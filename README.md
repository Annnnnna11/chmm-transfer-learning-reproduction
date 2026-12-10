# CHMM Transfer Learning Reproduction

Independent partial reproduction of *Statistical Mechanics of Transfer Learning in Fully Connected Networks in the Proportional Limit*, Alessandro Ingrosso, Rosalba Pacelli, Pietro Rotondo and Federica Gerace, Physical Review Letters 134, 177301 (2025). [Paper](https://doi.org/10.1103/PhysRevLett.134.177301) · [Supplement](https://journals.aps.org/prl/supplemental/10.1103/PhysRevLett.134.177301) · [Chinese notes](README_zh.md)

The project studies transfer learning in a one-hidden-layer erf network using paired correlated hidden manifold (CHMM) data, a replica-symmetric saddle solver and a separate coupled Langevin simulator. [Research workflow](docs/research_workflow.md) · [Mathematical model](docs/mathematical_model.md) · [Formula registry](docs/formula_registry.md)

## Windows theory and archived controls

- Reference freeze gain is −0.049605. Row/column replacement and two additional predetermined instances retained negative freeze gains at reference parameters.
- All 72 theoretical points across 12 configurations passed R08. At width 2000, freeze gives +0.005941, while the best sampled finite coupling, γ=5, gives +0.010455. The full Figure 2(b) trend remains unresolved.
- The Windows theory scan and migration evidence remain in the root tree. The Mac completed the B1 numerical workflow and published its separate archive below. R08 theory acceptance and numerical equilibrium are separate assessments.

![Width sensitivity from the archived theoretical scan](results/chmm/full_parameter_sensitivity_rho01/A_width_theory.png)

## Final Mac B1 numerical results

The numerical program is complete. The study uses a finite, small CHMM system with training/test data generated from paired ReLU hidden manifolds and sign labels, and a width-100 erf student. The B1 run used $N_0=500$, $N_1=100$, $P_s=40$, $P_t=10$, $D_s=D_t=300$, 10,000 target test points, $\rho=0.1$, $\eta=q=1$, $T_s=T_t=0.01$, unit prior precisions, $dt=0.001$, float64 and master seed 5003. The theory uses the archived replica-symmetric saddles, and numerical tests target coupled Gibbs posteriors with Euler–Maruyama updates.

| Condition | B1 theoretical half MSE | Mac half MSE | Mac gain over scratch |
| --- | ---: | ---: | ---: |
| Scratch, γ=0 | 0.647477 | 0.651189 | 0 |
| Finite coupling, γ=1 | 0.629578 | 0.634324 | +0.016865 |
| Freeze | 0.659469 | 0.663782 | −0.012594 |

The slow-mixing study found wide training-input orthogonal subspaces. Their Gaussian Gibbs factor can be evolved exactly as an OU process or refreshed independently at recorded samples; the active coordinates and readout still undergo Euler updates. The refresh improved the measured B1 diagnostic sampling efficiency, with persistent slow mixing in the active and readout blocks. Seven final numerical groups each ran four chains with three million new evolution steps and one million subsequent collection steps. The Mac numerical estimates are **Diagnostic Only**. The five frozen F27 results are exact Gaussian conditionals at the selected source configurations; the source posterior remains unqualified. The finite-coupling and freeze gains have the same point-estimate signs as theory. Their diagnostic uncertainties and unresolved active-block discretization limit inference. This is a local small-system numerical study, with no claim of complete paper reproduction or large-network efficiency.

[Mac archive and reproduction entry points](archives/mac/README.md) · [Final report](archives/mac/results/chmm/final_b1/final_simulation_report.md) · [Quantitative comparison and uncertainty](archives/mac/results/chmm/final_b1/final_theory_comparison.md) · [Slow-mixing validation](archives/mac/results/chmm/slow_mixing/slow_mixing_validation_report.md)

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
- `archives/mac/` contains the Mac snapshot, raw scalar observations, code, configurations, tests, reports and final figures. Its [local-only artifact list](archives/mac/excluded_artifacts_manifest.csv) provides SHA-256 values. The original Windows files retain their existing paths.
- `migration_verification/` contains test, timing and recovery evidence. Exact recovery and checkpoint benchmarks require the retained local archive. [Omitted artifacts and restoration](docs/omitted_artifacts.csv)

The reference instance does not identify the authors' undisclosed parameters. See the [acceptance criteria](docs/acceptance_criteria.md) for convergence, finite-step checks and theory–simulation comparison.
