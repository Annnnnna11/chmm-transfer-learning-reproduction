"""Independent diagnostics for the saved reference theory, run from the project root."""
import argparse
import csv
from dataclasses import replace
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from numpy.polynomial.hermite import hermgauss
from scipy.linalg import cho_factor, cho_solve, eigvalsh, svd
from scipy.special import erf

from chmm_repro.config import load_config, sha256, write_json
from chmm_repro.data import CHMM
from chmm_repro.theory import SourceAction, SourceState, TransferAction, solve_points

OUT = Path("studies/02_theory_and_sensitivity/results/theory_audit_rho01")
CONFIG = Path("studies/01_reference_reproduction/configs/chmm_reference.json")
DATA = Path("data/reference.npz")
FORMAL = Path("studies/01_reference_reproduction/results/formal_rho01")
GAMMAS = (0, .25, .5, 1, 2, 5, 10, 20, 50, 100, "freeze")


def spectrum(matrix):
    symmetric = (matrix + matrix.T) / 2
    eig = eigvalsh(symmetric, check_finite=False)
    return {"dimension": len(eig), "min": eig[0], "max": eig[-1],
            "mean_diagonal": np.mean(np.diag(matrix)),
            "symmetry_max_error": np.max(abs(matrix - matrix.T)),
            "numerical_rank": np.count_nonzero(eig > 1e-10 * max(1, eig[-1]))}


def cov_kernel(left, right, cross, variance_left, variance_right):
    dot = left @ right.T / left.shape[1]
    a = variance_left * np.mean(left * left, axis=1)
    b = variance_right * np.mean(right * right, axis=1)
    return (2 / np.pi) * np.arcsin((2 * cross * dot) / np.sqrt(np.outer(1 + 2*a, 1 + 2*b)))


def gaussian_precision(source, target, gamma, n):
    matrix = np.eye(n+1) * (target + gamma)
    matrix[0, 0] = source + n*gamma
    matrix[0, 1:] = matrix[1:, 0] = -gamma
    return matrix


def kernel_quadrature(model):
    nodes, weights = hermgauss(72)
    z, residual = np.sqrt(2)*nodes[:, None], np.sqrt(2)*nodes[None, :]
    weight = np.outer(weights, weights)/np.pi
    s, t, st, tt = model.scales
    xs, xt = model.source_action.x, model.x
    d = xt.shape[1]
    # Include the same target pattern in distinct replicas and a cross-task pair.
    cases = ((t*(xt[0]@xt[0])/d, t*(xt[0]@xt[0])/d, tt*(xt[0]@xt[0])/d, model.ktt[0, 0]),
             (s*(xs[0]@xs[0])/d, t*(xt[0]@xt[0])/d, st*(xs[0]@xt[0])/d, model.b[0, 0]),
             (t*(xt[0]@xt[0])/d, t*(xt[1]@xt[1])/d, t*(xt[0]@xt[1])/d, model.kt[0, 1]))
    return [float(abs(np.sum(weight * erf(np.sqrt(a)*z) *
                              erf(c/np.sqrt(a)*z+np.sqrt(max(0, b-c*c/a))*residual)) - expected))
            for a, b, c, expected in cases]


def reference_matrices(model, vector):
    q, r, c, bt, br, bc = vector
    ks, kt, ktt, b = model.source_action.ks, model.kt, model.ktt, model.b
    s, t, st, tt = model.scales
    prior = np.array([[s, st, st], [st, t, tt], [st, tt, t]])
    readout = np.array([[model.source.q, c, c], [c, q, r], [c, r, q]])
    conjugate = np.array([[1+model.source.bar, bc, bc], [bc, 1+bt, br], [bc, br, 1+bt]])
    delta = q*kt-r*ktt
    d = model.prior.temperature*np.eye(len(kt)) + delta
    cov_source = model.source_action.prior.temperature*np.eye(len(ks)) + model.source.q*ks
    R = r*ktt-c*c*b.T@np.linalg.solve(cov_source, b)
    raw = np.block([[ks, b, b], [b.T, kt, ktt], [b.T, ktt, kt]])
    ren = np.block([[model.source.q*ks, c*b, c*b], [c*b.T, q*kt, r*ktt], [c*b.T, r*ktt, q*kt]])
    return {name: spectrum(matrix) for name, matrix in {
        "preactivation_replica_scales": prior, "readout_overlap_two_target_replicas": readout,
        "conjugate_two_target_replicas": conjugate, "K_s": ks, "K_t":kt, "K_tt":ktt,
        "K_t_minus_K_tt":kt-ktt, "joint_kernel_two_target_replicas": raw,
        "joint_renormalized_kernel_two_target_replicas": ren, "Sigma_s": cov_source,
        "Delta":delta, "D":d, "R":R}.items()} | {
            "K_st": {"shape": b.shape, "frobenius": np.linalg.norm(b),
                     "spectral_norm": svd(b, compute_uv=False, check_finite=False)[0],
                     "min_entry": np.min(b), "max_entry": np.max(b)},
            "quadrature_absolute_errors": kernel_quadrature(model),
            "scales": model.scales, "q_minus_r": q-r, "d_b": 1+bt-br,
            "r_minus_c_sq_over_qs": r-c*c/model.source.q}


