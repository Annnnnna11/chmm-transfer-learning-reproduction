"""Reference-instance diagnostic of the quenched transfer saddle and freeze limit."""

from dataclasses import replace
import json
from pathlib import Path
from time import monotonic

import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.optimize import brentq

from chmm_repro.config import load_config, sha256, write_json
from chmm_repro.data import CHMM
from chmm_repro.model import features, frozen_observables, frozen_posterior
from chmm_repro.theory import SourceAction, TransferAction, solve_points


OUTPUT = Path(__file__).resolve().parent
REFERENCE = Path("data/reference.npz")
FORMAL = Path("studies/01_reference_reproduction/results/formal_rho01")
CONFIG = Path("studies/01_reference_reproduction/configs/chmm_reference.json")
COUPLINGS = (0, 0.25, 0.5, 1, 2, 3, 5, 8, 12, 20, 40, 100, 1000, 10000, "freeze")


def source_term(source, q, gamma, hidden_precision):
    """Restore the O(n) source-kernel term of C09 at fixed source saddle."""
    gram = source.x @ source.x.T / source.x.shape[1]
    diagonal = np.diag(gram)
    a = 1 / source.prior.hidden
    coupling_fraction = 1 if gamma == "freeze" else gamma / (hidden_precision + gamma)
    da = -coupling_fraction * hidden_precision * a**2

    def kernel(scale):
        marginals = 1 + 2 * scale * diagonal
        z = 2 * scale * gram / np.sqrt(marginals[:, None] * marginals[None, :])
        return 2 / np.pi * np.arcsin(z)

    marginals = 1 + 2 * a * diagonal
    z = 2 * a * gram / np.sqrt(marginals[:, None] * marginals[None, :])
    dz = z * (1 / a - diagonal[:, None] / marginals[:, None] - diagonal[None, :] / marginals[None, :])
    delta_kernel = (2 * da / np.pi) * dz / np.sqrt(1 - z**2)
    factor = cho_factor(source.prior.temperature * np.eye(len(source.y)) + q * kernel(a), lower=True)
    alpha = cho_solve(factor, source.y)
    analytic = -q * (np.trace(cho_solve(factor, delta_kernel)) - alpha @ delta_kernel @ alpha) / source.width

    def data_action(n):
        scale = 1 / (source.prior.hidden + n * coupling_fraction * hidden_precision)
        effective = cho_factor(source.prior.temperature * np.eye(len(source.y)) + q * kernel(scale), lower=True)
        return -(2 * np.log(np.diag(effective[0])).sum() + source.y @ cho_solve(effective, source.y)) / source.width

    h = 1e-4
    finite_difference = (data_action(h) - data_action(-h)) / (2 * h)
    return {"delta_variance": da, "delta_kernel_max": np.max(np.abs(delta_kernel)),
            "omitted_action": analytic, "central_difference": finite_difference,
            "absolute_derivative_error": abs(analytic - finite_difference)}


