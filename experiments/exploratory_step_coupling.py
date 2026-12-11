"""Compare two source step sizes using identical Brownian increments."""
from dataclasses import dataclass
import json
from pathlib import Path
import time

from experiments.exploratory_dynamics import CONFIG

import numpy as np

from chmm_repro.config import load_config, rng, write_json
from chmm_repro.data import CHMM
from chmm_repro.model import GibbsEnergy, Weights
from chmm_repro.sampling import langevin_step


@dataclass(frozen=True)
class NoisePair:
    hidden: np.ndarray
    readout: np.ndarray


class SuppliedNoise:
    def __init__(self, pair):
        self.draws = iter((pair.hidden, pair.readout))

    def standard_normal(self, shape):
        values = next(self.draws)
        if values.shape != (shape if isinstance(shape, tuple) else (shape,)):
            raise ValueError("Brownian increment shape mismatch")
        return values


def rms(values):
    return np.sqrt(np.mean(values**2))


def main():
    settings = json.loads(CONFIG.read_text())
    root = Path(settings["output"])
    manifest = json.loads((root / "manifest.json").read_text())
    config = load_config(settings["reference_config"])
    data = CHMM.load(settings["reference_data"], config.data)
    model = GibbsEnergy(data.xs, data.ys, config.source)
    with np.load(root / "initial/checkpoint0.npz", allow_pickle=False) as saved:
        initial = Weights(saved["hidden"], saved["readout"])
    results = []
    started = time.monotonic()
    for dt in (.002, .005):
        coarse = Weights(initial.hidden.copy(), initial.readout.copy())
        fine = Weights(initial.hidden.copy(), initial.readout.copy())
        gen = rng("exploratory_dynamics", "brownian_coupling", dt, "checkpoint0")
        steps = round(2/dt)
        rows = []
        for step in range(1, steps + 1):
            if time.time() >= manifest["deadline_unix"]-10:
                break
            draws = [NoisePair(gen.standard_normal(initial.hidden.shape),
                               gen.standard_normal(initial.readout.shape)) for _ in range(2)]
            merged = NoisePair((draws[0].hidden+draws[1].hidden)/np.sqrt(2),
                               (draws[0].readout+draws[1].readout)/np.sqrt(2))
            langevin_step(model, coarse, dt, SuppliedNoise(merged))
            for draw in draws:
                langevin_step(model, fine, dt/2, SuppliedNoise(draw))
            if step % 25:
                continue
            a, b = (model.observables(state, data.x_source_test, data.y_source_test)
                    for state in (coarse, fine))
            rows.append({
                "physical_time": step*dt,
                "hidden_coarse_minus_fine_rms": rms(coarse.hidden-fine.hidden),
                "readout_coarse_minus_fine_rms": rms(coarse.readout-fine.readout),
                "hidden_fine_displacement_rms": rms(fine.hidden-initial.hidden),
                "readout_fine_displacement_rms": rms(fine.readout-initial.readout),
                "coarse_minus_fine": {metric: a[metric]-b[metric] for metric in
                    ("test_loss", "train_loss", "hidden_sq_norm", "readout_mean_sq", "energy")},
            })
        results.append({"coarse_dt": dt, "fine_dt": dt/2, "target_steps": steps,
                        "last_recorded_time": rows[-1]["physical_time"] if rows else 0, "trace": rows})
    write_json(root / "brownian_step_coupling.json", {
        "status": "Diagnostic Only", "initial": "checkpoint0", "temperature": config.source.temperature,
        "design": "One coarse increment equals the sum of the two fine Brownian increments.",
        "comparison": "Local path sensitivity; no stationary-bias or sampling-uncertainty estimate.",
        "runtime_seconds": time.monotonic()-started, "cases": results,
    })


if __name__ == "__main__":
    main()
