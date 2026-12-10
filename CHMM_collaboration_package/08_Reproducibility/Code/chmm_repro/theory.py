"""Float64 replica-symmetric CHMM solver. This module has no sampler dependency."""
from dataclasses import dataclass

import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.optimize import brentq, least_squares, root


def gram(a, b):
    if a.ndim != 2 or b.ndim != 2 or a.shape[1] != b.shape[1] or a.shape[1] == 0:
        raise ValueError("Gram inputs must share a nonzero input dimension")
    return np.asarray(a, dtype=np.float64) @ np.asarray(b, dtype=np.float64).T / a.shape[1]


def row_variance(x):
    return np.einsum("ij,ij->i", x, x) / x.shape[1]


def covariance_scales(lambda_s, lambda_t, gamma):
    """F10. Order is source, same-target, cross-task, cross-replica."""
    source_variance = 1 / lambda_s
    if gamma == "freeze":
        return (source_variance,) * 4
    if not np.isfinite(gamma) or gamma < 0:
        raise ValueError("invalid coupling")
    precision = lambda_t + gamma
    shared = gamma / precision
    return (source_variance, 1 / precision + shared**2 * source_variance,
            shared * source_variance, shared**2 * source_variance)


def erf_kernel(cross, variance_a, variance_b):
    """F11, with separate marginal variances even on cross-replica diagonal."""
    pair_variance = variance_a[:, None] * variance_b[None, :]
    if (not np.isfinite(cross).all() or not np.isfinite(pair_variance).all()
            or np.any(variance_a < 0) or np.any(variance_b < 0)
            or np.any(cross**2 - pair_variance > 1e-12 * np.maximum(1, pair_variance))):
        raise ValueError("illegal Gaussian covariance")
    argument = 2 * cross / np.sqrt((1 + 2 * variance_a[:, None]) * (1 + 2 * variance_b[None, :]))
    if np.max(np.abs(argument), initial=0) > 1 + 1e-12:
        raise ValueError("illegal erf kernel argument")
    return 2 / np.pi * np.arcsin(np.clip(argument, -1, 1))


def _psd(matrix, name):
    if not np.isfinite(matrix).all():
        raise ValueError(f"{name} is nonfinite")
    error = np.max(np.abs(matrix - matrix.T), initial=0)
    if error > 1e-12 * max(1, np.max(abs(matrix), initial=0)):
        raise ValueError(f"{name} is not symmetric")
    eigenvalues = np.linalg.eigvalsh(matrix)
    if eigenvalues[0] < -1e-10 * max(1, eigenvalues[-1]):
        raise ValueError(f"{name} is not PSD: min eigenvalue {eigenvalues[0]}")
    return float(eigenvalues[0])


def trace_product(a, b):
    return np.einsum("ij,ji->", a, b)


def _logdet(factor):
    return 2 * np.log(np.diag(factor[0])).sum()


@dataclass
class SourceState:
    q: float
    bar: float
    factor: tuple
    alpha: np.ndarray
    diagnostics: dict


class SourceAction:
    """F16, source order parameters do not depend on any target inputs."""
    def __init__(self, x, y, width, prior):
        self.x, self.y, self.width, self.prior = x, y, width, prior
        cov = gram(x, x) / prior.hidden
        self.ks = erf_kernel(cov, np.diag(cov), np.diag(cov))
        self.kernel_min_eig = _psd(self.ks, "K_s")

    def evaluate(self, q, bar):
        if q <= 0 or bar <= -1:
            raise ValueError("source q and 1+bar must be positive")
        factor = cho_factor(self.prior.temperature * np.eye(len(self.y)) + q * self.ks, lower=True)
        alpha = cho_solve(factor, self.y)
        terms = np.trace(cho_solve(factor, self.ks)) - alpha @ self.ks @ alpha
        ell = self.prior.readout
        lhs = np.array([ell * bar, ell * q])
        rhs = np.array([terms / self.width, 1 / (1 + bar)])
        action = (ell*q*bar - np.log1p(bar)
                  - (_logdet(factor) - len(self.y)*np.log(self.prior.temperature) + self.y@alpha)/self.width
                  - self.x.shape[1]*np.log(self.prior.hidden) - np.log(ell))
        return float(action), lhs, rhs, factor, alpha

    def solve(self, tolerance=1e-10):
        ell = self.prior.readout

        def residual(q):
            bar = 1/(ell*q) - 1
            _, lhs, rhs, _, _ = self.evaluate(q, bar)
            return lhs[0] - rhs[0]

        # Check a broad positive interval around the prior solution. If several
        # roots are found, retain them and require a branch decision.
        scan = np.geomspace(1e-5 / ell, 1e5 / ell, 81)
        values = [residual(q) for q in scan]
        roots = []
        for lo, hi, left, right in zip(scan[:-1], scan[1:], values[:-1], values[1:]):
            if left == 0 or np.signbit(left) != np.signbit(right):
                q = brentq(residual, lo, hi, xtol=1e-14)
                if not any(np.isclose(q, other, rtol=1e-8, atol=1e-10) for other in roots):
                    roots.append(q)
        if len(roots) != 1:
            raise ValueError(f"source root was not unique on the checked positive intervals: {roots}")
        q = roots[0]
        bar = 1/(ell*q) - 1
        action, lhs, rhs, factor, alpha = self.evaluate(q, bar)
        scaled = scaled_norm(lhs, rhs)
        if scaled > tolerance:
            raise ValueError(f"source residual {scaled} exceeds {tolerance}")
        return SourceState(q, bar, factor, alpha, {
            "q": q, "bar": bar, "action": action, "residual": (lhs-rhs).tolist(), "scaled_residual": scaled,
            "kernel_min_eigenvalue": self.kernel_min_eig, "roots_in_checked_intervals": roots,
            "source_q_scan_bounds": [float(scan[0]), float(scan[-1])],
        })


