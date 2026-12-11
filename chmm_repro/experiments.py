"""Small-scale execution, conditional comparisons and resource measurements."""
import csv
from dataclasses import asdict, replace
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
from statistics import median
import subprocess
from time import perf_counter

import numpy as np

from .platform_support import peak_rss_bytes
from .config import MASTER_SEED, rng, seed_key, sha256, write_json
from .data import CHMM
from .diagnostics import diagnose_group, summarize_conditions
from .model import GibbsEnergy, Weights, features, frozen_observables, frozen_posterior
from .sampling import ChainPlan, langevin_step, read_chain, run_chain
from .theory import SourceAction, SourceState, TransferAction, solve_points

# Diagnostic-length plan. The formal defaults remain defined by ChainPlan.
PILOT_PLAN = ChainPlan(burn=24000, retained=180, interval=200, trace_interval=200, checkpoint_interval=12000)
CHAINS = 4
METRICS = ("test_loss", "readout_mean_sq")


def environment():
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=False)
        revision = commit.stdout.strip() if commit.returncode == 0 else None
    except FileNotFoundError:
        revision = None
    return {
        "python": platform.python_version(),
        "dependencies": {p: importlib.metadata.version(p) for p in ("numpy", "scipy", "matplotlib")},
        "platform": platform.platform(), "cpu_threads_visible": os.cpu_count(),
        "blas": np.show_config(mode="dicts")["Build Dependencies"]["blas"],
        "execution_device": "CPU", "gpu_used": False,
        "thread_settings": {name: os.environ.get(name) for name in ("OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
                                                                     "OMP_NUM_THREADS")},
        "git_commit": revision,
        "code_files": {file.name: sha256(file) for file in sorted(Path(__file__).parent.glob("*.py"))},
    }


def _context(config, data_path):
    config_values = json.dumps(asdict(config), sort_keys=True)
    formula = Path(__file__).resolve().parent.parent / "docs/mathematics/formula_registry.md"
    return {
        "scope": config.scope, "master_seed": MASTER_SEED, "dataset_sha256": sha256(data_path),
        "config_sha256": hashlib.sha256(config_values.encode()).hexdigest(),
        "formula_sha256": sha256(formula), "sampler_sha256": sha256(Path(__file__).with_name("sampling.py")),
        "model_sha256": sha256(Path(__file__).with_name("model.py")),
        "python": platform.python_version(), "numpy": np.__version__,
        "scipy": importlib.metadata.version("scipy"),
    }


def _group(model, test_arrays, config, plan, output, group, context):
    chains, files, elapsed = [], [], []
    for chain in range(CHAINS):
        labels = ("simulation", config.data.instance, *group, chain)
        fixed = model.source if model.frozen or model.coupling else None
        initial = Weights.initialize(config.width, config.data.n0, model.prior,
                                     rng(*labels, "initial"), fixed)
        file = output / f"chain_{chain}.npz"
        started = perf_counter()
        run_chain(model, initial, plan, (*labels, "noise"), file, *test_arrays, context=context)
        elapsed.append(perf_counter()-started)
        files.append(file.name)
        chains.append(read_chain(file, plan))
    diagnostics = diagnose_group(chains, plan.interval, source=model.source is None, frozen=model.frozen)
    diagnostics.update(plan=asdict(plan), trace_files=files, elapsed_seconds=elapsed,
                       burn_time=plan.burn*plan.dt, post_burn_time=plan.retained*plan.interval*plan.dt,
                       init_stream_keys=[seed_key("simulation", config.data.instance, *group, i, "initial")
                                         for i in range(CHAINS)])
    write_json(output / "diagnostics.json", diagnostics)
    return chains, diagnostics


