"""Run the preregistered one-factor scan without changing production inputs or solver."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict, replace
import json
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import numpy as np
from scipy.linalg import eigvalsh

from chmm_repro.config import MASTER_SEED, load_config, sha256, write_json
from chmm_repro.data import CHMM
from chmm_repro.theory import SourceAction, SourceState, TransferAction, scaled_norm, solve_points
from experiments.theory_audit import variance_components
from experiments.axis_compare import shared_variance_details

OUT = Path("studies/02_theory_and_sensitivity/results/full_parameter_sensitivity_rho01")
CONFIG = Path("studies/01_reference_reproduction/configs/chmm_reference.json")
DATA = Path("data/reference.npz")
CORE = Path("chmm_repro/theory.py")
GRID = (0, 1, 2, 5, 10, "freeze")
FACTORS = {"width": (250,500,1000,2000), "s1": (.5,1,2), "s2": (.5,1,2),
           "t1": (.5,1,2), "t2": (.5,1,2)}
PARAMETERS = ("qt","qtt","qst","bar_qt","bar_qtt","bar_qst")


def case_specs(cfg):
    yield "baseline","baseline",1,cfg
    for factor,values in FACTORS.items():
        for value in values:
            if value == (500 if factor=="width" else 1):
                continue
            new = replace(cfg,width=value) if factor=="width" else replace(
                cfg, **{("source" if factor[0]=="s" else "target"):
                        replace(cfg.source if factor[0]=="s" else cfg.target,
                                **{("hidden" if factor[1]=="1" else "readout"):value})})
            yield f"{factor}_{value:g}",factor,value,new


def key_for(role,cfg):
    p = cfg.source if role=="source" else cfg.target
    return role, cfg.width,p.hidden,p.readout,p.temperature


def fresh_roots(configs,data):
    roots={}
    for cfg in configs:
        for role,x,y,prior in (("source",data.xs,data.ys,cfg.source),("uncoupled_target",data.xt,data.yt,cfg.target)):
            key = key_for(role,cfg)
            if key in roots:
                continue
            start=perf_counter()
            s=SourceAction(x,y,cfg.width,prior).solve(1e-10)
            roots[key]={"state":s.diagnostics,"seconds":perf_counter()-start}
    return roots


def matrix_checks(model,v,point,R):
    q,r,c,bt,br,_=v
    # Q with two target replicas, distinct from the analytically-continued conjugate matrix.
    overlap=np.array([[model.source.q,c,c],[c,q,r],[c,r,q]])
    scales=model.scales
    a,b,u,v_rep=scales
    prior=np.array([[a,u,u],[u,b,v_rep],[u,v_rep,b]])
    return {"q_minus_r":q-r,"r":r,"qs_q_minus_c2":model.source.q*q-c*c,
            "r_minus_c2_over_qs":r-c*c/model.source.q,"source_conjugate_scale":1+model.source.bar,
            "target_conjugate_scale":1+bt-br,
            "readout_overlap_min_eigenvalue":eigvalsh(overlap)[0],
            "gaussian_scale_min_eigenvalue":eigvalsh(prior)[0],
            "connected_min_eigenvalue":point["connected_kernel_min_eig"],
            "train_covariance_min_eigenvalue":model.prior.temperature+point["connected_kernel_min_eig"],
            "source_train_covariance_min_eigenvalue":model.source_action.prior.temperature+
                model.source.q*model.source_action.kernel_min_eig,
            "conditioned_replica_min_eigenvalue":eigvalsh((R+R.T)/2,subset_by_index=(0,0))[0],
            "prediction_variance_min":point["variance_min"],"covariance_scales":scales,
            "independent_freeze_kernel_equal":bool(np.array_equal(model.kt,model.ktt)) if model.gamma=="freeze" else None,
            "kernel_min_eigenvalues":point["kernel_checks"]}


def solve_case(spec,roots):
    name,factor,value,cfg=spec
    start=perf_counter()
    data=CHMM.load(DATA,cfg.data)
    timing=[]
    solve_original=TransferAction.solve

    def read_root(action,tolerance=1e-10):
        role="source" if action.x is data.xs else "uncoupled_target"
        saved=roots[key_for(role,cfg)]["state"]
        q,bar=saved["q"],saved["bar"]
        _,lhs,rhs,fac,alpha=action.evaluate(q,bar)
        if scaled_norm(lhs,rhs)>tolerance:
            raise ValueError(f"Cached {role} root failed current tolerance")
        return SourceState(q,bar,fac,alpha,saved)

    def timed(action,seed,tolerance):
        t0=perf_counter()
        try:
            answer=solve_original(action,seed,tolerance)
        except Exception:
            timing.append({"gamma":action.gamma,"seconds":perf_counter()-t0,"root_returned":False})
            raise
        timing.append({"gamma":action.gamma,"seconds":perf_counter()-t0,"root_returned":True})
        return answer

    with patch.object(SourceAction,"solve",read_root), patch.object(TransferAction,"solve",timed):
        results,pred=solve_points(data,cfg,tolerance=1e-8)
    total_solver=perf_counter()-start
    path=OUT/f"{name}.json"
    record={"case":name,"factor":factor,"factor_value":value,"config":asdict(cfg),"ratios":cfg.ratios,
            "continuation_seconds_including_validation":total_solver,"target_root_timings":timing,
            "source_cache_key":key_for("source",cfg),"target_cache_key":key_for("uncoupled_target",cfg), **results}
    write_json(path,record)
    source=SourceAction(data.xs,data.ys,cfg.width,cfg.source)
    s=results["source"]
    state=read_root(source)
    for p in results["points"]:
        g=p["gamma"]
        p["target_solve_seconds"]=sum(t["seconds"] for t in timing if t["gamma"]==g)
        if p["status"]!="accepted":
            continue
        t0=perf_counter()
        model=TransferAction(source,state,data.xt,data.yt,cfg.target,g,verify=False)
        vec=np.array(p["root"])
        _,lhs,rhs,_,R=model.evaluate(vec,calculate_action=False)
        p.update(order_parameters=dict(zip(PARAMETERS,vec)),residual=lhs-rhs,
                 scaled_residual=scaled_norm(lhs,rhs),physical=matrix_checks(model,vec,p,R))
        prediction=pred[str(g)]
        decomp=variance_components(model,vec,data,prediction) | shared_variance_details(model,data,vec,prediction[0])
        np.testing.assert_allclose(p["test_loss"],decomp["mean_squared_error_half"]+decomp["variance_half"],
                                   atol=1e-11,rtol=1e-11)
        np.testing.assert_allclose(decomp["source_and_cross_replica_variance_half"],
                                   decomp["cross_replica_variance_half"]-decomp["source_schur_subtraction_half"],
                                   atol=1e-11,rtol=1e-11)
        p.update(loss_decomposition=decomp,extra_validation_seconds=perf_counter()-t0)
    record["worker_wall_seconds"]=perf_counter()-start
    write_json(path,record)
    np.savez_compressed(OUT/f"{name}_predictions.npz",
                        **{f"{g}_{k}":x for g,p in pred.items() for k,x in zip(("mean","variance"),p)})
    print(name,[(p["gamma"],round(p.get("test_loss",0),7),p["status"]) for p in results["points"]],
          round(record["worker_wall_seconds"],2),flush=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--workers",type=int,choices=(1,2,3,4),default=4)
    parser.add_argument("--only",nargs="+",help="Retry selected case names with the same registered scan")
    args=parser.parse_args()
    clock=perf_counter()
    cfg=replace(load_config(CONFIG),couplings=GRID)
    specs=list(case_specs(cfg))
    assert len(specs)==12
    manifest={"reference":str(DATA),"data_sha256":sha256(DATA),"config_sha256":sha256(CONFIG),
              "theory_sha256":sha256(CORE),"master_seed":MASTER_SEED,"grid":GRID,
              "configurations":{n:asdict(c) for n,_,_,c in specs},"tolerance":1e-8,"tight_tolerance":1e-10,
              "analysis":"regular single-factor scan with source and uncoupled-target root cache",
              "elapsed_time_definition":"seconds measured in this environment"}
    write_json(OUT/"design.json",manifest)
    data=CHMM.load(DATA,cfg.data)
    roots=fresh_roots((item[-1] for item in specs),data)
    write_json(OUT/"one_task_roots.json",[{"key":k,**v} for k,v in roots.items()])
    selected=[spec for spec in specs if not args.only or spec[0] in args.only]
    assert not args.only or set(args.only)=={s[0] for s in selected}
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures={pool.submit(solve_case,s,roots):s[0] for s in selected}
        failed={}
        for future in as_completed(futures):
            try:
                future.result()
            except Exception as exc:
                failed[futures[future]]=repr(exc)
                print(futures[future],repr(exc),flush=True)
    write_json(OUT/"execution.json",{"scan_seconds":perf_counter()-clock,"workers":args.workers,
                                     "cases_executed":[s[0] for s in selected],"worker_failures":failed})
    if failed:
        raise SystemExit(1)


if __name__=="__main__":
    main()
