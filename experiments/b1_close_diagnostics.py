"""Finish inexpensive finite-coupling and F27 diagnostics at the saved auxiliary source."""
from pathlib import Path
import time

import numpy as np
from experiments.b1_controller import advance, compare_steps, fixed_end
from experiments.b1_formal import ROOT, initialize, read, load_case, get_model, run_group
from chmm_repro.config import write_json
from chmm_repro.model import Weights
from chmm_repro.platform_support import exclusive_lock
from experiments.historical_checkpoint_curvature_bound import largest_eigenvalue, local_bound


def main():
    path=ROOT/"auxiliary_conditions.json"
    if not path.exists():
        return
    with exclusive_lock(ROOT/"runner.lock"):
        plan=initialize(ROOT)
        record=read(path)
        fixed=Path(record["fixed"])
        cutoff=plan["compute_deadline"]
        for end in (800000,1600000,3000000,6000000,12000000,20000000,30000000):
            previous=record["freeze_langevin"]
            rates=[w["seconds"]/(w["reached"]-w["started_at"]) for w in previous["workers"]
                   if w["reached"]>w["started_at"]]
            estimate=(end-previous["end"])*max(rates,default=.00005)
            if previous["accepted"] or time.time()+1.5*estimate+150>=cutoff:
                break
            record["freeze_langevin"]=advance(plan,"auxiliary_freeze","freeze",.001,end,100000,fixed)
            write_json(path,record)
        # One longer, matched transient window, rather than pursuing a conditioned equilibrium
        # after the source phase has demonstrated that the full comparison cannot qualify.
        coarse=record["gamma1"]
        if coarse.get("metrics") and time.time()+1500<cutoff:
            second=advance(plan,"auxiliary_gamma1","gamma1",.001,400000,100000,fixed)
            fine_group=advance(plan,"auxiliary_gamma1_half","gamma1",.0005,800000,200000,fixed)
            if second.get("metrics") and fine_group.get("metrics"):
                record["gamma1"]=second
                record["gamma1_step"]=compare_steps(second,fine_group)
                record["gamma1_half"]=fine_group
                write_json(path,record)

        cfg,data=load_case("B1")
        with np.load(fixed,allow_pickle=False) as cp:
            fixed_weights=cp["hidden"]
        results=[]
        for group,role in (("source","source"),("scratch","scratch"),
                           ("source_half","source"),("auxiliary_gamma1","gamma1"),
                           ("auxiliary_gamma1_half","gamma1")):
            model,_,_=get_model(cfg,data,role,fixed_weights if role=="gamma1" else None)
            x=model.x/np.sqrt(cfg.data.n0)
            gram=x@x.T
            top=largest_eigenvalue(gram)
            for cp_path in sorted((ROOT/group).glob("chain_*/latest.npz")):
                with np.load(cp_path,allow_pickle=False) as cp:
                    bound=local_bound(model,Weights(cp["hidden"],cp["readout"]),x,gram,top)
                    results.append({"group":group,"chain":cp_path.parent.name,"step":int(cp["step"]),
                                    "dt":float(cp["dt"]),**bound})
        write_json(ROOT/"final_curvature.json",results)


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prime-freeze",action="store_true")
    parser.add_argument("--prime-end",type=int,default=1600000)
    args=parser.parse_args()
    if args.prime_freeze:
        plan=read(ROOT/"manifest.json")
        source=ROOT/"source"
        while time.time() < plan["compute_deadline"]-600:
            records=sorted(source.glob("diagnostic_002000000_burn*.json"))
            if records:
                record=read(records[-1])
                if record.get("metrics") and not record["accepted"]:
                    fixed=fixed_end("diagnostic_lane0",0,2000000,diagnostic=True)
                    run_group(ROOT,plan,"auxiliary_freeze","freeze",.001,args.prime_end,100000,fixed,workers=1)
                break
            time.sleep(8)
    else:
        main()
