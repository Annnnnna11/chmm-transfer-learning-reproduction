"""Atomic, incremental checkpoints for the bounded formal CHMM run."""
import argparse
import hashlib
import json
from pathlib import Path
import signal
import time

import numpy as np

from .config import load_config, rng, seed_key, sha256, write_json
from .data import CHMM
from .diagnostics import diagnose_group
from .model import GibbsEnergy, Weights
from .sampling import langevin_step

CHAIN_COUNT = 4
BASE_INTERVAL = 1000
BURN_LIMIT = 1000000
_interrupt = False


def interrupt(*_):
    global _interrupt
    _interrupt = True


def save_npz(path, **arrays):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.tmp")
    with temp.open("wb") as stream:
        np.savez(stream, **arrays)
        stream.flush()
    temp.replace(path)


def chain_context(group, chain, dt, config, data_sha, fixed=None):
    stream = ("formal", config.data.instance, group, chain)
    return {
        "schema": 1, "dataset_sha256": data_sha,
        "configuration": hashlib.sha256(repr(config).encode()).hexdigest(),
        "group": group, "chain": chain, "temperature": config.source.temperature if group == "source"
        else config.target.temperature, "dt": dt, "trace_interval": BASE_INTERVAL,
        "initial_stream": list(seed_key(*stream, "initial")),
        "noise_stream": list(seed_key(*stream, "noise")),
        "fixed_hidden_sha256": None if fixed is None else hashlib.sha256(fixed).hexdigest(),
        "numpy": np.__version__,
        "modules_sha256": {name: sha256(Path(__file__).with_name(name))
                           for name in ("model.py", "sampling.py", "formal_chains.py")},
    }


def read_status(folder, index=None):
    path = folder / (f"chain_{index}/latest.npz" if index is not None else "latest.npz")
    if not path.exists():
        return {"step": 0, "seconds": 0., "failure": ""}
    with np.load(path, allow_pickle=False) as saved:
        return {"step": int(saved["step"]), "seconds": float(saved["seconds"]),
                "failure": str(saved["failure"])}


def model_for(data, config, group, fixed):
    if group == "source":
        return GibbsEnergy(data.xs, data.ys, config.source), (data.x_source_test,data.y_source_test)
    frozen = group.endswith("_freeze")
    gamma = 0 if frozen or group == "gamma_0" else 1
    return GibbsEnergy(data.xt, data.yt, config.target, gamma, fixed, frozen), (data.x_test,data.y_test)


def advance(path, group, chain, dt, target, deadline, config, data, data_sha, fixed=None):
    """Advance one chain; save state and non-overlapping raw sample shards."""
    path.mkdir(parents=True, exist_ok=True)
    model, test = model_for(data, config, group, fixed)
    context = chain_context(group, chain, dt, config, data_sha, fixed)
    identity = json.dumps(context, sort_keys=True)
    labels = ("formal", config.data.instance, group, chain)
    generator = rng(*labels, "noise")
    latest = path / "latest.npz"
    if latest.exists():
        with np.load(latest, allow_pickle=False) as saved:
            if str(saved["identity"]) != identity:
                raise RuntimeError(f"checkpoint identity mismatch: {latest}")
            step, seconds = int(saved["step"]), float(saved["seconds"])
            if str(saved["failure"]):
                return read_status(path)
            generator.bit_generator.state = json.loads(str(saved["rng_state"]))
            weights = Weights(saved["hidden"], saved["readout"])
            trace, names = list(saved["trace"]), list(saved["trace_names"])
            shards = saved["shards"].tolist()
    else:
        weights = Weights.initialize(config.width, config.data.n0, model.prior, rng(*labels,"initial"), fixed)
        metrics = model.observables(weights,*test)
        step, seconds, shards = 0, 0., []
        trace, names = [[0, *metrics.values()]], ["step", *metrics]
    start = time.monotonic()
    last_save = start
    held_steps, held_v, held_w = [], [], []
    failure = ""

    def commit():
        nonlocal last_save
        if held_steps:
            name = f"draws_{held_steps[0]:08d}_{held_steps[-1]:08d}.npz"
            save_npz(path / name, steps=held_steps, readout=held_v, hidden=held_w)
            shards.append(name)
            held_steps.clear()
            held_v.clear()
            held_w.clear()
        save_npz(latest, identity=identity, step=step, seconds=seconds+time.monotonic()-start,
                 failure=failure, hidden=weights.hidden, readout=weights.readout,
                 rng_state=json.dumps(generator.bit_generator.state),
                 trace_names=names, trace=trace, shards=np.asarray(shards,dtype=str))
        last_save = time.monotonic()

    while step < target:
        if (_interrupt or time.time() >= deadline-20):
            break
        langevin_step(model, weights, dt, generator)
        step += 1
        if step % BASE_INTERVAL == 0:
            metrics = model.observables(weights, *test)
            if any(not np.isfinite(val) for key,val in metrics.items()
                   if key != "source_distance_sq" or model.source is not None):
                failure = f"non-finite observable at step {step}"
                break
            trace.append([step, *metrics.values()])
            held_steps.append(step)
            held_v.append(weights.readout.copy())
            if not model.frozen:
                held_w.append(weights.hidden.copy())
        if step % 5000 == 0 or time.monotonic()-last_save >= 75:
            commit()
    commit()
    return read_status(path)


