"""Check invariants and produce the tables and five R01 theory figures."""
import csv
import json
from pathlib import Path
from time import perf_counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np

from chmm_repro.config import write_json
from .run_theory_scan import FACTORS, GRID, OUT

DISPLAY={"baseline":"Reference","width_250":"N₁ 250","width_1000":"N₁ 1000","width_2000":"N₁ 2000",
         **{f"{f}_{x}":f"λ_{f} {x}" for f in ("s1","s2","t1","t2") for x in ("0.5","2")}}
COLORS=("#175a86","#b75126","#2b7761","#77599c")
PARTS=("mean_squared_error_half","connected_variance_half","source_and_cross_replica_variance_half")
PART_LABELS=("Predictive mean error","Connected variance","Source and cross-replica variance")
PRIOR_LABELS={"s1":r"Source hidden precision $\lambda_{s,1}$", "s2":r"Source readout precision $\lambda_{s,2}$",
              "t1":r"Target hidden precision $\lambda_{t,1}$", "t2":r"Target readout precision $\lambda_{t,2}$"}


def group(factor):
    baseline=500 if factor=="width" else 1
    return [(x,"baseline" if x==baseline else f"{factor}_{x:g}") for x in FACTORS[factor]]


def at(case,gamma):
    return next(p for p in case["points"] if p["gamma"]==gamma)


def read_cases():
    directory=json.loads((OUT/"design.json").read_text(encoding="utf-8"))
    cases={n:json.loads((OUT/f"{n}.json").read_text(encoding="utf-8")) for n in directory["configurations"]}
    for n,c in cases.items():
        assert c["config"]==directory["configurations"][n]
        assert [p["gamma"] for p in c["points"]]==list(GRID)
    return cases


def check_invariance(cases):
    before=cases["baseline"]
    checks=[]
    for n,c in cases.items():
        if c["factor"] in ("s1","s2","t1"):
            g="freeze" if c["factor"]=="t1" else 0
            a,b=at(before,g),at(c,g)
            with np.load(OUT/"baseline_predictions.npz") as orig,np.load(OUT/f"{n}_predictions.npz") as new:
                array_errors={k:float(np.max(abs(new[f"{g}_{k}"]-orig[f"{g}_{k}"]))) for k in ("mean","variance")}
            diff=abs(b["test_loss"]-a["test_loss"])
            norm_err=abs(b["readout_mean_sq"]-a["readout_mean_sq"])
            root_err=np.max(abs(np.array(a["root"])-b["root"]))
            checks.append({"case":n,"gamma":g,"prediction_difference":array_errors,"test_loss_difference":diff,
                           "readout_difference":norm_err,"target_root_max_difference":root_err,
                           "passed_at_1e-10":max(diff,norm_err,root_err,*array_errors.values())<=1e-10})
        if c["factor"] in ("t1","t2"):
            err=max(abs(before["source"][k]-c["source"][k]) for k in ("q","bar"))
            checks.append({"case":n,"check":"source stationary parameters","absolute_difference":err,
                           "passed_at_1e-10":err<=1e-10})
    return checks


def r05_exact_endpoint_matches(cases):
    # At independent freeze the target hidden marginal is 1/lambda_s1.
    # Equal-precision uncoupled comparisons already exist in the one-factor grid.
    output=[]
    for n in ("s1_0.5","s1_2","t1_0.5","t1_2"):
        c=cases[n]
        s=c["config"]["source"]["hidden"]
        match="baseline" if s==1 else f"t1_{s:g}"
        p=at(c,"freeze")
        z=at(c,0)["test_loss"]
        m=at(cases[match],0)["test_loss"]
        output.append({"case":n,"matched_uncoupled_case":match,"frozen_hidden_scale":1/s,
                       "own_uncoupled_loss":z,"matched_uncoupled_loss":m,"freeze_loss":p["test_loss"],
                       "own_gain":z-p["test_loss"],"marginal_prior_gain_component":z-m,
                       "gain_over_matched_prior":m-p["test_loss"]})
    return output