def _extract_sources(chains, number, config, accepted, output):
    if any(chain["failure"] for chain in chains) or any(len(chain["hidden"]) == 0 for chain in chains):
        raise RuntimeError("source trajectory incomplete; failure remains in the source diagnostics")
    indices, hidden, readout = [], [], []
    for chain_id, draws in enumerate(chains):
        count = len(range(chain_id, number, len(chains)))
        if count > len(draws["hidden"]):
            raise ValueError("insufficient retained source configurations")
        if count:
            generator = rng("source_extraction", config.data.instance, chain_id)
            # Draw one index per equally sized stratum. Source diagnostics are evaluated separately.
            for stratum in np.array_split(np.arange(len(draws["hidden"])), count):
                index = int(generator.choice(stratum))
                indices.append((chain_id, index, int(draws["retained_trace"][index,0])))
                hidden.append(draws["hidden"][index])
                readout.append(draws["readout"][index])
    np.savez_compressed(output / "source_configurations.npz", hidden=hidden, readout=readout,
                        chain_sample_step=indices, eligible_as_equilibrium=accepted)
    write_json(output / "source_configurations.json", {
        "label": "accepted_source_draws" if accepted else "diagnostic_candidates_only",
        "chain_sample_step": indices, "extraction_streams": [
            seed_key("source_extraction", config.data.instance, chain_id) for chain_id in range(len(chains))],
    })
    return hidden


def _freeze_condition(data, fixed, prior, chains, output):
    if any(chain["failure"] for chain in chains) or any(len(chain["readout"]) == 0 for chain in chains):
        return None
    readout = np.concatenate([chain["readout"] for chain in chains])
    estimated_mean = readout.mean(axis=0)
    estimated_cov = np.cov(readout, rowvar=False)
    mu, cov = frozen_posterior(data.xt, data.yt, fixed, prior)
    estimated = frozen_observables(data.x_test, data.y_test, fixed, estimated_mean, estimated_cov)
    exact = frozen_observables(data.x_test, data.y_test, fixed, mu, cov)
    np.savez_compressed(output / "frozen_moments.npz", exact_mean=mu, sampled_mean=estimated_mean,
                        exact_cov=cov, sampled_cov=estimated_cov,
                        **{f"exact_{key}": val for key,val in exact.items()},
                        **{f"sampled_{key}": val for key,val in estimated.items()})
    result = {
        "readout_mean_rmse": float(np.sqrt(np.mean((mu-estimated_mean)**2))),
        "readout_covariance_rmse": float(np.sqrt(np.mean((cov-estimated_cov)**2))),
        "prediction_mean_rmse": float(np.sqrt(np.mean((estimated["prediction_mean"]-exact["prediction_mean"])**2))),
        "prediction_variance_rmse": float(np.sqrt(np.mean((estimated["prediction_variance"]-exact["prediction_variance"])**2))),
        "exact_test_loss": exact["test_loss"],
        "empirical_test_loss": float(np.mean((readout @ features(data.x_test,fixed).T-data.y_test)**2)/2),
        "exact_readout_mean_sq": exact["readout_mean_sq"], "empirical_readout_mean_sq": float(np.mean(readout**2)),
    }
    write_json(output / "frozen_comparison.json", result)
    return result


