"""Summarize saved CHMM exploration trajectories. Run from the project root."""
import argparse
import csv
from dataclasses import dataclass, replace
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from chmm_repro.config import write_json
from chmm_repro.diagnostics import acf, diagnose


METRICS = {
    "train_loss": "Training loss (half sum)",
    "test_loss": "Source test loss (half mean)",
    "energy": "Gibbs energy",
    "hidden_sq_norm": "Hidden squared norm",
    "readout_mean_sq": "Readout mean square",
    "gradient_norm": "Gradient L2 norm",
}
DISPLACEMENTS = {
    "hidden_displacement_rms": "Hidden RMS change from start",
    "readout_displacement_rms": "Readout RMS change from start",
}
AXES = {
    "step": "Langevin updates",
    "physical_time": "Physical time",
    "wall_seconds": "Per-chain wall time (s)",
}
COLORS = ("#166b82", "#bb5824", "#577d37", "#77558f", "#aa536a", "#5b6a8a")
REFERENCE_T = 0.01
REFERENCE_DT = 0.001
ORIGINAL_SWEEP_STEPS = 12000
ORIGINAL_DT = {0.001, 0.002, 0.005, 0.01}
ORIGINAL_T = {0.01, 0.05, 0.1, 0.2}
STEP_PAIRS = (("dt001", "dt002", 50), ("dt0025", "dt005", 60))


@dataclass
class Run:
    condition: str
    lane: str
    dt: float
    temperature: float
    step: int
    status: str
    failure: str
    data: dict
    checkpoint: Path

    def __getitem__(self, column):
        return self.data[column]

    def label(self, dimension):
        return f"dt={self.dt:g}" if dimension == "step" else f"T={self.temperature:g}"


def load_runs(root):
    runs = []
    columns = set(AXES) | set(METRICS) | set(DISPLACEMENTS)
    for path in sorted((root / "runs").glob("*/*.npz")):
        with np.load(path, allow_pickle=False) as archive:
            if "trace" not in archive:
                continue
            names = list(archive["trace_names"])
            values = archive["trace"]
            if not columns.issubset(names) or values.ndim != 2 or len(names) != values.shape[1]:
                raise ValueError(f"unexpected trajectory schema: {path}")
            values = values[np.isfinite(values[:, [names.index(key) for key in columns]]).all(axis=1)]
            if not len(values):
                continue
            data = dict(zip(names, values.T))
            if (np.any(np.diff(data["step"]) <= 0) or np.any(np.diff(data["wall_seconds"]) < 0)
                    or not np.allclose(data["physical_time"], data["step"] * float(archive["dt"]))):
                raise ValueError(f"invalid trajectory clock: {path}")
            runs.append(Run(path.parent.name, path.stem, float(archive["dt"]),
                            float(archive["temperature"]), int(archive["step"]),
                            str(archive["status"]), str(archive["failure"]), data, path))
    if not runs:
        raise ValueError(f"no exploratory trajectories in {root / 'runs'}")
    return runs


def subdivisions(run, end=None):
    """Retain four consecutive equal-step windows using observed endpoints."""
    end = run["step"][-1] if end is None else end
    interval = max(1, int(np.median(np.diff(run["step"])))) if len(run["step"]) > 1 else 1
    regular = (run["step"] % interval == 0) & (run["step"] <= end) & (run["step"] > 0)
    return interval, np.array_split(np.flatnonzero(regular), 4)


def window_stats(values):
    if not len(values):
        return {"n": 0, "mean": None, "variance": None}
    return {"n": len(values), "mean": float(values.mean()),
            "variance": float(values.var(ddof=1)) if len(values) >= 2 else None}