def audit(cases):
    records=[]
    for n,c in cases.items():
        for p in c["points"]:
            if p["status"]!="accepted" or "physical" not in p:
                records.append({"case":n,"gamma":p["gamma"],"passed":False,"reason":p["status"]})
                continue
            ph=p["physical"]
            psd=["readout_overlap_min_eigenvalue","gaussian_scale_min_eigenvalue","connected_min_eigenvalue",
                 "conditioned_replica_min_eigenvalue","prediction_variance_min","r","qs_q_minus_c2"]
            pos=["q_minus_r","source_conjugate_scale","target_conjugate_scale","train_covariance_min_eigenvalue",
                 "source_train_covariance_min_eigenvalue"]
            attempt_methods={a["method"] for a in c["attempts"] if a["gamma"]==p["gamma"] and "root" in a}
            passed=(all(ph[k]>=-1e-10 for k in psd) and all(ph[k]>0 for k in pos) and
                    min(ph["kernel_min_eigenvalues"].values())>=-1e-10 and len(p["candidates"])==1 and
                    p["scaled_residual"]<=1e-10 and
                    {"forward","backward","multi_start_0.8","multi_start_1.2","tolerance_check"}<=attempt_methods and
                    (p["gamma"]!="freeze" or ph["independent_freeze_kernel_equal"]))
            records.append({"case":n,"gamma":p["gamma"],"passed":bool(passed),"successful_methods":sorted(attempt_methods)})
    return records


def write_tables(cases):
    rows,overview=[],[]
    for n,c in cases.items():
        baseline=at(c,0)["test_loss"]
        frozen=at(c,"freeze")
        for p in c["points"]:
            g=p["gamma"]
            rows.append({"case":n,"width":c["config"]["width"],"alpha_s":c["ratios"]["alpha_s"],
                         "alpha_t":c["ratios"]["alpha_t"],
                         "lambda_s1":c["config"]["source"]["hidden"],"lambda_s2":c["config"]["source"]["readout"],
                         "lambda_t1":c["config"]["target"]["hidden"],"lambda_t2":c["config"]["target"]["readout"],
                         "gamma":g,"status":p["status"],
                         "test_loss":p["test_loss"],"gain":baseline-p["test_loss"],
                         "readout_mean_sq":p["readout_mean_sq"],"qs":c["source"]["q"],"bar_qs":c["source"]["bar"],
                         **p["order_parameters"],**p["loss_decomposition"],"scaled_residual":p["scaled_residual"],
                         "target_solve_seconds":p["target_solve_seconds"],"extra_validation_seconds":p["extra_validation_seconds"]})
        winner=min(c["points"],key=lambda p:p["test_loss"])
        overview.append({"case":n,"g2":baseline-at(c,2)["test_loss"],"frozen_gain":baseline-frozen["test_loss"],
                         "best_gamma_sampled":winner["gamma"],"max_gain":baseline-winner["test_loss"],
                         "baseline_loss":baseline,"frozen_loss":frozen["test_loss"],
                         **{k:frozen["loss_decomposition"][k]-at(c,0)["loss_decomposition"][k] for k in PARTS}})
    for filename,values in (("theory_points.csv",rows),("configuration_summary.csv",overview)):
        with (OUT/filename).open("w",encoding="utf-8",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=list(values[0]))
            writer.writeheader()
            writer.writerows(values)
    return overview


def plot_curves(ax,cases,factor):
    for (value,n),col in zip(group(factor),COLORS):
        c=cases[n]
        label=f"{value:g}"
        if factor=="width":
            label=rf"$N_1={value}$"
        ax.plot(GRID[:-1],[at(c,g)["test_loss"] for g in GRID[:-1]],"o-",ms=4,lw=1.75,color=col,label=label)
        ax.scatter(13,at(c,"freeze")["test_loss"],marker="D",color=col,s=36,zorder=4)
    ax.axvline(11.4,color="#aaaaaa",lw=.85)
    ax.set_xlim(-.45,13.6)
    ax.set_xticks([*GRID[:-1],13],[*GRID[:-1],"freeze"])
    ax.set(xlabel=r"Finite coupling $\gamma$ and independent freeze",ylabel="Test loss (half MSE)")
    ax.grid(axis="y",alpha=.23)
    ax.legend(frameon=False)