def data_term(model, vector, xx, yy):
    q, r, c, *_ = vector
    s, t, st, tt = model.scales
    x = np.vstack([model.x, xx])
    xs, ys = model.source_action.x, model.source_action.y
    ks = cov_kernel(xs, xs, s, s, s)
    b = cov_kernel(xs, x, st, s, t)
    ktt = cov_kernel(x, x, tt, t, t)
    delta = q*cov_kernel(x, x, t, t, t)-r*ktt
    cov_source = model.source_action.prior.temperature*np.eye(len(xs))+model.source.q*ks
    rhs = np.linalg.solve(cov_source, np.column_stack([ys, b]))
    offset = b.T @ rhs[:, 0]
    R = r*ktt-c*c*b.T@rhs[:, 1:]
    y = np.r_[model.y, yy]
    n = len(model.y)
    D = model.prior.temperature*np.eye(n)+delta[:n, :n]
    projector = np.linalg.solve(D, delta[:n, n:])
    J = np.vstack([-projector, np.eye(len(yy))])
    m = projector.T @ model.y + c*J.T@offset
    vc = np.diag(delta[n:, n:]-delta[n:, :n]@projector)
    vr = np.einsum("ij,ij->j", J, R@J)
    z = y-c*offset

    def phi(beta_test):
        weights = np.r_[np.full(n, 1/model.prior.temperature), np.full(len(yy), beta_test)]
        M = np.eye(len(x)) + weights[:, None]*delta
        H = np.linalg.solve(M, np.diag(weights))
        sign, logdet = np.linalg.slogdet(M)
        assert sign == 1
        return logdet + np.sum(H*R.T) + z@H@z

    step = 2e-5
    by_derivative = (phi(step)-phi(-step))/(4*step*len(yy))
    h = np.mean((m-yy)**2+vc+vr)/2
    return h, m, vc, vr, by_derivative


def variance_components(model, vector, data, prediction):
    _, _, _, factor, _ = model.evaluate(vector, calculate_action=False)
    q,r = vector[:2]
    target_scale, replica_scale = model.scales[1], model.scales[3]
    variance = prediction[1]
    blocks = []
    for x in np.array_split(data.x_test, 40):
        kt, ktt = model.target_kernels(x)
        D_cross = q*kt-r*ktt
        a = np.mean(x*x, axis=1)
        test_diag = (2/np.pi)*(q*np.arcsin(2*target_scale*a/(1+2*target_scale*a))
                               -r*np.arcsin(2*replica_scale*a/(1+2*target_scale*a)))
        blocks.append(test_diag - np.einsum("ij,ij->j", D_cross, cho_solve(factor, D_cross)))
    connected = np.concatenate(blocks)
    return {"mean_squared_error_half": np.mean((prediction[0]-data.y_test)**2)/2,
            "variance_half": np.mean(variance)/2,
            "connected_variance_half": np.mean(connected)/2,
            "source_and_cross_replica_variance_half": np.mean(variance-connected)/2,
            "predictive_variance_max": np.max(variance)}


def finite_gradient(function, at, step=1e-5):
    return np.array([(function(at+direction*step)-function(at-direction*step))/(2*step)
                     for direction in np.eye(len(at))])