def freeze_observable_check(data, config, source, source_state, vector):
    """Recover F19/F20 as derivatives, using a literal augmented covariance."""
    action = TransferAction(source, source_state, data.xt, data.yt, config.target, "freeze")
    q, r, c, *_ = vector
    xtest, ytest = data.x_test[:6], data.y_test[:6]
    derived, mean, variance = action.observables(vector, xtest, ytest)
    x = np.vstack([data.xt, xtest])
    y = np.concatenate([data.yt, ytest])
    gram = x @ x.T / data.xs.shape[1] / config.source.hidden
    marginal = 1 + 2 * np.diag(gram)
    kernel = 2 / np.pi * np.arcsin(2 * gram / np.sqrt(marginal[:, None] * marginal[None, :]))
    b = action.cross_source(x)
    delta = (q - r) * kernel
    shift = r * kernel - c**2 * (b.T @ cho_solve(source_state.factor, b))
    residual = y - c * b.T @ source_state.alpha
    train_precision = np.full(len(data.yt), 1 / config.target.temperature)
    delta_factor = np.linalg.cholesky(delta)

    def phi(test_precision):
        beta = np.concatenate([train_precision, np.full(len(ytest), test_precision)])
        system = np.eye(len(y)) + beta[:, None] * delta
        response = np.linalg.solve(system, np.diag(beta))
        # Sylvester's identity puts the determinant in symmetric positive-definite coordinates.
        symmetric_system = np.eye(len(y)) + delta_factor.T @ (beta[:, None] * delta_factor)
        logdet = 2 * np.log(np.diag(np.linalg.cholesky(symmetric_system))).sum()
        return logdet + np.trace(response @ shift) + residual @ response @ residual

    def action_at_readout_precision(precision):
        target = replace(config.target, readout=precision)
        return TransferAction(source, source_state, data.xt, data.yt, target, "freeze", verify=False).evaluate(vector)[0]

    h = 1e-5
    independent_loss = (phi(h) - phi(-h)) / (4 * h * len(ytest))
    ell = config.target.readout
    independent_norm = -(action_at_readout_precision(ell + h) - action_at_readout_precision(ell - h)) / (2 * h)
    return {"test_points": 6, "loss": derived["test_loss"], "loss_from_test_precision": independent_loss,
            "loss_abs_error": abs(derived["test_loss"] - independent_loss),
            "loss_mean_component": np.mean((mean - ytest)**2) / 2, "loss_variance_component": np.mean(variance) / 2,
            "readout_mean_sq": derived["readout_mean_sq"], "readout_from_derivative": independent_norm,
            "readout_abs_error": abs(derived["readout_mean_sq"] - independent_norm)}


def freeze_root_check(action, vector):
    """Eliminate five variables after solving a monotone scalar freeze equation."""
    ell = action.prior.readout
    width = action.width
    temperature = action.prior.temperature
    eigenvalues = np.linalg.eigvalsh(action.kt)
    connected = brentq(lambda s: ell * s + np.sum(s * eigenvalues / (temperature + s * eigenvalues)) / width - 1,
                        0, 1 / ell, xtol=1e-14)
    d_bar = 1 / (ell * connected)
    a_bar = 1 + action.source.bar
    readout_scale_sq = action.readout_scale**2
    factor = cho_factor(temperature * np.eye(len(action.y)) + connected * action.kt, lower=True)
    p_u = cho_solve(factor, action.u)
    p_k = cho_solve(factor, action.kt)
    p_bab = cho_solve(factor, action.b_ab)
    c_denominator = width * readout_scale_sq * a_bar * d_bar + action.u @ p_u - np.trace(p_bab)
    c = (action.y @ p_u) / c_denominator
    b_c = -action.readout_scale * c * a_bar * d_bar
    z_solved = cho_solve(factor, action.y - c * action.u)
    r_denominator = ell * d_bar**2 - np.trace(p_k @ p_k) / width
    r = (b_c**2 / a_bar + (z_solved @ action.kt @ z_solved - c**2 * np.trace(p_k @ p_bab)) / width) / r_denominator
    b_r = b_c**2 / a_bar - ell * d_bar**2 * r
    root = np.array([r + connected, r, c, b_r + d_bar - 1, b_r, b_c])
    return {"connected_q_minus_r": connected, "c_denominator": c_denominator, "r_denominator": r_denominator,
            "root": root, "root_max_abs_diff": np.max(np.abs(root - vector))}


