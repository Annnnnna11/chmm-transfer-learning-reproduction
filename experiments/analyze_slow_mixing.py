"""Analyze same-step and same-wall B1 diagnostics from saved checkpoints."""
import csv
import json
from pathlib import Path

from experiments.slow_mixing import ROOT, ROLES, METHODS, DT, COLUMNS, INTERVAL, build

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from chmm_repro.config import sha256, write_json
from chmm_repro.diagnostics import acf, diagnose, _ess

OBS=COLUMNS[2:]
KEY=("test_loss","energy","parallel_sq_norm","orthogonal_sq_norm","readout_mean_sq")
PALETTE=dict(zip(METHODS,("#176982","#be6029","#508346")))
LABELS={"source":"Source","scratch":"Target γ=0","gamma1":"Target γ=1 (fixed source)"}


def read(name):
    return json.loads((ROOT/name).read_text())


def csv_rows(name,rows):
    path=ROOT/name
    with path.open("w",newline="",encoding="utf8") as handle:
        names=list(dict.fromkeys(k for row in rows for k in row))
        writer=csv.DictWriter(handle,fieldnames=names)
        writer.writeheader()
        writer.writerows(rows)


def get_traces(role,method,batches,values=None):
    if values is None:
        values=[]
        for lane in range(4):
            with np.load(ROOT/"chains"/role/method/f"lane{lane}.npz",allow_pickle=False) as cp:
                assert tuple(cp["columns"])==COLUMNS
                values.append(cp["trace"])
    index=min(len(v) for v in values)
    matrix=np.stack([v[:index] for v in values])
    step=matrix[0,:,0].astype(int)
    raw=matrix[:,:,1].max(axis=0)
    clock=np.full(len(step),np.nan)
    left_step=0
    left_wall=0.
    for batch in batches:
        if (batch["role"],batch["method"])!=(role,method):
            continue
        end=min(lane["last_complete"] for lane in batch["lanes"])
        if end<=left_step or end>step[-1]:
            continue
        i,j=np.searchsorted(step,[left_step,end])
        clock[i:j+1]=left_wall+(raw[i:j+1]-raw[i])/(raw[j]-raw[i])*batch["batch_seconds"]
        left_step=end
        left_wall+=batch["batch_seconds"]
    assert np.isfinite(clock).all(),(role,method,step[-1],left_step)
    return step,matrix,clock


def estimator(draws):
    stats=diagnose(draws,INTERVAL)
    if "rhat" not in stats:
        return stats
    middle=draws.shape[1]//2
    split=np.concatenate([draws[:,:middle],draws[:,-middle:]],axis=0)
    lo,hi=np.quantile(draws,[.05,.95])
    tail=[_ess((split<=threshold).astype(float))[0] for threshold in (lo,hi)]
    stats["tail_ess"]=min(tail) if None not in tail else None
    early,late=draws[:,:middle],draws[:,-middle:]
    stats.update(iat_physical=stats["iat_steps"]*DT if stats.get("iat_steps") else None,
                 lane_mean_min=draws.mean(axis=1).min(),lane_mean_max=draws.mean(axis=1).max(),
                 lane_means=draws.mean(axis=1).tolist(),
                 lane_standard_deviations=draws.std(axis=1,ddof=1).tolist(),
                 mean_late_minus_early=late.mean()-early.mean(),
                 drift_nominal=abs(late.mean()-early.mean())>max(.01*abs(stats["mean"]),2*np.sqrt(2)*stats["mcse"])
                 if stats["mcse"] is not None else None)
    return stats


def metrics(role,method,data,end,wall,comparison,burn=50000):
    steps,matrix,clock=data
    eligible=(steps>burn)&(steps<=end)
    rows=[]
    for k,name in enumerate(OBS,2):
        draws=matrix[:,eligible,k]
        if draws.shape[1]<8:
            continue
        stat=estimator(draws)
        if "bulk_ess" not in stat:
            continue
        rates=[]
        for lane in range(4):
            d=diagnose(np.delete(draws,lane,axis=0),INTERVAL)
            rates.append(d.get("bulk_ess"))
        ess=stat["bulk_ess"]
        rows.append({"role":role,"method":method,"comparison":comparison,"metric":name,
                     "end_step":end,"elapsed_wall_seconds":wall,"physical_time":end*DT,
                     "burn":burn,"draws_total":draws.size,
                     **stat,"ess_per_wall_second":None if ess is None else ess/wall,
                     "leave_one_chain_out_ess":rates,"nominal":not stat["accepted"] or bool(stat["drift_nominal"])})
    return rows


def mpl_save(fig,name,output=None):
    directory = ROOT/"slow_mixing_figures" if output is None else output
    directory.mkdir(parents=True,exist_ok=True)
    fig.savefig(directory/f"{name}.png",dpi=155)
    plt.close(fig)


