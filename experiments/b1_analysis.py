"""Saved B1 trajectory diagnostics, conditional predictions and report artifacts."""
import argparse
import csv
import json
from pathlib import Path
import time

from experiments.b1_formal import NAMES, ROOT, SMALL, read, load_case

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.linalg import cho_solve
from scipy.stats import t

from chmm_repro.config import sha256, write_json
from chmm_repro.diagnostics import acf
from chmm_repro.formal_chains import save_npz
from chmm_repro.model import features, frozen_observables, frozen_posterior
from chmm_repro.theory import SourceAction, SourceState, TransferAction, row_variance

COLUMNS = ("step", "seconds", *NAMES)
METRICS = ("train_loss", "test_loss", "energy", "hidden_sq_norm", "readout_mean_sq", "gradient_norm")
LABELS = ("Train loss", "Test loss", "Gibbs energy", "Hidden squared norm", "Readout mean square", "Gradient norm")
COLORS = ("#176882", "#a75622", "#587f37", "#75568b")


def table(path, rows):
    if rows:
        with path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
            writer.writeheader()
            writer.writerows(rows)


def traces(group):
    results = []
    for filename in sorted((ROOT/group).glob("chain_*/latest.npz")):
        with np.load(filename, allow_pickle=False) as archive:
            results.append((int(filename.parent.name.split("_")[1]), float(archive["dt"]), archive["trace"]))
    return results


def diag_history(group):
    return sorted((read(path) for path in (ROOT/group).glob("diagnostic_*.json")),
                  key=lambda d: (d["end"], d["burn"]))


def source_plot(data):
    fig, axes = plt.subplots(2, 2, figsize=(9, 7), layout="constrained")
    vmax=max(data.xs.max(),data.xt.max())
    for axis, inputs, title in zip(axes[0], (data.xs, data.xt), ("Source training", "Target training")):
        image = axis.imshow(inputs, aspect="auto", interpolation="nearest", cmap="viridis",vmin=0,vmax=vmax)
        fig.colorbar(image, ax=axis)
        axis.set(title=title, xlabel="Input feature", ylabel="Training row")
    fs, ft = data.fs, data.ft
    replaced = np.any(fs != ft, axis=0)
    a, b = axes[1]
    a.bar(["Source −1", "Source +1", "Target −1", "Target +1"],
          [sum(data.ys<0), sum(data.ys>0), sum(data.yt<0), sum(data.yt>0)], color=[COLORS[0]]*2+[COLORS[1]]*2)
    a.set(ylabel="Count", title="Observed labels")
    a.tick_params(axis="x", rotation=18)
    b.plot(np.linalg.norm(fs-ft, axis=0), ".", ms=3)
    b.set(title=f"Generator difference · {replaced.sum()} replaced latent columns",
          xlabel="Latent column", ylabel="Source–target column distance")
    fig.savefig(ROOT/"figure_A_data.png", dpi=160)
    plt.close(fig)


