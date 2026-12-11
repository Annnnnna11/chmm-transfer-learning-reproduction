"""Budgeted B1 phase control, with independent diagnostic branches."""
from pathlib import Path
import json
import time

import numpy as np

from experiments.b1_formal import ROOT, BLOCK, diagnose_group, initialize, read, run_group
from chmm_repro.config import sha256, write_json
from chmm_repro.formal_chains import save_npz
from chmm_repro.platform_support import exclusive_lock

METRICS = ("test_loss", "readout_mean_sq")


def available(group):
    steps = []
    for lane in range(4):
        path = ROOT/group/f"chain_{lane}/latest.npz"
        if not path.exists():
            return 0
        with np.load(path, allow_pickle=False) as cp:
            steps.append(int(cp["step"]))
    return min(steps)


def advance(plan, group, role, dt, step, burn, fixed=None, deadline=None):
    archived = ROOT/group/f"diagnostic_{step:09d}_burn{burn:09d}.json"
    if available(group) >= step and archived.exists():
        return read(archived)
    return run_group(ROOT, plan, group, role, dt, step, burn, fixed, deadline)


def compare_steps(coarse, fine):
    output = {"accepted": coarse["accepted"] and fine["accepted"], "metrics": {}, "status": "Unresolved"}
    if not coarse.get("metrics") or not fine.get("metrics"):
        return output
    for name in METRICS:
        a, b = coarse["metrics"][name], fine["metrics"][name]
        difference = a["mean"] - b["mean"]
        error = np.hypot(a["mcse"], b["mcse"])
        tolerance = .01*abs(b["mean"])
        equivalence = abs(difference)+1.96*error <= tolerance
        output["accepted"] &= bool(equivalence)
        output["metrics"][name] = {"coarse_mean": a["mean"], "fine_mean": b["mean"],
                                   "difference": difference, "nominal_combined_mcse": error,
                                   "tolerance": tolerance, "equivalence": equivalence}
    output["status"] = "Passed" if output["accepted"] else "Unresolved"
    return output


def fixed_end(draw_name, lane, steps, *, diagnostic):
    path = ROOT/"fixed"/f"{draw_name}.npz"
    source = ROOT/"source"/f"chain_{lane}"/f"draw_{steps:09d}.npz"
    with np.load(source, allow_pickle=False) as cp:
        save_npz(path, **{key: cp[key] for key in ("hidden", "readout", "step")})
    write_json(path.with_suffix(".json"), {"lane": lane, "step": steps, "sha256": sha256(path),
                "status": "Diagnostic Only" if diagnostic else "Accepted Source Draw"})
    return path


def conditional(plan, fixed, auxiliary, cutoff):
    tag = "auxiliary" if auxiliary else fixed.stem
    step = 200000
    burn = 100000
    coarse = advance(plan, tag+"_gamma1", "gamma1", .001, step, burn, fixed, cutoff)
    frozen = advance(plan, tag+"_freeze", "freeze", .001, step, burn, fixed, cutoff)
    fine = advance(plan, tag+"_gamma1_half", "gamma1", .0005, 2*step, 2*burn, fixed, cutoff)
    comparison = compare_steps(coarse, fine)
    if not auxiliary:
        while not comparison["accepted"] and time.time() + 700 < cutoff and step < 3000000:
            step += 200000
            coarse = advance(plan, tag+"_gamma1", "gamma1", .001, step, burn, fixed, cutoff)
            fine = advance(plan, tag+"_gamma1_half", "gamma1", .0005, 2*step, 2*burn, fixed, cutoff)
            comparison = compare_steps(coarse, fine)
        if frozen.get("metrics"):
            for target in (400000, 800000, 1600000, 3000000):
                if frozen["accepted"] or time.time()+180 >= cutoff:
                    break
                frozen = advance(plan, tag+"_freeze", "freeze", .001, target, burn, fixed, cutoff)
    write_json(ROOT/(tag+"_conditions.json"), {"fixed": str(fixed), "diagnostic_only": auxiliary,
                 "gamma1": coarse, "gamma1_step": comparison, "freeze_langevin": frozen})
    return not auxiliary and comparison["accepted"]


