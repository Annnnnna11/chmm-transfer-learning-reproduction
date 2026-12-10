"""Bounded follow-up measurements using the transferred code and read-only inputs."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import multiprocessing as mp
import os
from pathlib import Path
import shutil
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter, time

import numpy as np
import scipy

from chmm_repro.config import load_config, write_json
from chmm_repro.formal import CONFIG, DATA, OUTPUT, FormalRun
from chmm_repro.formal_chains import save_npz
from chmm_repro.migration_benchmark import worker
from chmm_repro.platform_support import exclusive_lock


def threads(count):
    for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "BLIS_NUM_THREADS"):
        os.environ[key] = str(count)


def source_counts(steps, repeats):
    results = []
    context = mp.get_context("spawn")
    for processes, count in ((4, 1), (2, 1), (4, 2), (2, 2), (4, 4), (1, 1), (1, 2), (1, 4)):
        threads(count)
        times = []
        with ProcessPoolExecutor(max_workers=processes, mp_context=context) as pool:
            # Run four independent chains in waves with the chosen worker count.
            for _ in range(repeats):
                rows = list(pool.map(worker, range(4), ["source"] * 4, [steps] * 4))
                times.append((max(row["end"] for row in rows) - min(row["start"] for row in rows)) / steps)
        results.append({"processes": processes, "threads": count,
                        "group_ms_per_step": median(times) * 1000,
                        "replicates_group_ms_per_step": [v * 1000 for v in times]})
        print(f"Source scaling {processes} processes x {count} threads: {median(times) * 1000:.2f} ms", flush=True)
    return results


def checkpoint_io(source, location):
    reads, writes = [], []
    with TemporaryDirectory(dir=location) as directory:
        path = Path(directory) / "checkpoint.npz"
        shutil.copyfile(source, path)
        for _ in range(15):
            t = perf_counter()
            with np.load(path, allow_pickle=False) as file:
                arrays = {key: file[key] for key in file.files}
            reads.append(perf_counter() - t)
            t = perf_counter()
            save_npz(path, **arrays)
            writes.append(perf_counter() - t)
    return {"read_ms": median(reads) * 1000, "atomic_write_ms": median(writes) * 1000}


def condition_groups(count):
    threads(count)
    results = {}
    for kind in ("target", "freeze"):
        samples = []
        with ProcessPoolExecutor(max_workers=4, mp_context=mp.get_context("spawn")) as pool:
            for _ in range(3):
                rows = list(pool.map(worker, range(4), [kind] * 4, [300] * 4))
                starts, ends = [row["start"] for row in rows], [row["end"] for row in rows]
                samples.append({
                    "group_ms_per_step": (max(ends) - min(starts)) / 300 * 1000,
                    "slowest_worker_ms_per_step": max(row["seconds_per_step"] for row in rows) * 1000,
                    "overlap_ms": max(0, min(ends) - max(starts)) * 1000,
                })
        results[kind] = samples
    return results


def measure_resume(root, count):
    threads(count)
    start_step = 1_450_000
    steps = 2000
    config = load_config(CONFIG)
    def command(directory, index, target):
        return [sys.executable, "-m", "chmm_repro.formal_chains",
                "--root", str(directory), "--config", str(CONFIG), "--data", str(DATA),
                "--group", "source", "--chain", str(index), "--dt", "0.001",
                "--target", str(target), "--deadline", str(time() + 120)]

    with TemporaryDirectory(dir=root) as directory:
        isolated = Path(directory)
        for index in range(4):
            chain = isolated / "source" / f"chain_{index}"
            chain.mkdir(parents=True)
            shutil.copyfile(OUTPUT / "source" / f"chain_{index}" / "latest.npz", chain / "latest.npz")
        start = perf_counter()
        jobs = [
            subprocess.Popen(command(isolated, index, start_step + steps),
                             stdout=subprocess.DEVNULL)
            for index in range(4)
        ]
        assert all(code == 0 for code in [job.wait(timeout=125) for job in jobs])
        elapsed = perf_counter() - start
        for index in range(4):
            chain = isolated / "source" / f"chain_{index}"
            with np.load(chain / "latest.npz", allow_pickle=False) as state:
                assert int(state["step"]) == start_step + steps and not str(state["failure"])
                np.testing.assert_array_equal(state["trace"][-2:, 0], [start_step + 1000, start_step + 2000])
                new_shards = [chain / name for name in state["shards"] if (chain / name).exists()]
            draw_steps = []
            for shard in new_shards:
                with np.load(shard, allow_pickle=False) as draws:
                    draw_steps.extend(draws["steps"].tolist())
                    assert draws["hidden"].shape == (len(draws["steps"]), config.width, config.data.n0)
            assert draw_steps == [start_step + 1000, start_step + 2000]
        source = OUTPUT / "source" / "chain_0" / "latest.npz"
        split_root = isolated / "split"
        split = split_root / "source" / "chain_0"
        split.mkdir(parents=True)
        shutil.copyfile(source, split / "latest.npz")
        for step in (start_step + 999, start_step + steps):
            subprocess.run(command(split_root, 0, step), check=True, timeout=125, stdout=subprocess.DEVNULL)
        with np.load(split / "latest.npz", allow_pickle=False) as a:
            with np.load(isolated / "source" / "chain_0" / "latest.npz", allow_pickle=False) as b:
                for key in ("step", "trace", "hidden", "readout", "rng_state", "identity"):
                    np.testing.assert_array_equal(a[key], b[key])
                endpoint = {key: a[key] for key in ("trace", "hidden", "readout", "rng_state", "step")}
    return {"steps_per_chain": steps, "seconds": elapsed,
            "projected_minutes_50000_each": elapsed / steps * 50000 / 60,
            "split_resume_with_new_shard": "exact on host"}, endpoint


def test_lock():
    with TemporaryDirectory() as work:
        path = Path(work) / "test.lock"
        check = (
            "from pathlib import Path; import sys; "
            "from chmm_repro.platform_support import exclusive_lock; "
            "with_lock = exclusive_lock(Path(sys.argv[1])); with_lock.__enter__()"
        )
        with exclusive_lock(path):
            blocked = subprocess.run([sys.executable, "-c", check, str(path)], capture_output=True)
            assert blocked.returncode and any(
                error in blocked.stderr for error in (b"BlockingIOError", b"PermissionError")
            ), blocked.stderr
        subprocess.run([sys.executable, "-c", check, str(path)], check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", required=True)
    parser.add_argument("--native-dir", type=Path)
    parser.add_argument("--scaling-steps", type=int, default=180, choices=(100, 180))
    parser.add_argument("--repeats", type=int, default=3, choices=(2, 3))
    parser.add_argument("--conditions-only", action="store_true")
    args = parser.parse_args()
    evidence = Path("migration_verification")
    if args.conditions_only:
        scaling_result = json.loads((evidence / f"probe_{args.label}.json").read_text(encoding="utf-8"))
        count = scaling_result["four_processes_best_threads"]
        write_json(evidence / f"target_groups_{args.label}.json", {
            "processes": 4, "threads": count, "steps_per_chain": 300, "trials": condition_groups(count),
        })
        return
    assert (OUTPUT / "manifest.json").is_file()
    FormalRun(OUTPUT, CONFIG, DATA).initialize()
    test_lock()
    scaling = source_counts(args.scaling_steps, args.repeats)
    best = min((r for r in scaling if r["processes"] == 4), key=lambda r: r["group_ms_per_step"])
    resume, endpoint = measure_resume(evidence, best["threads"])
    source = OUTPUT / "source" / "chain_0" / "latest.npz"
    io = {"project": checkpoint_io(source, evidence)}
    if args.native_dir:
        io["wsl_native"] = checkpoint_io(source, args.native_dir)
    save_npz(evidence / f"endpoint_{args.label}.npz", **endpoint)
    write_json(evidence / f"probe_{args.label}.json", {
        "scaling": scaling, "scaling_steps": args.scaling_steps, "scaling_repeats": args.repeats,
        "four_processes_best_threads": best["threads"],
        "four_chain_resume": resume, "io": io, "manifest": "passed", "exclusive_lock": "passed",
        "numpy_blas": np.show_config(mode="dicts")["Build Dependencies"]["blas"],
        "scipy_blas": scipy.show_config(mode="dicts")["Build Dependencies"]["blas"],
    })
    print(json.dumps({"best": best, "resume": resume, "io": io}))


if __name__ == "__main__":
    main()