def trace_plot(groups, history, designation):
    rows = []
    diagnostics = []
    selected = [group for group in groups if group in ("source", "scratch", "auxiliary_gamma1", "source_00_gamma1")]
    for group in groups:
        for lane, dt, trace in traces(group):
            for row in trace:
                rows.append({"group": group, "lane": lane, "dt": dt, "physical_time": row[0]*dt,
                             **dict(zip(COLUMNS, row))})
        for record in history[group]:
            for key, metric in record.get("metrics", {}).items():
                stats = {k: v for k, v in metric.items() if k not in ("window_means", "accepted")}
                diagnostics.append({"group": group, "dt": record["dt"], "end": record["end"],
                                    "burn": record["burn"], "metric": key, **stats})
    table(ROOT/"trajectories.csv", rows)
    table(ROOT/"diagnostics.csv", diagnostics)
    for use_physical in (False, True):
        fig, axes = plt.subplots(len(selected), len(METRICS), figsize=(19, max(3,3*len(selected))),
                                 squeeze=False, layout="constrained")
        for group, axes_row in zip(selected, axes):
            burn = designation.get(group, {}).get("burn", 100000)
            for lane, dt, values in traces(group):
                x = values[:, 0]*(dt if use_physical else 1)
                for key, title, axis in zip(METRICS, LABELS, axes_row):
                    axis.plot(x, values[:, COLUMNS.index(key)], color=COLORS[lane], lw=.65, label=f"Chain {lane+1}")
                    axis.axvline(burn*(dt if use_physical else 1), color="grey", lw=.5)
                    axis.set(title=f"{group} · {title}", xlabel="Physical time" if use_physical else "Updates")
            axes_row[0].legend(frameon=False, fontsize=7)
        fig.savefig(ROOT/f"figure_B_{'time' if use_physical else 'steps'}.png", dpi=140)
        plt.close(fig)
    for name in ("source", "scratch"):
        if name not in groups:
            continue
        fig, axes = plt.subplots(2, 3, figsize=(13, 7), layout="constrained")
        for key, color in zip(("test_loss","energy","readout_mean_sq","hidden_sq_norm"), COLORS):
            good = [row for row in history[name] if row.get("metrics")]
            if not good:
                continue
            x = [row["end"]*row["dt"] for row in good]
            for axis, title, field in zip(axes.flat, ("R-hat", "Bulk ESS", "Nominal MCSE", "Physical IAT"),
                                         ("rhat","bulk_ess","mcse","iat_physical")):
                axis.plot(x,[row["metrics"][key].get(field) for row in good],"o-",ms=3,label=key,color=color)
                axis.set(title=title,xlabel="Physical endpoint")
        axes[0,0].axhline(1.01,color=".5",ls="--")
        axes[0,1].axhline(400,color=".5",ls="--")
        record = designation.get(name, {})
        for lane, dt, rows in traces(name):
            series = rows[rows[:,0]>record.get("burn",0),COLUMNS.index("test_loss")]
            correlation = acf(series, min(200,len(series)//3)) if len(series)>8 else None
            if correlation is not None:
                axes[1,1].plot(np.arange(len(correlation))*1000*dt,correlation,color=COLORS[lane])
                axes[1,2].step(np.sort(series),np.arange(1,len(series)+1)/len(series),color=COLORS[lane])
        axes[1,1].set(title="Test loss empirical ACF",xlabel="Physical lag")
        axes[1,2].set(title="Test loss empirical CDF",xlabel="Test loss")
        axes[0,0].legend(frameon=False,fontsize=7)
        fig.suptitle(f"{name} · diagnostic cutoffs recorded per point · latest burn {record.get('burn')}")
        fig.savefig(ROOT/f"figure_C_{name}.png", dpi=150)
        plt.close(fig)


def theoretical(cfg, data):
    saved = read(SMALL/"B1/theory.json")
    s = saved["source"]
    source = SourceAction(data.xs, data.ys, cfg.width, cfg.source)
    _, _, _, factor, alpha = source.evaluate(s["q"],s["bar"])
    state = SourceState(s["q"],s["bar"],factor,alpha,s)
    rows = []
    with np.load(SMALL/"B1/theory_predictions.npz", allow_pickle=False) as values:
        for point in saved["points"]:
            gamma = point["gamma"]
            mean = values[f"{gamma}_mean"]
            variance = values[f"{gamma}_variance"]
            model = TransferAction(source, state, data.xt, data.yt, cfg.target, gamma)
            q,r,*_ = point["root"]
            _, _, _, factor, _ = model.evaluate(point["root"], calculate_action=False)
            kt,ktt = model.target_kernels(data.x_test)
            delta = q*kt-r*ktt
            own_var = model.scales[1]*row_variance(data.x_test)
            own_t = 2/np.pi*np.arcsin(2*own_var/(1+2*own_var))
            own_tt = 2/np.pi*np.arcsin(2*model.scales[3]*row_variance(data.x_test)/(1+2*own_var))
            connected = q*own_t-r*own_tt-np.einsum("ij,ij->j",delta,cho_solve(factor,delta))
            rows.append({"gamma": gamma, "loss": point["test_loss"], "gain": point["transfer_gain"],
                         "readout": point["readout_mean_sq"], "mean_prediction_error": .5*np.mean((mean-data.y_test)**2),
                         "connected_variance": .5*connected.mean(), "source_variance": .5*(variance-connected).mean()})
    return rows


def conditional_moments(group, diagnostic, y):
    end, burn = diagnostic["end"], diagnostic["burn"]
    sum1, sum2, n = np.zeros(len(y)), np.zeros(len(y)), 0
    for path in (ROOT/group).glob("chain_*/prediction_*.npz"):
        with np.load(path, allow_pickle=False) as cp:
            if burn < int(cp["step"]) <= end:
                sum1 += cp["first"]
                sum2 += cp["second"]
                n += int(cp["count"])
    if not n or not diagnostic.get("metrics"):
        return None
    mean = sum1/n
    var = np.maximum(0, sum2/n-mean**2)
    loss = .5*np.mean((mean-y)**2+var)
    diagnostic_loss = diagnostic["metrics"]["test_loss"]["mean"]
    np.testing.assert_allclose(loss, diagnostic_loss, atol=1e-11)
    return mean, var, diagnostic["metrics"]["readout_mean_sq"]["mean"], diagnostic["metrics"]["test_loss"]["mcse"], n


def aggregate(gamma, moments, y, label):
    mean, conditional_variance, norm, mcse, n = zip(*moments)
    mean = np.asarray(mean)
    y_mean = mean.mean(axis=0)
    source_variance = mean.var(axis=0)
    variance = np.mean(conditional_variance, axis=0)
    half = lambda value: float(.5*np.mean(value))
    losses = .5*np.mean((mean-y)**2+conditional_variance, axis=1)
    sd = losses.std(ddof=1) if len(losses)>1 else None
    save_npz(ROOT/f"{label}_gamma_{gamma}_prediction.npz", mean=y_mean, conditional_variance=variance,
             source_variance=source_variance)
    return {"gamma":gamma,"loss":losses.mean(),"readout":np.mean(norm),"source_sd":sd,
            "source_se":None if sd is None else sd/np.sqrt(len(losses)), "k":0 if gamma==0 else len(losses),
            "mcse":np.linalg.norm(mcse)/len(mcse),"n":sum(n),"status":label,
            "mean_prediction_error":half((y_mean-y)**2),"connected_variance":half(variance),
            "source_variance":half(source_variance)}


def effective_state(groups):
    path = ROOT/"stages.json"
    state = read(path) if path.exists() else {}
    primary = state.get("primary", {})
    for role in ("source", "scratch"):
        candidates = [d for d in diag_history(role) if d.get("metrics")]
        if candidates:
            primary.setdefault(role,candidates[-1])
    for condition in sorted(ROOT.glob("*_conditions.json")):
        row=read(condition)
        state.setdefault("step_checks",{})[condition.stem+"_gamma1"]=row["gamma1_step"]
    return state, primary


def compare(state, primary, theory, cfg, data):
    rows, freeze_checks = [], []
    y = data.y_test
    step_checks = state.get("step_checks", {})
    if "scratch" in primary:
        moment = conditional_moments("scratch", primary["scratch"], y)
        if moment:
            accepted = bool(step_checks.get("scratch",{}).get("accepted"))
            rows.append(aggregate(0, [moment], y, "Accepted" if accepted else "Diagnostic Only"))
    conditions = list(sorted(ROOT.glob("source_*_conditions.json")))+list(ROOT.glob("auxiliary_conditions.json"))
    formal_finite, formal_frozen = [], []
    for path in conditions:
        record = read(path)
        source_path = Path(record["fixed"])
        tag = "auxiliary" if record["diagnostic_only"] else source_path.stem
        with np.load(source_path, allow_pickle=False) as cp:
            fixed = cp["hidden"]
        for frozen_checkpoint in (ROOT/(tag+"_freeze")).glob("chain_*/latest.npz"):
            with np.load(frozen_checkpoint, allow_pickle=False) as checkpoint:
                np.testing.assert_array_equal(checkpoint["hidden"],fixed)
        mean, cov = frozen_posterior(data.xt,data.yt,fixed,cfg.target)
        exact = frozen_observables(data.x_test,y,fixed,mean,cov)
        precise = (exact["prediction_mean"],exact["prediction_variance"],exact["readout_mean_sq"],0.,0)
        sample = conditional_moments(tag+"_freeze", record["freeze_langevin"], y)
        if sample:
            simulated = aggregate("freeze_langevin_"+tag,[sample],y,"Diagnostic Only")
            exact_loss, exact_norm = exact["test_loss"], exact["readout_mean_sq"]
            norm_mcse = record["freeze_langevin"]["metrics"]["readout_mean_sq"]["mcse"]
            phi=features(data.xt,fixed)
            hessian=phi.T@phi+cfg.target.temperature*cfg.target.readout*np.eye(cfg.width)
            eigenvalues,vectors=np.linalg.eigh(hessian)
            dt=record["freeze_langevin"]["dt"]
            variance_bias=(cfg.target.temperature/eigenvalues)*(1/(1-.5*dt*eigenvalues)-1)
            test_modes=features(data.x_test,fixed)@vectors
            metrics_match = (abs(simulated["loss"]-exact_loss) <= max(2*simulated["mcse"],.01*abs(exact_loss))
                             and abs(simulated["readout"]-exact_norm) <= max(2*norm_mcse,.01*abs(exact_norm)))
            freeze_checks.append({"tag":tag,"F27_loss":exact_loss,"Langevin_loss":simulated["loss"],
                                  "F27_norm":exact_norm,"Langevin_norm":simulated["readout"],
                                  "loss_nominal_mcse":simulated["mcse"],"norm_nominal_mcse":norm_mcse,
                                  "exact_euler_test_loss_bias":.5*np.mean(test_modes**2,axis=0)@variance_bias,
                                  "exact_euler_readout_bias":variance_bias.mean(),
                                  "predictive_mean_rmse":np.sqrt(np.mean((sample[0]-exact["prediction_mean"])**2)),
                                  "predictive_variance_rmse":np.sqrt(np.mean((sample[1]-exact["prediction_variance"])**2)),
                                  "validated":record["freeze_langevin"]["accepted"] and metrics_match})
        finite = conditional_moments(tag+"_gamma1",record["gamma1"],y)
        if record["diagnostic_only"]:
            if finite:
                rows.append(aggregate(1,[finite],y,"Diagnostic Only"))
            rows.append(aggregate("freeze",[precise],y,"Diagnostic Only"))
        else:
            formal_frozen.append(precise)
            if finite and record["gamma1_step"]["accepted"]:
                formal_finite.append(finite)
    if len(formal_finite)==5:
        rows.append(aggregate(1,formal_finite,y,"Accepted"))
    if len(formal_frozen)==5:
        flag=any(check["tag"].startswith("source_") and check["validated"] for check in freeze_checks)
        rows.append(aggregate("freeze",formal_frozen,y,"Accepted" if flag else "Diagnostic Only"))
    baseline=next((r for r in rows if r["gamma"]==0),None)
    lookup={r["gamma"]:r for r in theory}
    for r in rows:
        model=lookup[r["gamma"]]
        error=r["loss"]-model["loss"]
        r.update(theory_loss=model["loss"],signed_error=error,absolute_error=abs(error),
                 relative_error=abs(error)/model["loss"],theory_readout=model["readout"],
                 readout_absolute_error=abs(r["readout"]-model["readout"]),
                 readout_relative_error=abs(r["readout"]-model["readout"])/model["readout"])
        if baseline:
            gain=baseline["loss"]-r["loss"]
            r.update(gain=gain,relative_gain_percent=100*gain/baseline["loss"],
                     gain_status="Diagnostic Only")
            if r["status"] == baseline["status"] == "Accepted":
                r["gain_status"]="Accepted"
                se=np.hypot(np.hypot(r["mcse"],baseline["mcse"]),r["source_se"] or 0)
                critical=float(t.ppf(.975,r["k"]-1)) if r["k"]>1 else 1.96
                r["gain_ci95"]=[gain-critical*se,gain+critical*se] if r["gamma"]!=0 else [0.,0.]
                r["gain_evidence"]="positive" if r["gain_ci95"][0]>.005 else (
                    "negative" if r["gain_ci95"][1]<-.005 else "uncertain")
    accepted=[r for r in rows if r["status"]=="Accepted"]
    errors=[r["signed_error"] for r in accepted]
    norm_errors=[r["readout_absolute_error"] for r in accepted]
    write_json(ROOT/"comparison.json",{"conditions":rows,"freeze_checks":freeze_checks,
               "formal_count":len(errors),"mae":np.mean(np.abs(errors)) if errors else None,
               "rmse":np.sqrt(np.mean(np.square(errors))) if errors else None,
               "readout_mae":np.mean(norm_errors) if errors else None,
               "readout_rmse":np.sqrt(np.mean(np.square(norm_errors))) if errors else None})
    table(ROOT/"comparison.csv",rows)
    table(ROOT/"frozen_validation.csv",freeze_checks)
    return rows,freeze_checks


def comparison_plots(theory, sim, checks, state):
    def xpos(value):
        return 12 if value == "freeze" else value
    finite=[p for p in theory if p["gamma"]!="freeze"]
    frozen=theory[-1]
    for code,field,label in (("D","loss","Posterior mean test loss"),("E","gain","Gain vs γ=0")):
        fig,ax=plt.subplots(figsize=(8,4.5),layout="constrained")
        ax.plot([p["gamma"] for p in finite],[p[field] for p in finite],"o-",label="R08 theory",color=COLORS[0])
        ax.scatter(12,frozen[field],marker="D",color=COLORS[0])
        for index,row in enumerate(sim):
            if row.get(field) is None:
                continue
            accepted=row["status"]=="Accepted" and (field!="gain" or row["gain_status"]=="Accepted")
            if field=="gain" and not accepted:
                # Include point estimates only. Transient trajectories have no valid gain interval.
                error=None
            elif field=="gain":
                lo,hi=row["gain_ci95"]
                error=[[row[field]-lo],[hi-row[field]]]
            else:
                error=np.hypot(row["mcse"],row["source_se"] or 0)
            ax.errorbar(xpos(row["gamma"])+.11,row[field],yerr=error,fmt="o" if accepted else "x",
                        capsize=3,color=COLORS[2] if accepted else COLORS[1],
                        label=("Accepted" if accepted else "Diagnostic only") if index==0 else None)
        if field=="gain":
            ax.axhline(0,color=".55",lw=.7)
        ax.set(xticks=[0,1,2,5,10,12],xticklabels=["0","1","2","5","10","freeze"],ylabel=label,xlabel="Coupling")
        ax.legend(frameon=False)
        fig.savefig(ROOT/f"figure_{code}.png",dpi=160)
        plt.close(fig)
    fig,ax=plt.subplots(figsize=(10,4.5),layout="constrained")
    entries=[("Theory",r) for r in theory if r["gamma"] in (0,1,"freeze")]+[
             ("Accepted" if r["status"]=="Accepted" else "Diagnostic",r) for r in sim]
    bottom=np.zeros(len(entries))
    for key,label,color in zip(("mean_prediction_error","connected_variance","source_variance"),
                               ("Mean prediction error","Connected variance","Source variance"),COLORS):
        values=np.array([r[key] for _,r in entries])
        ax.bar(range(len(values)),values,bottom=bottom,label=label,color=color)
        bottom+=values
    ax.set(xticks=list(range(len(entries))),xticklabels=[f"{s}\nγ={r['gamma']}" for s,r in entries],
           ylabel="Half MSE components")
    ax.legend(frameon=False)
    ax.set_title("One-point conditional diagnostics carry no cross-source estimate")
    fig.savefig(ROOT/"figure_F.png",dpi=160)
    plt.close(fig)
    if checks:
        fig,axes=plt.subplots(1,2,figsize=(9,4),layout="constrained")
        for ax,key in zip(axes,("loss","norm")):
            x=np.arange(len(checks))
            ax.scatter(x-.08,[r[f"F27_{key}"] for r in checks],label="Exact F27")
            ax.errorbar(x+.08,[r[f"Langevin_{key}"] for r in checks],
                        yerr=[r[f"{key}_nominal_mcse"] for r in checks],fmt="x",label="Langevin (nominal MCSE)")
            ax.set(xticks=x,xticklabels=[r["tag"] for r in checks],ylabel=key)
        axes[0].legend(frameon=False)
        fig.savefig(ROOT/"figure_G.png",dpi=160)
        plt.close(fig)
    candidates=[]
    for role in ("source","scratch","source_half","scratch_half","auxiliary_gamma1","auxiliary_gamma1_half"):
        good=[d for d in diag_history(role) if d.get("metrics")]
        if good:
            measured=[w for d in good for w in d["workers"] if w["reached"]>w["started_at"]]
            rates=[w["seconds"]/(w["reached"]-w["started_at"]) for w in measured]
            if not rates:
                rates=[rows[-1,1]/rows[-1,0] for _,_,rows in traces(role) if rows[-1,0]>0]
            seconds_per_update=np.median(rates) if rates else None
            candidates.append((role,good[-1],seconds_per_update))
    if candidates:
        fig,axes=plt.subplots(1,3,figsize=(12,4.5),layout="constrained")
        for ax,key,title in zip(axes,("seconds","nominal_bulk_ess_per_wall_second","mean"),
                                ("Active wall seconds per 100k updates","Nominal ESS / second","Mean test loss")):
            values=[]
            for _,d,seconds_per_update in candidates:
                if key=="seconds":
                    val=None if seconds_per_update is None else seconds_per_update*100000
                else:
                    val=d["metrics"]["test_loss"].get(key,0)
                values.append(np.nan if val is None else val)
            ax.bar(range(len(candidates)),values,color=COLORS[0])
            ax.set(xticks=list(range(len(candidates))),xticklabels=[r for r,_,_ in candidates],title=title)
            ax.tick_params(axis="x",rotation=60)
        fig.savefig(ROOT/"figure_H.png",dpi=160)
        plt.close(fig)
    table(ROOT/"step_bias.csv",[{"group":key,"metric":m,**v} for key,result in state.get("step_checks",{}).items()
                               for m,v in result.get("metrics",{}).items()])
    contrasts=[(key,m,v) for key,result in state.get("step_checks",{}).items()
               for m,v in result.get("metrics",{}).items()]
    if contrasts:
        fig,axes=plt.subplots(1,2,figsize=(10,4),layout="constrained")
        for axis,metric in zip(axes,("test_loss","readout_mean_sq")):
            selected=[(key,v) for key,m,v in contrasts if m==metric]
            x=np.arange(len(selected))
            axis.errorbar(x,[v["difference"] for _,v in selected],
                          yerr=[1.96*v["nominal_combined_mcse"] for _,v in selected],fmt="o",label="Nominal 95% interval")
            axis.scatter(x,[v["tolerance"] for _,v in selected],marker="_",c="black",label="Equivalence limits")
            axis.scatter(x,[-v["tolerance"] for _,v in selected],marker="_",c="black")
            axis.axhline(0,color=".6",linewidth=.65)
            axis.set(xticks=x,xticklabels=[name for name,_ in selected],title=metric,ylabel="Coarse minus fine")
        axes[0].legend(frameon=False,fontsize=8)
        fig.savefig(ROOT/"figure_H_step_bias.png",dpi=160)
        plt.close(fig)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--preview",action="store_true")
    args=p.parse_args()
    cfg,data=load_case("B1")
    groups=[p.name for p in sorted(ROOT.iterdir()) if p.is_dir() and traces(p.name)]
    state,primary=effective_state(groups)
    source_plot(data)
    trace_plot(groups,{g:diag_history(g) for g in groups},primary)
    theory=theoretical(cfg,data)
    table(ROOT/"theory.csv",theory)
    sim,checks=compare(state,primary,theory,cfg,data)
    comparison_plots(theory,sim,checks,state)
    if not args.preview:
        plan=read(ROOT/"manifest.json")
        changed=[name for name,expected in plan["inputs"].items() if sha256(name)!=expected]
        write_json(ROOT/"verification.json",{"changed_inputs":changed,"elapsed_at_analysis_seconds":time.time()-plan["started_unix"]})
        write_json(ROOT/"status.json",{"phase":"Finished",
                   "source_sampling_passed":primary.get("source",{}).get("accepted",False),
                   "source_step_agreement_passed":state.get("step_checks",{}).get("source",{}).get("accepted",False),
                   "formal_conditions":[r["gamma"] for r in sim if r["status"]=="Accepted"],
                   "conditional_freeze_validation_passed":[r["tag"] for r in checks if r["validated"]],
                   "completed_unix":time.time(),"remaining_budget_seconds":max(0,plan["report_deadline"]-time.time())})
        if changed:
            raise RuntimeError(f"protected inputs changed: {changed}")


if __name__=="__main__":
    main()