def action_checks(model, vector):
    # Use a nonstationary point so a derivative test cannot pass by comparing two zeros.
    at = vector + np.array([.025, .008, .012, .008, -.005, .007])
    _, lhs, rhs, factor, _ = model.evaluate(at)
    expected = (lhs-rhs)[[4, 5, 3, 1, 2, 0]] * [1, -1, 2, 1, -1, 2]
    numeric = finite_gradient(lambda x: model.evaluate(x)[0], at)
    q_s, b_s = model.source.q, model.source.bar
    sr = model.source_action
    sp = np.array([q_s*1.03, b_s+.01])
    _, sl, sh, *_ = sr.evaluate(*sp)
    source_error = np.max(abs(finite_gradient(lambda v: sr.evaluate(*v)[0], sp)-(sl-sh)))
    step = 1e-5
    prior = model.prior
    def action_with_readout(precision):
        test = TransferAction(sr, model.source, model.x, model.y,
                              replace(prior, readout=precision), model.gamma, verify=False)
        return test.evaluate(vector)[0]
    norm_fd = -(action_with_readout(prior.readout+step)-action_with_readout(prior.readout-step))/(2*step)
    _,_,_,D,_ = model.evaluate(vector, calculate_action=False)
    literal_66 = (1-vector[2])*(model.u@cho_solve(D, model.y))/model.width
    return {"source_gradient_max_error": source_error, "target_gradient_max_error": np.max(abs(numeric-expected)),
            "readout_envelope_absolute_error": abs(norm_fd-model.norm(vector)),
            "literal_sm66_lhs_minus_rhs_scaled_by_width_at_project_root": literal_66}


def source_correction(model, vector):
    """Real-n Schur expansion, including the source covariance change at O(n)."""
    gamma = model.gamma
    source_prior = model.source_action.prior
    s, t = source_prior.hidden, model.prior.hidden
    kappa = 1. if gamma == "freeze" else gamma/(t+gamma)
    a = kappa*t
    scale0 = 1/s
    xs, ys = model.source_action.x, model.source_action.y
    qs = model.source.q
    ks = cov_kernel(xs, xs, scale0, scale0, scale0)
    C = xs @ xs.T / xs.shape[1]
    diagonal = C.diagonal()
    u = 2*scale0*C/np.sqrt(np.outer(1+2*scale0*diagonal, 1+2*scale0*diagonal))
    dlog = diagonal/(1+2*scale0*diagonal)
    dk = -(a/s**2)*(2/np.pi)*u*(1/scale0-dlog[:,None]-dlog[None,:])/np.sqrt(1-u*u)
    S = source_prior.temperature*np.eye(len(xs))+qs*ks
    factor = cho_factor(S)
    alpha = cho_solve(factor, ys)
    logdet_contribution = qs*np.trace(cho_solve(factor, dk))
    quadratic_contribution = -qs*(alpha@dk@alpha)
    expected = -(logdet_contribution+quadratic_contribution)/model.width
    shift = 1e-4
    def source_data(n):
        phi = 1/(s+n*a)
        kn = cov_kernel(xs, xs, phi, phi, phi)
        factor_n = cho_factor(source_prior.temperature*np.eye(len(xs))+qs*kn)
        return 2*np.sum(np.log(np.diag(factor_n[0])))+ys@cho_solve(factor_n,ys)
    fd = -(source_data(shift)-source_data(-shift))/(2*shift*model.width)

    # A source and target subset keeps the joint Schur verification small.
    # Source-only n-variation is compared while both calculations share the same target blocks.
    # n is analytically continued through its two eigenspaces of replica index.
    xx, y0, xt, yt = xs[:48], ys[:48], model.x[:24], model.y[:24]
    def phi(n, v, move_source):
        q,r,c = v[:3]
        s_n = 1/(s+n*a)
        vt = (0. if gamma == "freeze" else 1/(t+gamma))+kappa*kappa*s_n
        B = c*cov_kernel(xx,xt,kappa*s_n,s_n,vt)
        Kt, Ktt = cov_kernel(xt,xt,vt,vt,vt), cov_kernel(xt,xt,kappa*kappa*s_n,vt,vt)
        k_scale = s_n if move_source else scale0
        A = source_prior.temperature*np.eye(len(xx))+qs*cov_kernel(xx,xx,k_scale,k_scale,k_scale)
        D = model.prior.temperature*np.eye(len(xt))+q*Kt-r*Ktt
        solve = np.linalg.solve(A, np.column_stack([y0, B]))
        joint = D+n*(r*Ktt-B.T@solve[:,1:])
        z = yt-B.T@solve[:,0]
        return np.linalg.slogdet(A)[1]+(n-1)*np.linalg.slogdet(D)[1]+np.linalg.slogdet(joint)[1] + y0@solve[:,0]+n*z@np.linalg.solve(joint,z)
    differences = []
    for n in (1e-2, 1e-3, 1e-4):
        contributions = []
        for v in (vector, vector + [.12, .04, -.02, 0, 0, 0]):
            centered = (phi(n,v,True)-phi(n,v,False)-phi(-n,v,True)+phi(-n,v,False))/(2*n)
            contributions.append(-centered/model.width)
        differences.append({"n": n, "source_action_contribution_at_two_target_vectors": contributions})
    hterm = a/s
    normalized_logdet_fd = (np.log1p(shift*hterm)-np.log1p(-shift*hterm))/(2*shift)
    def source_action_with_hidden(precision):
        action = SourceAction(xs,ys,model.width,replace(source_prior,hidden=precision))
        return action.evaluate(qs,model.source.bar)[0]
    source_precision_derivative = (source_action_with_hidden(s+shift)-source_action_with_hidden(s-shift))/(2*shift)
    gamma_source_penalty = expected-xs.shape[1]*hterm
    assert abs(gamma_source_penalty-a*source_precision_derivative) < 1e-5
    determinant = []
    if gamma != "freeze":
        ell = t+gamma
        for n in (1, 2, 4):
            A = gaussian_precision(s,t,gamma,n)
            M = np.linalg.inv(A)
            exp = np.full((n+1,n+1), kappa*kappa/(s+n*a))
            exp[0,0] = 1/(s+n*a)
            exp[0,1:] = exp[1:,0] = kappa/(s+n*a)
            exp[1:,1:] += np.eye(n)/ell
            determinant.append({"n":n, "inverse_max_error":np.max(abs(M-exp)),
                                "logdet_absolute_error":abs(np.linalg.slogdet(A)[1]-(n*np.log(ell)+np.log(s+n*a)))})
    return {"action_source_correction":expected,"source_correction_finite_difference":fd,
            "max_inverse_ordering_commutator":np.max(abs(cho_solve(factor,dk)-cho_solve(factor,dk).T)),
            "normalized_hidden_logdet_coefficient_per_input":hterm,
            "normalized_hidden_logdet_coefficient_fd":normalized_logdet_fd,
            "combined_gamma_dependent_source_term":gamma_source_penalty,
            "combined_term_from_source_hidden_precision_derivative":a*source_precision_derivative,
            "integer_replica_precision_checks":determinant,
            "separate_target_vectors_schur_test":differences}