def frozen_step_validation(data, fixed, prior, output):
    """Independent small linear validation with known discrete stationary starts."""
    fixed = fixed[:4].copy()
    at, ae = features(data.xt, fixed), features(data.x_test[:64], fixed)
    mu, cov = frozen_posterior(data.xt, data.yt, fixed, prior)
    hessian = at.T@at + prior.temperature*prior.readout*np.eye(len(mu))
    eigenvalues, basis = np.linalg.eigh(hessian)
    exact = frozen_observables(data.x_test[:64], data.y_test[:64], fixed, mu, cov)
    results, arrays = [], {"exact_mean": mu, "exact_cov": cov}
    for dt in (.001, .0005, .00025):
        discrete = (basis * (prior.temperature/(eigenvalues*(1-dt*eigenvalues/2)))) @ basis.T
        generator = rng("frozen_validation", data.config.instance, dt, "noise")
        starts = rng("frozen_validation", data.config.instance, dt, "stationary_start")
        vectors = mu + starts.normal(size=(8192,len(mu))) @ np.linalg.cholesky(discrete).T
        forcing = at.T@data.yt
        for _ in range(round(.25/dt)):
            vectors += -dt*(vectors@hessian-forcing) + np.sqrt(2*prior.temperature*dt)*generator.standard_normal(vectors.shape)
        predicted = vectors@ae.T
        losses = np.mean((predicted-data.y_test[:64])**2, axis=1)/2
        norms = np.mean(vectors**2, axis=1)
        discrete_mu = ae@mu
        discrete_variance = np.einsum("ij,ij->i", ae@discrete, ae)
        centered = vectors - mu
        covariance_samples = centered[:,:,None]*centered[:,None,:]
        predicted_squares = (predicted-discrete_mu)**2
        def max_z(samples, expectation):
            return float(np.max(np.abs(np.mean(samples, axis=0)-expectation)
                                / (np.std(samples, axis=0, ddof=1)/np.sqrt(len(samples)))))
        observables = {
            "dt": dt, "steps": round(.25/dt), "physical_time": .25, "independent_endpoints": len(vectors),
            "continuous_loss": exact["test_loss"], "continuous_norm": exact["readout_mean_sq"],
            "discrete_exact_loss": float(np.mean((discrete_mu-data.y_test[:64])**2+discrete_variance)/2),
            "discrete_exact_norm": float((mu@mu+np.trace(discrete))/len(mu)),
            "sample_loss": float(losses.mean()), "sample_loss_mcse": float(losses.std(ddof=1)/np.sqrt(len(losses))),
            "sample_norm": float(norms.mean()), "sample_norm_mcse": float(norms.std(ddof=1)/np.sqrt(len(norms))),
            "covariance_rmse_to_continuous": float(np.sqrt(np.mean((discrete-cov)**2))),
            "max_readout_mean_z": max_z(vectors, mu),
            "max_readout_covariance_z": max_z(covariance_samples, discrete),
            "max_prediction_mean_z": max_z(predicted, discrete_mu),
            "max_prediction_variance_z": max_z(predicted_squares, discrete_variance),
            "loss_z": max_z(losses, np.mean((discrete_mu-data.y_test[:64])**2+discrete_variance)/2),
            "norm_z": max_z(norms, (mu@mu+np.trace(discrete))/len(mu)),
        }
        observables["passed"] = all(value < 5 for key,value in observables.items() if key.endswith("_z"))
        results.append(observables)
        arrays[f"draws_{dt}"] = vectors
        arrays[f"discrete_cov_{dt}"] = discrete
    np.savez_compressed(output / "frozen_step_validation.npz", **arrays)
    write_json(output / "frozen_step_validation.json", {
        "scope": "auxiliary analytic initialization, independent exact-size discrete chains",
        "rows": results,
    })


def _step_comparison(original, refined):
    result = {}
    for metric in METRICS:
        a, b = (report["observables"].get(metric,{}) for report in (original,refined))
        if "mean" not in a or "mean" not in b:
            result[metric] = {"status": "incomplete"}
            continue
        delta = b["mean"]-a["mean"]
        errors = (a.get("mcse"),b.get("mcse"))
        combined = float(np.linalg.norm(errors)) if None not in errors else None
        eligible = (original["accepted"] and refined["accepted"] and combined is not None)
        tolerance = max(2*combined, .01*abs(a["mean"])) if eligible else None
        result[metric] = {"estimate_dt": a["mean"], "estimate_half_dt": b["mean"], "signed_difference": delta,
                          "combined_mcse": combined, "tolerance": tolerance,
                          "status": ("passed" if abs(delta) <= tolerance else "step_bias")
                          if eligible else "inconclusive_chain_diagnostics"}
    return result


