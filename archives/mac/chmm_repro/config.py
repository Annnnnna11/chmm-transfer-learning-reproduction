"""Configuration and reproducible RNG streams for CHMM experiments."""
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path

import numpy as np

MASTER_SEED = 5003


def json_dumps(value, **options):
    def numpy_value(obj):
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        if isinstance(obj, np.bool_):
            return bool(obj)
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            return float(obj)
        raise TypeError(f"{type(obj).__name__} is not JSON serializable")
    return json.dumps(value, default=numpy_value, allow_nan=False, **options)


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json_dumps(value, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def sha256(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def seed_key(*labels):
    encoded = json.dumps(labels, separators=(",", ":"), allow_nan=False).encode()
    digest = hashlib.sha256(encoded).digest()[:16]
    return tuple(int.from_bytes(digest[i:i+4], "little") for i in range(0, 16, 4))


def rng(*labels):
    return np.random.default_rng(np.random.SeedSequence(MASTER_SEED, spawn_key=seed_key(*labels)))


def positive_ints(*values):
    if any(type(value) is not int or value <= 0 for value in values):
        raise ValueError("dimensions and counts must be positive integers")


@dataclass(frozen=True)
class DataConfig:
    instance: str
    ps: int
    pt: int
    test: int
    n0: int
    latent: int
    rho: float
    eta_feature: float = 1.0
    q_teacher: float = 1.0

    def __post_init__(self):
        positive_ints(self.ps, self.pt, self.test, self.n0, self.latent)
        if not isinstance(self.instance, str) or not self.instance:
            raise ValueError("a nonempty data instance ID is required")
        if not 0 <= self.rho <= 1 or not -1 <= self.eta_feature <= 1 or not -1 <= self.q_teacher <= 1:
            raise ValueError("rho must be in [0,1], eta_feature and q_teacher in [-1,1]")


@dataclass(frozen=True)
class Prior:
    temperature: float = 0.01
    hidden: float = 1.0
    readout: float = 1.0

    def __post_init__(self):
        for value in (self.temperature, self.hidden, self.readout):
            if not math.isfinite(value) or value <= 0:
                raise ValueError("temperature and prior precisions must be finite and positive")


@dataclass(frozen=True)
class RunConfig:
    scope: str
    data: DataConfig
    width: int
    source: Prior
    target: Prior
    couplings: tuple
    source_configurations: int

    def __post_init__(self):
        positive_ints(self.width, self.source_configurations)
        if self.scope not in ("diagnostic", "reference"):
            raise ValueError("scope must be diagnostic or reference")
        if (not self.couplings or self.couplings[0] != 0 or len(set(self.couplings)) != len(self.couplings)
                or ("freeze" in self.couplings and self.couplings[-1] != "freeze")):
            raise ValueError("coupling sequence must start at 0, have unique values, and end with freeze if present")
        finite = tuple(value for value in self.couplings if value != "freeze")
        if any(type(x) not in (int, float) or not math.isfinite(x) or x < 0 for x in finite) or finite != tuple(sorted(finite)):
            raise ValueError("finite coupling values must be nonnegative and ordered")

    @property
    def ratios(self):
        return {"alpha_s": self.data.ps / self.width, "alpha_t": self.data.pt / self.width}


def load_config(path):
    values = json.loads(Path(path).read_text())
    if values.pop("master_seed") != MASTER_SEED:
        raise ValueError("the confirmed master seed is 5003")
    values["data"] = DataConfig(**values["data"])
    values["source"] = Prior(**values["source"])
    values["target"] = Prior(**values["target"])
    values["couplings"] = tuple(values["couplings"])
    return RunConfig(**values)