def conditional_freeze(data, config):
    path = FORMAL/"source/chain_0/latest.npz"
    if not path.is_file():
        previous = OUT/"independent_checks.json"
        archived = json.loads(previous.read_text(encoding="utf-8")).get("fixed_source_f27") if previous.exists() else None
        return {**(archived or {}), "execution": "archived only; local formal checkpoint required to recompute"}
    with np.load(path,allow_pickle=False) as saved:
        w, step = saved["hidden"], int(saved["step"])
    n, d = w.shape
    A = erf(data.xt@w.T/np.sqrt(d))/np.sqrt(n)
    At = erf(data.x_test@w.T/np.sqrt(d))/np.sqrt(n)
    prior, T = config.target.readout, config.target.temperature
    H = A.T@A/T+prior*np.eye(n)
    C = cho_solve(cho_factor(H), np.eye(n))
    m = C@A.T@data.yt/T
    u, s, vh = svd(A, full_matrices=False)
    eig = s*s/T
    m_svd = vh.T@((s/T)/(prior+eig)*(u.T@data.yt))
    projected = At@vh.T
    v_svd = np.sum(At**2,axis=1)/prior-np.sum(projected**2*(eig/(prior*(prior+eig))),axis=1)
    v_direct = np.einsum("ij,ij->i",At,At@C)
    trace_svd = (n-len(s))/prior + np.sum(1/(prior+eig))
    assert np.max(abs(m-m_svd))<1e-10 and np.max(abs(v_direct-v_svd))<1e-10
    return {"step":step, "checkpoint_sha256":sha256(path),
            "test_loss":np.mean((data.y_test-At@m)**2+v_direct)/2,
            "readout_mean_sq":(m@m+np.trace(C))/n,
            "mean_squared_error_half":np.mean((data.y_test-At@m)**2)/2,
            "variance_half":np.mean(v_direct)/2,
            "parameter_mean_max_error":np.max(abs(m-m_svd)),
            "predictive_diagonal_max_error":np.max(abs(v_direct-v_svd)),
            "readout_trace_absolute_error":abs(trace_svd-np.trace(C)),
            "min_H_eigenvalue":prior}


