"""CLI for data generation, authorized diagnostics, benchmarks and replotting."""
import argparse
from pathlib import Path

from .config import load_config
from .data import CHMM, generate, statistics


def main():
    parser = argparse.ArgumentParser(prog="python -m chmm_repro", description="Reference/pilot utility CLI; final B1 protocol and results: studies/03_small_scale_simulation/README.md")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("generate","pilot","benchmark"):
        command = commands.add_parser(name)
        command.add_argument("--config", type=Path, required=True)
        command.add_argument("--data", type=Path, required=True)
        command.add_argument("--out", type=Path, required=True)
    plot = commands.add_parser("plot")
    plot.add_argument("--data", type=Path, required=True)
    plot.add_argument("--out", type=Path, required=True)
    plot.add_argument("--run", type=Path)
    args = parser.parse_args()
    if args.command == "plot":
        from .plots import data_plots, run_plots
        data_plots(CHMM.load(args.data), args.out)
        if args.run:
            run_plots(args.run, args.out)
        return
    config = load_config(args.config)
    if args.command == "generate":
        if args.data.exists():
            data = CHMM.load(args.data, config.data)
        else:
            data = generate(config.data)
            data.save(args.data)
        statistics(data,args.out)
    else:
        from .experiments import benchmark, run_pilot
        if args.command == "pilot":
            run_pilot(config,args.data,args.out)
        else:
            benchmark(config,args.data,args.out)


if __name__ == "__main__":
    main()