def local_iat(series):
    """Initial positive monotone pairs with a conservative finite-window check."""
    if len(series) < 40:
        return None, None
    correlation = acf(series, len(series) // 4)
    if correlation is None:
        return None, None
    pairs = correlation[:len(correlation) // 2 * 2].reshape(-1, 2).sum(axis=1)
    cutoffs = np.flatnonzero(pairs <= 0)
    if len(cutoffs) == 0:
        return None, None
    cutoff = int(cutoffs[0])
    iat = max(1.0, 2 * np.minimum.accumulate(pairs[:cutoff]).sum() - 1)
    if len(series) < 20 * iat:
        return None, None
    return float(iat), float(len(series) / iat)


def local_diagnostics(run):
    interval, windows = subdivisions(run)
    output = {}
    tail = np.concatenate(windows[-2:])
    for metric in METRICS | DISPLACEMENTS:
        values = run[metric]
        summary = [window_stats(values[indices]) for indices in windows]
        row = {"windows": summary, "tail_draws": len(tail), "tail_start_step": (
            float(run["step"][tail[0]]) if len(tail) else None),
               "min_observed": float(values.min()), "max_observed": float(values.max())}
        if metric in DISPLACEMENTS:
            row["status"] = "initial_state_reference_only"
        elif run.failure:
            row["status"] = "numerical_screen_failed"
        else:
            last = values[tail]
            tail_seconds = float(np.ptp(run["wall_seconds"][tail])) if len(tail) > 1 else 0.
            iat, ess = local_iat(last)
            if iat is None:
                row["status"] = "insufficient_window_or_unresolved_acf"
            else:
                sd = float(last.std(ddof=1))
                shift = abs(summary[-2]["mean"] - summary[-1]["mean"]) / sd
                mcse = sd / np.sqrt(ess)
                stable = shift <= 0.5 and tail_seconds > 0
                row.update(status="local_estimate_only" if stable else "window_drift_or_clock_unresolved",
                           standardized_window_shift=shift,
                           nominal_iat_steps=iat * interval, nominal_iat_physical=iat * interval * run.dt,
                           nominal_raw_ess=ess, nominal_mcse=mcse,
                           local_ess_per_second=ess / tail_seconds if stable else None,
                           tail_seconds=tail_seconds)
        output[metric] = row
    return output


def joint_diagnostics(runs):
    """Compare matching physical chains only at exactly shared saved steps."""
    usable = [run for run in runs if not run.failure]
    if len(usable) < 2:
        return {"status": "fewer_than_two_unfailed_lanes", "lanes": [r.lane for r in usable]}
    if len({(r.dt, r.temperature) for r in usable}) != 1:
        raise ValueError("joint diagnostics require identical discretized laws")
    common = usable[0]["step"]
    for run in usable[1:]:
        common = np.intersect1d(common, run["step"])
    if len(common) < 20:
        return {"status": "insufficient_common_draws", "lanes": [r.lane for r in usable]}
    interval = int(np.median(np.diff(common)))
    tail = common[(common > common[-1] / 2) & (common % interval == 0)]
    selected = [np.searchsorted(run["step"], tail) for run in usable]
    output = {}
    for key in METRICS:
        diagnostic = diagnose(np.stack([run[key][index] for run, index in zip(usable, selected)]), interval)
        diagnostic.pop("accepted", None)
        diagnostic["status"] = ("exploratory_nominal" if "rhat" in diagnostic else "insufficient_or_constant")
        if diagnostic.get("iat_steps") is not None:
            diagnostic["iat_physical"] = diagnostic["iat_steps"] * usable[0].dt
        output[key] = diagnostic
    return {"status": "exploratory_only", "lanes": [r.lane for r in usable],
            "dt": usable[0].dt, "temperature": usable[0].temperature,
            "common_end_step": float(common[-1]), "tail_steps": tail, "metrics": output}


def matching_window(runs, max_step):
    window = []
    for run in runs:
        if run.failure or run["step"][-1] < max_step:
            continue
        included = run["step"] <= max_step
        window.append(replace(run, step=max_step, data={key: value[included] for key, value in run.data.items()}))
    return window


def matched(runs, sweep, sample_window):
    """Match finite paths by latest reported observation at or before each horizon."""
    rows = []
    if len(runs) < 2:
        return rows
    for clock in AXES:
        shared_end = min(run[clock][-1] for run in runs)
        for fraction in (0.25, 0.5, 1.0):
            horizon = float(shared_end * fraction)
            for run in runs:
                index = max(0, np.searchsorted(run[clock], horizon, side="right") - 1)
                rows.append({"sweep": sweep, "sample_window": sample_window, "clock": clock,
                             "horizon": horizon, "fraction": fraction,
                             "condition": run.condition, "lane": run.lane, "dt": run.dt,
                             "temperature": run.temperature, "recorded_horizon": float(run[clock][index]),
                             **{key: float(run[key][index]) for key in AXES | METRICS | DISPLACEMENTS}})
    return rows


def write_csv(path, rows):
    if not rows:
        return
    fields = dict.fromkeys(key for row in rows for key in row)
    with path.open("w", newline="", encoding="utf-8") as stream:
        out = csv.DictWriter(stream, fieldnames=list(fields))
        out.writeheader()
        out.writerows(rows)


def style(axis):
    axis.spines[["top", "right"]].set_visible(False)
    axis.grid(color="#d7dee2", linewidth=0.6, alpha=0.7)


def save(fig, folder, name):
    folder.mkdir(parents=True, exist_ok=True)
    fig.savefig(folder / f"{name}.png", dpi=160, facecolor="white")
    plt.close(fig)


def trajectory_plot(runs, dimension, folder, clock="physical_time"):
    if not runs:
        return
    name = "step-size" if dimension == "step" else "temperature"
    fig, axes = plt.subplots(2, 3, figsize=(12.6, 6.8), layout="constrained")
    fig.suptitle(f"CHMM source {name} sweep · checkpoint 0 · exploratory trajectories", fontweight="bold")
    for axis, (metric, title) in zip(axes.flat, METRICS.items()):
        for color, run in zip(COLORS, runs):
            axis.plot(run[clock], run[metric], color=color, lw=1, label=run.label(dimension),
                      linestyle="--" if run.failure else "-")
            if run.failure:
                axis.scatter(run[clock][-1], run[metric][-1], s=18, marker="x", color=color, zorder=4)
        axis.set(title=title, xlabel=AXES[clock])
        style(axis)
    axes[0, 0].legend(fontsize=8, frameon=False, ncols=2)
    save(fig, folder, f"{dimension}_sweep_{clock}")


def matched_plot(runs, folder, name, sample_window):
    if len(runs) < 2:
        return
    fig, axes = plt.subplots(2, 3, figsize=(12.5, 6.5), layout="constrained")
    title = f"CHMM source trajectories · matched horizons · {name} sweep"
    if sample_window == "original_12000_steps":
        title += " · first 12,000 updates"
    fig.suptitle(title, fontweight="bold")
    key = "step" if name == "step-size" else "temperature"
    for j, (clock, xlabel) in enumerate(AXES.items()):
        max_common = min(run[clock][-1] for run in runs)
        for i, metric in enumerate(("test_loss", "readout_mean_sq")):
            axis = axes[i, j]
            for color, run in zip(COLORS, runs):
                observed = run[clock] <= max_common
                axis.plot(run[clock][observed], run[metric][observed], color=color,
                          linewidth=1, label=run.label(key))
            axis.set(xlabel=xlabel, title=METRICS[metric])
            style(axis)
    axes[0, 0].legend(fontsize=8, frameon=False)
    suffix = "_first_12000" if sample_window == "original_12000_steps" else ""
    save(fig, folder, f"matched_{key}_horizons{suffix}")


def initial_plot(grouped, folder):
    panels = [(condition, runs) for condition, runs in grouped.items() if len(runs) > 1]
    if not panels:
        return
    fig, axes = plt.subplots(len(panels), 3, figsize=(12.5, 3 * len(panels)),
                             squeeze=False, layout="constrained")
    fig.suptitle("CHMM source trajectories · dependence on initial state", fontweight="bold")
    for row, (condition, runs) in zip(axes, panels):
        common_end = min(run["physical_time"][-1] for run in runs)
        for axis, metric in zip(row, ("test_loss", *DISPLACEMENTS)):
            for color, run in zip(COLORS, runs):
                observed = run["physical_time"] <= common_end
                axis.plot(run["physical_time"][observed], run[metric][observed], color=color,
                          linewidth=1, label=run.lane)
            axis.set(title=f"{condition} · {(METRICS | DISPLACEMENTS)[metric]}", xlabel="Physical time")
            style(axis)
        row[0].legend(fontsize=8, frameon=False)
    save(fig, folder, "initial_state_dependence")


def distribution_plot(runs, folder, dimension):
    if not runs:
        return
    selection = ("test_loss", "energy", "hidden_sq_norm", "readout_mean_sq")
    fig, axes = plt.subplots(2, 4, figsize=(14, 6.5), layout="constrained")
    fig.suptitle("CHMM source exploration · common physical-time suffix", fontweight="bold")
    common_end = min(run["physical_time"][-1] for run in runs)
    for color, run in zip(COLORS, runs):
        interval, _ = subdivisions(run)
        mask = ((run["physical_time"] > common_end / 2) & (run["physical_time"] <= common_end)
                & (run["step"] % interval == 0))
        for a, b, metric in zip(axes[0], axes[1], selection):
            series = np.sort(run[metric][mask])
            if len(series) < 9:
                continue
            a.step(series, np.arange(1, len(series) + 1) / len(series), where="post",
                   color=color, lw=1.1, label=run.label(dimension))
            recent = acf(run[metric][mask], len(series) // 4)
            if recent is not None:
                b.plot(np.arange(len(recent)) * interval * run.dt, recent, color=color, lw=1.1)
    for a, b, metric in zip(axes[0], axes[1], selection):
        a.set(title=METRICS[metric], ylabel="Empirical CDF")
        b.set(xlabel="Physical-time lag", ylabel="Empirical ACF")
        b.axhline(0, color="#6a777c", lw=0.75)
        style(a)
        style(b)
    axes[0, 0].legend(fontsize=8, frameon=False)
    save(fig, folder, f"{dimension}_distributions_acf")


def joint_plot(joint, folder, subset):
    observed = {key: val for key, val in joint.items() if "metrics" in val}
    if not observed:
        return
    fig, axes = plt.subplots(2, 2, figsize=(12, 7.2), layout="constrained")
    fig.suptitle(f"CHMM source · {subset} · exploratory diagnostics on common latter half", fontweight="bold")
    metrics = ("test_loss", "readout_mean_sq", "hidden_sq_norm", "energy", "train_loss", "gradient_norm")
    short_labels = ("Test loss", "Readout", "Hidden", "Energy", "Train loss", "Gradient")
    for axis, (stat, label) in zip(axes.flat, (("rhat", "Split rank / folded R-hat"),
                                             ("bulk_ess", "Rank bulk ESS"),
                                             ("iat_physical", "Nominal IAT (physical time)"),
                                             ("mcse", "Nominal MCSE / sample SD"))):
        for color, result in zip(COLORS, observed.values()):
            values = []
            for metric in metrics:
                estimates = result["metrics"][metric]
                value = estimates.get(stat)
                if stat == "mcse" and value is not None:
                    deviation = estimates.get("conditional_sd")
                    value = value / deviation if deviation else None
                values.append(value)
            axis.plot(short_labels, values, "o", color=color, ms=6,
                      label=f"dt={result['dt']:g}, T={result['temperature']:g} · {len(result['lanes'])} lanes")
        if stat == "rhat":
            axis.axhline(1.01, color="#626e76", ls="--", lw=0.8)
        if stat == "bulk_ess":
            axis.axhline(400, color="#626e76", ls="--", lw=0.8)
            axis.set_yscale("log")
        axis.set_title(label)
        style(axis)
    axes[0, 0].legend(fontsize=8, frameon=False)
    suffix = "_checkpoint_lanes" if subset == "checkpoint lanes" else ""
    save(fig, folder, f"joint_diagnostics{suffix}")


def weight_snapshots(runs, initial_path, folder, dimension):
    if not runs:
        return []
    snapshots = []
    if initial_path.exists():
        snapshots.append(("Starting snapshot", initial_path, 0.))
    baseline_snapshot = initial_path.parent.parent / "snapshots/dt001_checkpoint0_12000.npz"
    for run in runs:
        path = run.checkpoint
        if dimension == "temperature" and run.condition == "dt001" and baseline_snapshot.exists():
            path = baseline_snapshot
        snapshots.append((run.label(dimension), path, run.dt))
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.7), layout="constrained")
    fig.suptitle("CHMM source weights · checkpoint 0 and final snapshots", fontweight="bold")
    rows = []
    for index, (label, path, dt) in enumerate(snapshots):
        with np.load(path, allow_pickle=False) as saved:
            if not {"hidden", "readout"}.issubset(saved.files):
                continue
            step = int(saved["step"]) if dt else 0
            physical_time = step * dt
            for name, axis in zip(("hidden", "readout"), axes):
                values = np.sort(saved[name].ravel())
                if not len(values) or not np.isfinite(values).all():
                    continue
                probability = np.linspace(0, 1, min(1001, len(values)))
                display, quantiles = np.quantile(values, probability), np.quantile(values, [0.05, 0.5, 0.95])
                axis.plot(display, probability, color=COLORS[index % len(COLORS)], lw=1.15,
                          ls="--" if step == 0 else "-", label=f"{label} (time {physical_time:g})")
                rows.append({"sweep": dimension, "label": label, "layer": name, "step": step,
                             "physical_time": physical_time, "n_coordinates": len(values),
                             "mean": float(values.mean()), "sd": float(values.std()),
                             "q05": float(quantiles[0]), "median": float(quantiles[1]), "q95": float(quantiles[2])})
    for name, axis in zip(("Hidden", "Readout"), axes):
        axis.set(title=f"{name} weights", xlabel="Weight coordinate", ylabel="Empirical CDF")
        style(axis)
    axes[0].legend(fontsize=8, frameon=False)
    save(fig, folder, f"{dimension}_weight_snapshots")
    return rows


def equal_time_pairs(grouped, folder):
    rows = []
    panels = []
    for fine, coarse, end in STEP_PAIRS:
        fine_lanes = {run.lane: run for run in grouped.get(fine, [])}
        coarse_lanes = {run.lane: run for run in grouped.get(coarse, [])}
        for lane in sorted(fine_lanes.keys() & coarse_lanes.keys()):
            fine_run, coarse_run = fine_lanes[lane], coarse_lanes[lane]
            if any(run.failure or run["physical_time"][-1] < end - 1e-9 for run in (fine_run, coarse_run)):
                continue
            # Rounded keys remove only floating-point representational differences.
            common_time, fine_index, coarse_index = np.intersect1d(
                fine_run["physical_time"].round(10), coarse_run["physical_time"].round(10), return_indices=True)
            tail = (common_time >= end / 2) & (common_time <= end)
            tail_fine, tail_coarse = fine_index[tail], coarse_index[tail]
            if len(tail_fine) < 2:
                continue
            panels.append((fine_run, coarse_run, end))
            for metric in METRICS:
                fine_values, coarse_values = fine_run[metric][tail_fine], coarse_run[metric][tail_coarse]
                rows.append({"fine": fine, "coarse": coarse, "lane": lane, "fine_dt": fine_run.dt,
                             "coarse_dt": coarse_run.dt, "first_time": float(common_time[tail][0]),
                             "last_time": float(common_time[tail][-1]), "common_draws": len(tail_fine),
                             "metric": metric, "fine_mean": float(fine_values.mean()),
                             "coarse_mean": float(coarse_values.mean()),
                             "coarse_minus_fine": float((coarse_values - fine_values).mean()),
                             "difference_sd_descriptive": float((coarse_values - fine_values).std(ddof=1)),
                             "status": "transient_descriptive_only"})
    if not panels:
        return rows
    fig, axes = plt.subplots(len(panels), 3, figsize=(12, 3 * len(panels)), squeeze=False, layout="constrained")
    fig.suptitle("Source step halving · matched physical time · descriptive comparisons", fontweight="bold")
    for row, (fine, coarse, end) in zip(axes, panels):
        for axis, metric in zip(row, ("test_loss", "readout_mean_sq", "gradient_norm")):
            for color, run in zip(COLORS, (fine, coarse)):
                visible = run["physical_time"] <= end + 1e-9
                axis.plot(run["physical_time"][visible], run[metric][visible], color=color, lw=1.0,
                          label=run.label("step"))
            axis.axvspan(end / 2, end, color="#becbd1", alpha=0.28)
            axis.set(title=f"{fine.lane} · {METRICS[metric]}", xlabel="Physical time")
            style(axis)
        row[0].legend(fontsize=8, frameon=False)
    save(fig, folder, "step_halving_matched")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("studies/03_small_scale_simulation/results/exploratory_dynamics"))
    args = parser.parse_args()
    root = args.root
    runs = load_runs(root)
    grouped = {condition: [run for run in runs if run.condition == condition]
               for condition in sorted({run.condition for run in runs})}
    dt = sorted((run for run in runs if run.lane == "checkpoint0" and run.temperature == REFERENCE_T),
                key=lambda run: run.dt)
    temperature = sorted((run for run in runs if run.lane == "checkpoint0" and run.dt == REFERENCE_DT),
                         key=lambda run: run.temperature)
    local_rows = []
    for run in runs:
        local_rows.append({"condition": run.condition, "lane": run.lane, "dt": run.dt,
                           "temperature": run.temperature, "step": run.step,
                           "last_observed_step": float(run["step"][-1]), "wall_seconds": float(run["wall_seconds"][-1]),
                           "status": run.status, "failure": run.failure, "metrics": local_diagnostics(run)})
    joint = {condition: joint_diagnostics(entries) for condition, entries in grouped.items()}
    checkpoint_joint = {condition: joint_diagnostics([run for run in entries if run.lane.startswith("checkpoint")])
                        for condition, entries in grouped.items()}
    checkpoint_common_time = {
        condition: joint_diagnostics(matching_window(
            [run for run in entries if run.lane.startswith("checkpoint") and run["physical_time"][-1] >= 50],
            round(50/entries[0].dt)))
        for condition, entries in grouped.items() if condition in ("dt001", "dt002")
    }
    original_joint = {condition: joint_diagnostics(matching_window(entries, ORIGINAL_SWEEP_STEPS))
                      for condition, entries in grouped.items() if entries[0].dt in ORIGINAL_DT}
    match_rows = []
    weight_rows = []
    for sweep, entries in (("step", dt), ("temperature", temperature)):
        usable = [run for run in entries if not run.failure]
        original = [run for run in entries if (run.dt in ORIGINAL_DT if sweep == "step"
                                               else run.temperature in ORIGINAL_T)]
        original = matching_window(original, ORIGINAL_SWEEP_STEPS)
        original_window = "original_12000_steps"
        sweep_name = "step-size" if sweep == "step" else sweep
        match_rows.extend(matched(usable, sweep, "all_observed"))
        match_rows.extend(matched(original, sweep, original_window))
        trajectory_plot(entries, sweep, root / "figures")
        matched_plot(usable, root / "figures", sweep_name, "all_observed")
        matched_plot(original, root / "figures", sweep_name, original_window)
        distribution_plot(usable, root / "figures", sweep)
        weight_rows.extend(weight_snapshots(usable, root / "initial/checkpoint0.npz", root / "figures", sweep))
    initial_plot(grouped, root / "figures")
    joint_plot(original_joint, root / "figures", "all initial states, first 12,000 steps")
    joint_plot(checkpoint_joint, root / "figures", "checkpoint lanes")
    paired = equal_time_pairs(grouped, root / "figures")

    write_json(root / "exploratory_statistics.json", {
        "interpretation": "Exploratory diagnostics only. Nominal estimates can reflect transient dynamics.",
        "single_chain_rule": "Last two quarters. Initial positive monotone pairs, positive sequence must end by N/4, "
                             "at least 20 estimated IATs, and report ESS/s only if quarter means differ by <=0.5 tail SD.",
        "joint_rule": "Each condition separately, using the common equal-step latter half of independent lanes.",
        "matching_rule": "Latest saved value at or before each shared horizon. Numerical failures omitted.",
        "pair_rule": "Matched observations on the common physical-time grid in the latter half. "
                     "Descriptive difference only. The shared seed is not a Brownian bridge across step sizes.",
        "lanes": local_rows, "joint": joint, "checkpoint_joint": checkpoint_joint,
        "checkpoint_joint_at_physical_time_50": checkpoint_common_time,
        "original_round_joint": original_joint,
        "equal_physical_time_pairs": paired,
    })
    diagnostic_rows = []
    for run in local_rows:
        for metric, values in run["metrics"].items():
            row = {key: run[key] for key in ("condition", "lane", "dt", "temperature", "step", "wall_seconds")}
            row.update(metric=metric, **{key: value for key, value in values.items() if key != "windows"})
            for index, stats in enumerate(values["windows"], 1):
                row.update({f"quarter_{index}_{name}": value for name, value in stats.items()})
            diagnostic_rows.append(row)
    write_csv(root / "exploratory_diagnostics.csv", diagnostic_rows)
    write_csv(root / "matched_horizons.csv", match_rows)
    write_csv(root / "weight_snapshots.csv", weight_rows)
    write_csv(root / "step_halving_matched.csv", paired)
    print(f"Analyzed {len(runs)} lanes in {len(grouped)} conditions at {root}")


if __name__ == "__main__":
    main()