def conditional_frozen(data, config, reference_sha):
    """F27 on unqualified source endpoints, with an independent dual verification."""
    output = []
    for chain in range(4):
        checkpoint = FORMAL / "source" / f"chain_{chain}" / "latest.npz"
        with np.load(checkpoint, allow_pickle=False) as saved:
            hidden = saved["hidden"]
            step = int(saved["step"])
            assert json.loads(str(saved["identity"]))["dataset_sha256"] == reference_sha and step == 1_450_000
        mean, covariance = frozen_posterior(data.xt, data.yt, hidden, config.target)
        result = frozen_observables(data.x_test, data.y_test, hidden, mean, covariance)
        d = features(data.xt, hidden)
        test = features(data.x_test, hidden)
        ell = config.target.readout
        cross = d @ test.T / ell
        factor = cho_factor(config.target.temperature*np.eye(len(d)) + d @ d.T / ell, lower=True)
        dual_mean = cross.T @ cho_solve(factor, data.yt)
        dual_variance = np.einsum("ij,ij->i", test, test) / ell - np.einsum(
            "ij,ij->j", cross, cho_solve(factor, cross))
        output.append({"source_chain": chain, "source_step": step, "checkpoint": str(checkpoint),
                       "checkpoint_sha256": sha256(checkpoint), "test_loss": result["test_loss"],
                       "readout_mean_sq": result["readout_mean_sq"],
                       "primal_dual_mean_max_error": np.max(np.abs(dual_mean - result["prediction_mean"])),
                       "primal_dual_variance_max_error": np.max(np.abs(dual_variance - result["prediction_variance"]))})
    return output


def main():
    start = monotonic()
    original = load_config(CONFIG)
    config = replace(original, couplings=COUPLINGS)
    reference_sha = sha256(REFERENCE)
    with (FORMAL / "manifest.json").open() as stream:
        identity = json.load(stream)["identity"]
    assert reference_sha == identity["data_sha256"] and sha256(CONFIG) == identity["config_sha256"]
    data = CHMM.load(REFERENCE, config.data)
    report, predictions = solve_points(data, config)
    source = SourceAction(data.xs, data.ys, config.width, config.source)
    source_state = source.solve()
    freeze = TransferAction(source, source_state, data.xt, data.yt, config.target, "freeze")
    freeze_mean, freeze_variance = predictions["freeze"]
    for point in report["points"]:
        gamma = point["gamma"]
        if point["status"] != "accepted":
            continue
        action = TransferAction(source, source_state, data.xt, data.yt, config.target, gamma, verify=False)
        mean, variance = predictions[str(gamma)]
        point.update({"scales": action.scales, "squared_bias_term": np.mean((mean - data.y_test)**2) / 2,
                      "variance_term": np.mean(variance) / 2,
                      "K_t_freeze_max_abs_diff": np.max(np.abs(action.kt - freeze.kt)),
                      "K_tt_freeze_max_abs_diff": np.max(np.abs(action.ktt - freeze.ktt)),
                      "K_st_freeze_max_abs_diff": np.max(np.abs(action.b - freeze.b)),
                      "mean_freeze_rms_diff": np.sqrt(np.mean((mean - freeze_mean)**2)),
                      "variance_freeze_rms_diff": np.sqrt(np.mean((variance - freeze_variance)**2))})
    with (FORMAL / "theory.json").open() as stream:
        historical = json.load(stream)["points"]
    prior_comparison = []
    for old in historical:
        new = next(point for point in report["points"] if point["gamma"] == old["gamma"])
        prior_comparison.append({"gamma": old["gamma"], "absolute_loss_difference": abs(new["test_loss"] - old["test_loss"]),
                                 "root_max_absolute_difference": np.max(np.abs(np.array(new["root"]) - old["root"]))})
    write_json(OUTPUT / "theory_diagnostic.json", {
        "classification": "Diagnostic Only", "data_sha256": reference_sha, "config_sha256": sha256(CONFIG),
        "theory_sha256": sha256("chmm_repro/theory.py"), **report, "formal_theory_comparison": prior_comparison,
        "r06_omitted_source_action": {str(g): source_term(source, source_state.q, g, config.target.hidden)
                                      for g in (0, 1, 10000, "freeze")},
        "freeze_normalization_checks": freeze_observable_check(data, config, source, source_state, report["points"][-1]["root"]),
        "freeze_scalar_root_check": freeze_root_check(freeze, report["points"][-1]["root"]),
        "conditional_frozen_on_unqualified_source_endpoints": conditional_frozen(data, config, reference_sha),
        "wall_seconds": monotonic() - start,
    })


if __name__ == "__main__":
    main()