def endpoint_check(source, state, data, cfg, model, vector):
    def equation(v):
        _, lhs, rhs, *_ = model.evaluate(v, calculate_action=False)
        return lhs-rhs
    h = 1e-5
    jacobian = np.column_stack([(equation(vector+h*v)-equation(vector-h*v))/(2*h) for v in np.eye(6)])
    values = svd(jacobian, compute_uv=False)
    base_loss = model.observables(vector,data.x_test,data.y_test)[0]["test_loss"]
    checks = []
    for gamma in (999.,9999.):
        trial = TransferAction(source,state,data.xt,data.yt,cfg.target,gamma)
        root, result = trial.solve(vector,1e-10)
        obs, *_ = trial.observables(root,data.x_test,data.y_test)
        checks.append({"gamma":gamma,"root":root,"loss":obs["test_loss"],"norm":obs["readout_mean_sq"],
                       "scaled_residual":result["scaled_residual"],"gap_to_freeze":base_loss-obs["test_loss"],
                       "root_distance_inf":np.max(abs(root-vector)),
                       "target_kernel_distance_inf":np.max(abs(trial.kt-model.kt)),
                       "replica_kernel_distance_inf":np.max(abs(trial.ktt-model.ktt)),
                       "cross_kernel_distance_inf":np.max(abs(trial.b-model.b))})
    return {"freeze_residual_jacobian_min_singular_value":values[-1],
            "freeze_residual_jacobian_condition":values[0]/values[-1],
            "large_gamma_checks":checks}


