# Mac numerical simulation archive

This directory preserves the Mac implementation and experiments in their original relative layout. The existing top-level Windows implementation, theory analyses and migration verification remain available at the [repository root](../../README.md). [Mac–Windows file comparison](overlap_with_windows.csv) records byte-level overlap. Different versions remain in their respective trees.

## Evidence index

| Stage | Scientific evidence | Original observations |
| --- | --- | --- |
| Initial small pilot | [Pilot comparison](results/chmm/pilot/comparison.csv), [implementation checks](docs/local_reproduction_report.md) | [Pilot outputs](results/chmm/pilot/) |
| Reference 500-wide sampling | [Formal report](results/chmm/formal_rho01/report.md), [diagnostics](results/chmm/formal_rho01/final_diagnostics.json) | [Four scalar trajectories](results/chmm/formal_rho01/public_traces.npz) |
| Step, temperature and curvature | [Dynamics report](results/chmm/exploratory_dynamics/exploratory_dynamics_report.md), [curvature](results/chmm/exploratory_dynamics/checkpoint_curvature_bound.json) | [Scalar trajectories](results/chmm/exploratory_dynamics/public_traces.npz) |
| Fixed-ratio A1/A2/B1/B2 | [Small-scale report](results/chmm/small_scale/small_scale_simulation_report.md), [theory points](results/chmm/small_scale/theory_points.csv) | [B1/B2 short trajectories](results/chmm/small_scale/public_traces.npz) |
| Original B1 full Langevin | [B1 report](results/chmm/B1_formal/B1_full_simulation_report.md), [F27 check](results/chmm/B1_formal/frozen_validation.csv) | [Scalar trajectories](results/chmm/B1_formal/public_traces.npz) |
| Orthogonal sampling and A/B/C | [Derivation](results/chmm/slow_mixing/slow_mixing_mathematical_derivation.md), [validation](results/chmm/slow_mixing/slow_mixing_validation_report.md), [benchmarks](results/chmm/slow_mixing/slow_mixing_benchmark.csv) | [Scalar trajectories](results/chmm/slow_mixing/public_traces.npz), [Gaussian validation](results/chmm/slow_mixing/gaussian_validation.npz) |
| Final B1 run | [Run report](results/chmm/final_b1/final_simulation_report.md), [research summary](results/chmm/final_b1/final_research_summary.md), [theory comparison](results/chmm/final_b1/final_theory_comparison.csv), [sampling decisions](results/chmm/final_b1/final_sampling_decisions.csv) | [Scalar trajectories](results/chmm/final_b1/public_traces.npz), [prediction moments](results/chmm/final_b1/moments/), [figures](results/chmm/final_b1/figures/) |

Each supplemental `public_traces.npz` contains the observation array at the archived recording cadence, without network weights or RNG state. Its adjacent `public_trace_index.json` supplies series names, source checkpoint hashes and columns. Failed and unresolved runs remain in the archive. For derived final report paths, see the table above. Earlier Windows evidence is indexed in the root README.

## Environment and read-only checks

Use Python 3.12.16 and the pinned [requirements.lock](requirements.lock). From the repository root on macOS or WSL:

```sh
uv venv --python 3.12.16 .venv
uv pip sync --python .venv/bin/python requirements.lock
repo="$PWD"
cd archives/mac
"$repo/.venv/bin/python" -m tools.use_shared_reference
OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 MPLCONFIGDIR="$repo/.mpl-cache" \
  "$repo/.venv/bin/python" -m unittest discover -s tests -v
MPLCONFIGDIR="$repo/.mpl-cache" "$repo/.venv/bin/python" -m tools.replot_public_archive --output "$repo/figure-check"
```

The materialization command checks and copies the existing public synthetic dataset byte-for-byte. It does not regenerate it. On Windows, use the project’s Windows interpreter and the same Python modules. The replot command reads public summaries and scalar traces and writes to the requested output directory. It does not simulate Langevin chains or solve saddle equations.

The recorded run entry points are `python -m tools.slow_mixing` and `python -m tools.final_b1_entry`. Other historical stage commands are recorded in their run reports. These are documentation of the completed runs. Exact checkpoint continuation and regeneration of prediction moments from all retained weight samples require the original local data and authorized runtime. Restore only into a separate checkout. Verify the SHA-256 first using the [artifact manifest](excluded_artifacts_manifest.csv). Public figures are reproducible without the private checkpoint shards.

## Local-only material

Detailed exclusions record each checkpoint/shard, large raw CSV replacement, migration package and paper copy. The shared reference record is a deduplication, not an unavailable dataset. Virtual environments, caches, build intermediates and credentials are outside the public snapshot. Publisher materials can be accessed through the [paper](https://doi.org/10.1103/PhysRevLett.134.177301), [supplement](https://journals.aps.org/prl/supplemental/10.1103/PhysRevLett.134.177301) and [arXiv record](https://arxiv.org/abs/2407.07168). [SHA-256 and upload inventory](upload_file_manifest.csv) · [Archive report](mac_final_archiving_report.md)
