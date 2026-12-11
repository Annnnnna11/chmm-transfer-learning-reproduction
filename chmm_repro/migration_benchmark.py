"""Bounded CPU benchmark with native Windows-compatible spawn."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np

from .config import load_config, rng, write_json
from .data import CHMM
from .formal_chains import save_npz
from .model import GibbsEnergy, Weights
from .platform_support import peak_rss_bytes
from .sampling import langevin_step
from .theory import solve_points


def worker(index, kind, steps):
    config = load_config("studies/01_reference_reproduction/configs/chmm_reference.json")
    data = CHMM.load("data/reference.npz", config.data)
    generator = rng("migration_benchmark", kind, index)
    frozen = kind == "freeze"
    fixed = Weights.initialize(config.width, config.data.n0, config.source, generator).hidden
    if kind == "source":
        model = GibbsEnergy(data.xs, data.ys, config.source)
    else:
        model = GibbsEnergy(data.xt, data.yt, config.target, 0 if frozen else 1, fixed, frozen)
    weights = Weights.initialize(config.width, config.data.n0, model.prior, generator,
                                 fixed if kind!="source" else None)
    for _ in range(5):
        langevin_step(model, weights, .001, generator)
    begin = perf_counter()
    for _ in range(steps):
        langevin_step(model, weights, .001, generator)
    end = perf_counter()
    return {"worker":index,"start":begin,"end":end,"seconds_per_step":(end-begin)/steps,
            "peak_rss_bytes":peak_rss_bytes(),"blas_numpy":np.show_config(mode="dicts").get("Build Dependencies",{})}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--steps",type=int, default=120,choices=range(20,301), metavar="20..300")
    parser.add_argument("--output",type=Path,default=Path("migration_benchmark.json"))
    args=parser.parse_args()
    configs=[]
    keys=("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS")
    for kind,processes,threads in [("source",1,1),("source",1,2),("source",4,1),("source",4,2),
                                    ("target",1,1),("freeze",1,1)]:
        os.environ.update(dict.fromkeys(keys,str(threads)))
        with ProcessPoolExecutor(max_workers=processes,mp_context=mp.get_context("spawn")) as pool:
            jobs=[pool.submit(worker,i,kind,args.steps) for i in range(processes)]
            rows=[job.result() for job in jobs]
        seconds=max(x["end"] for x in rows)-min(x["start"] for x in rows)
        configs.append({"kind":kind,"processes":processes,"blas_threads_requested":threads,
                        "steps_per_chain":args.steps,"parallel_seconds":seconds,"workers":rows,
                        "projected_hours_50000_each":seconds/args.steps*50000/3600})
    ref=Path("studies/01_reference_reproduction/results/formal_rho01/source/chain_0/latest.npz")
    with TemporaryDirectory(dir=Path.cwd()) as temp:
        p=Path(temp)/"checkpoint.npz"; shutil.copyfile(ref,p)
        t=perf_counter()
        with np.load(p,allow_pickle=False) as file:
            args_npz={k:file[k] for k in file.files}
        read=perf_counter()-t
        t=perf_counter(); save_npz(p,**args_npz); write=perf_counter()-t
    config=load_config("studies/01_reference_reproduction/configs/chmm_reference.json")
    data=CHMM.load("data/reference.npz",config.data)
    t=perf_counter(); theory,_=solve_points(data,config); theory_seconds=perf_counter()-t
    write_json(args.output,{"macos_four_source_50000_hours":.26,"configurations":configs,
                            "checkpoint":{"bytes":ref.stat().st_size,"read_seconds":read,"write_seconds":write},
                            "theory_seconds":theory_seconds,"theory_statuses":[p["status"] for p in theory["points"]],
                            "controller_peak_rss_bytes":peak_rss_bytes(),
                            "scope":"isolated diagnostic only; formal states are read-only"})


if __name__=="__main__":
    main()