def figures(data,rows,bench,output=None):
    roles=[r for r in ROLES if (r,"A") in data]
    for metric_set,title,filename in (
            (("test_loss",),"Test loss","01_test_loss"),
            (("orthogonal_sq_norm",),"Orthogonal squared norm","02_orthogonal_norm"),
            (("parallel_sq_norm","readout_mean_sq"),"Active layer norms","03_active_norms")):
        fig,axes=plt.subplots(len(roles),len(metric_set),figsize=(10,3*len(roles)),squeeze=False,layout="constrained")
        for role,axs in zip(roles,axes):
            for metric,axis in zip(metric_set,axs):
                for method in METHODS:
                    step,matrix,_=data[role,method]
                    for lane in range(4):
                        axis.plot(step*DT,matrix[lane,:,COLUMNS.index(metric)],color=PALETTE[method],alpha=.48,lw=.7,
                                  label=method if lane==0 else None)
                axis.axvline(50,color=".65",lw=.6)
                axis.set(title=f"{LABELS[role]} · {metric.replace('_',' ')}",xlabel="Physical time (active only for C)")
                axis.grid(alpha=.17)
        axes[0,0].legend(frameon=False,ncol=3)
        fig.suptitle(title)
        mpl_save(fig,filename,output)
    fig,axes=plt.subplots(len(roles),len(KEY),figsize=(15,2.8*len(roles)),squeeze=False,layout="constrained")
    acf_rows=[]
    for role,axs in zip(roles,axes):
        for metric,axis in zip(KEY,axs):
            for method in METHODS:
                step,matrix,_=data[role,method]
                for lane,values in enumerate(matrix[:,(step>50000)&(step<=500000),COLUMNS.index(metric)]):
                    values=acf(values,min(120,len(values)//3))
                    if values is None:
                        continue
                    lags=np.arange(len(values))*INTERVAL*DT
                    axis.plot(lags,values,color=PALETTE[method],alpha=.45,lw=.75,label=method if lane==0 else None)
                    acf_rows.extend({"role":role,"method":method,"metric":metric,"lane":lane,
                                     "physical_lag":t,"acf":v} for t,v in zip(lags,values))
            axis.set(title=f"{LABELS[role]}\n{metric.replace('_',' ')}",xlabel="Physical lag")
            axis.axhline(0,color=".6",lw=.6)
    axes[0,0].legend(frameon=False)
    mpl_save(fig,"04_acf",output)
    for (role,method),(step,matrix,_) in data.items():
        mask=(step>50000)&(step<=500000)
        for metric in (name for name in OBS if name not in KEY):
            for lane,values in enumerate(matrix[:,mask,COLUMNS.index(metric)]):
                values=acf(values,min(120,len(values)//3))
                if values is not None:
                    acf_rows.extend({"role":role,"method":method,"metric":metric,"lane":lane,
                                     "physical_lag":lag*INTERVAL*DT,"acf":v} for lag,v in enumerate(values))
    if output is None:
        csv_rows("acf.csv",acf_rows)
    for field,axis_key,title,filename in (
            ("rhat","end_step","Rank-normalized split R-hat","05_rhat_steps"),
            ("bulk_ess","end_step","Bulk ESS","06_ess_steps"),
            ("bulk_ess","elapsed_wall_seconds","Bulk ESS","07_ess_wall")):
        fig,axes=plt.subplots(len(roles),len(KEY),figsize=(15,2.8*len(roles)),squeeze=False,layout="constrained")
        for role,axs in zip(roles,axes):
            for metric,axis in zip(KEY,axs):
                for method in METHODS:
                    curve=[r for r in rows if r["role"]==role and r["method"]==method and r["metric"]==metric
                           and r["comparison"]=="trajectory"]
                    axis.plot([r[axis_key] for r in curve],[r[field] for r in curve],"o-",ms=2,
                              color=PALETTE[method],label=method)
                axis.axhline(1.01 if field=="rhat" else 400,color=".65",ls="--",lw=.55)
                axis.set(title=f"{LABELS[role]}\n{metric.replace('_',' ')}",
                         xlabel="Iterations" if axis_key=="end_step" else "Measured wall seconds")
        axes[0,0].legend(frameon=False)
        fig.suptitle(title+" · diagnostic windows")
        mpl_save(fig,filename,output)
    for mode in ("same_step","same_wall"):
        fig,axes=plt.subplots(2,len(roles),figsize=(14,7),squeeze=False,layout="constrained")
        for col,role in enumerate(roles):
            rows_by_method={m:{r["metric"]:r for r in rows if (r["role"],r["method"],r["comparison"])==
                            (role,m,mode)} for m in METHODS}
            x=np.arange(len(KEY))
            for index,method in enumerate(METHODS):
                by=rows_by_method[method]
                if not all(k in by for k in KEY):
                    continue
                axes[0,col].bar(x+(index-1)*.25,[by[k]["ess_per_wall_second"] for k in KEY],
                                .23,color=PALETTE[method],label=method)
                axes[1,col].bar(x+(index-1)*.25,[by[k]["ess_speedup"] for k in KEY],.23,color=PALETTE[method])
            axes[0,col].set(title=LABELS[role],ylabel="Diagnostic ESS / wall second",yscale="log")
            axes[1,col].set(ylabel="ESS/s ratio vs A",yscale="log")
            axes[1,col].axhline(1,color=".55",lw=.6)
            for axis in axes[:,col]:
                axis.set_xticks(x,[k.replace("_"," ") for k in KEY],rotation=25,ha="right")
        axes[0,0].legend(frameon=False)
        mpl_save(fig,f"08_efficiency_{mode}",output)
    validation=read("slow_mixing_validation_tests.json")
    fig,axes=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    with np.load(ROOT/"gaussian_validation.npz",allow_pickle=False) as observations:
        for gamma,axis in enumerate(axes):
            summary=validation["analytic_gaussian"][str(gamma)]
            mean=summary["expected_mean"][0]
            variance=summary["expected_variance"]
            values=np.linspace(mean-4*np.sqrt(variance),mean+4*np.sqrt(variance),200)
            axis.plot(values,np.exp(-.5*(values-mean)**2/variance)/np.sqrt(2*np.pi*variance),label="Exact density")
            for method,key in (("B","exact_ou"),("C","refresh")):
                axis.hist(observations[f"gamma{gamma}_{key}"][:,0],bins=65,density=True,histtype="step",
                          color=PALETTE[method],label=method)
            axis.set(title=f"Gaussian reference · γ={gamma}",xlabel="Orthogonal coefficient",ylabel="Density")
        axes[0].legend(frameon=False)
    mpl_save(fig,"09_gaussian_validation",output)


def main():
    plan=read("manifest.json")
    benchmark=read("benchmark_raw.json")
    batches=read("batches.json")
    locations={(b["role"],b["method"]) for b in batches}
    data={(r,m):get_traces(r,m,batches) for r in ROLES if all((r,k) in locations for k in METHODS) for m in METHODS}
    rows=[]
    orthogonal_moments=[]
    for role in ROLES:
        if (role,"A") not in data:
            continue
        common_step=min(data[role,k][0][-1] for k in METHODS)
        common_wall=min(data[role,k][2][-1] for k in METHODS)
        _,_,_,initial,space=build(role,0)
        dimension=(initial.hidden.shape[0]*space.u.shape[1])
        mean_norm=np.sum(np.broadcast_to(space.center,(initial.hidden.shape[0],space.u.shape[1]))**2)
        expected=dimension/space.precision+mean_norm
        standard_deviation=np.sqrt(2*dimension/space.precision**2+4*mean_norm/space.precision)
        for method in METHODS:
            info=data[role,method]
            steps,_,clock=info
            for step in sorted(set([100000,200000,300000,400000,500000,600000,800000,1000000])&set(steps)):
                rows.extend(metrics(role,method,info,step,float(clock[np.searchsorted(steps,step)]),"trajectory"))
            i=np.searchsorted(steps,common_step)
            rows.extend(metrics(role,method,info,common_step,float(clock[i]),"same_step"))
            if common_step>=500000:
                rows.extend(metrics(role,method,info,common_step,float(clock[i]),"late_window",burn=200000))
            norm=info[1][:,(steps>50000)&(steps<=common_step),COLUMNS.index("orthogonal_sq_norm")]
            orthogonal_moments.append({"role":role,"method":method,"expected_continuous_norm":expected,
                                       "expected_continuous_sd":standard_deviation,
                                       "observed_norm":norm.mean(),"observed_sd":norm.std(ddof=1),"draws":norm.size})
            i=np.searchsorted(clock,common_wall,side="right")-1
            rows.extend(metrics(role,method,info,steps[i],common_wall,"same_wall"))
    lookup={(r["role"],r["comparison"],r["metric"]):r for r in rows if r["method"]=="A" and r["comparison"]!="trajectory"}
    for r in rows:
        if r["comparison"]=="trajectory":
            continue
        base=lookup.get((r["role"],r["comparison"],r["metric"]))
        if not base or not base["ess_per_wall_second"]:
            continue
        rate=r["ess_per_wall_second"]
        if rate is not None:
            r["ess_speedup"]=rate/base["ess_per_wall_second"]
            r["ess_ratio"]=r["bulk_ess"]/base["bulk_ess"]
            sensitivity=[(x/r["elapsed_wall_seconds"])/(y/base["elapsed_wall_seconds"])
                         for x,y in zip(r["leave_one_chain_out_ess"],base["leave_one_chain_out_ess"]) if x and y]
            r["speedup_sensitivity_min"]=min(sensitivity) if sensitivity else None
            r["speedup_sensitivity_max"]=max(sensitivity) if sensitivity else None
    write_json(ROOT/"diagnostics.json",rows)
    write_json(ROOT/"orthogonal_moments.json",orthogonal_moments)
    csv_rows("slow_mixing_diagnostics.csv",rows)
    csv_rows("slow_mixing_benchmark.csv",[{"parallel_batch_seconds":batch["batch_seconds"],**w}
              for batch in benchmark for w in batch["lanes"]])
    figures(data,rows,benchmark)
    failed=[name for name,digest in plan["inputs"].items() if sha256(name)!=digest]
    write_json(ROOT/"protected_inputs_verification.json",{"changed":failed,"files_checked":len(plan["inputs"])})
    if failed:
        raise RuntimeError(f"protected inputs changed: {failed}")


if __name__=="__main__":
    main()
