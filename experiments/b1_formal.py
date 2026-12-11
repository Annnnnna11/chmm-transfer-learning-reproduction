"""B1-only checkpointed Langevin stages. Existing short-chain files are read-only."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
import json
import multiprocessing
from pathlib import Path
import time

from experiments.small_scale_simulation import load_case, ROOT as SMALL, protected_paths
import numpy as np
from chmm_repro.config import rng, sha256, write_json
from chmm_repro.diagnostics import diagnose
from chmm_repro.formal_chains import save_npz
from chmm_repro.model import GibbsEnergy, Weights, features, predict
from chmm_repro.platform_support import exclusive_lock
from chmm_repro.sampling import langevin_step

ROOT = Path("studies/03_small_scale_simulation/results/B1_formal")
INTERVAL = 1000
BLOCK = 10000
REQUIRED = ("train_loss", "test_loss", "energy", "hidden_sq_norm", "readout_mean_sq")
NAMES = (*REQUIRED, "gradient_norm", "source_distance_sq")


def read(path):
    return json.loads(path.read_text())


def initialize(root):
    path = root/"manifest.json"
    if path.exists():
        return read(path)
    inputs = [*protected_paths(), Path("docs/mathematics/formula_registry.md"), Path("docs/mathematics/acceptance_criteria.md"),
              SMALL/"design.json", *(SMALL/"B1"/name for name in
              ("config.json", "train_indices.json", "theory.json", "theory_predictions.npz")),
              *sorted((SMALL/"B1/chains").glob("*.npz"))]
    hashes = {str(p): sha256(p) for p in inputs}
    cfg, _ = load_case("B1")
    assert cfg.width == 100 and cfg.ratios == {"alpha_s": .4, "alpha_t": .1}
    started = time.time()
    plan = {
        "started_unix": started, "compute_deadline": started+13200, "report_deadline": started+14400,
        "interval": INTERVAL, "checkpoint_interval": BLOCK, "inputs": hashes, "workers": 4,
        "design": {"initial_burn_physical": 100, "burn_limit_physical": 1000,
                   "burn_rule": "Keep the initial cutoff unless the staged rule advances it after sustained drift; retain records.",
                   "condition_steps": [.001, .0005], "sources": [0, 1, 2, 3, 0],
                   "source_pick": "One draw nearest the midpoint of each equal physical-time stratum; chain 0 uses separate first/last quartiles.",
                   "step_bias": "Two-sided 95% combined-MCSE interval wholly within 1% of the fine mean; same physical window.",
                   "early_stop": "After assessing trajectories and throughput, stop when defensible marginal progress is unlikely in remaining time."},
    }
    write_json(path, plan)
    return plan


def get_model(cfg, data, role, fixed):
    if role == "source":
        return GibbsEnergy(data.xs, data.ys, cfg.source), data.x_source_test, data.y_source_test
    model = GibbsEnergy(data.xt, data.yt, cfg.target, float(role == "gamma1"), fixed, role == "freeze")
    return model, data.x_test, data.y_test


def chain(root, group, role, dt, lane, end, deadline, fixed_path):
    folder = root/group/f"chain_{lane}"
    folder.mkdir(parents=True, exist_ok=True)
    while time.time() < deadline:
        try:
            with exclusive_lock(folder/"chain.lock"):
                return simulate_chain(root, group, role, dt, lane, end, deadline, fixed_path)
        except BlockingIOError:
            time.sleep(.4)
    return {"chain": lane, "reached": 0, "started_at": 0, "seconds": 0., "failure": "deadline waiting for chain lock"}


def simulate_chain(root, group, role, dt, lane, end, deadline, fixed_path):
    cfg, data = load_case("B1")
    fixed = None
    if fixed_path is not None:
        with np.load(fixed_path, allow_pickle=False) as archive:
            fixed = archive["hidden"]
    model, x, y = get_model(cfg, data, role, fixed)
    fixed_test_design = features(x, fixed) if model.frozen else None
    path = root/group/f"chain_{lane}"
    path.mkdir(parents=True, exist_ok=True)
    latest = path/"latest.npz"
    origin = None
    labels = ("B1_formal", role, lane, str(fixed_path), dt)
    generator = rng(*labels, "noise")
    start, elapsed = 0, 0.
    trace = []
    if latest.exists():
        initial = latest
    elif dt == .001 and role in ("source", "scratch"):
        origin = SMALL/"B1/chains"/f"{role}_dt0.001_lane{lane}.npz"
        initial = origin
    else:
        initial = None
    if initial is not None:
        with np.load(initial, allow_pickle=False) as state:
            assert float(state["dt"]) == dt and not str(state["failure"])
            weights = Weights(state["hidden"], state["readout"])
            generator.bit_generator.state = json.loads(str(state["rng_state"]))
            start = int(state["step"])
            if origin:
                columns = list(state["columns"])
                for row in state["trace"]:
                    if int(row[0]) % INTERVAL == 0:
                        trace.append([row[0], row[2], *(row[columns.index(name)] for name in NAMES[:-1]), 0.])
                elapsed = float(trace[-1][1])
            else:
                trace = state["trace"].tolist()
                elapsed = float(state["seconds"])
    else:
        if role in ("source", "scratch"):
            labels = ("small_scale", "B1", role, lane)
            weights = Weights.initialize(cfg.width, cfg.data.n0, model.prior, rng(*labels, "initial"))
            scale = (.7, 1., 1., 1.4)[lane]
            weights.hidden *= scale
            weights.readout *= scale
            generator = rng(*labels, "b1_half_step_noise")
        else:
            weights = Weights.initialize(cfg.width, cfg.data.n0, model.prior, rng(*labels, "initial"),
                                         fixed if model.frozen else None)
    started = time.monotonic()
    step = start
    failure = ""
    count = 0
    first = np.zeros(len(y))
    second = np.zeros(len(y))

    def observe():
        nonlocal first, second, count
        if role == "source":
            obs = model.observables(weights, x, y)
        else:
            prediction = fixed_test_design@weights.readout if model.frozen else predict(x, weights)
            obs = model.observables(weights)
            obs["test_loss"] = .5*np.mean((prediction-y)**2)
        gw, gv = model.gradient(weights)
        grad = np.linalg.norm(gv) if gw is None else np.hypot(np.linalg.norm(gw), np.linalg.norm(gv))
        row = [step, elapsed+time.monotonic()-started, *(obs[key] for key in REQUIRED),
               grad, obs["source_distance_sq"] if fixed is not None else 0.]
        if not np.isfinite(row).all():
            return False
        trace.append(row)
        if role != "source" and step > start:
            first += prediction
            second += prediction**2
            count += 1
        return True

    def commit():
        save_npz(latest, dt=dt, step=step, hidden=weights.hidden, readout=weights.readout, trace=trace,
                 names=("step", "seconds", *NAMES), seconds=elapsed+time.monotonic()-started, failure=failure,
                 rng_state=json.dumps(generator.bit_generator.state))

    if not trace:
        if not observe():
            raise RuntimeError("nonfinite initial state")
    if not latest.exists():
        commit()
    while step < end:
        if step % BLOCK == 0:
            limits_file = root/"stage_limits.json"
            if limits_file.exists() and step >= read(limits_file).get("max_steps", {}).get(group, end):
                break
        if step % 100 == 0 and time.time() >= deadline:
            break
        step += 1
        langevin_step(model, weights, dt, generator)
        if step % INTERVAL == 0:
            if not observe():
                failure = f"nonfinite observable at {step}"
                break
        if step % BLOCK == 0:
            if role == "source":
                save_npz(path/f"draw_{step:09d}.npz", step=step, hidden=weights.hidden, readout=weights.readout)
            else:
                save_npz(path/f"prediction_{step:09d}.npz", step=step, first=first, second=second, count=count)
            first.fill(0.)
            second.fill(0.)
            count = 0
            commit()
    if failure:
        write_json(path/"failure.json", {"failure": failure})
    return {"chain": lane, "reached": step, "started_at": start, "seconds": time.monotonic()-started,
            "failure": failure}


def diagnose_group(root, group, role, dt, end, burn):
    traces = []
    for lane in range(4):
        folder = root/group/f"chain_{lane}"
        with np.load(folder/"latest.npz", allow_pickle=False) as cp:
            if int(cp["step"]) < end or (folder/"failure.json").exists():
                return {"status": "Incomplete", "accepted": False, "end": end, "burn": burn}
            traces.append(cp["trace"])
    matrix = np.stack([tr[(tr[:, 0]>burn)&(tr[:, 0]<=end)] for tr in traces])
    required = set(REQUIRED)
    if role == "freeze":
        required.remove("hidden_sq_norm")
    if role == "gamma1":
        required.add("source_distance_sq")
    metrics = {}
    for j, name in enumerate(NAMES, 2):
        d = diagnose(matrix[:, :, j], INTERVAL)
        half = matrix.shape[1]//2
        means = [part.mean(axis=1) for part in (matrix[:, :half, j], matrix[:, -half:, j])]
        difference = float(abs(means[0].mean()-means[1].mean()))
        d["window_means"] = means
        d["mean_drift"] = difference
        d["drift_ok"] = "mcse" in d and d["mcse"] is not None and difference <= max(
            2*np.sqrt(2)*d["mcse"], .01*abs(d["mean"]))
        if d.get("iat_steps"):
            d["iat_physical"] = d["iat_steps"]*dt
            d["nominal_bulk_ess_per_wall_second"] = d["bulk_ess"]/max(np.ptp(matrix[:, :, 1], axis=1))
        metrics[name] = d
    accepted = all(metrics[k]["accepted"] and metrics[k]["drift_ok"] for k in required)
    return {"status": "Sampling Passed" if accepted else "Diagnostic Only", "accepted": accepted,
            "end": end, "burn": burn, "dt": dt, "metrics": metrics}


def run_group(root, plan, group, role, dt, end, burn, fixed=None, deadline=None, workers=4):
    with ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn")) as pool:
        tasks = [pool.submit(chain, root, group, role, dt, lane, end,
                             min(plan["compute_deadline"], deadline or float("inf")), fixed)
                 for lane in range(4)]
        run = [f.result() for f in tasks]
    diagnostic = diagnose_group(root, group, role, dt, end, burn)
    diagnostic.update(group=group, role=role, workers=run, timestamp=datetime.now(timezone.utc).isoformat())
    write_json(root/group/f"diagnostic_{end:09d}_burn{burn:09d}.json", diagnostic)
    print(json.dumps({"group": group, "end": end, "burn": burn, "accepted": diagnostic["accepted"],
                      "test": {k: v for k, v in diagnostic.get("metrics", {}).get("test_loss", {}).items()
                               if k in ("rhat", "bulk_ess", "mcse")}, "seconds": max(x["seconds"] for x in run)}), flush=True)
    return diagnostic


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--initial", action="store_true")
    parser.add_argument("--group")
    parser.add_argument("--role", choices=("source", "scratch", "gamma1", "freeze"))
    parser.add_argument("--dt", type=float, default=.001)
    parser.add_argument("--end", type=int, default=200000)
    parser.add_argument("--burn", type=int, default=100000)
    parser.add_argument("--fixed", type=Path)
    args = parser.parse_args()
    ROOT.mkdir(parents=True, exist_ok=True)
    with exclusive_lock(ROOT/"runner.lock"):
        plan = initialize(ROOT)
        if args.initial:
            for role in ("source", "scratch"):
                run_group(ROOT, plan, role, role, .001, 200000, 100000)
        elif args.group and args.role:
            run_group(ROOT, plan, args.group, args.role, args.dt, args.end, args.burn, args.fixed)
        else:
            parser.error("provide --initial or --group with --role")


if __name__ == "__main__":
    main()
