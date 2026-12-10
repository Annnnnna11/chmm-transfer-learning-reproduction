"""Render public observation tables and traces without model or sampler execution."""
import argparse
import csv
import json
from pathlib import Path

from tools import analyze_slow_mixing as slow
from tools import final_b1_report as final
import numpy as np


def json_file(path):
    return json.loads(path.read_text(encoding="utf8"))


def observations(root):
    with np.load(root/"public_traces.npz",allow_pickle=False) as stored:
        return {entry["source"]:stored[entry["key"]] for entry in json_file(root/"public_trace_index.json")}


def final_plots(output):
    root=final.ROOT
    original=observations(root)
    groups={p.stem:json_file(p) for p in sorted((root/"groups").glob("*.json"))}
    histories={}
    for group in groups:
        traces=[original[f"checkpoints/{group}/chain_{lane}/latest.npz"] for lane in range(4)]
        n=min(map(len,traces))
        histories[group]=np.stack([trace[:n] for trace in traces])
    with (root/"final_loss_decomposition.csv").open(encoding="utf8") as source:
        theory=[{"gamma":r["gamma"] if r["gamma"]=="freeze" else int(r["gamma"]),
                 **{key:float(r[key]) for key in ("loss","predictive_mean_error","connected_variance","source_variance")}}
                for r in csv.DictReader(source) if r["label"]=="theory"]
    for r in theory:
        r["gain"]=theory[0]["loss"]-r["loss"]
    with (root/"final_runtime_summary.csv").open(encoding="utf8") as source:
        runtime=[{**r,"seconds":float(r["seconds"]),"new_steps":int(r["new_steps"])} for r in csv.DictReader(source)]
    final.render_figures(groups,json_file(root/"final_summary.json")["conditions"],theory,runtime,
                         histories=histories,output=output/"final_b1")


def slow_plots(output):
    root=slow.ROOT
    original=observations(root)
    batches=json_file(root/"batches.json")
    data={(role,method):slow.get_traces(role,method,batches,
         values=[original[f"chains/{role}/{method}/lane{lane}.npz"] for lane in range(4)])
          for role in slow.ROLES for method in slow.METHODS}
    slow.figures(data,json_file(root/"diagnostics.json"),json_file(root/"benchmark_raw.json"),
                 output=output/"slow_mixing")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    final_plots(args.output)
    slow_plots(args.output)
