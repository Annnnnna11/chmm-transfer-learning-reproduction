"""Check fixed-feature Euler bias against F27 on the actual source design."""
import json
import time

from experiments.exploratory_dynamics import CONFIG

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path
from scipy.linalg import eigh

from chmm_repro.config import load_config, rng, sha256, write_json
from chmm_repro.data import CHMM
from chmm_repro.model import GibbsEnergy, Weights, features, frozen_observables, frozen_posterior
from chmm_repro.sampling import langevin_step


STEPS = 64
REPLICAS = 2048


def standard_error(values):
    return float(values.std(ddof=1) / np.sqrt(values.size))


def main():
    started = time.monotonic()
    settings = json.loads(CONFIG.read_text())
    root = Path(settings["output"])
    config = load_config(settings["reference_config"])
    data = CHMM.load(settings["reference_data"], config.data)
    checkpoint = root / "initial/checkpoint0.npz"
    with np.load(checkpoint, allow_pickle=False) as copy:
        hidden, readout = copy["hidden"], copy["readout"]

    model = GibbsEnergy(data.xs, data.ys, config.source, source=hidden, frozen=True)
    temperature = config.source.temperature
    design = features(data.xs, hidden)
    hessian = design.T @ design + temperature * config.source.readout * np.eye(config.width)
    eigenvalues, vectors = eigh(hessian)
    test = features(data.x_source_test, hidden)
    projected_test = test @ vectors
    mean, covariance = frozen_posterior(data.xs, data.ys, hidden, config.source)
    exact = frozen_observables(data.x_source_test, data.y_source_test, hidden, mean, covariance)
    bias = test @ mean - data.y_source_test
    eigen_variance = temperature/eigenvalues
    test_projection_power = np.mean(projected_test**2, axis=0)

    def batch_metric(centered):
        predictions = centered @ projected_test.T + bias
        return .5*np.mean(predictions**2, axis=1), np.mean((centered + mean @ vectors)**2, axis=1)

    z = rng("exploratory_dynamics", "fixed_features", "stationary_draws").standard_normal(
        (REPLICAS, config.width))
    exact_draws = batch_metric(z*np.sqrt(eigen_variance))
    records = []
    stored_moments = []
    for dt in (.0005, .001, .002, .0025, .005, .01):
        ar = 1-dt*eigenvalues
        if np.max(np.abs(ar)) >= 1:
            records.append({"dt": dt, "stable": False})
            continue
        discrete_variance = eigen_variance / (1-.5*dt*eigenvalues)
        np.testing.assert_allclose((1-ar**2)*discrete_variance, 2*temperature*dt, rtol=1e-9)
        covariance_delta = discrete_variance - eigen_variance
        test_delta = .5 * (test_projection_power @ covariance_delta)
        norm_delta = covariance_delta.mean()
        noise_scale = np.sqrt(2*temperature*dt)

        # Orthogonal rotation of the actual frozen update, checked with identical ambient noise.
        actual = Weights(hidden.copy(), readout.copy())
        coordinates = (readout - mean) @ vectors
        a, b = (rng("exploratory_dynamics", "fixed_features", "coordinate_check") for _ in range(2))
        for _ in range(32):
            langevin_step(model, actual, dt, a)
            coordinates = ar*coordinates + noise_scale*(b.standard_normal(config.width) @ vectors)
        path_error = np.max(np.abs(actual.readout - (mean + coordinates @ vectors.T)))
        if path_error > 1e-10 or not np.array_equal(actual.hidden, hidden):
            raise RuntimeError(f"frozen update did not match the modal process for dt={dt}")

        # Independent stationary EM replicas. This validates the update and its stationary moments
        # without conflating a short transient from the reference endpoint with an equilibrium sample.
        coordinates = z * np.sqrt(discrete_variance)
        generator = rng("exploratory_dynamics", "fixed_features", "stationary_updates")
        for _ in range(STEPS):
            coordinates *= ar
            coordinates += noise_scale*generator.standard_normal(coordinates.shape)
        draws = batch_metric(coordinates)
        metrics = {}
        for name, change, values, continuous_values in zip(
                ("test_loss", "readout_mean_sq"), (test_delta, norm_delta), draws, exact_draws):
            value = exact[name] + change
            paired = values - continuous_values
            metrics[name] = {
                "continuous": exact[name], "em_stationary": value, "em_minus_continuous": change,
                "empirical_em": values.mean(), "empirical_em_mcse": standard_error(values),
                "em_minus_f27_empirical_paired": paired.mean(),
                "em_minus_f27_empirical_paired_mcse": standard_error(paired),
                "em_mean_error_in_mcse": (values.mean()-value)/standard_error(values),
            }
        records.append({"dt": dt, "stable": True, "dt_lambda_max": dt*eigenvalues[-1],
                        "modal_variance_ratio_max": np.max(discrete_variance/eigen_variance),
                        "coordinate_check_max_error": path_error, "metrics": metrics})
        stored_moments.append(discrete_variance)

    save_path = root / "fixed_feature_benchmark.json"
    write_json(save_path, {"status": "Diagnostic Only", "checkpoint_sha256": sha256(checkpoint),
                           "data_sha256": sha256(settings["reference_data"]),
                           "lambda_min": eigenvalues[0], "lambda_max": eigenvalues[-1],
                           "temperature": temperature, "test_rows": len(data.y_source_test),
                           "replicas": REPLICAS, "stochastic_updates_per_replica": STEPS,
                           "cases": records, "seconds": time.monotonic()-started})
    np.savez(root / "fixed_feature_modes.npz", eigenvalues=eigenvalues, continuous=eigen_variance,
             discrete=stored_moments, dt=[row["dt"] for row in records if row["stable"]])
    figure_dir = root / "figures"
    figure_dir.mkdir(exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), layout="constrained")
    stable = [row for row in records if row["stable"]]
    steps = [row["dt"] for row in stable]
    for step, variance in zip(steps, stored_moments):
        axes[0].plot(eigenvalues, variance/eigen_variance, label=f"{step:g}", linewidth=1.5)
    axes[0].set(xlabel="Fixed-feature Hessian eigenvalue", ylabel="EM / Gibbs variance", xscale="log")
    axes[0].legend(title="Step size", frameon=False, ncol=2)
    for name, label in (("test_loss", "Test loss"), ("readout_mean_sq", "Readout mean square")):
        axes[1].plot(steps, [abs(row["metrics"][name]["em_minus_continuous"]
                               / row["metrics"][name]["continuous"]) for row in stable], "o-", label=label)
    axes[1].set(xlabel="Step size", ylabel="Relative stationary bias", xscale="log", yscale="log")
    axes[1].legend(frameon=False)
    for ax in axes:
        ax.grid(alpha=.18)
    fig.suptitle("Fixed source features · F27 and Euler stationary covariance")
    fig.savefig(figure_dir / "fixed_feature_bias.png", dpi=170)
    plt.close(fig)
    print(save_path)


if __name__ == "__main__":
    main()
