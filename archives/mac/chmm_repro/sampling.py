"""Euler–Maruyama chains with distinct random streams and recoverable checkpoints."""
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path

import numpy as np

from .config import positive_ints, rng, seed_key
from .model import Weights


@dataclass(frozen=True)
class ChainPlan:
    burn: int = 100000
    retained: int = 200
    interval: int = 1000
    trace_interval: int = 1000
    dt: float = .001
    checkpoint_interval: int = 10000

    def __post_init__(self):
        if type(self.burn) is not int or not 0 <= self.burn <= 1000000:
            raise ValueError("burn must be between zero and the initial ceiling")
        positive_ints(self.retained, self.interval, self.trace_interval, self.checkpoint_interval)
        if not np.isfinite(self.dt) or self.dt <= 0:
            raise ValueError("dt must be finite and positive")

    @property
    def steps(self):
        return self.burn + self.retained * self.interval


def langevin_step(model, weights, dt, generator):
    # F05. Mutating the chain state cannot change the quenched reference.
    grad_hidden, grad_readout = model.gradient(weights)
    noise_scale = np.sqrt(2 * model.prior.temperature * dt)
    if grad_hidden is not None:
        weights.hidden += -dt * grad_hidden + noise_scale * generator.standard_normal(weights.hidden.shape)
    weights.readout += -dt * grad_readout + noise_scale * generator.standard_normal(weights.readout.shape)


def _signature(model, initial, plan, test_x, test_y, labels, context):
    fields = (model.x, model.y, model.source, initial.hidden, initial.readout, test_x, test_y)
    array_hashes = [None if array is None else
                    [array.shape, str(array.dtype), hashlib.sha256(np.ascontiguousarray(array)).hexdigest()]
                    for array in fields]
    schedule = {key: getattr(plan, key) for key in ("burn", "interval", "trace_interval", "dt")}
    return json.dumps({
        "version": 2, "schedule": schedule, "coupling": model.coupling, "frozen": model.frozen,
        "prior": asdict(model.prior), "arrays": array_hashes, "streams": labels, "context": context,
    }, sort_keys=True, allow_nan=False)


def run_chain(model, initial, plan, labels, checkpoint, test_x, test_y, *, stop_after=None, context=None):
    """Replay or resume one fixed-law chain with an atomic archive.

    A checkpoint contains one complete trace and all retained weights so far.
    The retained draw budget may be extended. Changing the drift, dataset,
    burn-in, sampling schedule or RNG stream requires a new checkpoint.
    """
    checkpoint = Path(checkpoint)
    checkpoint.parent.mkdir(parents=True, exist_ok=True)
    if model.frozen and not np.array_equal(initial.hidden, model.source):
        raise ValueError("frozen chain must be initialized to the saved source weights")
    signature = _signature(model, initial, plan, test_x, test_y, labels, context)
    generator = rng(*labels)
    names = tuple(model.observables(initial, test_x, test_y))
    if checkpoint.exists():
        with np.load(checkpoint, allow_pickle=False) as archive:
            if str(archive["signature"]) != signature:
                raise ValueError(f"checkpoint configuration mismatch at {checkpoint}")
            generator.bit_generator.state = json.loads(str(archive["rng_state"]))
            weights = Weights(archive["hidden"], archive["readout"])
            start = int(archive["step"])
            samples_w = list(archive["samples_hidden"])
            samples_v = list(archive["samples_readout"])
            trace = list(archive["trace"])
            failure = str(archive["failure"])
    else:
        weights = Weights(initial.hidden.copy(), initial.readout.copy())
        start, samples_w, samples_v = 0, [], []
        trace = [[0, *model.observables(weights, test_x, test_y).values()]]
        failure = ""

    def save(step):
        temporary = checkpoint.with_suffix(".tmp.npz")
        np.savez_compressed(
            temporary, signature=signature, run_plan=json.dumps(asdict(plan)),
            rng_state=json.dumps(generator.bit_generator.state),
            seed_key=seed_key(*labels), step=step, hidden=weights.hidden, readout=weights.readout,
            samples_hidden=np.asarray(samples_w), samples_readout=np.asarray(samples_v),
            trace_names=("step", *names), trace=np.asarray(trace), failure=failure,
        )
        temporary.replace(checkpoint)

    end = plan.steps if stop_after is None else min(plan.steps, stop_after)
    if failure:
        return {"step": start, "completed": False, "failure": failure}
    if end < start:
        raise ValueError("requested stop precedes checkpoint progress")
    for step in range(start + 1, end + 1):
        langevin_step(model, weights, plan.dt, generator)
        retain = step > plan.burn and (step - plan.burn) % plan.interval == 0
        observe = step % plan.trace_interval == 0 or retain
        if observe:
            row = model.observables(weights, test_x, test_y)
            if any(not np.isfinite(value) for key, value in row.items()
                   if key != "source_distance_sq" or model.source is not None):
                failure = f"non-finite model observable at step {step}"
                save(step)
                return {"step": step, "completed": False, "failure": failure}
            trace.append([step, *row.values()])
        if retain:
            if not model.frozen:
                samples_w.append(weights.hidden.copy())
            samples_v.append(weights.readout.copy())
        if step % plan.checkpoint_interval == 0:
            save(step)
    if start != end or not checkpoint.exists():
        save(end)
    return {"step": end, "completed": end == plan.steps, "failure": failure}


def read_chain(path, plan):
    with np.load(path, allow_pickle=False) as archive:
        names = list(archive["trace_names"])
        trace = archive["trace"]
        retained_steps = plan.burn + plan.interval * np.arange(1, len(archive["samples_readout"]) + 1)
        retained = np.isin(trace[:, 0], retained_steps)
        return {"names": names, "trace": trace, "retained_trace": trace[retained],
                "hidden": archive["samples_hidden"], "readout": archive["samples_readout"],
                "fixed_hidden": archive["hidden"], "failure": str(archive["failure"])}