def run_pilot(config, data_path, output):
    if config.scope != "diagnostic" or max(config.data.ps, config.data.n0, config.width) > 64 or config.data.test > 2048:
        raise ValueError("this entry point is limited to the authorized small-scale diagnostic budget")
    if tuple(config.couplings) != (0,1,"freeze") or config.source_configurations != 2:
        raise ValueError("the bounded pilot uses two diagnostic source configurations and 0, 1, freeze")
    started = datetime.now(timezone.utc).isoformat()
    begin = perf_counter()
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    context = _context(config, data_path)
    write_json(output / "manifest.json", {**context, "configuration": asdict(config), "ratios": config.ratios,
                                         "started_utc": started, "environment": environment()})

    # Both routes load the same immutable dataset independently.
    theory_data = CHMM.load(data_path, config.data)
    try:
        theory, predictions = solve_points(theory_data, config)
    except (ValueError, np.linalg.LinAlgError) as error:
        theory, predictions = {"error": str(error), "points": [], "attempts": []}, {}
    theory.update(dataset_sha256=context["dataset_sha256"])
    write_json(output / "theory.json", theory)
    np.savez_compressed(output / "theory_predictions.npz", **{
        f"{name}_{i}": array for i,(mean, var) in predictions.items() for name,array in (("mean",mean),("variance",var))})

    if sha256(data_path) != context["dataset_sha256"]:
        raise ValueError("dataset archive changed between the two routes")
    data = CHMM.load(data_path, config.data)
    source_chains, source_report = _group(GibbsEnergy(data.xs,data.ys,config.source),
                                        (data.x_source_test,data.y_source_test), config, PILOT_PLAN,
                                        output/"source", ("source",), context)
    fixed_sources = _extract_sources(source_chains, config.source_configurations, config,
                                     source_report["accepted"], output)
    frozen_step_validation(data, fixed_sources[0], config.target, output)
    targets, frozen_checks, gamma_steps, rows = {}, [], {}, []
    for gamma in config.couplings:
        name = "freeze" if gamma == "freeze" else str(gamma)
        reports = []
        for index,fixed in enumerate(fixed_sources):
            model = GibbsEnergy(data.xt,data.yt,config.target,
                                0 if gamma == "freeze" else gamma, fixed, gamma == "freeze")
            folder = output/f"target_{name}"/f"source_{index}"
            chains, report = _group(model, (data.x_test,data.y_test), config, PILOT_PLAN, folder,
                                    ("target", name, index), context)
            reports.append(report)
            if gamma == "freeze":
                frozen_checks.append(_freeze_condition(data, fixed, config.target, chains, folder))
            if gamma == 1 and index == 0:
                refined_plan = replace(PILOT_PLAN, dt=.0005, burn=2*PILOT_PLAN.burn, interval=2*PILOT_PLAN.interval,
                                       trace_interval=2*PILOT_PLAN.trace_interval,
                                       checkpoint_interval=2*PILOT_PLAN.checkpoint_interval)
                _, refined = _group(model, (data.x_test,data.y_test), config, refined_plan, folder/"dt_half",
                                    ("target",name,index,"dt_half"), context)
                gamma_steps = _step_comparison(report, refined)
        targets[name] = {metric: summarize_conditions(reports,metric) for metric in METRICS}
        point = next((item for item in theory["points"] if item["gamma"] == gamma), {})
        for metric, summary in targets[name].items():
            empirical = summary["mean"] if summary is not None else None
            analytic = point.get(metric)
            difference = empirical-analytic if empirical is not None and analytic is not None else None
            rows.append({
                "gamma": name, "metric": metric, "theoretical": analytic, "simulation": empirical,
                "signed_sim_minus_theory": difference, "absolute_difference": abs(difference) if difference is not None else None,
                "source_sd": summary["source_sd"] if summary is not None else None,
                "conditional_mcse": summary["conditional_mcse_of_mean"] if summary is not None else None,
                "nominal_source_se": summary["nominal_source_se"] if summary is not None else None,
                "theory_status": point.get("status","failed"),
                "sampling_passed": source_report["accepted"] and summary is not None and summary["all_conditions_accepted"],
                "interpretation": "diagnostic_only",
            })
    aggregate = {}
    for metric in METRICS:
        differences = [row["signed_sim_minus_theory"] for row in rows
                       if row["metric"] == metric and row["signed_sim_minus_theory"] is not None]
        if differences:
            aggregate[metric] = {"mae": float(np.mean(np.abs(differences))),
                                 "rmse": float(np.sqrt(np.mean(np.square(differences))))}
    write_json(output / "simulation.json", {
        "dataset_sha256": context["dataset_sha256"], "diagnostic_only": True,
        "source_accepted": source_report["accepted"], "targets": targets, "frozen": frozen_checks,
        "finite_coupling_step_comparison": gamma_steps, "comparison": rows, "diagnostic_errors": aggregate,
        "elapsed_seconds": perf_counter()-begin, "finished_utc": datetime.now(timezone.utc).isoformat(),
    })
    with (output / "comparison.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows


def benchmark(config, path, output):
    data = CHMM.load(path, config.data)
    fixed = Weights.initialize(config.width, config.data.n0, config.source,
                               rng("benchmark", "initial")).hidden
    timings = {}
    for name,gamma,source in (("source",0,True),("gamma_0",0,False),("gamma_1",1,False),
                              ("gamma_10",10,False),("freeze",0,False)):
        model = (GibbsEnergy(data.xs,data.ys,config.source) if source else
                 GibbsEnergy(data.xt,data.yt,config.target,gamma,fixed,name=="freeze"))
        generator = rng("benchmark", config.data.instance, name)
        state = Weights.initialize(config.width, config.data.n0, model.prior,
                                   generator, fixed if model.frozen or gamma else None)
        samples, test_seconds = [], []
        for _ in range(3):
            for _ in range(4):
                langevin_step(model,state,.001,generator)
            start = perf_counter()
            for _ in range(50):
                langevin_step(model,state,.001,generator)
            samples.append((perf_counter()-start)/50)
            start = perf_counter()
            test_x, test_y = (data.x_source_test,data.y_source_test) if source else (data.x_test,data.y_test)
            model.observables(state,test_x,test_y)
            test_seconds.append(perf_counter()-start)
        timings[name] = {"seconds_per_step_median": median(samples), "step_trials": samples,
                         "seconds_per_test_eval_median": median(test_seconds), "test_trials": test_seconds,
                         "total_timed_steps": 150}

    start = perf_counter()
    source_action = SourceAction(data.xs, data.ys, config.width, config.source)
    source_kernel_seconds = perf_counter()-start
    q_s = 1/config.source.readout
    start = perf_counter()
    _, _, _, factor, alpha = source_action.evaluate(q_s, 0.)
    source_eval_seconds = perf_counter()-start
    source_state = SourceState(q_s, 0., factor, alpha, {})
    theory_timings = {}
    for gamma in (0, 1, 10, "freeze"):
        start = perf_counter()
        model = TransferAction(source_action, source_state, data.xt, data.yt, config.target, gamma)
        kernels_seconds = perf_counter()-start
        vector = np.array([1/config.target.readout,0,0,0,0,0])
        start = perf_counter()
        model.evaluate(vector)
        eval_seconds = perf_counter()-start
        start = perf_counter()
        model.observables(vector,data.x_test,data.y_test)
        observables_seconds = perf_counter()-start
        theory_timings[str(gamma)] = {"kernels_seconds": kernels_seconds, "residual_seconds": eval_seconds,
                                     "test_batches_seconds": observables_seconds}
    # macOS ru_maxrss is bytes, Linux reports KiB.
    peak = peak_rss_bytes()
    median_step = lambda name: timings[name]["seconds_per_step_median"]
    test_cost = lambda name: timings[name]["seconds_per_test_eval_median"]
    source_floor = 4*(150000*median_step("source")+151*test_cost("source"))
    # Conditional per-source budget is 200 retained across four chains.
    target_floor = {name: 4*(150000*median_step(name)+151*test_cost(name)) for name in ("gamma_0","gamma_1","freeze")}
    aggregate_floor = source_floor + 10*sum(target_floor.values())
    write_json(output, {"environment": environment(), "dataset_sha256": sha256(path), "configuration": asdict(config),
                        "timings": timings, "process_peak_rss_bytes": peak,
                        "theory_timing_only": {"source_kernel_seconds": source_kernel_seconds,
                                               "source_action_eval_seconds": source_eval_seconds,
                                               "points_at_prior_order_parameters": theory_timings},
                        "serial_initial_projection_seconds": {
                            "source_four_chains": source_floor, "target_four_chains_per_source": target_floor,
                            "source_plus_k10_three_conditions": aggregate_floor,
                        },
                        "projection": "100000 burn + 50 retained per chain at interval 1000, "
                                      "151 evaluations per chain, using source-specific holdout or target test as applicable. "
                                      "Excludes checkpoints, convergence extensions and step-size audit.",
                        "microbenchmark_only": True})
