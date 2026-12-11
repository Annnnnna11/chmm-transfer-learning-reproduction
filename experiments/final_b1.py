"""Bounded, continuous B1 follow-up using validated sampler checkpoints."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime,timezone
import json
import multiprocessing as mp
from pathlib import Path
from time import perf_counter,time

from experiments.slow_mixing import ROOT as PILOT, COLUMNS, DT, INTERVAL, BLOCK
from experiments.b1_formal import ROOT as PREVIOUS, load_case, get_model, SMALL
import numpy as np

from chmm_repro.config import rng, sha256, write_json
from chmm_repro.diagnostics import diagnose
from chmm_repro.formal_chains import save_npz
from chmm_repro.model import Weights, predict
from chmm_repro.orthogonal_ou import OrthogonalOU
from chmm_repro.platform_support import exclusive_lock
from chmm_repro.sampling import langevin_step

ROOT=Path("studies/03_small_scale_simulation/results/final_b1")
KEYS=("train_loss","test_loss","energy","hidden_sq_norm","readout_mean_sq",
      "parallel_sq_norm","orthogonal_sq_norm")
METHOD_KEYS=("test_loss","energy","parallel_sq_norm","readout_mean_sq")
METHODS=("A","B","C")
APPROX="Approximate Equilibrium Sampling"
STRICT="Strict Sampling Passed"
DIAG="Diagnostic Only"


def read(path):
    return json.loads(path.read_text())


def make_plan():
    out=ROOT/"final_experiment_manifest.json"
    if out.exists():
        return read(out)
    evidence=read(PILOT/"diagnostics.json")
    validation=read(PILOT/"slow_mixing_validation_tests.json")
    if not validation["passed"] or len(read(PILOT/"batches.json"))<27:
        raise RuntimeError("the preceding comparison is incomplete or failed its mathematical checks")
    methods={}
    for role in ("source","scratch","gamma1"):
        scores={}
        for method in METHODS:
            rows=[r for r in evidence if (r["role"],r["method"],r["comparison"])==(role,method,"same_wall")
                  and r["metric"] in METHOD_KEYS]
            if len(rows)!=4:
                raise RuntimeError(f"incomplete matched-wall evidence for {role}/{method}")
            # Test loss gets two votes; use a log-median to avoid one very large ratio dominating.
            ratios=[r["ess_speedup"] for r in rows for _ in range(2 if r["metric"]=="test_loss" else 1)]
            median=float(np.exp(np.median(np.log(ratios))))
            rhat=float(np.median([r["rhat"] for r in rows]))
            scores[method]={"score":median,"median_rhat":rhat,"observables":[
                {k:r[k] for k in ("metric","rhat","iat_physical","ess_per_wall_second","ess_speedup")} for r in rows]}
        order=sorted(scores,key=lambda m:(scores[m]["score"],-scores[m]["median_rhat"]),reverse=True)
        chosen=order[0]
        if scores["C"]["score"]>=.8*scores[chosen]["score"]:
            chosen="C"  # faster update and exact Gaussian factor are preferred within a 20% diagnostic tie
        methods[role]={"selected":chosen,"evidence":scores}
    paths=[PILOT/"diagnostics.json",PILOT/"manifest.json",PILOT/"slow_mixing_validation_tests.json",
           PILOT/"slow_mixing_validation_report.md",SMALL/"B1/config.json",SMALL/"B1/train_indices.json",
           SMALL/"B1/theory.json",SMALL/"B1/theory_predictions.npz",
           Path("data/reference.npz"),Path("docs/mathematics/formula_registry.md"),
           Path("chmm_repro/model.py"),Path("chmm_repro/sampling.py"),Path("chmm_repro/orthogonal_ou.py"),
           *sorted((PILOT/"chains").glob("*/*/lane*.npz")),
           *sorted(PREVIOUS.glob("*/chain_*/latest.npz")),
           PREVIOUS/"fixed/diagnostic_lane0.npz",PREVIOUS/"comparison.json",
           *sorted(Path("studies/01_reference_reproduction/results/formal_rho01/source").glob("chain_*/latest.npz"))]
    plan={"budget":read(ROOT/"budget.json"),"methods":methods,"protected_sha256":{str(p):sha256(p) for p in paths},
          "spec":{"dt":DT,"dtype":"float64","workers":4,"interval":INTERVAL,"checkpoint_steps":BLOCK,
                  "new_warmup_steps":100000,"first_primary_check":1000000,"check_stride":500000,
                  "evolution_cap":3000000,"collection_cap":1000000,
                  "window":"Evolving: up to last 1M steps after warmup; margin comparison: last 500k vs previous 500k; collection only for verdict.",
                  "approx":{"rhat":1.05,"ess":100,"loss_mcse":.005},
                  "strict":{"rhat":1.01,"ess":400,"loss_mcse":.005},
                  "exploratory":{"rhat":1.10,"ess":50},
                  "method_rule":"Same-wall log median across loss (two votes), energy, parallel norm and readout. C preferred within 20% of maximum nominal score for exact Gaussian block and cost. No theory used.",
                  "source_rule":"Lanes 0,1,2,3,0; choose 15%, 50%, 50%, 50%, 85% collection positions on nearest archived step. Keep a second lane-0 draw only if at least 2 IAT estimated separation; otherwise diagnostic.",
                  "mcse":"Loss ≤.005; remaining means ≤max(.005, 1% magnitude). Drift guard on both half-window means and between-chain standardized means via split rank R-hat.",
                  "step_bias":"Unresolved from historical half-step controls; no new step test."}}
    write_json(out,plan)
    return plan


def data_for(role,fixed):
    cfg,data=load_case("B1")
    source=None
    if fixed:
        with np.load(fixed,allow_pickle=False) as saved:
            source=saved["hidden"]
    model,x,y=get_model(cfg,data,role,source)
    return cfg,data,model,x,y


def worker(group,role,method,lane,requested,deadline,fixed,phase):
    cfg,_,model,x,y=data_for(role,fixed)
    split=OrthogonalOU(model,DT)
    folder=ROOT/"checkpoints"/group/f"chain_{lane}"
    folder.mkdir(parents=True,exist_ok=True)
    latest=folder/"latest.npz"
    condition=sha256(fixed) if fixed else ""
    labels=("final_b1",role,group,method,lane,condition)
    gen,og=(rng(*labels,part) for part in ("updates","orthogonal"))
    origin=None
    if role!="gamma1":
        origin=(PREVIOUS/role/f"chain_{lane}"/"latest.npz" if method=="A"
                else PILOT/"chains"/role/method/f"lane{lane}.npz")
    start=0
    historic=0
    trace=[]
    elapsed=0.
    if latest.exists() or origin is not None:
        with np.load(latest if latest.exists() else origin,allow_pickle=False) as cp:
            archived_dt=float(cp["dt"]) if "dt" in cp else read(PILOT/"manifest.json")["dt"]
            assert archived_dt==DT
            state=Weights(cp["hidden"],cp["readout"])
            dimension=cfg.data.n0 if method=="A" else split.q.shape[1]
            assert state.hidden.shape==(cfg.width,dimension) and state.readout.shape==(cfg.width,)
            assert np.isfinite(state.hidden).all() and np.isfinite(state.readout).all()
            perp=cp["orthogonal"] if "orthogonal" in cp else np.empty((0,0))
            if method=="B":
                assert perp.shape==(cfg.width,split.u.shape[1]) and np.isfinite(perp).all()
            if latest.exists():
                assert str(cp["condition_sha256"])==condition and str(cp["method"])==method
                historic=int(cp["historical_step"])
                start=int(cp["new_step"])
                trace=cp["trace"].tolist()
                elapsed=float(cp["seconds"])
            else:
                historic=int(cp["step"])
                assert cp["trace"][-1,0]==historic
                if "columns" in cp:
                    assert tuple(cp["columns"])==COLUMNS
            gen.bit_generator.state=json.loads(str(cp["rng"] if "rng" in cp else cp["rng_state"]))
            if "ou_rng" in cp:
                og.bit_generator.state=json.loads(str(cp["ou_rng"]))
    else:
        weights=Weights.initialize(cfg.width,cfg.data.n0,model.prior,rng(*labels,"initial"))
        scale=(.7,1.,1.,1.4)[lane]
        weights.hidden*=scale
        weights.readout*=scale
        state,perp=(weights,np.empty((0,0))) if method=="A" else split.split(weights)
    started=perf_counter()
    step=start
    shape=(cfg.width,split.u.shape[1])
    last_full=None
    n=0
    first=np.zeros(len(y))
    second=np.zeros(len(y))

    def observe():
        nonlocal n,last_full
        if method=="A":
            last_full=state
            active,orth=split.split(state)
        else:
            orth=split.refresh(shape,og) if method=="C" else perp
            last_full=split.reconstruct(state,orth)
            active=state
        prediction=predict(x,last_full)
        obs=model.observables(last_full)
        row=[step,elapsed+perf_counter()-started,obs["train_loss"],.5*np.mean((prediction-y)**2),
             obs["energy"],obs["hidden_sq_norm"],np.vdot(active.hidden,active.hidden),np.vdot(orth,orth),
             obs["readout_mean_sq"],active.hidden[0,0],orth[0,0],last_full.readout[0],prediction[0],prediction[1]]
        if not np.isfinite(row).all():
            raise RuntimeError(f"nonfinite state in {group}/{lane} at {step}")
        trace.append(row)
        if phase=="collection" and role!="source":
            first[:]+=prediction
            second[:]+=prediction**2
            n+=1

    def commit():
        save_npz(latest,new_step=step,historical_step=historic,method=method,dt=DT,
                 condition_sha256=condition,hidden=state.hidden,readout=state.readout,
                 orthogonal=perp if method=="B" else np.empty((0,0)),rng=json.dumps(gen.bit_generator.state),
                 ou_rng=json.dumps(og.bit_generator.state),trace=trace or np.empty((0,len(COLUMNS))),
                 columns=COLUMNS,seconds=elapsed+perf_counter()-started)

    if not latest.exists():
        commit()
        write_json(folder/"origin.json",{"historical_step":historic,"origin":str(origin) if origin else None,
                   "sha256":sha256(origin) if origin else None,"condition_sha256":condition,"method":method})
    while step<requested:
        if step%100==0 and time()>=deadline:
            break
        if method=="A":
            langevin_step(model,state,DT,gen)
        else:
            langevin_step(split.reduced,state,DT,gen)
            if method=="B":
                split.evolve(perp,og)
        step+=1
        if step%INTERVAL==0:
            observe()
        if step%BLOCK==0:
            if phase=="collection":
                if role=="source":
                    save_npz(folder/f"draw_{step:08d}.npz",hidden=last_full.hidden,readout=last_full.readout,
                             new_step=step,historical_step=historic)
                else:
                    save_npz(folder/f"prediction_{step:08d}.npz",first=first,second=second,count=n,
                             hidden=last_full.hidden,readout=last_full.readout,new_step=step)
                    first.fill(0)
                    second.fill(0)
                    n=0
            commit()
    return {"lane":lane,"historical":historic,"starting":start,"new_step":step//BLOCK*BLOCK,
            "seconds":perf_counter()-started}


def load_trace(group):
    traces=[]
    for lane in range(4):
        with np.load(ROOT/"checkpoints"/group/f"chain_{lane}/latest.npz",allow_pickle=False) as cp:
            traces.append(cp["trace"])
    end=min(len(t) for t in traces)
    return np.stack([trace[:end] for trace in traces])


def diagnose_window(trace,begin,end):
    rows=trace[:,(trace[0,:,0]>begin)&(trace[0,:,0]<=end),:]
    stats={}
    for name in KEYS:
        x=rows[:,:,COLUMNS.index(name)]
        d=diagnose(x,INTERVAL)
        if "rhat" not in d:
            stats[name]=d
            continue
        n=x.shape[1]//2
        change=float(abs(x[:,:n].mean()-x[:,-n:].mean()))
        mcse=d["mcse"]
        d["window_change"]=change
        d["lane_means"]=x.mean(axis=1)
        d["drift_ok"]=mcse is not None and change<=max(2*np.sqrt(2)*mcse,.01*abs(d["mean"]))
        d["mcse_ok"]=mcse is not None and mcse <= (.005 if name=="test_loss" else max(.005,.01*abs(d["mean"])))
        d["iat_physical"]=d["iat_steps"]*DT if d["iat_steps"] is not None else None
        duration=np.max(rows[:,-1,1]-rows[:,0,1])
        d["ess_per_active_wall_second"]=d["bulk_ess"]/duration if duration and d["bulk_ess"] else None
        stats[name]=d
    return stats


def classify(stats):
    for label,rhat,ess in ((STRICT,1.01,400),(APPROX,1.05,100)):
        if all(d.get("rhat") is not None and d["rhat"]<=rhat and d["bulk_ess"] is not None
               and d["bulk_ess"]>=ess and d["drift_ok"] and d["mcse_ok"] for d in stats.values()):
            return label
    return DIAG


def changes(trace,step):
    window=500000
    if step<1100000:
        return {}
    a=diagnose_window(trace,step-2*window,step-window)
    b=diagnose_window(trace,step-window,step)
    detail={}
    for k in KEYS:
        prev,cur=a[k],b[k]
        try:
            detail[k]={"rhat_drop":prev["rhat"]-cur["rhat"],"iat_fraction_drop":1-cur["iat"]/prev["iat"],
                       "ess_rate_fraction_gain":cur["ess_per_active_wall_second"]/prev["ess_per_active_wall_second"]-1,
                       "mean_drift_shrank":cur["window_change"]<prev["window_change"]}
        except (KeyError,TypeError,ZeroDivisionError):
            continue
    return detail


def run_group(group,role,method,fixed,deadline,budget,initial_rate):
    summary_path=ROOT/"groups"/f"{group}.json"
    if summary_path.exists():
        stored=read(summary_path)
        if stored["finished"]:
            return stored
    else:
        stored={"group":group,"role":role,"method":method,"fixed":str(fixed) if fixed else None,
                "decisions":[],"batches":[],"finished":False}
    rate=initial_rate
    for batch in stored["batches"]:
        advanced=batch["new_end"]-batch["start"]
        if advanced:
            rate=batch["batch_seconds"]/advanced
    step=stored["batches"][-1]["new_end"] if stored["batches"] else 0
    evolution=stored.get("collection_start")
    prev_pass=bool(stored.get("previous_pass",False))
    context=mp.get_context("spawn")
    with ProcessPoolExecutor(4,mp_context=context) as pool:
        def advance(goal,phase,cutoff):
            nonlocal step,rate
            start=step
            began=perf_counter()
            futures=[pool.submit(worker,group,role,method,lane,goal,cutoff,fixed,phase) for lane in range(4)]
            state=[f.result() for f in futures]
            step=min(x["new_step"] for x in state)
            duration=perf_counter()-began
            if step>start:
                rate=max(1e-6,duration/(step-start))
            stored["batches"].append({"phase":phase,"start":start,"new_end":step,"planned_end":goal,
                                       "batch_seconds":duration,"lanes":state})

        while evolution is None:
            # Reserve enough for the requested collection with the latest measured throughput.
            reserve=min(1000000*rate*1.2,max(25.,.40*(deadline-time())))
            more=int(max(0.,deadline-time()-reserve-5)/(1.15*rate))//BLOCK*BLOCK
            incr=min(500000,3000000-step,more)
            if incr<BLOCK:
                evolution=step
                stored["evolution_reason"]="wall allowance reserved for subsequent samples"
                break
            goal=step+incr
            advance(goal,"evolution",deadline-reserve)
            trace=load_trace(group)
            stats=diagnose_window(trace,max(100000,step-1000000),step)
            grade=classify(stats)
            delta=changes(trace,step)
            evidence=sum(((v["rhat_drop"]>=.01)+(v["iat_fraction_drop"]>=.2)+
                          (v["ess_rate_fraction_gain"]>=.2)>=2) and v["mean_drift_shrank"] for v in delta.values())
            passed=grade!=DIAG
            reason="stage target not met; continue"
            if step>=3000000 or step<goal or incr<500000:
                reason="evolution step or time limit; collect"
                evolution=step
            elif grade==STRICT and (prev_pass or evidence<2):
                reason="strict and stable; collect"
                evolution=step
            elif passed and prev_pass and evidence<2:
                reason="approximate target confirmed and no clear additional improvement; collect"
                evolution=step
            elif passed:
                reason="passed; confirm or continue while equal-window improvement persists"
            stored["decisions"].append({"new_step":step,"classification":grade,"reason":reason,
                                         "same_window_changes":delta,"improved_observables":evidence,
                                         "metrics":stats,"remaining_group_seconds":max(0,deadline-time()),
                                         "remaining_total_seconds":max(0,budget["compute_deadline"]-time()),
                                         "next_500k_seconds":rate*500000,"elapsed_total_seconds":time()-budget["started"]})
            prev_pass=passed
            stored["previous_pass"]=prev_pass
            if evolution is not None:
                stored["collection_start"]=evolution
                stored["evolution_reason"]=reason
            write_json(summary_path,stored)
            print(json.dumps({"group":group,"phase":"evolution","new_step":step,"grade":grade,"reason":reason,
                              "rhat":stats["test_loss"].get("rhat"),"ess":stats["test_loss"].get("bulk_ess"),
                              "remaining_wall":max(0,deadline-time())}),flush=True)
        stored["collection_start"]=evolution
        write_json(summary_path,stored)
        allowance=int(max(0.,deadline-time()-8)/(1.15*rate))//BLOCK*BLOCK
        goal=min(evolution+1000000,step+allowance)
        if goal>step:
            advance(goal,"collection",deadline)
        stats=diagnose_window(load_trace(group),evolution,step) if (step>evolution and step>=8000) else {}
        sample_grade=classify(stats) if stats else DIAG
        previous_grade=stored["decisions"][-1]["classification"] if stored["decisions"] else DIAG
        grade=sample_grade if previous_grade in (APPROX,STRICT) else DIAG
        exploratory=bool(stats) and all(d.get("rhat") is not None and d["rhat"]<=1.10 and d["bulk_ess"]>=50
                                      for d in stats.values())
        stored.update(finished=True,new_end=step,collection_steps=step-evolution,collection_metrics=stats,
                      classification=grade,collection_standalone_grade=sample_grade,
                      minimum_exploratory_reached=exploratory,seconds_per_step=rate,
                      finished_utc=datetime.now(timezone.utc).isoformat())
        write_json(summary_path,stored)
        print(json.dumps({"group":group,"phase":"finished","new_step":step,
                          "collection_steps":step-evolution,"classification":grade,
                          "test_rhat":stats.get("test_loss",{}).get("rhat"),
                          "test_ess":stats.get("test_loss",{}).get("bulk_ess")}),flush=True)
    return stored


def choose_sources(source):
    begin,end=source["collection_start"],source["new_end"]
    positions=list(zip((0,1,2,3,0),(.15,.5,.5,.5,.85)))
    entries=[]
    iat=max((v.get("iat_steps") or 0 for v in source["collection_metrics"].values()),default=float("inf"))
    for idx,(lane,fraction) in enumerate(positions):
        desired=begin+(end-begin)*fraction
        choices=sorted((ROOT/"checkpoints/source"/f"chain_{lane}").glob("draw_*.npz"))
        if not choices:
            continue
        valid=[path for path in choices if int(path.stem.split("_")[1])>begin]
        if idx==4 and entries:
            valid=[p for p in valid if int(p.stem.split("_")[1])!=entries[0]["new_step"]]
        if not valid:
            continue
        ranked=min(valid,key=lambda path:abs(int(path.stem.split("_")[1])-desired))
        with np.load(ranked,allow_pickle=False) as cp:
            step=int(cp["new_step"])
            enough=idx!=4 or step-entries[0]["new_step"]>=2*iat
            path=ROOT/"fixed_sources"/f"source_{idx:02d}.npz"
            save_npz(path,hidden=cp["hidden"],readout=cp["readout"])
            entries.append({"index":idx,"lane":lane,"new_step":step,"historical_step":int(cp["historical_step"]),
                            "path":str(path),"sha256":sha256(path),"selection_fraction":fraction,
                            "within_lane_iat_separation":bool(enough),
                            "source_classification":source["classification"] if enough else DIAG})
    write_json(ROOT/"source_selection.json",entries)
    return entries


def forward():
    plan=make_plan()
    budget=plan["budget"]
    rates={}
    batches=read(PILOT/"batches.json")
    for role,choice in plan["methods"].items():
        selected=choice["selected"]
        times=[b["batch_seconds"] for b in batches if (b["role"],b["method"])==(role,selected)]
        ends=[b["requested"] for b in batches if (b["role"],b["method"])==(role,selected)]
        rates[role]=sum(times)/max(ends)
    def deadline(minutes):
        return min(time()+60*minutes,budget["compute_deadline"]-300)
    source=run_group("source","source",plan["methods"]["source"]["selected"],None,deadline(60),budget,rates["source"])
    selected=choose_sources(source)
    run_group("scratch","scratch",plan["methods"]["scratch"]["selected"],None,deadline(40),budget,rates["scratch"])
    for i,entry in enumerate(selected):
        remaining=budget["compute_deadline"]-300-time()
        share=min(remaining/(len(selected)-i),35*60)
        if share<max(25,2*BLOCK*rates["gamma1"]):
            break
        run_group(f"gamma1_{entry['index']:02d}","gamma1",plan["methods"]["gamma1"]["selected"],
                  Path(entry["path"]),time()+share,budget,rates["gamma1"])


if __name__=="__main__":
    ROOT.mkdir(parents=True,exist_ok=True)
    with exclusive_lock(ROOT/"controller.lock"):
        forward()
