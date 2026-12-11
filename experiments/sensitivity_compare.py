"""Bounded one-factor CHMM theory checks using the same archived column datasets."""
import csv
from dataclasses import asdict, replace
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.linalg import eigvalsh

from chmm_repro.config import load_config, sha256, write_json
from chmm_repro.data import CHMM
from chmm_repro.theory import SourceAction, SourceState, TransferAction, solve_points
from experiments.axis_compare import INSTANCES, paths, shared_variance_details
from experiments.theory_audit import variance_components

OUT = Path("studies/02_theory_and_sensitivity/results/parameter_sensitivity_rho01")
CONFIG = Path("studies/01_reference_reproduction/configs/chmm_reference.json")
ENDPOINTS = (0, "freeze")
EXTENSION = (0, 1, 2, 5, 10, "freeze")
CASES = ("baseline", "A_width", "B_readout")
SYMBOLS = ("q_t", "q_tt", "q_st", "bar_q_t", "bar_q_tt", "bar_q_st")


def solve(config, instance, case, grid, suffix):
    _, data_path, _ = paths(instance)
    data_config = replace(config.data, instance=instance)
    new = replace(config, data=data_config, couplings=grid)
    if case == "A_width":
        new = replace(new, width=1000)
    if case == "B_readout":
        new = replace(new, target=replace(new.target, readout=2.))
    data = CHMM.load(data_path, data_config)
    results, predictions = solve_points(data, new)
    source_action = SourceAction(data.xs, data.ys, new.width, new.source)
    s = results["source"]
    _, _, _, factor, alpha = source_action.evaluate(s["q"], s["bar"])
    state = SourceState(s["q"], s["bar"], factor, alpha, s)
    for point in results["points"]:
        if point["status"] != "accepted":
            continue
        g = point["gamma"]
        v = np.array(point["root"])
        model = TransferAction(source_action, state, data.xt, data.yt, new.target, g)
        _, lhs, rhs, _, R = model.evaluate(v, calculate_action=False)
        q, r, c, bt, br, _ = v
        pred = predictions[str(g)]
        decomposition = variance_components(model, v, data, pred)
        detail = shared_variance_details(model, data, v, pred[0])
        np.testing.assert_allclose(point["test_loss"], decomposition["mean_squared_error_half"] + decomposition["variance_half"],
                                   atol=1e-11, rtol=1e-11)
        np.testing.assert_allclose(decomposition["source_and_cross_replica_variance_half"],
                                   detail["cross_replica_variance_half"]-detail["source_schur_subtraction_half"],
                                   atol=1e-11, rtol=1e-11)
        delta = q*model.kt-r*model.ktt
        residual = lhs-rhs
        point.update(order_parameters=dict(zip(SYMBOLS, v)), loss_decomposition=decomposition | detail,
                     residual=residual, residual_inf=np.max(abs(residual)),
                     physical={
                         "q_t_minus_q_tt":q-r, "q_tt":r, "q_source_times_q_t_minus_q_st_sq":s["q"]*q-c*c,
                         "q_tt_minus_q_st_sq_over_q_source":r-c*c/s["q"],
                         "source_conjugate_scale":1+s["bar"], "target_conjugate_scale":1+bt-br,
                         "connected_train_kernel_min_eigenvalue":point["connected_kernel_min_eig"],
                         "effective_train_covariance_min_eigenvalue":new.target.temperature+point["connected_kernel_min_eig"],
                         "source_conditioned_replica_train_covariance_min_eigenvalue":
                             eigvalsh((R+R.T)/2, subset_by_index=(0,0))[0],
                         "max_abs_Kt_minus_Ktt":np.max(abs(model.kt-model.ktt)),
                         "predictive_variance_min":point["variance_min"],
                     })
    record = {"case":case,"instance":instance,"data_sha256":sha256(data_path),
              "config":asdict(new),"ratios":new.ratios, **results}
    write_json(OUT / f"{case}_{instance}_{suffix}.json", record)
    assert all(p["status"]=="accepted" for p in results["points"]), (case, instance)
    baseline = results["points"][0]["test_loss"]
    for point in results["points"]:
        point["transfer_gain"] = baseline-point["test_loss"]
    write_json(OUT / f"{case}_{instance}_{suffix}.json", record)
    np.savez_compressed(OUT/f"{case}_{instance}_{suffix}_predictions.npz",
                        **{f"{g}_{k}":arr for g,p in predictions.items() for k,arr in zip(("mean","variance"),p)})
    print(case,instance,[(p["gamma"],p["test_loss"],p["transfer_gain"]) for p in record["points"]],flush=True)
    return record


