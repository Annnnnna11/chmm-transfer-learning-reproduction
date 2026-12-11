"""Staged B1 comparison of full Langevin, exact OU and lazy Gaussian refresh."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import multiprocessing
import os
from pathlib import Path
from time import perf_counter, time

from experiments.b1_formal import load_case, get_model, SMALL
import numpy as np

from chmm_repro.config import rng, seed_key, sha256, write_json
from chmm_repro.formal_chains import save_npz
from chmm_repro.model import Weights, predict
from chmm_repro.orthogonal_ou import OrthogonalOU
from chmm_repro.platform_support import peak_rss_bytes, exclusive_lock
from chmm_repro.sampling import langevin_step

ROOT=Path(os.environ.get("CHMM_SLOW_MIXING_ROOT","studies/03_small_scale_simulation/results/slow_mixing"))
FIXED=Path("studies/03_small_scale_simulation/results/B1_formal/fixed/diagnostic_lane0.npz")
DT=.001
INTERVAL=1000
BLOCK=10000
ROLES=("source","scratch","gamma1")
METHODS=("A","B","C")
COLUMNS=("step","seconds","train_loss","test_loss","energy","hidden_sq_norm",
         "parallel_sq_norm","orthogonal_sq_norm","readout_mean_sq","parallel_coordinate",
         "orthogonal_coordinate","readout_coordinate","prediction_0","prediction_1")


def prepare():
    role_config=SMALL/"B1/config.json"
    reference=Path("data/reference.npz")
    protect=[role_config,SMALL/"B1/train_indices.json",reference,FIXED,Path("chmm_repro/model.py"),
             Path("chmm_repro/sampling.py"),Path("docs/mathematics/formula_registry.md"),
             *sorted(Path("studies/03_small_scale_simulation/results/B1_formal").glob("*/chain_*/latest.npz"))]
    hashes={str(p):sha256(p) for p in protect}
    manifest=ROOT/"manifest.json"
    if manifest.exists():
        current=json.loads(manifest.read_text())
        if hashes!=current["inputs"]:
            raise RuntimeError("protected inputs changed")
        return current
    started=time()
    plan={"inputs":hashes,"started_unix":started,"deadline_unix":started+7200,
          "dt":DT,"interval":INTERVAL,"checkpoint_steps":BLOCK,"burn":50000,"workers":4,
          "status":"Diagnostic Only","fixed_source_scope":"historical 2M unaccepted lane 0; conditional only",
          "seed_rule":"identical initialization per role/lane; separate method/lane update and orthogonal PCG64 streams",
          "clock_rule":"cumulative four-worker calendar including setup, tests and checkpoints, calibrated per staged batch"}
    write_json(manifest,plan)
    return plan


def build(role,lane):
    cfg,data=load_case("B1")
    fixed=None
    if role=="gamma1":
        with np.load(FIXED,allow_pickle=False) as cp:
            fixed=cp["hidden"]
    model,x,y=get_model(cfg,data,role,fixed)
    seed=("small_scale","B1",role,lane) if role!="gamma1" else ("slow_mixing","B1",role,lane)
    initial=Weights.initialize(cfg.width,cfg.data.n0,model.prior,rng(*seed,"initial"))
    scale=(.7,1.,1.,1.4)[lane]
    initial.hidden*=scale
    initial.readout*=scale
    return model,x,y,initial,OrthogonalOU(model,DT)


def worker(role,method,lane,end,deadline,benchmark=False):
    model,x,y,initial,split=build(role,lane)
    active,perp=split.split(initial)
    weights=initial
    tokens=("slow_mixing",role,method,lane)
    gen,ou=(rng(*tokens,tag) for tag in ("updates","orthogonal"))
    start=0
    elapsed=0.
    trace=[]
    path=ROOT/"chains"/role/method/f"lane{lane}.npz"
    if path.exists() and not benchmark:
        with np.load(path,allow_pickle=False) as cp:
            start=int(cp["step"])
            elapsed=float(cp["seconds"])
            trace=cp["trace"].tolist()
            gen.bit_generator.state=json.loads(str(cp["rng"]))
            ou.bit_generator.state=json.loads(str(cp["ou_rng"]))
            weights=Weights(cp["hidden"],cp["readout"])
            if method!="A":
                active=weights
                if method=="B":
                    perp=cp["orthogonal"]
    started=perf_counter()
    current=start
    shape=perp.shape

    def update():
        if method=="A":
            langevin_step(model,weights,DT,gen)
        else:
            langevin_step(split.reduced,active,DT,gen)
            if method=="B":
                split.evolve(perp,ou)

    def full_state(refresh=True):
        if method=="A":
            return weights
        orth=split.refresh(shape,ou) if method=="C" and refresh else perp
        return split.reconstruct(active,orth)

    def observe():
        full=full_state(current>0)
        if method=="A":
            parallel,orth=split.split(full)
        else:
            parallel=active
            orth=full.hidden@split.u if method=="C" else perp
        values=model.observables(full)
        prediction=predict(x,full)
        row=[current,elapsed+perf_counter()-started,values["train_loss"],.5*np.mean((prediction-y)**2),
             values["energy"],values["hidden_sq_norm"],np.vdot(parallel.hidden,parallel.hidden),
             np.vdot(orth,orth),values["readout_mean_sq"],parallel.hidden[0,0],orth[0,0],
             full.readout[0],prediction[0],prediction[1]]
        if not np.isfinite(row).all():
            raise RuntimeError(f"nonfinite {role}/{method}/{lane}/{current}")
        trace.append(row)

    if benchmark:
        update()
        started=perf_counter()
        for _ in range(end):
            update()
        per_step=(perf_counter()-started)/end
        started=perf_counter()
        for _ in range(30):
            full_state()
        reconstruction=(perf_counter()-started)/30
        started=perf_counter()
        for i in range(10):
            current=i+1
            observe()
        return {"role":role,"method":method,"lane":lane,"updates":end,"seconds_per_update":per_step,
                "seconds_per_reconstruction":reconstruction,"seconds_per_observation":(perf_counter()-started)/10,
                "peak_rss_bytes":peak_rss_bytes()}
    if not trace:
        observe()

    def commit():
        state=weights if method=="A" else active
        save_npz(path,step=current,seconds=elapsed+perf_counter()-started,hidden=state.hidden,
                 readout=state.readout,orthogonal=perp if method=="B" else np.empty((0,0)),
                 rng=json.dumps(gen.bit_generator.state),ou_rng=json.dumps(ou.bit_generator.state),
                 stream_key=seed_key(*tokens,"updates"),ou_stream_key=seed_key(*tokens,"orthogonal"),
                 columns=COLUMNS,trace=trace)

    if not path.exists():
        commit()
    while current<end:
        if current%100==0 and time()>=deadline:
            break
        update()
        current+=1
        if current%INTERVAL==0:
            observe()
        if current%BLOCK==0:
            commit()
    return {"role":role,"method":method,"lane":lane,"requested":end,"last_complete":current//BLOCK*BLOCK,
            "elapsed":perf_counter()-started,"peak_rss_bytes":peak_rss_bytes()}


def execute(role,end,deadline,benchmark=False,methods=METHODS):
    ctx=multiprocessing.get_context("spawn")
    log=[]
    for method in methods:
        started=perf_counter()
        with ProcessPoolExecutor(4,mp_context=ctx) as pool:
            jobs=[pool.submit(worker,role,method,lane,end,deadline,benchmark) for lane in range(4)]
            lanes=[f.result() for f in jobs]
        item={"role":role,"method":method,"requested":end,"batch_seconds":perf_counter()-started,"lanes":lanes}
        print(json.dumps(item),flush=True)
        log.append(item)
    return log


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=("benchmark","run"))
    args=parser.parse_args()
    ROOT.mkdir(parents=True,exist_ok=True)
    with exclusive_lock(ROOT/"run.lock"):
        plan=prepare()
        deadline=plan["deadline_unix"]
        if args.stage=="benchmark":
            reports=[row for role in ROLES for row in execute(role,2000,deadline,True)]
            write_json(ROOT/"benchmark_raw.json",reports)
        else:
            benchmark=json.loads((ROOT/"benchmark_raw.json").read_text())
            forecast=sum(max(w["seconds_per_update"]+w["seconds_per_observation"]/INTERVAL
                             for w in row["lanes"]) *500000 for row in benchmark)
            # Checkpoint/startup and resource-contention margin.
            print(json.dumps({"pilot2_estimated_seconds":1.6*forecast+120,"remaining_seconds":deadline-time()}),flush=True)
            if time()+1.6*forecast+120>deadline-600:
                raise RuntimeError("pilot2 forecast exceeds the authorized wall budget")
            ledger=ROOT/"batches.json"
            history=json.loads(ledger.read_text()) if ledger.exists() else []
            for role in ROLES:
                for end in (10000,100000,500000):
                    for method in METHODS:
                        if any((r["role"],r["method"],r["requested"])==(role,method,end)
                               and all(lane["last_complete"]>=end for lane in r["lanes"]) for r in history):
                            continue
                        recent=execute(role,end,deadline-600,methods=(method,))
                        history.extend(recent)
                        write_json(ledger,history)
                        if not all(lane["last_complete"]>=end for lane in recent[0]["lanes"]):
                            return
            # Extend the cheap branch only where needed to improve common-wall coverage.
            for row in benchmark:
                if row["method"]!="C":
                    continue
                role=row["role"]
                if any((r["role"],r["method"],r["requested"])==(role,"C",1000000)
                       and all(lane["last_complete"]>=1000000 for lane in r["lanes"]) for r in history):
                    continue
                spent={m:sum(r["batch_seconds"] for r in history if r["role"]==role and r["method"]==m) for m in METHODS}
                marginal=max(w["seconds_per_update"]+w["seconds_per_observation"]/INTERVAL for w in row["lanes"])
                if spent["C"]>=min(spent["A"],spent["B"]) or time()+1.8*marginal*500000+10>=deadline-600:
                    continue
                started=perf_counter()
                with ProcessPoolExecutor(4,mp_context=multiprocessing.get_context("spawn")) as pool:
                    futures=[pool.submit(worker,role,"C",lane,1000000,deadline-600) for lane in range(4)]
                    lanes=[future.result() for future in futures]
                item={"role":role,"method":"C","requested":1000000,"batch_seconds":perf_counter()-started,"lanes":lanes}
                print(json.dumps(item),flush=True)
                history.append(item)
                write_json(ROOT/"batches.json",history)


if __name__=="__main__":
    main()
