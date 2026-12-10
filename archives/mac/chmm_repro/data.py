"""CHMM data generation and integrity checks, F22–F24 / Appendix A4–A7."""
from dataclasses import asdict, dataclass, fields
import json
from pathlib import Path

import numpy as np

from .config import MASTER_SEED, DataConfig, rng, seed_key, sha256, write_json

STREAMS = ("source_features", "feature_noise", "source_teacher", "teacher_noise",
           "source_latent", "target_latent", "test_latent", "source_test_latent")


def target_generator(config, source_features, feature_noise, source_teacher, teacher_noise):
    replaced = int(np.floor(config.rho * config.latent))
    target_features = (config.eta_feature * source_features
                       + np.sqrt(1 - config.eta_feature**2) * feature_noise)
    target_features[:, :replaced] = feature_noise[:, :replaced]
    target_teacher = (config.q_teacher * source_teacher
                      + np.sqrt(1 - config.q_teacher**2) * teacher_noise)
    return target_features, target_teacher


def realize(latent, features, teacher):
    scale = np.sqrt(latent.shape[1])
    inputs = np.maximum(latent @ features.T / scale, 0)
    labels = np.where(latent @ teacher / scale < 0, -1., 1.)
    return inputs, labels


@dataclass
class CHMM:
    config: DataConfig
    fs: np.ndarray
    ft: np.ndarray
    feature_noise: np.ndarray
    theta_s: np.ndarray
    theta_t: np.ndarray
    teacher_noise: np.ndarray
    cs: np.ndarray
    ct: np.ndarray
    ctest: np.ndarray
    c_source_test: np.ndarray
    xs: np.ndarray
    xt: np.ndarray
    x_test: np.ndarray
    x_source_test: np.ndarray
    ys: np.ndarray
    yt: np.ndarray
    y_test: np.ndarray
    y_source_test: np.ndarray

    @property
    def arrays(self):
        return {field.name: getattr(self, field.name) for field in fields(self) if field.name != "config"}

    def validate(self):
        c = self.config
        for prefix, rows, latent, features, teacher in (
            ("s", c.ps, self.cs, self.fs, self.theta_s),
            ("t", c.pt, self.ct, self.ft, self.theta_t),
            ("_test", c.test, self.ctest, self.ft, self.theta_t),
            ("_source_test", min(c.test, 256), self.c_source_test, self.fs, self.theta_s),
        ):
            inputs, labels = getattr(self, "x" + prefix), getattr(self, "y" + prefix)
            if (latent.shape != (rows, c.latent) or features.shape != (c.n0, c.latent)
                    or teacher.shape != (c.latent,) or inputs.shape != (rows, c.n0) or labels.shape != (rows,)):
                raise ValueError(f"unexpected CHMM dimensions for {prefix}")
            check_inputs, check_labels = realize(latent, features, teacher)
            if not np.allclose(inputs, check_inputs, rtol=1e-12, atol=1e-12) or not np.array_equal(labels, check_labels):
                raise ValueError(f"inconsistent saved CHMM inputs or labels for {prefix}")
        if self.feature_noise.shape != self.fs.shape or self.teacher_noise.shape != self.theta_s.shape:
            raise ValueError("CHMM noise shape does not match its source variable")
        ft, teacher = target_generator(c, self.fs, self.feature_noise, self.theta_s, self.teacher_noise)
        if not np.array_equal(ft, self.ft) or not np.array_equal(teacher, self.theta_t):
            raise ValueError("target mechanisms do not match the saved column-axis/teacher construction")
        if any(a.dtype != np.float64 or not np.isfinite(a).all() for a in self.arrays.values()):
            raise ValueError("CHMM arrays must be finite and float64")
        partitions = (self.cs, self.ct, self.ctest, self.c_source_test)
        row_sets = [{row.tobytes() for row in part} for part in partitions]
        if any(len(rows) != len(part) for rows, part in zip(row_sets, partitions)) or any(
            a & b for index, a in enumerate(row_sets) for b in row_sets[index+1:]
        ):
            raise ValueError("latent partitions contain duplicate rows")

    def save(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.validate()
        temporary = path.with_suffix(".tmp.npz")
        np.savez_compressed(temporary, **self.arrays, config=json.dumps(asdict(self.config)))
        temporary.replace(path)
        write_json(path.with_suffix(".json"), {
            "file": path.name, "sha256": sha256(path), "master_seed": MASTER_SEED, "config": asdict(self.config),
            "streams": {name: seed_key("data", self.config.instance, name) for name in STREAMS},
            "formula_ids": ["F22", "F23", "F24"], "float": "float64",
        })

    @classmethod
    def load(cls, path, expected_config=None):
        with np.load(path, allow_pickle=False) as archive:
            config = DataConfig(**json.loads(str(archive["config"])))
            instance = cls(config, **{field.name: archive[field.name] for field in fields(cls) if field.name != "config"})
        if expected_config is not None and config != expected_config:
            raise ValueError("saved CHMM config differs from requested experiment")
        instance.validate()
        return instance


def generate(config):
    streams = {name: rng("data", config.instance, name) for name in STREAMS}
    fs = streams["source_features"].normal(size=(config.n0, config.latent))
    feature_noise = streams["feature_noise"].normal(size=fs.shape)
    theta_s = streams["source_teacher"].normal(size=config.latent)
    teacher_noise = streams["teacher_noise"].normal(size=theta_s.shape)
    ft, theta_t = target_generator(config, fs, feature_noise, theta_s, teacher_noise)
    cs = streams["source_latent"].normal(size=(config.ps, config.latent))
    ct = streams["target_latent"].normal(size=(config.pt, config.latent))
    ctest = streams["test_latent"].normal(size=(config.test, config.latent))
    c_source_test = streams["source_test_latent"].normal(size=(min(config.test, 256), config.latent))
    xs, ys = realize(cs, fs, theta_s)
    xt, yt = realize(ct, ft, theta_t)
    x_test, y_test = realize(ctest, ft, theta_t)
    x_source_test, y_source_test = realize(c_source_test, fs, theta_s)
    data = CHMM(config, fs, ft, feature_noise, theta_s, theta_t, teacher_noise, cs, ct, ctest, c_source_test,
                xs, xt, x_test, x_source_test, ys, yt, y_test, y_source_test)
    data.validate()
    return data


def _pair_stats(a, b):
    if a.size < 2:
        return {"pearson": None, "cross_moment": float(np.mean(a * b))}
    std_product = np.std(a) * np.std(b)
    return {"pearson": float(np.mean((a-a.mean()) * (b-b.mean())) / std_product) if std_product else None,
            "cross_moment": float(np.mean(a * b))}


def statistics(data, output):
    """Distributions and covariances are recorded separately by random variable."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    stats, covariances = {}, {}
    for field in ("cs", "ct", "ctest", "xs", "xt", "x_test"):
        values = getattr(data, field)
        centered = values - values.mean(axis=0)
        covariance = centered.T @ centered / max(1, len(values) - 1)
        covariances[field] = covariance
        off_diagonal = covariance - np.diag(np.diag(covariance))
        stats[field] = {
            "mean": float(values.mean()), "variance": float(values.var()),
            "mean_marginal_variance": float(np.diag(covariance).mean()),
            "off_diagonal_covariance_rms": float(np.sqrt(np.mean(off_diagonal**2))),
        }
    for field in ("fs", "ft", "feature_noise", "theta_s", "theta_t", "teacher_noise"):
        values = getattr(data, field)
        stats[field] = {"mean": float(values.mean()), "variance": float(values.var()),
                        "quantiles_025_50_975": np.quantile(values, [.025, .5, .975]).tolist()}
    c = data.config
    replaced = int(np.floor(c.rho * c.latent))
    element = _pair_stats(data.fs, data.ft)
    expected = (1 - replaced / c.latent) * c.eta_feature
    effective_correlations = np.r_[np.zeros(replaced), np.full(c.latent - replaced, c.eta_feature)]
    cross_moment_se = float(np.sqrt(np.sum(1 + effective_correlations**2) / c.n0) / c.latent)
    stats["feature_relationship"] = {
        "replaced_columns": replaced, "effective_replacement_fraction": replaced / c.latent,
        "expected_cross_moment": expected, "cross_moment_analytic_se": cross_moment_se,
        "cross_moment_z": (element["cross_moment"] - expected) / cross_moment_se, **element,
        "replaced": _pair_stats(data.fs[:, :replaced], data.ft[:, :replaced]) if replaced else None,
        "retained": _pair_stats(data.fs[:, replaced:], data.ft[:, replaced:]) if replaced < c.latent else None,
    }
    stats["teacher_relationship"] = {**_pair_stats(data.theta_s, data.theta_t), "expected": c.q_teacher}
    stats["label_counts"] = {
        field: {label: int(np.sum(getattr(data, field) == target)) for label, target in (("negative", -1), ("positive", 1))}
        for field in ("ys", "yt", "y_test", "y_source_test")
    }
    stats["train_test"] = {"latent_row_overlap": 0, "shared_target_teacher_and_features": True,
                           "distinct_latent_rng_streams": True}
    np.savez_compressed(output / "covariances.npz", **covariances)
    write_json(output / "data_statistics.json", stats)
    return stats