def make_plot(rows, endpoint):
    gamma = np.array([float(r["gamma"]) for r in rows[:-1]])
    fig, ax = plt.subplots(2,2,figsize=(11,7.5),layout="constrained")
    def curve(axis, field, label, color):
        axis.plot(gamma, [r[field] for r in rows[:-1]], "o-", ms=4, lw=1.8, label=label, color=color)
        axis.axhline(rows[-1][field], ls="--", lw=1.1, alpha=.75, color=color)
    curve(ax[0,0],"test_loss","Test loss","#165a86")
    ax[0,0].scatter([p["gamma"] for p in endpoint],[p["loss"] for p in endpoint],
                    marker="s",facecolors="white",edgecolors="#165a86",label="Large coupling checks")
    ax[0,0].axhline(rows[0]["test_loss"],ls=":",color="#555555",label=r"$\gamma=0$ baseline")
    ax[0,0].set_title("Target test loss · half MSE")
    curve(ax[0,1],"mean_squared_error_half","Mean prediction error","#297b65")
    curve(ax[0,1],"variance_half","Predictive variance","#a45224")
    ax[0,1].set_title("Test loss components")
    for field, label, color in zip(("q","r","c"),("$Q_t$","$Q_{tt}$","$Q_{st}$"),("#165a86","#a45224","#297b65")):
        curve(ax[1,0],field,label,color)
    ax[1,0].set_title("Target order parameters")
    for field, label, color in zip(("bt","br","bc"),(r"$\bar Q_t$",r"$\bar Q_{tt}$",r"$\bar Q_{st}$"),("#165a86","#a45224","#297b65")):
        curve(ax[1,1],field,label,color)
    ax[1,1].set_title("Conjugate order parameters")
    for i, axis in enumerate(ax.flat):
        axis.set_xscale("symlog",linthresh=.25)
        axis.set_xlim(-.04, 135 if i else 15000)
        ticks = [0, .25, 1, 5, 20, 100] + ([] if i else [999, 9999])
        axis.set_xticks(ticks, [str(tick) for tick in ticks])
        axis.set_xlabel(r"Coupling $\gamma$")
        axis.grid(alpha=.22)
        axis.legend(loc="best",frameon=False,fontsize=8)
    fig.suptitle(r"CHMM reference instance, $\rho=0.1$   |   Dashed lines denote independent freeze", fontsize=13)
    fig.savefig(OUT/"coupling_scan.png",dpi=185)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rescan",action="store_true")
    args = parser.parse_args()
    cfg = load_config(CONFIG)
    d = CHMM.load(DATA,cfg.data)
    scan_path = OUT/"scan.json"
    hashes = {"config_sha256":sha256(CONFIG),"data_sha256":sha256(DATA),
              "theory_sha256":sha256("chmm_repro/theory.py")}
    if args.rescan:
        result, pred = solve_points(d, replace(cfg,couplings=GAMMAS))
        write_json(scan_path,dict(result,**hashes,order_parameters=["q","r","c","bt","br","bc"]))
        np.savez_compressed(OUT/"predictions.npz", **{f"{g}_{k}":x for g,a in pred.items() for k,x in zip(("mean","var"),a)})
    scan = json.loads(scan_path.read_text(encoding="utf-8"))
    assert all(scan[k]==v for k,v in hashes.items())
    source = SourceAction(d.xs,d.ys,cfg.width,cfg.source)
    q,b = scan["source"]["q"],scan["source"]["bar"]
    _,_,_,factor,alpha = source.evaluate(q,b)
    state = SourceState(q,b,factor,alpha,scan["source"])
    checks,rows,r06={},[],{}
    with np.load(OUT/"predictions.npz",allow_pickle=False) as predictions:
        for point in scan["points"]:
            assert point["status"]=="accepted", point
            gamma = point["gamma"]
            v = np.array(point["root"])
            model = TransferAction(source,state,d.xt,d.yt,cfg.target,gamma)
            pred = (predictions[f"{gamma}_mean"],predictions[f"{gamma}_var"])
            subset = np.linspace(0,len(d.y_test)-1,32,dtype=int)
            loss, mean, vc, vr, by_diff = data_term(model,v,d.x_test[subset],d.y_test[subset])
            e = {"mean_max_error":np.max(abs(mean-pred[0][subset])),
                 "variance_max_error":np.max(abs(vc+vr-pred[1][subset])),
                 "beta_test_derivative_absolute_error":abs(loss-by_diff)}
            assert max(e.values())<1e-7, e
            matrix = reference_matrices(model,v)
            assert max(matrix["quadrature_absolute_errors"]) < 1e-8, matrix
            equations = action_checks(model,v)
            assert max(equations[k] for k in equations if k.endswith("_error"))<1e-7, equations
            checks[str(gamma)] = {"matrices":matrix, "test_derivatives":e, "action_derivatives":equations}
            if gamma in (0, 2, 100, "freeze"):
                r06[str(gamma)] = source_correction(model,v)
            if gamma=="freeze":
                endpoint = endpoint_check(source,state,d,cfg,model,v)
            _,lhs,rhs,*_ = model.evaluate(v,calculate_action=False)
            row = {"gamma":gamma, "test_loss":point["test_loss"],"readout_mean_sq":point["readout_mean_sq"],
                   **dict(zip(scan["order_parameters"],v)),**variance_components(model,v,d,pred),
                   "residual_inf":np.max(abs(lhs-rhs))}
            rows.append(row)
            print("Checked",gamma,"loss",row["test_loss"],flush=True)
    # One matched-marginal-prior negative control at the grid minimum, on the same target data.
    target_scale = checks["2"]["matrices"]["scales"][1]
    matched_prior = replace(cfg.target,hidden=1/target_scale)
    matched_state = SourceAction(d.xt,d.yt,cfg.width,matched_prior).solve()
    matched = TransferAction(source,state,d.xt,d.yt,matched_prior,0)
    matched_vec = np.array([matched_state.q,0,0,matched_state.bar,0,0])
    result, *_ = matched.observables(matched_vec,d.x_test,d.y_test)
    write_json(OUT/"independent_checks.json",dict(hashes=hashes, checks=checks,r06=r06,endpoint=endpoint,
               fixed_source_f27=conditional_freeze(d,cfg),
               matched_prior_control=dict(gamma_reference=2, hidden_precision=matched_prior.hidden, **result)))
    with (OUT/"scan.csv").open("w",encoding="utf-8",newline="") as stream:
        writer = csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    make_plot(rows,endpoint["large_gamma_checks"])


if __name__=="__main__":
    main()