def scaled_norm(lhs, rhs):
    return float(np.max(abs(lhs-rhs) / np.maximum(1, np.maximum(abs(lhs), abs(rhs)))))


class TransferAction:
    """F12 and F15–F20. SM(66) is evaluated with the corrected linear term."""
    def __init__(self, source_action, source_state, xt, yt, prior, gamma, verify=True):
        self.source_action, self.source = source_action, source_state
        self.x, self.y, self.prior, self.gamma = xt, yt, prior, gamma
        self.width = source_action.width
        self.scales = covariance_scales(source_action.prior.hidden, prior.hidden, gamma)
        self.vs = self.scales[0] * row_variance(source_action.x)
        self.vt = self.scales[1] * row_variance(xt)
        self.kt, self.ktt = self.target_kernels(xt)
        self.b = self.cross_source(xt)
        self.source_b = cho_solve(self.source.factor, self.b)
        self.b_ab = self.b.T @ self.source_b
        self.u = self.b.T @ self.source.alpha
        self.readout_scale = np.sqrt(self.source_action.prior.readout * prior.readout)
        self.kernel_checks = {}
        if verify:
            self.kernel_checks = {
                "K_t": _psd(self.kt, "K_t"), "K_tt": _psd(self.ktt, "K_tt"),
                "K_t_minus_K_tt": _psd(self.kt-self.ktt, "K_t-K_tt"),
                "source_target_block": _psd(np.block([[source_action.ks, self.b], [self.b.T, self.kt]]),
                                           "source-target block"),
            }

    def target_kernels(self, other):
        other_v = self.scales[1] * row_variance(other)
        cov = gram(self.x, other)
        return (erf_kernel(self.scales[1]*cov, self.vt, other_v),
                erf_kernel(self.scales[3]*cov, self.vt, other_v))

    def cross_source(self, other):
        return erf_kernel(self.scales[2]*gram(self.source_action.x, other),
                          self.vs, self.scales[1]*row_variance(other))

    def evaluate(self, vector, calculate_action=True):
        q, r, c, bt, br, bc = vector
        a_b, d_b = 1 + self.source.bar, 1 + bt - br
        if d_b <= 0 or not np.isfinite(vector).all():
            raise ValueError("target conjugate determinant must be positive")
        delta = q*self.kt-r*self.ktt
        factor = cho_factor(self.prior.temperature * np.eye(len(self.y)) + delta, lower=True)
        z, covariance_shift = self.y - c*self.u, r*self.ktt - c*c*self.b_ab
        pz = cho_solve(factor, z)
        p_kt = cho_solve(factor, self.kt)
        p_ktt = cho_solve(factor, self.ktt)
        p_shift = r*p_ktt-c*c*cho_solve(factor, self.b_ab)
        ell, scale = self.prior.readout, self.readout_scale
        temp = (br-bc*bc/a_b) / d_b**2
        v_kt = trace_product(p_shift, p_kt) + pz@self.kt@pz
        v_ktt = trace_product(p_shift, p_ktt) + pz@self.ktt@pz
        lhs = np.array([scale*c, ell*q, ell*r, scale*bc, ell*bt, ell*br])
        rhs = np.array([
            -bc/(a_b*d_b), 1/d_b-temp, -temp,
            (-c*np.trace(cho_solve(factor, self.b_ab)) - self.u@pz)/self.width,
            (np.trace(p_kt)-v_kt)/self.width, -v_ktt/self.width,
        ])
        action = None
        if calculate_action:
            phi = (_logdet(factor) - len(self.y)*np.log(self.prior.temperature)
                   + np.trace(p_shift) + z@pz)
            entropy = 2*scale*bc*c + ell*(bt*q-br*r) - np.log(d_b) - (br-bc*bc/a_b)/d_b
            lambda_s = self.source_action.prior.hidden
            lambda_t = self.prior.hidden
            if self.gamma == "freeze":
                # Subtract the divergent parameter-independent d*log(λt1+γ) before taking the limit.
                constant = self.x.shape[1] * lambda_t / lambda_s + np.log(ell)
            else:
                precision = lambda_t + self.gamma
                constant = self.x.shape[1]*(np.log(precision) + (self.gamma/precision)*lambda_t/lambda_s) + np.log(ell)
            action = float(entropy - constant - phi/self.width)
        return action, lhs, rhs, factor, covariance_shift

    def norm(self, vector):
        q, r, c, bt, br, bc = vector
        ell = self.prior.readout
        mean = 1/ell + r*br - q*bt - np.sqrt(self.source_action.prior.readout/ell)*c*bc
        return float(mean)

    def observables(self, vector, x_test, y_test, batch_size=128):
        q, r, c, *_ = vector
        _, _, _, factor, covariance_shift = self.evaluate(vector, calculate_action=False)
        m, v = [], []
        for start in range(0, len(y_test), batch_size):
            current = x_test[start:start+batch_size]
            kt, ktt = self.target_kernels(current)
            delta = q*kt-r*ktt
            inverse_delta = cho_solve(factor, delta)
            b_test = self.cross_source(current)
            source_projection = b_test - self.b @ inverse_delta
            m.append(inverse_delta.T@self.y + c*source_projection.T@self.source.alpha)
            variance_test = self.scales[1] * row_variance(current)
            own_t = 2/np.pi*np.arcsin(2*variance_test/(1+2*variance_test))
            own_tt = 2/np.pi*np.arcsin(2*self.scales[3]*row_variance(current)/(1+2*variance_test))
            # J^T R_e J accumulated in diagonal blocks, with b projection combined before solving.
            trace_shift = (r*own_tt - 2*r*np.einsum("ij,ij->j", ktt, inverse_delta)
                           + r*np.einsum("ij,ij->j", inverse_delta, self.ktt@inverse_delta)
                           - c*c*np.einsum("ij,ij->j", source_projection,
                                          cho_solve(self.source.factor, source_projection)))
            v.append(q*own_t - r*own_tt - np.einsum("ij,ij->j", delta, inverse_delta) + trace_shift)
        mean, variance = np.concatenate(m), np.concatenate(v)
        norm = self.norm(vector)
        delta_train_min = _psd(q*self.kt - r*self.ktt, "connected train kernel")
        if not np.isfinite(variance).all() or np.min(variance) < -1e-10 * max(1, np.max(abs(variance))):
            raise ValueError(f"negative or invalid predictive variance: {np.min(variance)}")
        test_loss = float(np.mean((mean-y_test)**2 + variance) / 2)
        if not np.isfinite(test_loss+norm) or test_loss < 0 or norm < 0:
            raise ValueError("negative or invalid loss or readout norm")
        return {"test_loss": test_loss, "readout_mean_sq": norm, "readout_sq_norm": norm*self.width,
                "readout_scaled_sq": self.prior.readout*norm, "variance_min": float(np.min(variance)),
                "connected_kernel_min_eig": delta_train_min}, mean, variance

    def physical(self, vector):
        q, r, c, *_ = vector
        if q <= r or r < -1e-10 or c*c > self.source.q*q + 1e-10 or self.norm(vector) < 0:
            raise ValueError("target order parameters violate diagonal/overlap/norm constraints")
        _psd(q*self.kt-r*self.ktt, "connected train kernel")

    def solve(self, seed, tolerance):
        def equation(vector):
            _, lhs, rhs, _, _ = self.evaluate(vector, calculate_action=False)
            return lhs - rhs

        def physical_coordinates(parameters):
            log_connected, r, c, log_det, br, bc = parameters
            return np.array([r + np.exp(log_connected), r, c, np.exp(log_det) + br - 1, br, bc])

        q, r, c, bt, br, bc = seed
        transformed = [np.log(max(q-r, 1e-10)), max(r, 0), c, np.log(max(1+bt-br, 1e-10)), br, bc]
        try:
            candidate = root(equation, seed, method="hybr", options={"xtol": 1e-11, "maxfev": 160})
            vector = candidate.x
            if np.max(abs(equation(vector))) > tolerance:
                raise ValueError(str(candidate.message))
            solver = "hybr"
        except (ValueError, np.linalg.LinAlgError, FloatingPointError):
            # Bound the coordinates representing positive matrix scales during
            # trials. Still solve the original six stationarity equations.
            bounds = ([-25, 0, -np.inf, -25, -np.inf, -np.inf],
                      [25, np.inf, np.inf, 25, np.inf, np.inf])
            candidate = least_squares(lambda z: equation(physical_coordinates(z)), transformed, bounds=bounds,
                                      xtol=1e-13, ftol=1e-13, gtol=1e-13, max_nfev=240)
            vector = physical_coordinates(candidate.x)
            solver = "bounded_residual_root"
        action, lhs, rhs, _, _ = self.evaluate(vector)
        residual = scaled_norm(lhs, rhs)
        if residual > tolerance:
            raise ValueError(f"root solver: {candidate.message}; scaled residual {residual:.3g}")
        self.physical(vector)
        if self.gamma == 0 and max(abs(vector[[1, 2, 4, 5]])) > 1e-10:
            raise ValueError("nonzero transfer overlaps at gamma=0")
        return vector, {"solver": solver, "residual": (lhs-rhs).tolist(), "scaled_residual": residual,
                             "action": action, "function_evaluations": int(candidate.nfev)}


