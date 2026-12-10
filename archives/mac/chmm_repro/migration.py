"""Read-only archive/checkpoint verification and short isolated recovery."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import time

import numpy as np

from .config import load_config, sha256, write_json
from .data import CHMM
from .formal import CONFIG, DATA, OUTPUT, FormalRun
from .formal_chains import advance, chain_context, diagnostics


def inspect(root, *, full=False):
    config = load_config(CONFIG)
    digest = sha256(DATA)
    data = CHMM.load(DATA, config.data)
    manifest = json.loads((root/"manifest.json").read_text())["identity"]
    if digest != manifest["data_sha256"] or sha256(CONFIG) != manifest["config_sha256"]:
        raise ValueError("manifest data/config digest mismatch")
    chains=[]
    for i in range(4):
        folder=root/"source"/f"chain_{i}"
        path=folder/"latest.npz"
        with np.load(path,allow_pickle=False) as a:
            step=int(a["step"])
            identity=json.loads(str(a["identity"]))
            assert identity==chain_context("source",i,.001,config,digest)
            shape=(config.width,config.data.n0)
            assert a["hidden"].shape==shape and a["readout"].shape==(config.width,)
            assert all(a[n].dtype==np.float64 and np.isfinite(a[n]).all() for n in ("hidden","readout"))
            state=json.loads(str(a["rng_state"]))
            rng=np.random.Generator(np.random.PCG64())
            rng.bit_generator.state=state
            trace=a["trace"]
            names=list(a["trace_names"])
            assert trace.shape==(step//1000+1,len(names))
            assert np.array_equal(trace[:,0],np.arange(step//1000+1)*1000)
            assert np.isfinite(np.delete(trace,names.index("source_distance_sq"),axis=1)).all()
            assert not str(a["failure"])
            shards=a["shards"].tolist()
        all_steps=[]
        for name in shards:
            assert Path(name).name==name
            with np.load(folder/name,allow_pickle=False) as a:
                s=a["steps"]
                all_steps.extend(s.tolist())
                if full:
                    for field, dimensions in (("hidden",shape),("readout",(config.width,))):
                        values=a[field]
                        assert values.shape==(len(s),*dimensions)
                        assert values.dtype==np.float64 and np.isfinite(values).all()
        assert all_steps==list(range(1000,step+1,1000))
        chains.append({"chain":i,"step":step,"trace_rows":len(trace),"shards":len(shards),
                       "archived_draws_including_burn_in":len(all_steps),"rng":state["bit_generator"],
                       "latest_sha256":sha256(path),"identity_paths":"none"})
    # Only latest.npz references its shards. Test two continuations of the same state in isolation.
    with TemporaryDirectory() as work:
        destinations=[Path(work)/n for n in ("direct","split")]
        original=root/"source"/"chain_0"/"latest.npz"
        for folder in destinations:
            folder.mkdir()
            shutil.copyfile(original,folder/"latest.npz")
        step=chains[0]["step"]
        for folder,end in ((destinations[0],step+2),(destinations[1],step+1),(destinations[1],step+2)):
            assert advance(folder,"source",0,.001,end,time.time()+90,config,data,digest)["step"]==end
        with np.load(destinations[0]/"latest.npz") as a,np.load(destinations[1]/"latest.npz") as b:
            for key in ("step","hidden","readout","rng_state","trace","identity"):
                np.testing.assert_array_equal(a[key],b[key])
        assert sha256(original)==chains[0]["latest_sha256"]
    old=json.loads((root/"source"/"diagnostics.json").read_text())
    burn=FormalRun.next_burn(None,old,.001)
    current=diagnostics(root/"source",burn,.001,group="source")
    theory=json.loads((root/"theory.json").read_text())
    assert theory["dataset_sha256"]==digest
    with np.load(root/"theory_predictions.npz",allow_pickle=False) as a:
        assert len(a.files)==6 and all(a[k].shape==(config.data.test,) and np.isfinite(a[k]).all() for k in a.files)
    return {"data_sha256":digest,"config_sha256":sha256(CONFIG),"chains":chains,
            "shard_payloads_checked":full,"isolated_two_step_resume":"bitwise equal on host",
            "gates":json.loads((root/"gate_status.json").read_text()),"recovered_source_diagnostics":current,
            "theory":[{"gamma":p["gamma"],"status":p["status"],"test_loss":p["test_loss"]} for p in theory["points"]]}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full",action="store_true",help="load and validate every sample array")
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    result=inspect(OUTPUT,full=args.full)
    if args.output:
        write_json(args.output,result)
    print(f"Verified {len(result['chains'])} checkpoints; source accepted: "
          f"{result['recovered_source_diagnostics']['accepted']}; isolated resume passed")


if __name__=="__main__":
    main()
