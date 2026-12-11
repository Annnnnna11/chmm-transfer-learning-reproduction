"""Bounded source-only CHMM exploration, separate from the formal runner."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import replace
from datetime import datetime, timezone
import json
import multiprocessing
import os
from pathlib import Path
import platform
import signal
import time

for name in ("VECLIB_MAXIMUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"

import numpy as np

from chmm_repro.config import load_config, rng, seed_key, sha256, write_json
from chmm_repro.data import CHMM
from chmm_repro.formal_chains import save_npz
from chmm_repro.model import GibbsEnergy, Weights
from chmm_repro.platform_support import exclusive_lock
from chmm_repro.sampling import langevin_step


CONFIG = Path("studies/03_small_scale_simulation/configs/chmm_exploratory_dynamics.json")
NAMES = ("step", "physical_time", "wall_seconds", "train_loss", "test_loss", "energy",
         "hidden_sq_norm", "readout_mean_sq", "gradient_norm", "hidden_displacement_rms",
         "readout_displacement_rms")
STOP = False


def request_stop(*_):
    global STOP
    STOP = True


def prepare(settings, root):
    root.mkdir(parents=True, exist_ok=True)
    manifest_path = root / "manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text())
        if manifest["exploratory_config_sha256"] != sha256(CONFIG):
            raise ValueError("exploratory configuration already recorded with a different hash")
        return manifest
    formal = Path(settings["formal_root"])
    formal_manifest = json.loads((formal / "manifest.json").read_text())
    with (formal / "runner.lock").open("rb") as lock:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBRLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
        checkpoints = {}
        for index in range(4):
            path = formal / f"source/chain_{index}/latest.npz"
            digest = sha256(path)
            with np.load(path, allow_pickle=False) as source:
                if int(source["step"]) != 1450000 or str(source["failure"]):
                    raise ValueError(f"unexpected formal source progress in {path}")
                identity = json.loads(str(source["identity"]))
                if identity["dataset_sha256"] != formal_manifest["identity"]["data_sha256"]:
                    raise ValueError(f"unexpected formal dataset in {path}")
                checkpoints[str(path)] = digest
                if index < 2:
                    copy = root / f"initial/checkpoint{index}.npz"
                    save_npz(copy, hidden=source["hidden"], readout=source["readout"],
                             formal_step=source["step"], formal_sha256=digest)
                    checkpoints[str(copy)] = sha256(copy)
    inputs = {p: sha256(p) for p in (settings["reference_config"], settings["reference_data"],
              str(formal / "theory.json"), str(formal / "theory_predictions.npz"),
              str(formal / "status.json"), str(formal / "final_diagnostics.json"),
              "chmm_repro/model.py", "chmm_repro/sampling.py")}
    for key, p in (("config", settings["reference_config"]), ("data", settings["reference_data"])):
        if inputs[p] != formal_manifest["identity"][f"{key}_sha256"]:
            raise ValueError(f"reference {key} hash differs from the formal manifest")
    started = time.time()
    manifest = {
        "status": "Diagnostic Only",
        "settings": settings,
        "exploratory_config_sha256": sha256(CONFIG),
        "inputs_sha256": inputs | checkpoints,
        "started_unix": started,
        "started_utc": datetime.fromtimestamp(started, timezone.utc).isoformat(),
        "deadline_unix": started + settings["budget_minutes"] * 60,
        "environment": {"platform": platform.platform(), "python": platform.python_version(),
                        "numpy": np.__version__, "cpu_count": os.cpu_count(), "blas_threads": 1},
        "stream_rule": "Same fresh PCG64 noise across conditions within a lane; independent lanes; "
                       "never continue formal RNG. Not a Brownian bridge across time steps.",
        "divergence_screen": "Nonfinite measurements or thresholds relative to starting observables. "
                             "Thresholds are deliberately broad numerical blow-up guards.",
    }
    write_json(manifest_path, manifest)
    return manifest


def experiment(settings, manifest, condition, lane, requested):
    signal.signal(signal.SIGTERM, request_stop)
    root = Path(settings["output"])
    path = root / "runs" / condition / f"{lane}.npz"
    case = settings["conditions"][condition]
    dt, temperature = case["dt"], case["temperature"]
    cfg = load_config(settings["reference_config"])
    data = CHMM.load(settings["reference_data"], cfg.data)
    model = GibbsEnergy(data.xs, data.ys, replace(cfg.source, temperature=temperature))
    labels = ("exploratory_dynamics", cfg.data.instance, lane)
    generator = rng(*labels, "noise")
    if lane == "fresh":
        initial = Weights.initialize(cfg.width, cfg.data.n0, model.prior, rng(*labels, "initial"))
    else:
        with np.load(root / f"initial/{lane}.npz", allow_pickle=False) as copy:
            initial = Weights(copy["hidden"], copy["readout"])
    weights = Weights(initial.hidden.copy(), initial.readout.copy())
    step = 0
    elapsed = cpu_elapsed = 0.
    trace = []
    failure = ""
    if path.exists():
        with np.load(path, allow_pickle=False) as saved:
            if float(saved["dt"]) != dt or float(saved["temperature"]) != temperature:
                raise ValueError(f"cannot change an active exploration branch: {path}")
            step, trace = int(saved["step"]), list(saved["trace"])
            elapsed, cpu_elapsed = float(saved["seconds"]), float(saved["cpu_seconds"])
            failure = str(saved["failure"])
            generator.bit_generator.state = json.loads(str(saved["rng_state"]))
            weights = Weights(saved["hidden"], saved["readout"])

    started, cpu_started = time.monotonic(), time.process_time()

    def observe():
        row = model.observables(weights, data.x_source_test, data.y_source_test)
        gw, gv = model.gradient(weights)
        gradient = np.sqrt(np.vdot(gw, gw) + np.vdot(gv, gv))
        return [step, step*dt, elapsed + time.monotonic()-started, row["train_loss"],
                row["test_loss"], row["energy"], row["hidden_sq_norm"], row["readout_mean_sq"],
                gradient, np.sqrt(np.mean((weights.hidden - initial.hidden)**2)),
                np.sqrt(np.mean((weights.readout - initial.readout)**2))]

    def commit(status):
        save_npz(path, trace=trace, trace_names=NAMES, step=step, dt=dt, temperature=temperature,
                 seconds=elapsed + time.monotonic()-started, status=status,
                 cpu_seconds=cpu_elapsed + time.process_time()-cpu_started, failure=failure,
                 hidden=weights.hidden, readout=weights.readout, rng_state=json.dumps(generator.bit_generator.state),
                 seed_key=seed_key(*labels, "noise"))

    if failure or step >= requested:
        return {"condition": condition, "lane": lane, "step": step, "seconds": elapsed, "failure": failure}
    if not trace:
        trace.append(observe())
    first = np.array(trace[0])
    limits = np.maximum(100*first[3:9], (10*len(data.ys), 100, 100*len(data.ys), 1e7, 1e3, 1e3))
    with np.errstate(over="ignore", invalid="ignore"):
        while step < requested and not STOP and time.time() < manifest["deadline_unix"]-10:
            langevin_step(model, weights, dt, generator)
            step += 1
            if step % settings["trace_interval"] == 0:
                row = observe()
                values = np.array(row)
                if not np.isfinite(values).all() or np.any(values[3:9] > limits):
                    failure = f"step {step}: nonfinite observable or divergence guard, values {values[3:9]}"
                    break
                trace.append(row)
            if step % settings["checkpoint_interval"] == 0:
                commit("running")
    status = "unstable" if failure else ("completed" if step == requested else "interrupted")
    commit(status)
    return {"condition": condition, "lane": lane, "step": step,
            "seconds": elapsed + time.monotonic()-started, "failure": failure}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("screen", "main", "followup", "temperature-snapshot"))
    parser.add_argument("--case", action="append", help="Follow-up condition:lane:steps, repeatable")
    args = parser.parse_args()
    settings = json.loads(CONFIG.read_text())
    root = Path(settings["output"])
    root.mkdir(parents=True, exist_ok=True)
    if args.stage == "temperature-snapshot":
        baseline_temperature_snapshot(settings, root)
        return
    with exclusive_lock(root / "exploration.lock"):
        run_batch(args, parser, settings, root)


def baseline_temperature_snapshot(settings, root):
    """Replay the overwritten baseline endpoint for a time-matched weight CDF."""
    started = time.monotonic()
    manifest = json.loads((root / "manifest.json").read_text())
    cfg = load_config(settings["reference_config"])
    data = CHMM.load(settings["reference_data"], cfg.data)
    model = GibbsEnergy(data.xs, data.ys, cfg.source)
    with np.load(root / "initial/checkpoint0.npz", allow_pickle=False) as copy:
        weights = Weights(copy["hidden"], copy["readout"])
    generator = rng("exploratory_dynamics", cfg.data.instance, "checkpoint0", "noise")
    target, dt = settings["main_steps"], settings["conditions"]["dt001"]["dt"]
    for _ in range(target):
        if time.time() >= manifest["deadline_unix"]-10:
            raise TimeoutError("exploration budget ended before the temperature snapshot")
        langevin_step(model, weights, dt, generator)
    metrics = model.observables(weights, data.x_source_test, data.y_source_test)
    keys = ("train_loss", "test_loss", "energy", "hidden_sq_norm", "readout_mean_sq")
    with np.load(root / "runs/dt001/checkpoint0.npz", allow_pickle=False) as actual:
        trace = actual["trace"]
        recorded = trace[trace[:, 0] == target, 3:8].squeeze()
    np.testing.assert_allclose([metrics[key] for key in keys], recorded, rtol=1e-12, atol=1e-12)
    save_npz(root / "snapshots/dt001_checkpoint0_12000.npz", hidden=weights.hidden,
             readout=weights.readout, step=target, dt=dt, temperature=cfg.source.temperature,
             seconds=time.monotonic()-started, rng_state=json.dumps(generator.bit_generator.state))


def run_batch(args, parser, settings, root):
    manifest = prepare(settings, root)
    if args.stage == "followup":
        if not args.case:
            parser.error("--case is required for followup")
        jobs = []
        available_lanes = {lane for case in settings["conditions"].values() for lane in case["lanes"]}
        for text in args.case:
            condition, lane, target = text.split(":")
            if (condition not in settings["conditions"] or lane not in available_lanes
                    or int(target) <= 0 or int(target) % settings["trace_interval"]):
                parser.error(f"invalid job {text}")
            jobs.append((condition, lane, int(target)))
        if len({(condition, lane) for condition, lane, _ in jobs}) != len(jobs):
            parser.error("duplicate follow-up checkpoint")
    else:
        jobs = [(condition, lane, settings[f"{args.stage}_steps"])
                for condition, case in settings["conditions"].items() if not case.get("followup")
                for lane in (case["lanes"][:1] if args.stage == "screen" else case["lanes"])]
        if args.stage == "main":
            screened = {}
            for condition in {job[0] for job in jobs}:
                with np.load(root / "runs" / condition / "checkpoint0.npz", allow_pickle=False) as checkpoint:
                    screened[condition] = (int(checkpoint["step"]) >= settings["screen_steps"]
                                           and not str(checkpoint["failure"]))
            jobs = [job for job in jobs if screened[job[0]]]
    with ProcessPoolExecutor(settings["workers"], mp_context=multiprocessing.get_context("spawn")) as executor:
        futures = [executor.submit(experiment, settings, manifest, *job) for job in jobs]
        for future in as_completed(futures):
            print(json.dumps(future.result()), flush=True)


if __name__ == "__main__":
    main()