def solve_points(data, config, tolerance=1e-8):
    """Bidirectional continuation, finite bridge points and retained multi-start outcomes."""
    source = SourceAction(data.xs, data.ys, config.width, config.source)
    source_state = source.solve(min(tolerance, 1e-10))
    uncoupled = SourceAction(data.xt, data.yt, config.width, config.target).solve(min(tolerance, 1e-10))
    baseline = np.array([uncoupled.q, 0., 0., uncoupled.bar, 0., 0.])
    # Bridges support continuation only; their results remain in the attempt log.
    requested = list(config.couplings)
    finite = [float(g) for g in requested if g != "freeze"]
    nodes = sorted(set(finite + [.5*(a+b) for a, b in zip(finite[:-1], finite[1:])]))
    if requested[-1] == "freeze":
        last = nodes[-1]
        lam = config.target.hidden
        fraction = last / (last + lam)
        for progress in (.5, .8, .95):
            interpolated = fraction + progress*(1 - fraction)
            nodes.append(lam * interpolated/(1-interpolated))
        nodes.append("freeze")
    models, attempts, roots = {}, [], {}

    def attempt(gamma, seed, method, threshold=tolerance):
        try:
            if gamma not in models:
                models[gamma] = TransferAction(source, source_state, data.xt, data.yt, config.target, gamma)
            model = models[gamma]
            vector, detail = model.solve(seed, threshold)
            # Check every requested candidate, including branches not selected.
            if gamma in requested:
                model.observables(vector, data.x_test, data.y_test)
        except (ValueError, RuntimeError, np.linalg.LinAlgError, FloatingPointError) as error:
            attempts.append({"gamma": gamma, "method": method, "seed": seed.tolist(), "error": str(error)})
            return None
        log = {"gamma": gamma, "method": method, "seed": seed.tolist(), "root": vector.tolist(), **detail}
        attempts.append(log)
        if gamma in requested:
            group = roots.setdefault(gamma, [])
            if not any(np.allclose(vector, found, atol=1e-9, rtol=1e-7) for found in group):
                group.append(vector)
        return vector

    forward, backward = {}, {}
    for direction, path, initial, found in (
        ("forward", nodes, baseline, forward), ("backward", list(reversed(nodes)), None, backward),
    ):
        seed = initial if initial is not None else forward.get(nodes[-1], baseline)
        for gamma in path:
            vector = attempt(gamma, seed, direction)
            if vector is None and not np.array_equal(seed, baseline):
                vector = attempt(gamma, baseline, f"{direction}_restart")
            if vector is not None:
                found[gamma] = vector
                seed = vector

    points, predictions = [], {}
    for gamma in requested:
        for scale in (.8, 1.2):
            seed = baseline.copy()
            seed[0] *= scale
            seed[[1, 2, 4, 5]] = (.04, .03, -.02, .02) if scale > 1 else (.02, -.03, -.01, -.02)
            attempt(gamma, seed, f"multi_start_{scale}")
        candidates = roots.get(gamma, [])
        confirmed = (
            len(candidates) == 1 and gamma in forward and gamma in backward
            and np.allclose(forward[gamma], backward[gamma], rtol=1e-7, atol=1e-9)
        )
        tightened = attempt(gamma, candidates[0], "tolerance_check", min(tolerance, 1e-10)) if confirmed else None
        confirmed = confirmed and tightened is not None and len(roots[gamma]) == 1
        point = {"gamma": gamma, "status": ("accepted" if confirmed else
                 "ambiguous" if candidates else "failed"), "candidates": [v.tolist() for v in roots.get(gamma, [])]}
        if confirmed:
            values, mean, variance = models[gamma].observables(tightened, data.x_test, data.y_test)
            predictions[str(gamma)] = (mean, variance)
            point.update(values, root=tightened.tolist(), kernel_checks=models[gamma].kernel_checks)
        points.append(point)
    return {"source": source_state.diagnostics, "points": points, "attempts": attempts}, predictions
