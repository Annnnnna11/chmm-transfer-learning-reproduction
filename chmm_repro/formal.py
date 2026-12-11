"""Run the approved CHMM reference experiment under one persistent deadline."""
import argparse
from datetime import datetime, timezone, timedelta
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

import numpy as np

from .config import json_dumps, load_config, rng, seed_key, sha256, write_json
from .data import CHMM, statistics
from .diagnostics import summarize_conditions
from .experiments import environment
from .formal_chains import BURN_LIMIT, BASE_INTERVAL, diagnostics, get_draws, read_status, save_npz
from .platform_support import exclusive_lock
from .model import frozen_observables, frozen_posterior
from .theory import solve_points

OUTPUT = Path("studies/01_reference_reproduction/results/formal_rho01")
CONFIG = Path("studies/01_reference_reproduction/configs/chmm_reference.json")
DATA = Path("data/reference.npz")
METRICS = ("test_loss", "readout_mean_sq")
ENV = {**os.environ, "PYTHONUTF8":"1", **{k: os.environ.get(k,"1") for k in ("OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")}}
DAILY_FIGURES = OUTPUT / "figures"
STOP = False


class StopRun(Exception):
    pass


def _stop(*_):
    global STOP
    STOP = True


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def active_budget(root):
    pointer = root / "active_continuation.json"
    if not pointer.exists():
        return read_json(root / "budget.json")
    name = read_json(pointer)["name"]
    if not name.startswith("budget_") or Path(name).name != name or not name.endswith(".json"):
        raise ValueError("invalid continuation budget pointer")
    return read_json(root / "continuation_budgets" / name)


def create_budget(root, hours, cutoff):
    import math
    now = datetime.now(timezone.utc)
    if hours is not None:
        if not math.isfinite(hours) or hours <= 1:
            raise ValueError("total hours must be finite and greater than the one-hour report reserve")
        cutoff = now + timedelta(hours=hours-1)
    else:
        cutoff = datetime.fromisoformat(cutoff)
        if cutoff.utcoffset() is None or cutoff <= now:
            raise ValueError("the compute deadline must be future ISO-8601 with an explicit UTC offset")
    budget = {"started_unix":now.timestamp(),"compute_deadline_unix":cutoff.timestamp(),
              "report_deadline_unix":(cutoff+timedelta(hours=1)).timestamp(),
              "gate1_planning_hours":3.5, "historical_budget_sha256":sha256(root / "budget.json")}
    name = now.strftime("budget_%Y%m%dT%H%M%S%fZ.json")
    write_json(root / "continuation_budgets" / name,budget)
    write_json(root / "active_continuation.json",{"name":name})


def utc(timestamp):
    return datetime.fromtimestamp(timestamp, timezone.utc).isoformat()


def progress(root, stage, **kwargs):
    budget = active_budget(root)
    now = time.time()
    status = {"timestamp_utc": utc(now), "stage": stage,
              "elapsed_seconds": now-budget["started_unix"],
              "remaining_compute_seconds": max(0, budget["compute_deadline_unix"]-now),
              "compute_deadline_utc": utc(budget["compute_deadline_unix"]),
              "report_deadline_utc": utc(budget["report_deadline_unix"]), **kwargs}
    write_json(root / "status.json", status)
    with (root / "progress.jsonl").open("a", encoding="utf-8") as f:
        f.write(json_dumps(status, ensure_ascii=False)+"\n")
    print(json_dumps(status, ensure_ascii=False), flush=True)


def compact(report):
    return {key: {field: value.get(field) for field in ("rhat","bulk_ess","raw_ess","iat_steps","mcse","mean")}
            for key,value in report.get("observables",{}).items()
            if key in report.get("required_observables",[])}


