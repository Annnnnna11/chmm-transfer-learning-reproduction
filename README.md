# CHMM Transfer Learning Reproduction

Independent partial reproduction of *Statistical Mechanics of Transfer Learning in Fully Connected Networks in the Proportional Limit*, Alessandro Ingrosso, Rosalba Pacelli, Pietro Rotondo and Federica Gerace, Physical Review Letters 134, 177301 (2025). [Paper](https://doi.org/10.1103/PhysRevLett.134.177301) · [Supplement](https://journals.aps.org/prl/supplemental/10.1103/PhysRevLett.134.177301) · [Chinese notes](README_zh.md)

The project studies transfer learning in a one-hidden-layer erf network using paired correlated hidden manifold (CHMM) data, a replica-symmetric saddle solver and a separate coupled Langevin simulator. [Research workflow](docs/research_workflow.md) · [Mathematical model](docs/mathematical_model.md) · [Formula registry](docs/formula_registry.md)

## Results and status

- Reference freeze gain is −0.049605. Row/column replacement and two additional predetermined instances retained negative freeze gains at reference parameters.
- All 72 theoretical points across 12 configurations passed R08. At width 2000, freeze gives +0.005941, while the best sampled finite coupling, γ=5, gives +0.010455. The full Figure 2(b) trend remains unresolved.
- **B1 full numerical simulation is in progress on the Mac, pending final validation.** The formal directory contains historical snapshots. Theory acceptance does not establish Langevin equilibrium.

![Width sensitivity from the archived theoretical scan](results/chmm/full_parameter_sensitivity_rho01/A_width_theory.png)

## Environment and diagnostic commands

Use CPython 3.12.16 and the pinned lockfile. From Bash on macOS/Linux/WSL:

```sh
uv venv --python 3.12.16 .venv
uv pip sync --python .venv/bin/python requirements.lock
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLCONFIGDIR="$PWD/.mpl-cache"
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m chmm_repro --help
.venv/bin/python -m chmm_repro generate --config configs/chmm_diagnostic.json --data results/chmm/data/diagnostic.npz --out results/chmm/data/diagnostic_stats
.venv/bin/python -m chmm_repro pilot --config configs/chmm_diagnostic.json --data results/chmm/data/diagnostic.npz --out results/chmm/new_pilot
.venv/bin/python -m chmm_repro plot --data results/chmm/data/diagnostic.npz --run results/chmm/new_pilot --out results/chmm/new_figures
```

On Windows use the project’s Windows interpreter for the same modules. See [Windows/WSL setup](README_WINDOWS.md) and [migration evidence](docs/windows_takeover_report.md). The pilot is a small diagnostic. Use a disposable checkout when regenerating archived outputs.

## Reproduce the theory runs

Run the following modules with `python -m` from the repository root. The exact reference synthetic dataset is included at `results/chmm/data/reference.npz`. The master seed is 5003. Named training and test latent arrays preserve their respective row indices in original order.

| Analysis | Module arguments | Evidence |
|---|---|---|
| Theory discrepancy | `results.chmm.theory_audit_rho01.audit --rescan` | [Scan, derivations and freeze checks](results/chmm/theory_audit_rho01/theory_discrepancy_report.md). Recomputing the historical fixed-source F27 check requires the local checkpoint. |
| Data structure | `results.chmm.data_structure_audit_rho01.compare --workers 2` | [Three paired instances and kernel spectra](results/chmm/data_structure_audit_rho01/data_structure_discrepancy_report.md). The script regenerates omitted synthetic arrays from the frozen design. |
| Initial endpoints | `results.chmm.parameter_sensitivity_rho01.compare` | [Width and readout controls](results/chmm/parameter_sensitivity_rho01/parameter_sensitivity_report.md). |
| Full R01 | `results.chmm.full_parameter_sensitivity_rho01.run_scan --workers 4`, then `results.chmm.full_parameter_sensitivity_rho01.summarize` | [72 accepted points, timings and figures](results/chmm/full_parameter_sensitivity_rho01/full_parameter_sensitivity_report.md). |

## Repository layout and limits

- `chmm_repro/`, `configs/`, and `tests/` contain implementation, experiment settings and regression tests.
- `docs/` records derivations, risk decisions and progress. `results/chmm/` preserves theory and diagnostic results, including negative results.
- `migration_verification/` contains test, timing and recovery evidence. Exact recovery and checkpoint benchmarks require the retained local archive. [Omitted artifacts and restoration](docs/omitted_artifacts.csv)

The reference instance does not identify the authors' undisclosed parameters. See the [acceptance criteria](docs/acceptance_criteria.md) for convergence, finite-step checks and theory–simulation comparison.
