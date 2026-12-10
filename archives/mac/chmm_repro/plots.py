"""Rebuild all artifacts from saved scientific data and diagnostics."""
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .diagnostics import acf

COLORS = ("#146681", "#ca652a", "#467848", "#79508e")


def _save(fig, output, name):
    output.mkdir(parents=True, exist_ok=True)
    fig.savefig(output / (name + ".png"), dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def data_plots(data, output):
    output = Path(output)
    fig, ax = plt.subplots(2, 3, figsize=(12, 7), layout="constrained")
    c = data.config
    title = f"Saved CHMM instance · {c.instance} · N0={c.n0}, D={c.latent}, ρ={c.rho:g}"
    fig.suptitle(title, fontweight="bold")
    flatten = lambda a: a.ravel()[::max(1,a.size//80000)]
    for values,label,color in ((data.cs,"source",COLORS[0]),(data.ct,"target",COLORS[1]),
                              (data.ctest,"held-out target",COLORS[2])):
        ax[0,0].hist(flatten(values),bins=np.linspace(-4.5,4.5,47),density=True,histtype="step",
                     label=label,color=color,linewidth=1.4)
    z = np.linspace(-4.5,4.5,240)
    ax[0,0].plot(z,np.exp(-z**2/2)/np.sqrt(2*np.pi),color="#343b44",linewidth=1,label="N(0,1)")
    ax[0,0].set(title="Independent latent draws",xlabel="Latent value",ylabel="Density")
    ax[0,0].legend(frameon=False,fontsize=8)
    for values,label,color in ((data.xs,"source",COLORS[0]),(data.xt,"target",COLORS[1]),
                              (data.x_test,"held-out target",COLORS[2])):
        ax[0,1].hist(flatten(values),bins=np.linspace(0,4.5,42),density=True,histtype="step",
                     label=label,color=color,linewidth=1.5)
    ax[0,1].set(title="ReLU inputs",xlabel="Input value",ylabel="Density (includes mass at zero)")
    ax[0,1].legend(frameon=False,fontsize=8)
    fs,ft = data.fs.ravel(),data.ft.ravel()
    indices = np.arange(0,len(fs),max(1,len(fs)//2400))
    replaced = indices % c.latent < int(np.floor(c.rho*c.latent))
    for mask,label,color in ((replaced,"replaced",COLORS[1]),(~replaced,"retained",COLORS[0])):
        ax[0,2].scatter(fs[indices[mask]],ft[indices[mask]],s=7,alpha=.40,label=label,color=color,edgecolors="none")
    ax[0,2].set(title="Matched generative entries",xlabel="Source feature",ylabel="Target feature")
    ax[0,2].legend(frameon=False,fontsize=8)
    target_cov = np.cov(data.xt,rowvar=False)
    test_cov = np.cov(data.x_test,rowvar=False)
    limit = max(np.max(np.abs(target_cov)),np.max(np.abs(test_cov)))
    for axis,values,name in zip(ax[1,:2],(target_cov,test_cov),("Target train covariance","Target test covariance")):
        image=axis.imshow(values,cmap="RdBu_r",vmin=-limit,vmax=limit,interpolation="nearest")
        axis.set(title=name,xlabel="Input coordinate",ylabel="Input coordinate")
    fig.colorbar(image,ax=list(ax[1,:2]),shrink=.82,label="Sample covariance")
    labels = (data.ys,data.yt,data.y_test)
    positions = np.arange(3)
    proportion = [np.mean(y==1) for y in labels]
    ax[1,2].bar(positions,proportion,color=COLORS[0],label="+1")
    ax[1,2].bar(positions,1-np.array(proportion),bottom=proportion,color="#c9e1e8",label="−1")
    ax[1,2].set(xticks=positions,xticklabels=["source","target","held-out"],ylim=(0,1),
                title="Binary labels",ylabel="Fraction")
    ax[1,2].legend(frameon=False,fontsize=8)
    _save(fig,output,f"data_{c.instance}")


def _read(path):
    return json.loads(path.read_text())


def _trace_panel(axis, folder, key, show_burn=True):
    metadata = _read(folder / "diagnostics.json")
    plan = metadata["plan"]
    for index,file in enumerate(metadata["trace_files"]):
        with np.load(folder/file, allow_pickle=False) as archive:
            column = list(archive["trace_names"]).index(key)
            trace = archive["trace"]
            axis.plot(trace[:,0]*plan["dt"],trace[:,column],color=COLORS[index],lw=.9,label=f"chain {index+1}")
    if show_burn:
        axis.axvspan(0, metadata["burn_time"], color="#9aa8ac", alpha=.18, lw=0)
        axis.axvline(metadata["burn_time"],color="#69777e",ls="--",lw=.7)
    axis.set_xlabel("Physical time")
    axis.spines[["top","right"]].set_visible(False)


def _trace_plots(run, output):
    folder = run/"target_1"/"source_0"
    fig, axes = plt.subplots(2,3,figsize=(13,6.8),layout="constrained")
    fig.suptitle("Conditional Langevin trajectories · γ=1 · fixed source 0 · diagnostic run",fontweight="bold")
    labels = (("energy","Regularized energy"),("train_loss","Training loss (half sum)"),
              ("test_loss","Test loss (half mean)"),("hidden_sq_norm","Hidden-layer squared norm"),
              ("readout_mean_sq","Readout mean squared weight"),("source_distance_sq","Distance to fixed source squared"))
    for axis,(key,title) in zip(axes.flat,labels):
        _trace_panel(axis,folder,key)
        axis.set_title(title)
    axes[0,0].legend(ncols=2,frameon=False,fontsize=8)
    _save(fig,output,"langevin_traces")

    fig,axes=plt.subplots(1,3,figsize=(12,3.5),layout="constrained")
    fig.suptitle("Source burn-in and weight traces · four independent chains",fontweight="bold")
    for axis,(key,title) in zip(axes,(("energy","Regularized energy"),("readout_mean_sq","Readout mean square"),
                                     ("test_loss","Independent source test loss"))):
        _trace_panel(axis,run/"source",key)
        axis.set_title(title)
    axes[0].legend(ncols=2,frameon=False,fontsize=8)
    _save(fig,output,"source_burn_in")


def _diagnostic_plots(run, output):
    folder = run/"target_1"/"source_0"
    meta = _read(folder / "diagnostics.json")
    fig,axes=plt.subplots(2,2,figsize=(11,7),layout="constrained")
    fig.suptitle("Post-burn diagnostics · γ=1 · fixed source 0",fontweight="bold")
    for axis,key,title in zip(axes.flat[:2],("test_loss","readout_mean_sq"),("Test loss ACF","Readout mean-square ACF")):
        for index,file in enumerate(meta["trace_files"]):
            with np.load(folder/file, allow_pickle=False) as archive:
                col = list(archive["trace_names"]).index(key)
                trace = archive["trace"]
                estimate = acf(trace[trace[:,0] > meta["plan"]["burn"],col],80)
            if estimate is not None:
                axis.plot(np.arange(len(estimate))*meta["plan"]["interval"]*meta["plan"]["dt"],estimate,
                          color=COLORS[index],linewidth=1,label=f"chain {index+1}")
        axis.axhline(0,color="#888",lw=.7)
        axis.set(title=title,xlabel="Physical-time lag",ylabel="Autocorrelation")
    axes[0,0].legend(frameon=False,fontsize=8)
    display_metrics = [("train_loss","train"),("energy","energy"),("test_loss","test"),
                       ("hidden_sq_norm","hidden"),("readout_mean_sq","readout"),("source_distance_sq","distance")]
    for axis,key,title,threshold in ((axes[1,0],"bulk_ess","Bulk ESS",400),(axes[1,1],"rhat","Rank-normalized split R-hat",1.01)):
        entries = [(label,meta["observables"][metric].get(key)) for metric,label in display_metrics]
        visible = [(label,value) for label,value in entries if value is not None]
        axis.bar([label for label,value in visible],[value for label,value in visible],color=COLORS[0])
        axis.axhline(threshold,ls="--",color=COLORS[1],label="acceptance threshold")
        if key == "rhat":
            axis.set_ylim(bottom=.95)
        else:
            axis.set_yscale("log")
            axis.set_ylim(bottom=1)
        axis.set_title(title)
        axis.legend(frameon=False,fontsize=8)
    _save(fig,output,"posterior_diagnostics")

    rows = []
    for json_path in sorted(run.glob("**/diagnostics.json")):
        value = _read(json_path)
        for metric,entry in value["observables"].items():
            rows.append({"group":str(json_path.parent.relative_to(run)),"metric":metric,
                         **{name:entry.get(name) for name in ("status","mean","iat","iat_steps","raw_ess","bulk_ess","rhat","mcse")}})
    with (output/"diagnostics.csv").open("w",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _freeze_plots(run, output):
    fig,axes=plt.subplots(1,3,figsize=(12,3.6),layout="constrained")
    fig.suptitle("Fixed-feature Gaussian validation and step-size check",fontweight="bold")
    oracle = _read(run/"frozen_step_validation.json")["rows"]
    with np.load(run/"frozen_step_validation.npz",allow_pickle=False) as archive:
        grid=np.linspace(-3,3,220)
        for index,row in enumerate(oracle):
            dt=row["dt"]
            u=(archive[f"draws_{dt}"][:,0]-archive["exact_mean"][0])/np.sqrt(archive["exact_cov"][0,0])
            axes[0].hist(u,bins=36,density=True,histtype="step",color=COLORS[index],label=f"dt={dt:g}")
        axes[0].plot(grid,np.exp(-grid**2/2)/np.sqrt(2*np.pi),color="#25282b",lw=1.1,label="exact Gibbs")
    axes[0].set(title="Readout marginal",xlabel="Standardized readout coordinate",ylabel="Density")
    axes[0].legend(frameon=False,fontsize=8)
    axes[1].loglog([row["dt"] for row in oracle],[row["covariance_rmse_to_continuous"] for row in oracle],
                   marker="o",color=COLORS[0])
    axes[1].set(title="Exact Euler covariance bias",xlabel="Step size",ylabel="Covariance RMSE to Gibbs")
    for index,folder in enumerate((run/"target_1"/"source_0",run/"target_1"/"source_0"/"dt_half")):
        meta=_read(folder/"diagnostics.json")
        y=meta["observables"]["test_loss"]
        axes[2].errorbar(meta["plan"]["dt"],y["mean"],yerr=y.get("mcse"),fmt="o",color=COLORS[index],capsize=4)
    axes[2].set(title="Finite coupling · equal physical time",xlabel="Step size",ylabel="Test loss · conditional mean ± MCSE")
    axes[2].text(.025,.04,"Diagnostic estimates",transform=axes[2].transAxes,fontsize=8)
    _save(fig,output,"frozen_and_step_size")


def _comparison_plot(run, output):
    simulation=_read(run/"simulation.json")
    fig,axes=plt.subplots(2,2,figsize=(9.2,6.4),layout="constrained",sharex="col")
    fig.suptitle("Theory vs. short-chain pilot · diagnostic estimates",fontweight="bold")
    conditions=("0","1","freeze")
    for index,(metric,label) in enumerate((("test_loss","Test loss (half mean)"),
                                            ("readout_mean_sq","Readout mean squared weight"))):
        upper,lower = axes[:,index]
        rows=[row for row in simulation["comparison"] if row["metric"]==metric]
        for point,row in enumerate(rows):
            if row["theoretical"] is not None:
                upper.plot(point-.08,row["theoretical"],"s",color=COLORS[0],label="theory" if point==0 else None)
            if row["simulation"] is not None:
                upper.errorbar(point+.08,row["simulation"],yerr=row["source_sd"],fmt="o",capsize=4,
                               color=COLORS[1],label="pilot mean ± source SD" if point==0 else None)
            if row["signed_sim_minus_theory"] is not None:
                lower.bar(point,row["signed_sim_minus_theory"],width=.3,color=COLORS[index])
        upper.set(title=label,ylabel="Estimate")
        upper.legend(frameon=False,fontsize=8)
        lower.axhline(0,color="#555",lw=.8)
        lower.set(xticks=range(3),xticklabels=conditions,xlabel="Coupling branch",ylabel="Simulation − theory")
    _save(fig,output,"theory_comparison")


def run_plots(run, output):
    run,output = Path(run),Path(output)
    _trace_plots(run,output)
    _diagnostic_plots(run,output)
    _freeze_plots(run,output)
    _comparison_plot(run,output)
