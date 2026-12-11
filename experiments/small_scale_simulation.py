"""Fixed-ratio CHMM theory and bounded source/scratch trajectories."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
import json
import multiprocessing as mp
import os
from pathlib import Path
from time import perf_counter, process_time

for variable in ("VECLIB_MAXIMUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"

import numpy as np

from chmm_repro.config import json_dumps, load_config, rng, sha256, write_json
from chmm_repro.data import CHMM
from chmm_repro.formal_chains import save_npz
from chmm_repro.model import GibbsEnergy, Weights, features, frozen_observables, frozen_posterior
from chmm_repro.sampling import langevin_step
from chmm_repro.theory import solve_points
from experiments.historical_checkpoint_curvature_bound import largest_eigenvalue, local_bound

ROOT = Path("studies/03_small_scale_simulation/results/small_scale")
REFERENCE = Path("studies/01_reference_reproduction/configs/chmm_reference.json")
DATA = Path("data/reference.npz")
FORMAL = Path("studies/01_reference_reproduction/results/formal_rho01")
SIZES = {"A1": (100, 160, 40), "A2": (250, 400, 100), "B1": (100, 40, 10), "B2": (250, 100, 25)}
COUPLINGS = [0, 1, 2, 5, 10, "freeze"]
DT = (.001, .002)
STEPS = 20000
SCREEN = 1000


def digest(array):
    from hashlib import sha256 as hash_bytes
    return hash_bytes(np.ascontiguousarray(array).tobytes()).hexdigest()


def protected_paths():
    return [REFERENCE, DATA, FORMAL/"theory.json", FORMAL/"status.json",
            *(FORMAL/f"source/chain_{index}/latest.npz" for index in range(4))]


def prepare():
    reference = load_config(REFERENCE)
    data = CHMM.load(DATA, reference.data)
    manifest_path = ROOT/"design.json"
    hashes = {str(path): sha256(path) for path in protected_paths()}
    previous = json.loads(manifest_path.read_text()) if manifest_path.exists() else None
    if previous is not None and previous["protected_sha256"] != hashes:
        raise ValueError("protected inputs changed since the design was recorded")
    selections = {
        key: rng("small_scale", "nested_indices", key).permutation(size)
        for key, size in (("source", len(data.ys)), ("target", len(data.yt)))
    }
    base = json.loads(REFERENCE.read_text())
    designs = {}
    for label, (width, ps, pt) in SIZES.items():
        root = ROOT/label
        s, t = selections["source"][:ps], selections["target"][:pt]
        config = {**base, "data": {**base["data"], "ps": ps, "pt": pt}, "width": width, "couplings": COUPLINGS}
        write_json(root/"config.json", config)
        write_json(root/"train_indices.json", {"source": s, "target": t, "indexing": "zero-based row order"})
        resolved, subset = load_case(label)
        stats = {}
        for key in ("xs", "ys", "xt", "yt", "fs", "ft", "theta_s", "theta_t", "x_test", "y_test",
                    "x_source_test", "y_source_test"):
            array = getattr(subset, key)
            stats[key] = {"shape": array.shape, "sha256": digest(array), "mean": array.mean(), "sd": array.std()}
        designs[label] = {"ratios": resolved.ratios, "config_sha256": sha256(root/"config.json"),
                          "indices_sha256": sha256(root/"train_indices.json"), "arrays": stats}
    design = {"protected_sha256": hashes, "cases": designs,
              "selection": "separate PCG64 permutations of saved training rows, prefix by size; config.rng master 5003",
              "widths_and_counts": SIZES, "couplings": COUPLINGS}
    if previous is not None and previous != json.loads(json_dumps(design)):
        raise ValueError("existing design differs from requested data")
    write_json(manifest_path, design)


def load_case(label):
    root = ROOT/label
    config = load_config(root/"config.json")
    reference = CHMM.load(DATA, load_config(REFERENCE).data)
    indices = json.loads((root/"train_indices.json").read_text())
    s, t = indices["source"], indices["target"]
    data = replace(reference, config=config.data, xs=reference.xs[s], ys=reference.ys[s], cs=reference.cs[s],
                   xt=reference.xt[t], yt=reference.yt[t], ct=reference.ct[t])
    data.validate()
    return config, data


def theory(label):
    started = perf_counter()
    cfg, data = load_case(label)
    result, predictions = solve_points(data, cfg)
    points = result["points"]
    baseline = points[0].get("test_loss")
    for point in points:
        if point["status"] != "accepted":
            continue
        mean, variance = predictions[str(point["gamma"])]
        point.update(transfer_gain=None if baseline is None else baseline-point["test_loss"],
                     predictive_mean_loss=np.mean((mean-data.y_test)**2)/2,
                     predictive_variance_half=np.mean(variance)/2)
        np.testing.assert_allclose(point["test_loss"],
                                   point["predictive_mean_loss"]+point["predictive_variance_half"], atol=1e-12)
    result.update(seconds=perf_counter()-started, ratios=cfg.ratios, designation="R08 theory")
    write_json(ROOT/label/"theory.json", result)
    save_npz(ROOT/label/"theory_predictions.npz", **{f"{k}_{name}": values[i]
             for k, values in predictions.items() for i, name in enumerate(("mean", "variance"))})
    return label, sum(p["status"] == "accepted" for p in points), result["seconds"]


def model_for(cfg, data, role):
    if role == "source":
        return GibbsEnergy(data.xs, data.ys, cfg.source), (data.x_source_test, data.y_source_test)
    return GibbsEnergy(data.xt, data.yt, cfg.target), (data.x_test, data.y_test)


def chain(label, role, dt, lane, benchmark=False):
    cfg, data = load_case(label)
    fixed = None
    if role in ("gamma5", "freeze"):
        if not benchmark:
            raise ValueError("conditional roles are available here only for timing")
        with np.load(ROOT/label/"chains/source_dt0.001_lane0.npz", allow_pickle=False) as saved:
            fixed = saved["hidden"]
        frozen_role = role == "freeze"
        model = GibbsEnergy(data.xt, data.yt, cfg.target, 0 if frozen_role else 5, fixed, frozen_role)
    else:
        model, test = model_for(cfg, data, role)
    labels = ("small_scale", label, role, lane)
    weight = Weights.initialize(cfg.width, cfg.data.n0, model.prior, rng(*labels, "initial"),
                                fixed if model.frozen else None)
    # Deliberately dispersed scale at initialization, with independent directions and noise.
    scale = (.7, 1., 1., 1.4)[lane]
    if not model.frozen:
        weight.hidden *= scale
    weight.readout *= scale
    gen = rng(*labels, "noise")
    langevin_step(model, Weights(weight.hidden.copy(), weight.readout.copy()), dt, rng(*labels, "warm"))
    if benchmark:
        start = perf_counter()
        for _ in range(500):
            langevin_step(model, weight, dt, gen)
        return perf_counter()-start
    x = model.x/np.sqrt(cfg.data.n0)
    gram = x@x.T
    gram_max = largest_eigenvalue(gram)
    interval = 25 if role == "source" else 100
    columns = ("step", "time", "seconds", "train_loss", "test_loss", "energy", "hidden_sq_norm",
               "readout_mean_sq", "gradient_norm")
    started, cpu = perf_counter(), process_time()
    trace, curvature = [], {}
    failure = ""
    path = ROOT/label/"chains"/f"{role}_dt{dt:g}_lane{lane}.npz"

    def save(step):
        save_npz(path, hidden=weight.hidden, readout=weight.readout, step=step, trace=trace,
                 columns=columns, dt=dt, interval=interval, role=role, lane=lane,
                 rng_state=json.dumps(gen.bit_generator.state), failure=failure, cpu_seconds=process_time()-cpu)

    for step in range(STEPS+1):
        if step:
            langevin_step(model, weight, dt, gen)
        if step % interval == 0:
            obs = model.observables(weight, *test)
            gw, gv = model.gradient(weight)
            values = [obs[key] for key in columns[3:-1]]
            values.append(np.hypot(np.linalg.norm(gw), np.linalg.norm(gv)))
            if not np.isfinite(values).all() or max(abs(np.asarray(values))) > 1e8:
                failure = f"divergence guard at step {step}"
                break
            trace.append([step, step*dt, perf_counter()-started, *values])
        if step in (0, SCREEN, STEPS):
            curvature[str(step)] = local_bound(model, weight, x, gram, gram_max)
        if step and step % 2000 == 0:
            save(step)
    save(step)
    elapsed = perf_counter()-started
    write_json(path.with_suffix(".json"), {"condition": [label, role, dt, lane], "steps": step, "failure": failure,
                                         "seconds": elapsed, "curvature": curvature, "screen_limit": 1e8})
    return label, role, dt, lane, step, round(elapsed, 2), failure


def frozen(label):
    cfg, data = load_case(label)
    root = ROOT/label
    with np.load(root/"chains/source_dt0.001_lane0.npz", allow_pickle=False) as archive:
        fixed = archive["hidden"]
    mean, cov = frozen_posterior(data.xt, data.yt, fixed, cfg.target)
    exact = frozen_observables(data.x_test, data.y_test, fixed, mean, cov)
    phi, test = features(data.xt, fixed), features(data.x_test, fixed)
    temp = cfg.target.temperature
    h = phi.T@phi + temp*cfg.target.readout*np.eye(cfg.width)
    eigen, modes = np.linalg.eigh(h)
    np.testing.assert_allclose(h@mean, phi.T@data.yt, atol=1e-11)
    np.testing.assert_allclose(h@cov, temp*np.eye(cfg.width), atol=1e-11)
    model = GibbsEnergy(data.xt, data.yt, cfg.target, source=fixed, frozen=True)
    records = []
    for dt in DT:
        ar = 1-dt*eigen
        if np.max(abs(ar)) >= 1:
            records.append({"dt": dt, "stable": False})
            continue
        variance = temp/eigen/(1-.5*dt*eigen)
        np.testing.assert_allclose((1-ar**2)*variance, 2*temp*dt, rtol=1e-10)
        delta = variance-temp/eigen
        state = Weights(fixed.copy(), mean.copy())
        loc = np.zeros_like(mean)
        actual = rng("small_scale", label, "f27")
        rotated = rng("small_scale", label, "f27")
        for _ in range(128):
            langevin_step(model, state, dt, actual)
            loc = ar*loc + np.sqrt(2*temp*dt)*(rotated.standard_normal(cfg.width)@modes)
        path_error = np.max(abs(state.readout-mean-loc@modes.T))
        assert path_error < 1e-10 and np.array_equal(state.hidden, fixed)
        projected_test = test@modes
        loss_bias = .5*np.mean(projected_test**2, axis=0)@delta
        norm_bias = delta.mean()
        population = rng("small_scale", label, "f27_population")
        draws = population.standard_normal((512, cfg.width))*np.sqrt(variance)
        for _ in range(64):
            draws = ar*draws + np.sqrt(2*temp*dt)*population.standard_normal(draws.shape)
        values = ((.5*np.mean((draws@projected_test.T + test@mean-data.y_test)**2, axis=1),
                   exact["test_loss"]+loss_bias),
                  (np.mean((draws+mean@modes)**2, axis=1), exact["readout_mean_sq"]+norm_bias))
        empirical = []
        for samples, expected in values:
            mcse = samples.std(ddof=1)/np.sqrt(len(samples))
            empirical.append({"empirical_mean": samples.mean(), "exact_em_mean": expected,
                              "independent_replica_mcse": mcse, "difference_in_mcse": (samples.mean()-expected)/mcse})
        records.append({"dt": dt, "stable": True, "test_loss_bias": loss_bias, "replicas": len(draws),
                        "readout_mean_sq_bias": norm_bias, "path_error": path_error, "empirical": empirical})
    write_json(root/"f27.json", {"label": "Diagnostic only, unaccepted source endpoint",
                                "point": "source_dt0.001_lane0", "exact_loss": exact["test_loss"],
                                "exact_norm": exact["readout_mean_sq"], "lambda_max": eigen[-1], "cases": records})
    save_npz(root/"f27_predictions.npz", mean=exact["prediction_mean"], variance=exact["prediction_variance"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("prepare", "theory", "simulate", "frozen", "conditional-bench"))
    args = parser.parse_args()
    if args.stage == "prepare":
        prepare()
        return
    if args.stage == "frozen":
        for label in ("B1", "B2"):
            frozen(label)
        return
    ctx = mp.get_context("spawn")
    if args.stage == "theory":
        with ProcessPoolExecutor(4, mp_context=ctx) as pool:
            for result in pool.map(theory, SIZES):
                print(result, flush=True)
        return
    groups = [(label, role, dt) for label in ("B1", "B2") for role in ("source", "scratch") for dt in DT]
    if args.stage == "conditional-bench":
        groups = [(label, role, .001) for label in ("B1", "B2") for role in ("gamma5", "freeze")]
        with ProcessPoolExecutor(4, mp_context=ctx) as pool:
            write_json(ROOT/"conditional_performance.json", benchmarks(pool, groups))
        return
    start = perf_counter()
    with ProcessPoolExecutor(4, mp_context=ctx) as pool:
        write_json(ROOT/"performance.json", benchmarks(pool, groups[::2]))
        for group in groups:
            futures = [pool.submit(chain, *group, lane) for lane in range(4)]
            for result in futures:
                print(result.result(), flush=True)
    write_json(ROOT/"simulation_timing.json", {"elapsed_seconds": perf_counter()-start, "workers": 4,
                                              "steps_requested": STEPS, "designation": "Diagnostic Only"})


def benchmarks(pool, groups):
    metrics = []
    for label, role, dt in groups:
        solo = chain(label, role, dt, 0, True)
        wall = perf_counter()
        futures = [pool.submit(chain, label, role, dt, lane, True) for lane in range(4)]
        parallel = [result.result() for result in futures]
        metrics.append({"label": label, "role": role, "dt": dt, "steps": 500,
                        "solo_seconds": solo, "four_worker_seconds": parallel,
                        "batch_with_load_seconds": perf_counter()-wall})
    return metrics


if __name__ == "__main__":
    main()
