"""Summarize saved small-scale CHMM outputs and plot measured trajectories."""
import csv
import json

from experiments.small_scale_simulation import DT, ROOT, SIZES, protected_paths

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from chmm_repro.config import sha256, write_json
from chmm_repro.diagnostics import acf, diagnose
from experiments.analyze_exploratory_dynamics import local_iat

OBS = {"train_loss": "Training loss", "test_loss": "Test loss", "energy": "Gibbs energy",
       "hidden_sq_norm": "Hidden squared norm", "readout_mean_sq": "Readout mean square",
       "gradient_norm": "Gradient norm"}


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        fieldnames = list(dict.fromkeys(name for row in rows for name in row))
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def theory_summary():
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), layout="constrained")
    rows = []
    for label in SIZES:
        result = json.loads((ROOT/label/"theory.json").read_text())
        points = result["points"]
        for point in points:
            attempts = [a for a in result["attempts"] if a["gamma"] == point["gamma"]
                        and a["method"] == "tolerance_check" and "scaled_residual" in a]
            rows.append({"case": label, **{k: v for k, v in point.items() if k not in ("kernel_checks", "candidates")},
                         "scaled_residual": attempts[0]["scaled_residual"] if attempts else None})
        for axis, key in zip(axes, ("test_loss", "transfer_gain")):
            finite = [point for point in points if point["gamma"] != "freeze" and key in point]
            line, = axis.plot([p["gamma"] for p in finite], [p[key] for p in finite], "o-", label=label)
            frozen = points[-1].get(key)
            if frozen is not None:
                axis.scatter(12, frozen, color=line.get_color(), marker="D", zorder=4)
            axis.set_xticks([0, 1, 2, 5, 10, 12], ["0", "1", "2", "5", "10", "freeze"])
            axis.set_xlabel("Target coupling γ")
            axis.grid(alpha=.2)
    axes[0].set_ylabel("Theoretical target test loss")
    axes[1].set_ylabel("Transfer gain relative to γ=0")
    axes[1].axhline(0, color=".5", linewidth=.7)
    axes[0].legend(frameon=False)
    fig.savefig(ROOT/"theory.png", dpi=170)
    plt.close(fig)
    write_csv(ROOT/"theory_points.csv", rows)


def summarize_chains():
    comparison, joint, windows = [], [], []
    for label in ("B1", "B2"):
        for role in ("source", "scratch"):
            groups = {}
            for dt in DT:
                traces = []
                for lane in range(4):
                    archive = ROOT/label/"chains"/f"{role}_dt{dt:g}_lane{lane}.npz"
                    with np.load(archive, allow_pickle=False) as saved:
                        assert not str(saved["failure"]), archive
                        traces.append(saved["trace"])
                        cols = list(saved["columns"])
                groups[dt] = traces
                interval = int(traces[0][1, 0])
                for end in sorted({20., traces[0][-1, 1]}):
                    mask = (traces[0][:, 1] > end/2) & (traces[0][:, 1] <= end)
                    matrix = np.asarray(traces)[:, mask, :]
                    for name in OBS:
                        d = diagnose(matrix[:, :, cols.index(name)], interval)
                        d.pop("accepted", None)
                        joint.append({"case": label, "role": role, "dt": dt, "physical_end": end,
                                      "metric": name, **d, "status": "Diagnostic Only",
                                      "iat_physical": d["iat_steps"]*dt if d.get("iat_steps") is not None else None})
                for lane, trace in enumerate(traces):
                    for name in OBS:
                        data = trace[1:, cols.index(name)]
                        quarters = np.array_split(data, 4)
                        tail = np.concatenate(quarters[-2:])
                        iat, ess = local_iat(tail)
                        shift = abs(quarters[-1].mean()-quarters[-2].mean())
                        sd = tail.std(ddof=1)
                        seconds = trace[-1, 2]-trace[1+len(data)//2, 2]
                        resolved = ess is not None and shift <= .5*sd
                        windows.append({"case": label, "role": role, "dt": dt, "lane": lane, "metric": name,
                                        "quarter_means": [q.mean() for q in quarters],
                                        "quarter_variances": [q.var(ddof=1) for q in quarters],
                                        "iat_physical_if_resolved": iat*interval*dt if resolved else None,
                                        "ess_per_second_if_resolved": ess/seconds if resolved else None})
            fig, axes = plt.subplots(2, 3, figsize=(12, 7), layout="constrained")
            acf_fig, acf_axes = plt.subplots(2, 3, figsize=(12, 6), layout="constrained")
            for (name, title), axis, acf_axis in zip(OBS.items(), axes.flat, acf_axes.flat):
                col = cols.index(name)
                for color, (dt, traces) in zip(("#166b82", "#bb5824"), groups.items()):
                    for lane, trace in enumerate(traces):
                        axis.plot(trace[:, 1], trace[:, col], color=color, linewidth=.8, alpha=.65,
                                  label=f"dt={dt:g}" if lane == 0 else None)
                        tail = trace[trace[:, 1] > trace[-1, 1]/2, col]
                        values = acf(tail, min(150, len(tail)//4))
                        if values is not None:
                            acf_axis.plot(np.arange(len(values))*trace[1, 1], values, color=color, alpha=.55)
                        if dt != DT[0]:
                            continue
                        coarse = groups[DT[1]][lane]
                        for mode, a, b in (
                            ("equal_physical_time", trace[(trace[:, 1] > 10) & (trace[:, 1] <= 20)][1::2],
                             coarse[(coarse[:, 1] > 10) & (coarse[:, 1] <= 20)]),
                            ("equal_steps", trace[trace[:, 0] > 10000], coarse[coarse[:, 0] > 10000]),
                        ):
                            if mode == "equal_physical_time":
                                np.testing.assert_allclose(a[:, 1], b[:, 1])
                            comparison.append({"case": label, "role": role, "lane": lane, "metric": name,
                                               "mode": mode, "fine_mean": a[:, col].mean(),
                                               "coarse_mean": b[:, col].mean(),
                                               "coarse_minus_fine": b[:, col].mean()-a[:, col].mean()})
                axis.set(title=title, xlabel="Physical time")
                acf_axis.set(title=title, xlabel="Physical-time lag", ylabel="Empirical ACF")
                axis.grid(alpha=.2)
                acf_axis.grid(alpha=.2)
            axes[0, 0].legend(frameon=False)
            fig.suptitle(f"{label} {role} · four trajectories per step size")
            acf_fig.suptitle(f"{label} {role} · latter-half empirical ACF (blue .001, orange .002)")
            fig.savefig(ROOT/f"{label}_{role}_trajectories.png", dpi=160)
            acf_fig.savefig(ROOT/f"{label}_{role}_acf.png", dpi=160)
            plt.close(fig)
            plt.close(acf_fig)
    write_csv(ROOT/"joint_diagnostics.csv", joint)
    write_csv(ROOT/"step_comparison.csv", comparison)
    write_json(ROOT/"chain_windows.json", windows)


if __name__ == "__main__":
    theory_summary()
    summarize_chains()
    before = json.loads((ROOT/"design.json").read_text())["protected_sha256"]
    assert before == {str(path): sha256(path) for path in protected_paths()}
    write_json(ROOT/"protected_verification.json", {"matched": True, "sha256": before})