def drive():
    plan = initialize(ROOT)
    deadline = plan["compute_deadline"]
    # Reserve wall time for same-duration half-step and conditional diagnostics.
    primary_cutoff = deadline - 30*60
    state = {}
    for role in ("source", "scratch"):
        state[role] = read(ROOT/role/"diagnostic_000200000_burn000100000.json")
    milestones = (250000, 300000, 400000, 500000, 750000, 1000000, 1500000, 2000000,
                  2500000, 3000000, 4000000, 5000000, 6500000, 8000000)
    burns = {role: 100000 for role in state}
    half = {}
    step_check = {}
    for target in milestones:
        for role in ("source", "scratch"):
            if step_check.get(role, {}).get("accepted") or time.time() + 100 >= primary_cutoff:
                continue
            previous = state[role]
            if target in (500000, 1000000, 2000000, 4000000):
                keys = ("test_loss", "energy", "hidden_sq_norm", "readout_mean_sq")
                persistent = sum(not previous["metrics"].get(k, {}).get("drift_ok", False) for k in keys)
                if persistent >= 2:
                    burns[role] = min(target//2//BLOCK*BLOCK, 1000000)
            diag = advance(plan, role, role, .001, target, burns[role], deadline=primary_cutoff)
            if diag.get("metrics"):
                state[role] = diag
            if diag.get("accepted"):
                fine_group = role+"_half"
                remaining = 2*target-available(fine_group)
                spent = max(x["seconds"]/max(1, x["reached"]-x["started_at"]) for x in diag["workers"])
                if time.time()+remaining*spent*1.2+300 < deadline:
                    half[role] = advance(plan, fine_group, role, .0005, 2*target, 2*burns[role],
                                         deadline=deadline-180)
                    step_check[role] = compare_steps(diag, half[role])
        write_json(ROOT/"stages.json", {"primary": state, "half": half, "step_checks": step_check})
        if all(step_check.get(role, {}).get("accepted") for role in state) or time.time()+100 >= primary_cutoff:
            break
    source_pass = step_check.get("source", {}).get("accepted", False)
    if not source_pass and time.time()+180 < deadline:
        end = min(500000, state["source"]["end"])
        birth = min(state["source"]["burn"], end//2)//BLOCK*BLOCK
        coarse = diagnose_group(ROOT, "source", "source", .001, end, birth)
        fine = advance(plan, "source_half", "source", .0005, end*2, birth*2, deadline=deadline-460)
        half["source_diagnostic"] = fine
        step_check["source_diagnostic"] = compare_steps(coarse, fine)
    if not source_pass:
        if time.time()+100 < deadline:
            fixed = fixed_end("diagnostic_lane0", 0, state["source"]["end"], diagnostic=True)
            conditional(plan, fixed, True, deadline-10)
    else:
        diag = state["source"]
        begin, end = diag["burn"], diag["end"]
        width = end-begin
        picked = [begin+int(width*f)//BLOCK*BLOCK for f in (.125,.5,.5,.5,.875)]
        separation = max(diag["metrics"][m]["iat_steps"] for m in METRICS)
        if picked[-1]-picked[0] >= 2*separation:
            fixed_sources = [fixed_end(f"source_{i:02d}", lane, step, diagnostic=False)
                             for i, (lane, step) in enumerate(zip((0,1,2,3,0),picked))]
            for fixed in fixed_sources:
                if time.time()+120 >= deadline:
                    break
                conditional(plan, fixed, False, deadline-10)
        else:
            write_json(ROOT/"selection_hold.json", {"reason": "insufficient separation on reused source lane",
                                                   "proposed_steps": picked, "iat_steps": separation})
    write_json(ROOT/"stages.json", {"primary": state, "half": half, "step_checks": step_check})


if __name__ == "__main__":
    with exclusive_lock(ROOT/"runner.lock"):
        drive()