def load_trace(folder, index):
    path = folder / f"chain_{index}/latest.npz"
    with np.load(path, allow_pickle=False) as saved:
        return (list(saved["trace_names"]), saved["trace"], str(saved["failure"]))


def diagnostics(folder, burn, dt, *, group):
    """Use a common equal-time suffix, discarding the selected burn-in in all chains."""
    traces = [load_trace(folder, i) for i in range(CHAIN_COUNT)]
    lengths = [int(t[-1,0]) for _,t,_ in traces]
    end = min(lengths)
    subset = [{"names":names, "retained_trace":t[(t[:,0]>burn)&(t[:,0]<=end)], "failure":failure}
              for names,t,failure in traces]
    frozen = group.endswith("_freeze")
    source = group in ("source","gamma_0")  # gamma=0 shares a source-independent law.
    report = diagnose_group(subset, BASE_INTERVAL, source=source, frozen=frozen)
    windows = {}
    required = report.get("required_observables", [])
    for metric in required:
        chains = [c["retained_trace"][:,c["names"].index(metric)] for c in subset]
        if min(map(len, chains)) < 8:
            continue
        x = np.asarray(chains)
        half = x.shape[1]//2
        early, late = x[:,:half],x[:,-half:]
        # Report observed windows separately. Rank/folded split R-hat already
        # tests the same split windows for shifts and dispersion.
        windows[metric] = {"early_means":early.mean(axis=1).tolist(),
                           "late_means":late.mean(axis=1).tolist()}
    report.update({"burn_steps":burn,"common_end_step":end,"chain_end_steps":lengths,
                   "physical_window":[burn*dt,end*dt],"dt":dt,"windows":windows,
                   "seconds_by_chain":[read_status(folder,i)["seconds"] for i in range(CHAIN_COUNT)]})
    return report


def get_draws(folder, index, selected, *, frozen=False):
    """Load requested committed draws only."""
    requested = set(selected)
    found = {}
    root = folder / f"chain_{index}"
    with np.load(root / "latest.npz", allow_pickle=False) as saved:
        shards = saved["shards"].tolist()
    for file in shards:
        first, last = (int(n) for n in file.removesuffix(".npz").split("_")[1:])
        if not any(first <= i <= last for i in requested):
            continue
        with np.load(root/file,allow_pickle=False) as shard:
            v, steps = shard["readout"], shard["steps"]
            w = None if frozen else shard["hidden"]
            for j, step in enumerate(steps):
                if int(step) in requested:
                    found[int(step)] = (None if frozen else w[j],v[j])
    if found.keys() != requested:
        raise ValueError(f"missing archived draws: {requested-found.keys()}")
    return found


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--config",type=Path,required=True)
    parser.add_argument("--data",type=Path,required=True)
    parser.add_argument("--group",required=True)
    parser.add_argument("--chain",type=int,required=True,choices=range(CHAIN_COUNT))
    parser.add_argument("--target",type=int,required=True)
    parser.add_argument("--deadline",type=float,required=True)
    parser.add_argument("--dt",type=float,default=.001)
    parser.add_argument("--fixed",type=Path)
    args = parser.parse_args()
    signal.signal(signal.SIGINT,interrupt)
    signal.signal(signal.SIGTERM,interrupt)
    config = load_config(args.config)
    data = CHMM.load(args.data, config.data)
    fixed = np.load(args.fixed,allow_pickle=False) if args.fixed else None
    status = advance(args.root / args.group / f"chain_{args.chain}",args.group,args.chain,args.dt,
                     args.target,args.deadline,config,data,sha256(args.data),fixed)
    print(json.dumps(status),flush=True)


if __name__ == "__main__":
    main()
