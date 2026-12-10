"""Trace diagnostics for independent chains sampling the same conditional law."""
import numpy as np
from scipy.special import ndtri
from scipy.stats import rankdata


def acf(series, max_lag=100):
    series = np.asarray(series, dtype=np.float64)
    centered = series - series.mean()
    if not np.any(centered):
        return None
    length = 1 << (2*len(series)-1).bit_length()
    spectrum = np.fft.rfft(centered, n=length)
    covariance = np.fft.irfft(spectrum * spectrum.conj(), n=length)[:min(len(series), max_lag+1)]
    return covariance / covariance[0]


def _rank_normalize(draws):
    ranks = rankdata(draws.ravel(), method="average").reshape(draws.shape)
    return ndtri((ranks - 3/8) / (draws.size + 1/4))


def _variance_decomposition(draws):
    n = draws.shape[1]
    within = np.mean(np.var(draws, axis=1, ddof=1))
    pooled = (n-1)/n*within + np.var(draws.mean(axis=1), ddof=1)
    return within, pooled


def _rhat(draws):
    within, pooled = _variance_decomposition(draws)
    return float(np.sqrt(pooled/within)) if within > 0 else None


def _ess(draws):
    """Geyer initial positive and monotone paired sums, using split chains."""
    chains, n = draws.shape
    within, pooled = _variance_decomposition(draws)
    if within <= 0 or pooled <= 0:
        return None, None
    centered = draws - draws.mean(axis=1, keepdims=True)
    length = 1 << (2*n-1).bit_length()
    spectrum = np.fft.rfft(centered, n=length, axis=1)
    autocov = np.fft.irfft(spectrum * spectrum.conj(), n=length, axis=1)[:, :n].mean(axis=0) / n
    correlation = 1 - (within-autocov)/pooled
    correlation[0] = 1
    pairs = []
    for lag in range(0, n-1, 2):
        pair = correlation[lag] + correlation[lag+1]
        if pair <= 0:
            break
        pairs.append(float(min(pair, pairs[-1]) if pairs else pair))
    iat = max(1., 2*sum(pairs)-1)
    return float(chains*n/iat), iat


def diagnose(draws, interval=1):
    """Split rank/folded R-hat, bulk ESS, raw ESS/IAT/mean MCSE."""
    draws = np.asarray(draws, dtype=np.float64)
    if draws.ndim != 2 or len(draws) < 2 or draws.shape[1] < 8 or not np.isfinite(draws).all():
        return {"status": "insufficient", "accepted": False}
    if np.all(draws == draws.flat[0]):
        return {"status": "constant", "accepted": False, "mean": float(draws.flat[0])}
    half = draws.shape[1] // 2
    split = np.concatenate([draws[:, :half], draws[:, -half:]], axis=0)
    rank = _rank_normalize(split)
    folded = _rank_normalize(abs(split - np.median(split)))
    rhats = (_rhat(rank), _rhat(folded))
    rhat = max(rhats) if None not in rhats else None
    bulk, rank_iat = _ess(rank)
    ess, raw_iat = _ess(split)
    mean, sd = float(draws.mean()), float(draws.std(ddof=1))
    mcse = sd / np.sqrt(ess) if ess is not None else None
    accepted = (rhat is not None and rhat <= 1.01 and bulk is not None and bulk >= 400
                and ess is not None and ess >= 400 and mcse <= max(.005, .01*abs(mean)))
    return {"status": "accepted" if accepted else "diagnostic_failed", "accepted": accepted,
            "draws_per_chain": int(draws.shape[1]), "n_chains": len(draws), "mean": mean,
            "conditional_sd": sd, "rhat": rhat, "rank_rhat": rhats[0], "folded_rhat": rhats[1],
            "bulk_ess": bulk, "raw_ess": ess, "iat": raw_iat,
            "iat_steps": raw_iat*interval if raw_iat is not None else None,
            "rank_iat": rank_iat, "mcse": mcse}


def diagnose_group(chains, interval, *, source=False, frozen=False):
    """Each call accepts source chains or chains of a single fixed source condition."""
    if not chains or any(chain["failure"] for chain in chains):
        return {"accepted": False, "status": "chain_failure", "observables": {}}
    lengths = [len(chain["retained_trace"]) for chain in chains]
    if len(set(lengths)) != 1 or lengths[0] < 8:
        return {"accepted": False, "status": "incomplete", "observables": {}}
    names = chains[0]["names"]
    matrix = np.stack([chain["retained_trace"] for chain in chains])
    observables = {}
    for column, name in enumerate(names):
        if name == "step":
            continue
        if source and name == "source_distance_sq":
            continue
        observables[name] = diagnose(matrix[:, :, column], interval)
    required = {"energy", "train_loss", "test_loss", "readout_mean_sq"}
    required |= set() if frozen else {"hidden_sq_norm"}
    if not source and not frozen:
        required.add("source_distance_sq")
    accepted = required <= observables.keys() and all(observables[name]["accepted"] for name in required)
    return {"accepted": accepted, "status": "accepted" if accepted else "diagnostic_failed",
            "observables": observables, "required_observables": sorted(required)}


def summarize_conditions(conditions, metric):
    """Average conditional means over source configurations; retain each error layer."""
    entries = [condition["observables"].get(metric) for condition in conditions]
    if any(entry is None or "mean" not in entry for entry in entries):
        return None
    means = [entry["mean"] for entry in entries]
    errors = [entry.get("mcse") for entry in entries]
    k = len(means)
    source_sd = float(np.std(means, ddof=1)) if k > 1 else None
    conditional_mcse = float(np.linalg.norm(errors)/k) if None not in errors else None
    return {"k": k, "mean": float(np.mean(means)), "source_sd": source_sd,
            "nominal_source_se": source_sd/np.sqrt(k) if source_sd is not None else None,
            "conditional_mcse_of_mean": conditional_mcse, "conditional_means": means,
            "all_conditions_accepted": all(condition["accepted"] for condition in conditions)}
