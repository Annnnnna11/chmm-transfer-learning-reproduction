"""Finish the dependency report, then run the authorized B1 pipeline without a manual gate."""
import os
import subprocess
import sys
import time

from experiments.final_b1 import ROOT,PILOT,read
from chmm_repro.config import write_json
from chmm_repro.platform_support import exclusive_lock


def run(module,*args,log):
    env=dict(os.environ,MPLCONFIGDIR=".mpl-cache",OPENBLAS_NUM_THREADS="1",
             VECLIB_MAXIMUM_THREADS="1",OMP_NUM_THREADS="1")
    with log.open("a",encoding="utf8") as file:
        return subprocess.run([sys.executable,"-m",module,*args],stdout=file,stderr=subprocess.STDOUT,
                              env=env,check=False).returncode


def prior_ready():
    ledger=PILOT/"batches.json"
    if not ledger.exists():
        return False
    rows=read(ledger)
    finished={(r["role"],r["method"]) for r in rows if r["requested"]==500000
              and all(l["last_complete"]>=500000 for l in r["lanes"])}
    return len(finished)==9


def main():
    budget=read(ROOT/"budget.json")
    entry=ROOT/"entry.log"
    while time.time()<budget["compute_deadline"]:
        try:
            with exclusive_lock(PILOT/"run.lock"):
                break
        except BlockingIOError:
            time.sleep(5)
    print("Prior worker released lock.",flush=True)
    if not prior_ready():
        if run("experiments.slow_mixing","run",log=PILOT/"experiment.log") or not prior_ready():
            raise RuntimeError("Could not finish prerequisite A/B/C comparison in its original budget.")
    if run("experiments.analyze_slow_mixing",log=entry) or run("experiments.slow_mixing_report",log=entry):
        raise RuntimeError("Could not generate prerequisite evidence")
    print("A/B/C diagnostics and report archived.",flush=True)
    if run("unittest","discover","-s","tests","-v",log=ROOT/"regression.log"):
        write_json(ROOT/"test_regression.json",{"passed":False})
        raise RuntimeError("regression checks failed")
    regression=(ROOT/"regression.log").read_text()
    import re
    count=int(re.findall(r"Ran (\d+) tests",regression)[-1])
    write_json(ROOT/"test_regression.json",{"passed":True,"tests_run":count,"log":"regression.log"})
    if run("experiments.final_b1",log=ROOT/"execution.log"):
        raise RuntimeError("B1 sampler halted; inspect the checkpointed execution log")
    if run("experiments.final_b1_report",log=entry):
        raise RuntimeError("Could not render the final report")


if __name__=="__main__":
    main()
