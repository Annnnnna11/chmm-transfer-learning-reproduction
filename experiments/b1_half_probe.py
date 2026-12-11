"""Record a bounded four-chain source step-halving prefix using two worker slots."""
from experiments.b1_formal import ROOT, read, run_group

if __name__ == "__main__":
    plan=read(ROOT/"manifest.json")
    run_group(ROOT, plan, "source_half", "source", .0005, 1000000, 200000, workers=2)