def plots(cases,overview):
    fig,ax=plt.subplots(figsize=(8.8,5.1),layout="constrained")
    plot_curves(ax,cases,"width")
    ax.set_title(r"Width sensitivity · CHMM theory, $\rho=0.1$ · Fixed training sets",pad=12)
    fig.savefig(OUT/"A_width_theory.png",dpi=180)
    plt.close(fig)
    fig,ax=plt.subplots(2,2,figsize=(12,7.9),layout="constrained")
    for panel,(factor,title) in zip(ax.flat,PRIOR_LABELS.items()):
        plot_curves(panel,cases,factor)
        panel.set_title(title)
    fig.suptitle(r"One-factor prior sensitivity · CHMM theory, $\rho=0.1$")
    fig.savefig(OUT/"B_prior_theory.png",dpi=180)
    plt.close(fig)
    x=np.arange(len(overview))
    labels=[DISPLAY[a["case"]] for a in overview]
    fig,ax=plt.subplots(figsize=(11,5),layout="constrained")
    for offset,key,label,col in zip((-.24,0,.24),("g2","frozen_gain","max_gain"),
                                   (r"$\gamma=2$","Independent freeze","Best sampled point"),COLORS):
        ax.bar(x+offset,[r[key] for r in overview],.23,label=label,color=col)
    ax.axhline(0,color="#444444",lw=.9)
    ax.grid(axis="y",alpha=.23)
    ax.set(xticks=x,xticklabels=labels,ylabel=r"$G=L(0)-L(\gamma)$",
           title="Transfer gain by configuration · CHMM theory")
    ax.tick_params(axis="x",rotation=23)
    ax.legend(frameon=False,ncols=3)
    fig.savefig(OUT/"C_transfer_gains_theory.png",dpi=180)
    plt.close(fig)
    fig,ax=plt.subplots(figsize=(11,5.2),layout="constrained")
    positive,negative=np.zeros(len(x)),np.zeros(len(x))
    for key,label,col in zip(PARTS,PART_LABELS,COLORS):
        values=np.array([r[key] for r in overview])
        ax.bar(x,values,.62,bottom=np.where(values>=0,positive,negative),label=label,color=col)
        positive+=np.maximum(values,0)
        negative+=np.minimum(values,0)
    ax.scatter(x,[-r["frozen_gain"] for r in overview],marker="D",s=30,color="#252525",label="Total loss change",zorder=4)
    ax.axhline(0,color="#444444",lw=.9)
    ax.grid(axis="y",alpha=.23)
    ax.set(xticks=x,xticklabels=labels,ylabel="Freeze minus uncoupled (half-MSE units)",
           title="Independent freeze effect by configuration · CHMM theory")
    ax.tick_params(axis="x",rotation=23)
    ax.legend(frameon=False,ncols=2)
    fig.savefig(OUT/"D_freeze_decomposition_theory.png",dpi=180)
    plt.close(fig)
    fig,ax=plt.subplots(2,2,figsize=(12,7.3),layout="constrained")
    ax[0,0].plot(x,[cases[r["case"]]["source"]["q"] for r in overview],"o",color=COLORS[0],ms=4)
    ax[0,0].set_title(r"$Q_s$ (independent of coupling)")
    for panel,key,title in zip(list(ax.flat)[1:],("qt","qtt","qst"),(r"$Q_t$",r"$Q_{tt}$",r"$Q_{st}$")):
        panel.set_title(title)
        for offset,g,c in zip((-.24,-.08,.08,.24),(0,2,10,"freeze"),COLORS):
            panel.scatter(x+offset,[at(cases[r["case"]],g)["order_parameters"][key] for r in overview],
                          s=21,color=c,marker="D" if g=="freeze" else "o")
    handles=[Line2D([],[],marker="D" if g=="freeze" else "o",linestyle="",color=c,label=str(g))
             for g,c in zip((0,2,10,"freeze"),COLORS)]
    ax[0,1].legend(handles=handles,title="Coupling points",frameon=False,ncols=2)
    for panel in ax.flat:
        panel.set_xticks(x,labels,rotation=36,ha="right",fontsize=8)
        panel.grid(axis="y",alpha=.22)
    fig.suptitle("Order-parameter response by configuration · CHMM theory")
    fig.savefig(OUT/"E_order_parameters_theory.png",dpi=180)
    plt.close(fig)


def main():
    t0=perf_counter()
    cases=read_cases()
    points=audit(cases)
    invariance=check_invariance(cases) if all(p["passed"] for p in points) else []
    write_json(OUT/"verification.json",{"point_checks":points,"invariance":invariance,
                                        "points_passed":sum(p["passed"] for p in points)})
    if not all(p["passed"] for p in points) or not all(i["passed_at_1e-10"] for i in invariance):
        raise SystemExit("Review verification.json")
    write_json(OUT/"matched_prior_endpoint_controls.json",r05_exact_endpoint_matches(cases))
    overview=write_tables(cases)
    plots(cases,overview)
    write_json(OUT/"postprocessing.json",{"seconds":perf_counter()-t0})


if __name__=="__main__":
    main()