def plot(records, extensions):
    fig, ax = plt.subplots(1,2,figsize=(11.5,4.6),layout="constrained")
    pos=np.arange(3)
    labels=("Reference","A · width 1000",r"B · $\lambda_{t,2}=2$")
    colors=("#24678c","#ba5528","#247658")
    for index,(record,color) in enumerate(zip(records,colors)):
        zero,freeze = record["points"]
        ax[0].plot([0,1],[zero["test_loss"],freeze["test_loss"]],"o-",color=color,label=labels[index])
        terms = ("mean_squared_error_half","connected_variance_half","source_and_cross_replica_variance_half")
        ax[1].bar(pos+(index-1)*.24, [freeze["loss_decomposition"][k]-zero["loss_decomposition"][k] for k in terms],
                  width=.22,color=color,label=labels[index])
    ax[0].set(xticks=(0,1),xticklabels=(r"$\gamma=0$","Independent freeze"),ylabel="Posterior-average test loss (half MSE)",
              title="Endpoint loss on the same CHMM instance")
    ax[1].set(xticks=pos,xticklabels=("Mean prediction\nerror","Connected\nvariance","Source and cross-\nreplica variance"),
              ylabel="Freeze minus uncoupled (half-MSE units)",title="Components of the freeze effect")
    ax[0].legend(frameon=False,fontsize=9)
    ax[1].axhline(0,color="#353535",lw=.8)
    for a in ax:
        a.grid(axis="y",alpha=.2)
    fig.suptitle(r"CHMM reference column replacement, $\rho=0.1$")
    fig.savefig(OUT/"parameter_sensitivity.png",dpi=180)
    plt.close(fig)
    if extensions:
        fig, ax = plt.subplots(figsize=(8,4.6),layout="constrained")
        for e in extensions:
            points=e["points"]
            x=np.arange(len(points))
            line,=ax.plot(x[:-1],[p["transfer_gain"] for p in points[:-1]],"o-",label=f'{e["case"]} · {e["instance"]}')
            ax.scatter(x[-1],points[-1]["transfer_gain"],marker="D",color=line.get_color())
        ax.axhline(0,color="#555555",lw=.8)
        ax.set(xticks=x,xticklabels=[p["gamma"] for p in points],xlabel="Coupling (evaluated points)",
               ylabel="Gain relative to uncoupled",title="Sign-triggered checks on archived column-replacement instances")
        ax.legend(frameon=False)
        fig.savefig(OUT/"sign_triggered_extension.png",dpi=180)
        plt.close(fig)


def main():
    cfg=load_config(CONFIG)
    manifest={"config_sha256":sha256(CONFIG),"theory_sha256":sha256("chmm_repro/theory.py"),
              "instance_data_sha256":{i:sha256(paths(i)[1]) for i in INSTANCES},
              "cases":{"A_width":{"width":1000},"B_readout":{"target_readout_precision":2}},
              "initial_grid":ENDPOINTS,"extension_grid":EXTENSION,
              "gain":"loss at gamma zero less loss at specified gamma",
              "sign_trigger":"positive freeze gain when baseline freeze gain is negative, and conversely"}
    write_json(OUT/"design.json",manifest)
    records=[solve(cfg,INSTANCES[0],case,ENDPOINTS,"endpoints") for case in CASES]
    expected=json.loads(Path("studies/01_reference_reproduction/results/formal_rho01/theory.json").read_text(encoding="utf-8"))
    for p in records[0]["points"]:
        prior=next(x for x in expected["points"] if x["gamma"]==p["gamma"])
        np.testing.assert_allclose(p["test_loss"],prior["test_loss"],atol=1e-12,rtol=1e-12)
    for k in ("q","bar"):
        np.testing.assert_allclose(records[2]["source"][k],records[0]["source"][k],atol=1e-12,rtol=1e-12)
    base_gain=records[0]["points"][-1]["transfer_gain"]
    triggered=[r["case"] for r in records[1:] if r["points"][-1]["transfer_gain"]*base_gain < 0]
    write_json(OUT/"extension_decision.json",{
        "baseline_gain":base_gain,"endpoint_gains":{r["case"]:r["points"][-1]["transfer_gain"] for r in records},
        "triggered_cases":triggered,"additional_instance_ids":INSTANCES[1:] if triggered else [],
    })
    extensions=[solve(cfg,i,case,EXTENSION,"expanded") for case in triggered for i in INSTANCES]
    rows=[]
    for rec in records+extensions:
        for p in rec["points"]:
            rows.append({"case":rec["case"],"instance":rec["instance"],"grid_size":len(rec["points"]),
                         "gamma":p["gamma"],"test_loss":p["test_loss"],"transfer_gain":p["transfer_gain"],
                         "readout_mean_sq":p["readout_mean_sq"],"source_q":rec["source"]["q"],
                         "source_bar_q":rec["source"]["bar"],"residual_inf":p["residual_inf"],
                         **p["order_parameters"],**p["loss_decomposition"],**p["physical"]})
    with (OUT/"theory_comparison.csv").open("w",encoding="utf-8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    plot(records,extensions)


if __name__=="__main__":
    main()
