"""Read-only paired CHMM structure audit. Run from the project root."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from dataclasses import asdict, replace
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.linalg import cho_solve, svd

from chmm_repro.config import MASTER_SEED, load_config, seed_key, sha256, write_json
from chmm_repro.data import CHMM, STREAMS, generate, realize
from chmm_repro.theory import SourceAction, SourceState, TransferAction, gram, solve_points
from experiments.theory_audit import variance_components

OUT = Path("studies/02_theory_and_sensitivity/results/data_structure_audit_rho01")
CONFIG = Path("studies/01_reference_reproduction/configs/chmm_reference.json")
REFERENCE = Path("data/reference.npz")
FORMAL = Path("studies/01_reference_reproduction/results/formal_rho01/theory.json")
INSTANCES = ("reference-0", "axis-audit-rho01-01", "axis-audit-rho01-02")
AXES = ("column", "row")
FULL_GRID = (0, 1, 2, 5, 10, "freeze")
REDUCED_GRID = (0, 2, "freeze")
PARAMETERS = ("q_t", "q_tt", "q_st", "bar_q_t", "bar_q_tt", "bar_q_st")


def design(config):
    return {
        "master_seed": MASTER_SEED, "instances": INSTANCES, "count": len(INSTANCES),
        "noise_streams": {instance: {name: seed_key("data", instance, name) for name in STREAMS}
                          for instance in INSTANCES},
        "grids": {instance: FULL_GRID if instance == INSTANCES[0] else REDUCED_GRID for instance in INSTANCES},
        "replacements": {"column": list(range(30)), "row": list(range(50))},
        "rho": config.data.rho, "other_config": asdict(config), "archived_reference_path": REFERENCE.as_posix(),
        "reference_sha256": sha256(REFERENCE), "config_sha256": sha256(CONFIG),
        "theory_sha256": sha256("chmm_repro/theory.py"),
        "gain_convention": "loss_at_gamma_0_minus_loss_at_gamma_on_same_axis",
        "row_column_difference_convention": "row_minus_column",
    }


def paths(instance):
    folder = OUT / instance
    column = REFERENCE if instance == INSTANCES[0] else folder / "column_data.npz"
    return folder, column, folder / "row_target_data.npz"


def assert_pair(column, row):
    for name, value in column.arrays.items():
        assert value.dtype == np.float64
        if name not in {"ft", "xt", "x_test"}:
            np.testing.assert_array_equal(value, row.arrays[name], err_msg=name)
    assert column.config == row.config
    column_count = int(np.floor(column.config.rho * column.config.latent))
    row_count = int(np.floor(column.config.rho * column.config.n0))
    assert (column_count, row_count) == (30, 50)
    assert column.config.eta_feature == 1
    for data, index, other, count in (
        (column, np.s_[:, :column_count], np.s_[:, column_count:], column_count * column.config.n0),
        (row, np.s_[:row_count, :], np.s_[row_count:, :], row_count * column.config.latent),
    ):
        np.testing.assert_array_equal(data.ft[index], column.feature_noise[index])
        np.testing.assert_array_equal(data.ft[other], column.fs[other])
        assert np.count_nonzero(data.ft != column.fs) == count
        for latent, observed, labels in ((data.ct, data.xt, data.yt), (data.ctest, data.x_test, data.y_test)):
            x, y = realize(latent, data.ft, data.theta_t)
            np.testing.assert_allclose(observed, x, atol=1e-12, rtol=1e-12)
            np.testing.assert_array_equal(labels, y)


def prepare(config):
    output = OUT / "design.json"
    frozen = design(config)
    assert len({tuple(i) for group in frozen["noise_streams"].values() for i in group.values()}) == 24
    if output.exists():
        assert json.loads(output.read_text(encoding="utf-8")) == json.loads(json.dumps(frozen))
    else:
        write_json(output, frozen)
    for instance in INSTANCES:
        folder, colpath, rowpath = paths(instance)
        folder.mkdir(exist_ok=True)
        c = replace(config.data, instance=instance)
        if not colpath.exists():
            generate(c).save(colpath)
        column = CHMM.load(colpath, c)
        if not rowpath.exists():
            ft = column.fs.copy()
            ft[:50,:] = column.feature_noise[:50,:]
            xt, yt = realize(column.ct, ft, column.theta_t)
            x_test, y_test = realize(column.ctest, ft, column.theta_t)
            row = replace(column, ft=ft, xt=xt, x_test=x_test, yt=yt, y_test=y_test)
            assert_pair(column,row)
            np.savez_compressed(rowpath, ft=ft, xt=xt, x_test=x_test)
        else:
            with np.load(rowpath,allow_pickle=False) as data:
                row = replace(column, **{name: data[name] for name in ("ft", "xt", "x_test")})
            assert_pair(column,row)
        write_json(folder / "pair_integrity.json", {
            "column_bundle": str(colpath.relative_to(Path.cwd())) if colpath.is_absolute() else str(colpath),
            "column_sha256": sha256(colpath), "row_target_file": rowpath.name, "row_sha256": sha256(rowpath),
            "identical_fields": [name for name in column.arrays if name not in ("ft", "xt", "x_test")],
            "target_label_counts": {"train_positive": np.count_nonzero(column.yt>0),
                                    "test_positive": np.count_nonzero(column.y_test>0)},
            "feature_cross_moment": {axis: np.mean(d.fs*d.ft) for axis,d in zip(AXES,(column,row))},
            "feature_variance": {axis: np.var(d.ft) for axis,d in zip(AXES,(column,row))},
            "relative_teacher_energy_in_replaced_latents_column": np.sum(column.theta_t[:30]**2)/np.sum(column.theta_t**2),
        })


def label_spectrum(matrix, ys, yt, center=False):
    if center:
        matrix = matrix-matrix.mean(axis=0)-matrix.mean(axis=1,keepdims=True)+matrix.mean()
        ys, yt = ys-ys.mean(), yt-yt.mean()
    u, s, vh = svd(matrix,full_matrices=False,check_finite=False)
    ysu, ytv = u.T@(ys/np.linalg.norm(ys)), vh@(yt/np.linalg.norm(yt))
    contribution = ysu*s*ytv
    return {"singular_values":s, "label_left_coordinates":ysu, "label_right_coordinates":ytv,
            "signed_label_bilinear_mode_contributions":contribution,
            "signed_label_bilinear":np.sum(contribution), "frobenius":np.linalg.norm(s),
            "label_bilinear_normalized_by_operator_norm":np.sum(contribution)/s[0] if s[0] else None,
            "label_response_rms_per_target":np.linalg.norm(matrix.T@ys)/np.sqrt(len(yt)),
            "top10_spectral_energy_share":np.sum(s[:10]**2)/np.sum(s**2) if s[0] else None}


def shared_variance_details(model,data,vector,predicted_mean):
    q,r,c = vector[:3]
    _,_,_,factor,_ = model.evaluate(vector,calculate_action=False)
    vt_scale, tt_scale = model.scales[1], model.scales[3]
    kt_trace, source_trace, target_squared, source_dot, signal_squared = [],[],[],[],[]
    b_test_label, projected_label = np.zeros(len(model.source.alpha)), np.zeros(len(model.source.alpha))
    for rows in np.array_split(np.arange(len(data.y_test)),40):
        x,y = data.x_test[rows], data.y_test[rows]
        kt,ktt = model.target_kernels(x)
        L = cho_solve(factor,q*kt-r*ktt)
        Btest = model.cross_source(x)
        Bprojected = Btest-model.b@L
        vt = np.mean(x*x,axis=1)
        own = (2/np.pi)*np.arcsin(2*tt_scale*vt/(1+2*vt_scale*vt))
        kt_trace.extend(own-2*np.einsum("ij,ij->j",ktt,L)+np.einsum("ij,ij->j",L,model.ktt@L))
        source_trace.extend(np.einsum("ij,ij->j",Bprojected,cho_solve(model.source.factor,Bprojected)))
        signal = c*Bprojected.T@model.source.alpha
        target_residual = L.T@data.yt-y
        np.testing.assert_allclose(target_residual+y+signal,predicted_mean[rows],rtol=1e-11,atol=1e-11)
        target_squared.extend(target_residual**2)
        source_dot.extend(signal*target_residual)
        signal_squared.extend(signal**2)
        b_test_label += Btest@y
        projected_label += Bprojected@y
    return {
        "cross_replica_variance_half": r*np.mean(kt_trace)/2,
        "source_schur_subtraction_half": c*c*np.mean(source_trace)/2,
        "unscaled_mean_JKttJ_diag": np.mean(kt_trace),
        "unscaled_mean_projected_source_solve_diag": np.mean(source_trace),
        "target_term_half_mse_at_joint_saddle":np.mean(target_squared)/2,
        "target_residual_source_signal_cross_term":np.mean(source_dot),
        "source_signal_half_square":np.mean(signal_squared)/2,
        "source_label_to_test_label_bilinear":data.ys@b_test_label/(np.linalg.norm(data.ys)*np.linalg.norm(data.y_test)),
        "source_label_to_test_projected_bilinear":data.ys@projected_label/(np.linalg.norm(data.ys)*np.linalg.norm(data.y_test)),
        "posterior_source_signal_signed_alignment_before_Qst":model.source.alpha@projected_label/len(data.y_test),
    }


def solve_case(task):
    instance,axis = task
    folder,colpath,rowpath = paths(instance)
    cfg = load_config(CONFIG)
    dc = replace(cfg.data,instance=instance)
    column = CHMM.load(colpath,dc)
    with np.load(rowpath,allow_pickle=False) as contents:
        row = replace(column, **{name: contents[name] for name in ("ft", "xt", "x_test")})
    assert_pair(column,row)
    d = column if axis=="column" else row
    cfg = replace(cfg,data=dc,couplings=FULL_GRID if instance==INSTANCES[0] else REDUCED_GRID)
    result, pred = solve_points(d,cfg)
    source = SourceAction(d.xs,d.ys,cfg.width,cfg.source)
    s = result["source"]
    _,_,_,factor,alpha = source.evaluate(s["q"],s["bar"])
    state = SourceState(s["q"],s["bar"],factor,alpha,s)
    C = gram(d.xs,d.xt)
    result["input_cross_gram"] = {key:label_spectrum(C,d.ys,d.yt,center)
                                  for key,center in (("raw",False),("centered",True))}
    for p in result["points"]:
        g = p["gamma"]
        if p["status"]!="accepted":
            continue
        v = np.array(p["root"])
        model = TransferAction(source,state,d.xt,d.yt,cfg.target,g,verify=False)
        prediction = pred[str(g)]
        variance = variance_components(model,v,d,prediction)
        detail = shared_variance_details(model,d,v,prediction[0])
        np.testing.assert_allclose(variance["variance_half"],
                                   variance["connected_variance_half"]+detail["cross_replica_variance_half"]-detail["source_schur_subtraction_half"],
                                   atol=1e-11,rtol=1e-11)
        np.testing.assert_allclose(variance["mean_squared_error_half"],
                                   detail["target_term_half_mse_at_joint_saddle"]+detail["target_residual_source_signal_cross_term"]+detail["source_signal_half_square"],
                                   atol=1e-11,rtol=1e-11)
        p.update(order_parameters=dict(zip(PARAMETERS,v)), loss_decomposition=variance|detail,
                 cross_kernel={key:label_spectrum(model.b,d.ys,d.yt,center)
                               for key,center in (("raw",False),("centered",True))})
    output = folder / f"{axis}_theory.json"
    write_json(output,dict(instance=instance,axis=axis, **result))
    # Include evidence for status failures before signaling an incomplete grid.
    assert all(point["status"]=="accepted" for point in result["points"]), output
    np.savez_compressed(folder/f"{axis}_predictions.npz",
                        **{f"{g}_{k}":x for g,pair in pred.items() for k,x in zip(("mean","variance"),pair)})
    print(instance,axis,[(p["gamma"],round(p["test_loss"],7)) for p in result["points"]],flush=True)


def csv_dump(name, rows):
    with (OUT/name).open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def summarize():
    cfg = load_config(CONFIG)
    results,rows,paired,geometry = {},[],[],[]
    for instance in INSTANCES:
        folder,colpath,rowpath = paths(instance)
        axes = {axis:json.loads((folder/f"{axis}_theory.json").read_text(encoding="utf-8")) for axis in AXES}
        assert axes["column"]["source"]==axes["row"]["source"]
        results[instance] = axes
        column = CHMM.load(colpath,replace(cfg.data,instance=instance))
        teacher = column.theta_t/np.linalg.norm(column.theta_t)
        s_projection = column.fs@teacher
        with np.load(rowpath,allow_pickle=False) as saved:
            targets = (column.ft,saved["ft"])
        for axis,features in zip(AXES,targets):
            t_projection = features@teacher
            expected = 1-np.sum(teacher[:30]**2) if axis=="column" else .9
            centered_gram = axes[axis]["input_cross_gram"]["centered"]
            geometry.append({"instance":instance,"axis":axis,
                             "feature_cross_moment":np.mean(column.fs*features),
                             "teacher_direction_cross_moment":np.mean(s_projection*t_projection),
                             "expected_teacher_direction_cross_moment_given_teacher":expected,
                             "centered_cross_gram_operator_norm":centered_gram["singular_values"][0],
                             "centered_cross_gram_label_bilinear":centered_gram["signed_label_bilinear"]})
        for axis,result in axes.items():
            baseline = result["points"][0]["test_loss"]
            for p in result["points"]:
                assert p["status"]=="accepted"
                rows.append({"instance":instance,"axis":axis,"gamma":p["gamma"],"test_loss":p["test_loss"],
                             "gain_vs_gamma0":baseline-p["test_loss"],"readout_mean_sq":p["readout_mean_sq"],
                             **p["loss_decomposition"],**p["order_parameters"]})
        for col,row in zip(axes["column"]["points"],axes["row"]["points"]):
            assert col["gamma"]==row["gamma"]
            gap = row["test_loss"]-col["test_loss"]
            baseline_gap = axes["row"]["points"][0]["test_loss"]-axes["column"]["points"][0]["test_loss"]
            paired.append({"instance":instance,"gamma":col["gamma"],"row_minus_column_loss":gap,
                           "row_minus_column_gain_vs_gamma0":baseline_gap-gap,
                           **{name+"_row_minus_column":row["loss_decomposition"][name]-value
                              for name,value in col["loss_decomposition"].items()}})
    previous=json.loads(FORMAL.read_text(encoding="utf-8"))
    for p in previous["points"]:
        now=next(x for x in results[INSTANCES[0]]["column"]["points"] if x["gamma"]==p["gamma"])
        np.testing.assert_allclose(now["test_loss"],p["test_loss"],rtol=1e-11,atol=1e-11)
    csv_dump("theory_comparison.csv",rows)
    csv_dump("paired_axis_effects.csv",paired)
    csv_dump("input_geometry.csv",geometry)
    plot(results,rows)


def plot(results,rows):
    colors={"column":"#16648c","row":"#af542a"}
    fig,ax=plt.subplots(2,2,figsize=(11.2,7.3),layout="constrained")
    panels=("test_loss","mean_squared_error_half","connected_variance_half","source_and_cross_replica_variance_half")
    labels=("Target test loss","Mean prediction error","Connected variance contribution","Source and cross-replica variance contribution")
    for axis in AXES:
        data=[r for r in rows if r["instance"]==INSTANCES[0] and r["axis"]==axis]
        for panel,field,label in zip(ax.flat,panels,labels):
            pos=np.arange(len(data))
            values=[r[field] for r in data]
            panel.plot(pos[:-1],values[:-1],"o-",color=colors[axis],label=f"{axis.capitalize()} replacement")
            panel.scatter(pos[-1],values[-1],marker="D",color=colors[axis],zorder=4)
            panel.set(xticks=pos,xticklabels=[r["gamma"] for r in data],title=label)
            panel.set_xlabel(r"Coupling $\gamma$ (sampled points)")
            panel.set_ylabel("Half-MSE units")
            panel.axvline(pos[-1]-.5,color="#bbbbbb",lw=.9)
            panel.grid(axis="y",alpha=.24)
    ax[0,0].legend(frameon=False)
    fig.suptitle(r"Reference CHMM instance, $\rho=0.1$ · Paired row and column replacement")
    fig.savefig(OUT/"reference_axis_comparison.png",dpi=180)
    plt.close(fig)
    fig,ax=plt.subplots(1,2,figsize=(11.2,4.4),layout="constrained")
    pos=np.arange(len(INSTANCES))
    for axis,offset in zip(AXES,(-.16,.16)):
        points= [[next(r for r in rows if r["instance"]==i and r["axis"]==axis and r["gamma"]==g)
                  for i in INSTANCES] for g in (2,"freeze")]
        for panel,series,title in zip(ax,points,("Fine-tuning at γ = 2","Independent freeze")):
            panel.bar(pos+offset, [r["gain_vs_gamma0"] for r in series], .30,
                      label=f"{axis.capitalize()} replacement", color=colors[axis])
            panel.axhline(0,color="#353535",lw=.8)
            panel.set(xticks=pos,xticklabels=("Reference","Independent 1","Independent 2"),title=title)
            panel.set_ylabel("Gain over the same axis at γ = 0")
            panel.grid(axis="y",alpha=.24)
    ax[0].legend(frameon=False)
    fig.suptitle("Paired transfer gains across the three predetermined CHMM instances")
    fig.savefig(OUT/"instance_transfer_gains.png",dpi=180)
    plt.close(fig)
    fig,ax=plt.subplots(1,2,figsize=(10.6,4.3),layout="constrained")
    for axis in AXES:
        freeze=results[INSTANCES[0]][axis]["points"][-1]["cross_kernel"]
        for panel,key,title in zip(ax,("raw","centered"),("Raw cross-task kernel","Double-centered cross-task kernel")):
            values=np.array(freeze[key]["singular_values"])
            positive=values>1e-12
            panel.loglog(np.arange(1,len(values)+1)[positive],values[positive],
                         color=colors[axis],label=f"{axis.capitalize()} replacement",lw=1.7)
            panel.set(title=title,xlabel="Singular-value rank",ylabel="Singular value")
            panel.grid(alpha=.22)
    ax[0].legend(frameon=False)
    fig.suptitle("Reference instance · Cross-task kernel at independent freeze")
    fig.savefig(OUT/"reference_cross_kernel_spectrum.png",dpi=180)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers",type=int,choices=(1,2),default=1)
    parser.add_argument("--summarize-only",action="store_true")
    args=parser.parse_args()
    if not args.summarize_only:
        prepare(load_config(CONFIG))
        tasks=[(instance,axis) for instance in INSTANCES for axis in AXES]
        if args.workers==1:
            for task in tasks:
                solve_case(task)
        else:
            with ProcessPoolExecutor(max_workers=args.workers) as pool:
                list(pool.map(solve_case,tasks))
    summarize()


if __name__=="__main__":
    main()