class FormalRun:
    def __init__(self, root, config_path, data_path):
        self.root, self.config_path, self.data_path = root, config_path, data_path
        self.budget = active_budget(root)
        self.deadline = self.budget["compute_deadline_unix"]
        self.config = load_config(config_path)
        self.digest = sha256(data_path)
        if (self.config.scope != "reference" or self.config.couplings != (0,1,"freeze") or
                (self.config.data.ps,self.config.data.pt,self.config.data.n0,self.config.data.latent,
                 self.config.width,self.config.data.test,self.config.data.rho,
                 self.config.source.temperature,self.config.target.temperature,
                 self.config.source_configurations) != (800,200,500,300,500,10000,.1,.01,.01,10)):
            raise ValueError("configuration differs from the authorized reference run")
        if self.digest != read_json(data_path.with_suffix(".json"))["sha256"]:
            raise ValueError("saved reference dataset digest changed")
        if self.digest != "a8ed258ec320f6b4aeb2c6d3d556702605fa9e8ca4c0aee1f55528c52a801f4b":
            raise ValueError("this run requires the previously validated reference NPZ")
        self.data = CHMM.load(data_path,self.config.data)
        self.bench = read_json(Path("studies/01_reference_reproduction/results/benchmark.json"))["timings"]
        self.paths = {"gate1": "Incomplete", "gate2": "Incomplete"}
        summary = self.root / "gate_status.json"
        if summary.exists():
            self.paths = read_json(summary)

    def initialize(self):
        # Write an immutable experiment contract. A resume verifies it instead of starting a fresh budget.
        from dataclasses import asdict
        p = self.root / "manifest.json"
        identity = {
            "data_sha256": self.digest,"config_sha256":sha256(self.config_path),
            "formula_sha256":sha256(Path("docs/mathematics/formula_registry.md")),
            "requirements_sha256":sha256(Path("requirements.lock")),"budget":read_json(self.root / "budget.json"),
            "config":asdict(self.config),"source_selection":"round-robin over independently seeded within-chain strata",
            "ten_order":[i%4 for i in range(10)],"five_subset":[0,1,2,3,4],
            "diagnostic_window":"common equal scheduled suffix; rank/folded split compares early and late",
            "burn_adaptation":"start 100000; every 50k physical-equivalent steps, after drift in at least two metrics, "
                              "discard the earlier half progressively, up to 1000000 physical-equivalent steps",
            "step_bias_rule":"pass existing tolerance plus two-sided 95% error interval confined to 1% relative scale",
            "prior_code_sha256": {x.name:sha256(x) for x in (
                Path("chmm_repro/theory.py"),Path("chmm_repro/formal_chains.py"),Path("chmm_repro/diagnostics.py"),
                Path("chmm_repro/model.py"),Path("chmm_repro/sampling.py"))},
        }
        identity=json.loads(json.dumps(identity))
        if p.exists() and read_json(p)["identity"] != identity:
            raise ValueError("formal run manifest differs; existing checkpoint is preserved")
        if not p.exists():
            write_json(p,{"identity":identity,"environment":environment()})

    def theory(self):
        path=self.root / "theory.json"
        if path.exists():
            return read_json(path)
        # The standalone numerical check can be prepared while source chains run.
        # It carries no simulated observables and does not authorize a target chain.
        try:
            theory,predictions = solve_points(CHMM.load(self.data_path,self.config.data),self.config)
        except (ValueError, RuntimeError, np.linalg.LinAlgError) as error:
            theory,predictions={"points":[],"error":str(error)},{}
        theory.update(dataset_sha256=self.digest,interpretation="Independent numerical theory; no paired validation yet")
        save_npz(self.root / "theory_predictions.npz",**{
            f"{label}_{key}":a for key,pair in predictions.items() for label,a in zip(("mean","variance"),pair)})
        write_json(path,theory)
        return theory

    def guard(self, minimum=0):
        if STOP:
            raise StopRun("operator interruption; durable checkpoints retained")
        if time.time()+max(40,minimum)>=self.deadline:
            raise StopRun("remaining compute time is insufficient for the next sampling block")
        if shutil.disk_usage(self.root).free < 3*(2**30):
            raise StopRun("remaining disk space is insufficient for safe checkpoint commits")

    def status(self, group):
        return [read_status(self.root/group,index) for index in range(4)]

    def seconds_per_step(self, group):
        rates=[s["seconds"]/s["step"] for s in self.status(group) if s["step"]>=5000 and s["seconds"]>0]
        if rates:
            return max(rates)
        benchmark = ("source" if group=="source" else "gamma_0" if group=="gamma_0"
                     else "freeze" if group.endswith("_freeze") else "gamma_1")
        return self.bench[benchmark]["seconds_per_step_median"]*1.15

    def bootstrapped(self):
        if not (self.root/"bootstrap_pids.json").exists():
            return
        check = [self.root/f"launch_source_{i}.log" for i in range(4)]
        last = time.time()
        while True:
            self.guard()
            statuses = self.status("source")
            if all(s["step"]>=150000 and check[i].read_text().strip() for i,s in enumerate(statuses)):
                return
            if any(s["failure"] or "Traceback" in check[i].read_text() for i,s in enumerate(statuses)):
                raise StopRun("initial source worker failed; inspect launch_source logs")
            latest=[self.root/"source"/f"chain_{i}"/"latest.npz" for i in range(4) if statuses[i]["step"]<150000]
            if latest and any(time.time()-(p.stat().st_mtime if p.exists() else self.budget["started_unix"])>300 for p in latest):
                raise StopRun("initial source checkpoints have not advanced for five minutes; inspect worker logs")
            if all(s["step"]>=108000 for s in statuses):
                diag=diagnostics(self.root/"source",100000,.001,group="source")
                write_json(self.root/"source"/"bootstrap_diagnostics.json",diag)
                detail=compact(diag)
            else:
                detail={}
            if time.time()-last>=55 or last==0:
                progress(self.root,"gate1_source",chain_steps=[s["step"] for s in statuses],
                         diagnostic_preview=detail, estimated_seconds_to_initial_checkpoint=max(
                             (150000-min(s["step"] for s in statuses))*self.seconds_per_step("source"),0))
                last=time.time()
            time.sleep(12)

    def advance(self, group, end, dt, fixed=None):
        rates=self.seconds_per_step(group)
        statuses=self.status(group)
        work=max(end-s["step"] for s in statuses)
        if work<=0:
            return
        # Include checkpoint and dispatch headroom, resize a proposed block near deadline.
        self.guard()
        can_do=int((self.deadline-time.time()-50)/(rates*1.15))
        if can_do < BASE_INTERVAL:
            raise StopRun("budget cannot fit another complete observation interval")
        if can_do < work:
            finish=min(s["step"] for s in statuses)+can_do
            if any(s["step"]>finish for s in statuses):
                raise StopRun("budget cannot bring uneven chains to a common observation window")
            end=(finish//BASE_INTERVAL)*BASE_INTERVAL
        folder=self.root/group
        folder.mkdir(parents=True,exist_ok=True)
        jobs=[]
        progress(self.root,"advancing_chains",group=group,dt=dt,ends_at=end,
                 chain_steps=[s["step"] for s in statuses],
                 estimated_seconds_for_block=round(max(end-s["step"] for s in statuses)*rates,1))
        for index,s in enumerate(statuses):
            if s["step"]>=end:
                continue
            if s["failure"]:
                raise StopRun(f"{group}/chain_{index} recorded {s['failure']}")
            command=[sys.executable,"-m","chmm_repro.formal_chains","--root",str(self.root),
                     "--config",str(self.config_path),"--data",str(self.data_path),"--group",group,
                     "--chain",str(index),"--target",str(end),"--deadline",str(self.deadline),"--dt",str(dt)]
            if fixed is not None:
                command+=["--fixed",str(fixed)]
            with (folder/f"chain_{index}.log").open("ab") as stream:
                jobs.append(subprocess.Popen(command,stdout=stream,stderr=stream,env=ENV,stdin=subprocess.DEVNULL))
        last=time.time()
        while any(p.poll() is None for p in jobs):
            if STOP:
                for child in jobs:
                    if child.poll() is None:
                        child.send_signal(signal.SIGTERM)
                for child in jobs:
                    child.wait()
                self.guard()
            if time.time()-last>=58:
                progress(self.root,"sampling",group=group,chain_steps=[s["step"] for s in self.status(group)],
                         pending_block_end=end)
                last=time.time()
            time.sleep(2)
        if any(p.returncode !=0 for p in jobs):
            raise StopRun(f"chain worker failed in {group}; inspect log")
        if min(s["step"] for s in self.status(group))<end:
            raise StopRun(f"compute deadline hit in {group}; current states saved")
        self.guard()

    def assess(self,group,burn,dt):
        folder=self.root/group
        diag=diagnostics(folder,burn,dt,group=group)
        diag["status_label"]= "Accepted Formal Result" if diag["accepted"] else "Diagnostic Only"
        write_json(folder/"diagnostics.json",diag)
        progress(self.root,"assessing",group=group,accepted=diag["accepted"],burn_steps=burn,
                 chain_steps=diag["chain_end_steps"],metrics=compact(diag),
                 seconds_per_parallel_step=self.seconds_per_step(group))
        return diag

    def next_burn(self, diag, dt):
        burn,end=diag["burn_steps"],diag["common_end_step"]
        ratio=.001/dt
        drifts=sum((value.get("rhat") or 0)>1.01 for name,value in diag.get("observables",{}).items()
                   if name in diag.get("required_observables",[]))
        if drifts>=2 and end-burn>=round(100000*ratio):
            return min(round(BURN_LIMIT*ratio), max(burn, (end//2000)*1000))
        return burn

    def fit_group(self, group, dt, fixed=None):
        folder=self.root/group
        old=read_json(folder/"diagnostics.json") if (folder/"diagnostics.json").exists() else None
        ratio=.001/dt
        burn=old["burn_steps"] if old else round(100000*ratio)
        migrated = self.root/"migration_audit.json"
        if group == "source" and migrated.exists() and migrated.is_file():
            audit = read_json(migrated)
            reports = audit["chains"]
            if all(read_status(folder,i)["step"] == record["step"] and
                   sha256(folder/f"chain_{i}/latest.npz") == record["latest_sha256"]
                   for i,record in enumerate(reports)):
                burn = max(burn, audit["recovered_source_diagnostics"]["burn_steps"])
        if old and old["accepted"] and old["burn_steps"] == burn:
            return old
        if min(s["step"] for s in self.status(group))<round(150000*ratio):
            self.advance(group,round(150000*ratio),dt,fixed)
        while True:
            diag=self.assess(group,burn,dt)
            if diag["accepted"]:
                return diag
            if any(s["failure"] for s in self.status(group)):
                raise StopRun(f"{group} recorded a non-finite or failed chain")
            new_burn=self.next_burn(diag,dt)
            if burn>=round(BURN_LIMIT*ratio) and sum((v.get("rhat") or 0)>1.01 for v in diag["observables"].values())>=2:
                raise StopRun(f"{group} remains nonstationary at the burn-in ceiling")
            burn=new_burn
            remaining=self.deadline-time.time()
            step_cost=self.seconds_per_step(group)
            max_block=int(max(0,remaining-80)/(step_cost*1.2))
            # Continue in bounded blocks; never equate the burn-in ceiling with a post-burn sample limit.
            block=min(round(50000*ratio), (max_block//BASE_INTERVAL)*BASE_INTERVAL)
            if block<8000:
                raise StopRun(f"insufficient time to improve {group} sampling diagnostics")
            self.advance(group,diag["common_end_step"]+block,dt,fixed)

    def extract(self, diag):
        root=self.root/"accepted_source"
        if (root/"selection.json").exists():
            meta=read_json(root/"selection.json")
            if any(sha256(root/f"source_{i:02d}_hidden.npy") != row["hidden_sha256"]
                   for i,row in enumerate(meta["draws"])):
                raise ValueError("extracted weights changed after selection")
            return meta
        if not diag["accepted"]:
            raise ValueError("source not accepted")
        root.mkdir(exist_ok=True)
        steps=np.arange(diag["burn_steps"]+BASE_INTERVAL,diag["common_end_step"]+1,BASE_INTERVAL)
        chosen, weights = {}, {}
        for chain in range(4):
            count=len(range(chain,10,4))
            generator=rng("formal_source_extraction",self.config.data.instance,chain)
            picked=[int(generator.choice(stratum)) for stratum in np.array_split(steps,count)]
            chosen[chain]=picked
            weights[chain]=get_draws(self.root/"source",chain,picked)
        rows=[]
        for i in range(10):
            chain,within=i%4,i//4
            step=chosen[chain][within]
            hidden,readout=weights[chain][step]
            # Selection metadata is committed only after all weight files are durable.
            np.save(root/f"source_{i:02d}_hidden.npy",hidden,allow_pickle=False)
            save_npz(root/f"source_{i:02d}.npz",hidden=hidden,readout=readout)
            rows.append({"id":i,"chain":chain,"step":step,
                         "hidden_sha256":sha256(root/f"source_{i:02d}_hidden.npy"),
                         "selection_stream":seed_key("formal_source_extraction",self.config.data.instance,chain)})
        meta={"draws":rows,"reduced_subset":[0,1,2,3,4],"eligible_window":[int(steps[0]),int(steps[-1])]}
        write_json(root/"selection.json",meta)
        return meta

    def fixed_path(self,index):
        return self.root/"accepted_source"/f"source_{index:02d}_hidden.npy"

    def step_comparison(self, main, fine):
        values={}
        shared_burn=max(main["burn_steps"],fine["burn_steps"]//2)
        shared_end=max(main["common_end_step"],fine["common_end_step"]//2)
        self.advance("source_00_gamma_1",shared_end,.001,self.fixed_path(0))
        self.advance("source_00_gamma_1_half",2*shared_end,.0005,self.fixed_path(0))
        main=self.assess("source_00_gamma_1",shared_burn,.001)
        fine=self.assess("source_00_gamma_1_half",2*shared_burn,.0005)
        for key in sorted(set(main["required_observables"]) & set(fine["required_observables"])):
            a,b=(report["observables"].get(key,{}) for report in (main,fine))
            if any(item.get("mcse") is None for item in (a,b)):
                values[key]={"status":"undetermined"}
                continue
            difference=b["mean"]-a["mean"]
            combined=float(np.hypot(a["mcse"],b["mcse"]))
            scale=max(abs(a["mean"]),abs(b["mean"]))
            tol=max(2*combined,.01*scale)
            ci_width=1.96*combined
            resolution=ci_width<=.01*scale
            status=("accepted" if resolution and abs(difference)+ci_width<=tol else
                    "difference_exceeds_tolerance" if resolution and abs(difference)-ci_width>tol else "undetermined")
            values[key]={"status":status,"dt_estimate":a["mean"],"half_dt_estimate":b["mean"],
                         "signed_half_minus_main":difference,"combined_mcse":combined,
                         "tolerance":tol,"ci95_half_width":ci_width}
        accepted=main["accepted"] and fine["accepted"] and all(values.get(k,{}).get("status")=="accepted" for k in METRICS)
        result={"accepted":accepted,"comparison":values,"physical_window":[.001*shared_burn,.001*shared_end],
                "main_pass":main["accepted"],"half_pass":fine["accepted"]}
        write_json(self.root/"step_comparison.json",result)
        return result,main,fine

    def gate1(self):
        self.bootstrapped()
        source=self.fit_group("source",.001)
        self.extract(source)
        main=self.fit_group("source_00_gamma_1",.001,self.fixed_path(0))
        # Extend the finer-step run to the coarse run's physical endpoint from the outset.
        self.advance("source_00_gamma_1_half",2*main["common_end_step"],.0005,self.fixed_path(0))
        fine=self.fit_group("source_00_gamma_1_half",.0005,self.fixed_path(0))
        while True:
            comparison,main,fine=self.step_comparison(main,fine)
            progress(self.root,"gate1_step_comparison",**comparison)
            if comparison["accepted"]:
                return
            if any(comparison["comparison"].get(key,{}).get("status")=="difference_exceeds_tolerance" for key in METRICS):
                raise StopRun("representative step-size bias exceeds the approved tolerance; Gate 2 held")
            current=main["common_end_step"]
            extend=50000
            self.guard(extend*(self.seconds_per_step("source_00_gamma_1")+
                               2*self.seconds_per_step("source_00_gamma_1_half"))*1.15)
            self.advance("source_00_gamma_1",current+extend,.001,self.fixed_path(0))
            self.advance("source_00_gamma_1_half",2*(current+extend),.0005,self.fixed_path(0))

    def freeze_validation(self,index,diag):
        folder=self.root/f"source_{index:02d}_freeze"
        fixed=np.load(self.fixed_path(index),allow_pickle=False)
        mu,cov=frozen_posterior(self.data.xt,self.data.yt,fixed,self.config.target)
        exact=frozen_observables(self.data.x_test,self.data.y_test,fixed,mu,cov)
        steps=list(range(diag["burn_steps"]+BASE_INTERVAL,diag["common_end_step"]+1,BASE_INTERVAL))
        readouts=np.concatenate([np.stack([draws[s][1] for s in steps])
                                 for draws in [get_draws(folder,i,steps,frozen=True) for i in range(4)]])
        sample_mean,sample_cov=readouts.mean(axis=0),np.cov(readouts,rowvar=False)
        sample=frozen_observables(self.data.x_test,self.data.y_test,fixed,sample_mean,sample_cov)
        # Marginal predictive moments above use the unbiased sample covariance.
        # Official estimates below use posterior averages of per-draw observables.
        sample_values={k:diag["observables"][k]["mean"] for k in METRICS}
        stats={"exact":{k:exact[k] for k in METRICS},"simulation":sample_values,
               "prediction_mean_rmse":float(np.sqrt(np.mean((exact["prediction_mean"]-sample["prediction_mean"])**2))),
               "prediction_variance_rmse":float(np.sqrt(np.mean((exact["prediction_variance"]-sample["prediction_variance"])**2))),
               "readout_mean_rmse":float(np.sqrt(np.mean((mu-sample_mean)**2))),
               "readout_covariance_rmse":float(np.sqrt(np.mean((cov-sample_cov)**2)))}
        stats["accepted"]=all(abs(sample_values[k]-exact[k]) <=
                              max(2*diag["observables"][k]["mcse"], .01*abs(exact[k])) for k in METRICS)
        save_npz(folder/"frozen_moments.npz",exact_mean=mu,exact_cov=cov,readout_mean=sample_mean,
                 readout_cov=sample_cov,**{f"exact_{k}":v for k,v in exact.items()},
                 **{f"sample_{k}":v for k,v in sample.items()})
        write_json(folder/"frozen_comparison.json",stats)
        return stats

    def gate2(self):
        representative=read_json(self.root/"source_00_gamma_1"/"diagnostics.json")
        steps=representative["common_end_step"]
        base=self.seconds_per_step("source_00_gamma_1")
        fixed=self.fixed_path(0)
        # Estimate each unknown group with the representative cost, except for the
        # analytically cheaper frozen drift, whose measured rate is used.
        freeze=self.seconds_per_step("source_00_freeze")
        available=max(0,self.deadline-time.time()-60)
        existing=read_json(self.root/"gate2_plan.json") if (self.root/"gate2_plan.json").exists() else None
        choices={}
        for k in range(1,11):
            choices[k]=((k*steps*base)+(k*steps*freeze))*1.2
        k = 10 if choices[10]<=available else 5 if choices[5]<=available else max(
            (n for n in range(1,5) if choices[n]<=available),default=0)
        k=existing["planned_k"] if existing else k
        plan={"planned_k":k,"selected_source_ids":list(range(k)),"estimated_seconds":choices.get(k,0),
              "available_seconds_at_decision":available,"representative_steps":steps,
              "label":"Original k=10" if k==10 else "Reduced-budget Reproduction",
              "gamma_zero_reuse":"one source-independent group, no across-source SD"}
        if not existing:
            write_json(self.root/"gate2_plan.json",plan)
        if k==0:
            raise StopRun("insufficient budget for a complete three-condition comparison")
        self.fit_group("gamma_0",.001)
        for i in range(k):
            freeze_group=f"source_{i:02d}_freeze"
            self.guard(min(choices[k]/max(k,1),steps*(base+freeze))*0.5)
            self.fit_group(f"source_{i:02d}_gamma_1",.001,self.fixed_path(i))
            freeze_diag=self.fit_group(freeze_group,.001,self.fixed_path(i))
            if not self.freeze_validation(i,freeze_diag)["accepted"]:
                progress(self.root,"frozen_baseline_mismatch",source_id=i)
            self.compare()
        return plan

    def compare(self):
        theory=read_json(self.root/"theory.json") if (self.root/"theory.json").exists() else {"points":[]}
        def load(group):
            p=self.root/group/"diagnostics.json"
            return read_json(p) if p.exists() else {}
        zero=load("gamma_0")
        gate1=self.paths.get("gate1")=="Accepted Formal Result"
        valid={}
        conditions={}
        paired_complete=[]
        for i in range(10):
            one=load(f"source_{i:02d}_gamma_1")
            freeze=load(f"source_{i:02d}_freeze")
            oracle=self.root/f"source_{i:02d}_freeze"/"frozen_comparison.json"
            check=read_json(oracle) if oracle.exists() else {}
            accepted_one=gate1 and one.get("accepted",False)
            accepted_freeze=gate1 and freeze.get("accepted",False) and check.get("accepted",False)
            conditions[str(i)]={"gamma_1":"Accepted Formal Result" if accepted_one else "Diagnostic Only" if one else "Incomplete",
                               "freeze":"Accepted Formal Result" if accepted_freeze else "Failed Validation" if check else "Diagnostic Only" if freeze else "Incomplete"}
            if gate1 and zero.get("accepted") and accepted_one and accepted_freeze:
                paired_complete.append(i)
            if accepted_one or accepted_freeze:
                valid[i]=(one,freeze)
        rows=[]
        for gamma in (0,1,"freeze"):
            point=next((p for p in theory.get("points",[]) if p["gamma"]==gamma),{})
            for metric in METRICS:
                if gamma==0 and gate1 and zero.get("accepted"):
                    obs=zero["observables"][metric]
                    sim={"mean":obs["mean"],"source_sd":None,
                         "conditional_mcse_of_mean":obs["mcse"],"k":0}
                elif gamma!=0 and paired_complete:
                    sim=summarize_conditions([valid[i][0 if gamma==1 else 1] for i in paired_complete],metric)
                else:
                    sim=None
                accepted=sim is not None and point.get("status")=="accepted" and bool(paired_complete)
                estimate=sim["mean"] if sim else None
                predicted=point.get(metric) if point.get("status")=="accepted" else None
                difference=estimate-predicted if accepted else None
                rows.append({"gamma":gamma,"metric":metric,"theory":predicted,"simulation":estimate,
                             "status":"Accepted Formal Result" if accepted else "Incomplete",
                             "source_k":sim["k"] if sim else 0,
                             "source_sd":sim.get("source_sd") if sim else None,
                             "conditional_mcse":sim.get("conditional_mcse_of_mean") if sim else None,
                             "signed_error":difference,"absolute_error":abs(difference) if difference is not None else None})
        errors={}
        for metric in METRICS:
            vals=[row["signed_error"] for row in rows if row["metric"]==metric and row["signed_error"] is not None]
            errors[metric]={"condition_count":len(vals),"paired_source_k":len(paired_complete),
                            "mae":float(np.mean(np.abs(vals))) if vals else None,
                            "rmse":float(np.sqrt(np.mean(np.square(vals)))) if vals else None}
        result={"actual_paired_k":len(paired_complete),"completed_source_ids":paired_complete,
                "condition_statuses":conditions,"rows":rows,"error_metrics":errors,"shared_gamma_zero":True}
        write_json(self.root/"comparison.json",result)
        return result

    def run(self):
        self.initialize()
        statistics(self.data,self.root/"data_statistics")
        theory=self.theory()
        progress(self.root,"theory_preflight",points=[{"gamma":p["gamma"],"status":p["status"]}
                                                      for p in theory.get("points",[])])
        try:
            if self.paths.get("gate1")!="Accepted Formal Result":
                self.gate1()
                self.paths["gate1"]="Accepted Formal Result"
                write_json(self.root/"gate_status.json",self.paths)
            self.gate2()
            result=self.compare()
            self.paths["gate2"]="Accepted Formal Result" if result["actual_paired_k"]>0 else "Incomplete"
            self.paths["reason"]="all scheduled sampling groups ended; inspect condition statuses"
        except StopRun as error:
            self.paths["reason"]=str(error)
        except Exception as error:
            self.paths["reason"]=f"{type(error).__name__}: {error}"
            with (self.root/"runner_error.log").open("a") as stream:
                import traceback
                traceback.print_exc(file=stream)
        finally:
            write_json(self.root/"gate_status.json",self.paths)
            comparison=self.compare()
            progress(self.root,"finalizing",gates=self.paths,actual_paired_k=comparison["actual_paired_k"])
            from .formal_report import finalize
            finalize(self.root,self.config,self.data,self.budget,self.paths,comparison)
            progress(self.root,"finished",gates=self.paths,actual_paired_k=comparison["actual_paired_k"])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=OUTPUT)
    parser.add_argument("--config",type=Path,default=CONFIG)
    parser.add_argument("--data",type=Path,default=DATA)
    parser.add_argument("--bootstrap-finished",action="store_true",
                        help="use only after verifying the original four launch workers have stopped")
    budgets=parser.add_mutually_exclusive_group()
    budgets.add_argument("--new-total-hours",type=float,help="new explicit total wall-clock budget including one-hour report reserve")
    budgets.add_argument("--new-compute-deadline",help="new explicit ISO-8601 compute cutoff with timezone")
    args=parser.parse_args()
    signal.signal(signal.SIGTERM,_stop)
    signal.signal(signal.SIGINT,_stop)
    lock_file=args.root/"runner.lock"
    with exclusive_lock(lock_file):
        if args.new_total_hours is not None or args.new_compute_deadline:
            create_budget(args.root,args.new_total_hours,args.new_compute_deadline)
        if time.time()+40>=active_budget(args.root)["compute_deadline_unix"]:
            parser.error("no active compute budget remains; specify an explicit new budget")
        if args.bootstrap_finished and (args.root/"bootstrap_pids.json").exists():
            (args.root/"bootstrap_pids.json").replace(args.root/"bootstrap_pids.archived.json")
        FormalRun(args.root,args.config,args.data).run()


if __name__=="__main__":
    main()
