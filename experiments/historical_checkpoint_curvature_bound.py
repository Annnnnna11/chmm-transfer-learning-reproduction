"""Read-only local curvature bounds for the four saved reference source states.

Run from the project root with PYTHONPATH=. and BLAS threads set to one.
"""
import argparse
from dataclasses import replace
from pathlib import Path

import numpy as np
from scipy.linalg import eigh
from scipy.special import erf

from chmm_repro.config import load_config, sha256, write_json
from chmm_repro.data import CHMM
from chmm_repro.model import GibbsEnergy, Weights


def largest_eigenvalue(matrix):
    last = len(matrix) - 1
    return float(eigh(matrix, subset_by_index=(last, last), eigvals_only=True)[0])


def weight_dot(a, b):
    return np.vdot(a.hidden, b.hidden) + np.vdot(a.readout, b.readout)


def scale_weights(weights, factor):
    return Weights(weights.hidden * factor, weights.readout * factor)


def local_bound(model, weights, scaled_inputs, input_gram, input_norm_squared):
    width_scale = 1 / np.sqrt(weights.readout.size)
    preactivation = scaled_inputs @ weights.hidden.T
    features = width_scale * erf(preactivation)
    derivative = 2 * width_scale / np.sqrt(np.pi) * np.exp(-preactivation**2)
    residual = features @ weights.readout - model.y

    # J J^T includes both the readout and first-layer parameters.
    hidden_derivative = derivative * weights.readout
    gauss_newton = features @ features.T + (hidden_derivative @ hidden_derivative.T) * input_gram
    size = len(gauss_newton)
    top_values, top_vectors = eigh(gauss_newton, subset_by_index=(size - 2, size - 1))
    gauss_newton_second, gauss_newton_max = top_values

    # The residual Hessian is block diagonal by neuron, with one hidden and
    # one readout sub-block per neuron. Bound its spectral norm per neuron.
    signed_row_weight = residual[:, None] * (-2 * preactivation * hidden_derivative)
    hidden_block_bound = input_norm_squared * np.max(abs(signed_row_weight), axis=0)
    cross_block_norm = np.linalg.norm(scaled_inputs.T @ (residual[:, None] * derivative), axis=0)
    residual_bound = np.max(
        (hidden_block_bound + np.hypot(hidden_block_bound, 2 * cross_block_norm)) / 2
    )

    temperature = model.prior.temperature
    prior_min = temperature * min(model.prior.hidden, model.prior.readout)
    prior_max = temperature * max(model.prior.hidden, model.prior.readout)
    upper_bound = gauss_newton_max + residual_bound + prior_max
    lower_bound = gauss_newton_max - residual_bound + prior_min
    second_upper_bound = gauss_newton_second + residual_bound + prior_max

    def hessian_times(direction):
        dz = scaled_inputs @ direction.hidden.T
        dfeatures = derivative * dz
        dr = dfeatures @ weights.readout + features @ direction.readout
        dpreactivation_force = (
            dr[:, None] * hidden_derivative
            + signed_row_weight * dz
            + residual[:, None] * derivative * direction.readout
        )
        return Weights(
            dpreactivation_force.T @ scaled_inputs
            + temperature * model.prior.hidden * direction.hidden,
            dfeatures.T @ residual + features.T @ dr
            + temperature * model.prior.readout * direction.readout,
        )

    top_train_vector = top_vectors[:, -1]
    direction = Weights(
        (top_train_vector[:, None] * hidden_derivative).T @ scaled_inputs,
        features.T @ top_train_vector,
    )
    direction = scale_weights(direction, 1 / np.sqrt(weight_dot(direction, direction)))
    for _ in range(6):
        hv = hessian_times(direction)
        direction = scale_weights(hv, 1 / np.sqrt(weight_dot(hv, hv)))
    hv = hessian_times(direction)
    rayleigh = weight_dot(direction, hv)
    eigen_residual = Weights(hv.hidden - rayleigh * direction.hidden, hv.readout - rayleigh * direction.readout)
    eigen_residual_norm = np.sqrt(weight_dot(eigen_residual, eigen_residual))
    certified_upper = upper_bound
    if rayleigh > second_upper_bound:
        certified_upper = min(upper_bound, rayleigh + eigen_residual_norm**2 / (rayleigh - second_upper_bound))
    # Check the analytic Hessian-vector product against the full model gradient.
    fd_errors = {}
    for epsilon in (1e-4, 1e-5):
        positive = Weights(weights.hidden + epsilon * direction.hidden,
                           weights.readout + epsilon * direction.readout)
        negative = Weights(weights.hidden - epsilon * direction.hidden,
                           weights.readout - epsilon * direction.readout)
        hidden_positive, readout_positive = model.gradient(positive)
        hidden_negative, readout_negative = model.gradient(negative)
        fd_error = Weights(
            (hidden_positive - hidden_negative) / (2 * epsilon) - hv.hidden,
            (readout_positive - readout_negative) / (2 * epsilon) - hv.readout,
        )
        fd_errors[str(epsilon)] = np.sqrt(weight_dot(fd_error, fd_error) / weight_dot(hv, hv))
    grad_hidden, grad_readout = model.gradient(weights)
    return {
        "train_loss": float(residual @ residual / 2),
        "gradient_norm": float(np.hypot(np.linalg.norm(grad_hidden), np.linalg.norm(grad_readout))),
        "gauss_newton_lambda_max": gauss_newton_max,
        "residual_hessian_norm_upper_bound": residual_bound,
        "full_hessian_lambda_max_lower_bound": lower_bound,
        "full_hessian_lambda_max_upper_bound": upper_bound,
        "full_hessian_lambda_second_upper_bound": second_upper_bound,
        "hessian_top_rayleigh": rayleigh,
        "rayleigh_residual_norm": eigen_residual_norm,
        "rayleigh_certified_upper_bound": certified_upper,
        "hvp_relative_difference_from_centered_fd": fd_errors,
        "dt_times_upper_bound": {str(dt): dt * certified_upper for dt in (.001, .002, .005, .01)},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exploratory-endpoints", action="store_true",
                        help="read saved checkpoint0 endpoints of completed exploratory branches")
    args = parser.parse_args()
    config_path = Path("studies/01_reference_reproduction/configs/chmm_reference.json")
    dataset_path = Path("data/reference.npz")
    config = load_config(config_path)
    data = CHMM.load(dataset_path, config.data)
    model = GibbsEnergy(data.xs, data.ys, config.source)
    scaled_inputs = data.xs / np.sqrt(config.data.n0)
    input_gram = scaled_inputs @ scaled_inputs.T
    input_norm_squared = largest_eigenvalue(input_gram)
    result_root = Path(__file__).parent
    if args.exploratory_endpoints:
        checkpoints = sorted((result_root / "runs").glob("*/checkpoint0.npz"))
        output = result_root / "exploratory_endpoint_curvature.json"
    else:
        checkpoint_dir = Path("studies/01_reference_reproduction/results/formal_rho01/source")
        checkpoints = [checkpoint_dir / f"chain_{chain_id}" / "latest.npz" for chain_id in range(4)]
        output = result_root / "checkpoint_curvature_bound.json"
    states = []
    for checkpoint in checkpoints:
        with np.load(checkpoint, allow_pickle=False) as archive:
            if args.exploratory_endpoints and str(archive["status"]) != "completed":
                continue
            weights = Weights(archive["hidden"], archive["readout"])
            step = int(archive["step"])
            dt = float(archive["dt"]) if args.exploratory_endpoints else .001
            ts = float(archive["temperature"]) if args.exploratory_endpoints else config.source.temperature
        if ts != config.source.temperature:
            checked = GibbsEnergy(data.xs, data.ys, replace(config.source, temperature=ts))
        else:
            checked = model
        bound = local_bound(checked, weights, scaled_inputs, input_gram, input_norm_squared)
        states.append({
            "checkpoint_path": checkpoint.as_posix(),
            "checkpoint_sha256": sha256(checkpoint),
            "step": step,
            "dt": dt,
            "temperature": ts,
            "dt_times_certified_upper_bound": dt*bound["rayleigh_certified_upper_bound"],
            **bound,
        })
    write_json(output, {
        "dataset_sha256": sha256(dataset_path),
        "config_sha256": sha256(config_path),
        "input_gram_lambda_max": input_norm_squared,
        "states": states,
    })


if __name__ == "__main__":
    main()
