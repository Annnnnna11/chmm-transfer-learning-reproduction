# CHMM Transfer Learning Reproduction

Independent partial reimplementation of *Statistical Mechanics of Transfer Learning in Fully Connected Networks in the Proportional Limit*, Physical Review Letters 134, 177301 (2025). DOI: https://doi.org/10.1103/PhysRevLett.134.177301

## 当前状态

实现 CHMM 数据生成、单隐藏层 erf 网络、耦合 Langevin、条件后验诊断及独立理论求解。13项自动测试通过。已有短链未通过平衡态诊断，当前结果只用于诊断，不能视为定量复现成功。正式运行目录仅含历史状态与理论输出快照，不能用来判断运行进程的实时状态。

## 环境与使用

验证环境为 Python 3.12.16，依赖固定于 requirements.lock。

```sh
uv venv --python 3.12.16 .venv
uv pip sync --python .venv/bin/python requirements.lock
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m chmm_repro --help
```

小规模诊断入口：

```sh
.venv/bin/python -m chmm_repro generate --config configs/chmm_diagnostic.json --data results/chmm/data/diagnostic.npz --out results/chmm/data/diagnostic_stats
.venv/bin/python -m chmm_repro pilot --config configs/chmm_diagnostic.json --data results/chmm/data/diagnostic.npz --out results/chmm/new_pilot
MPLCONFIGDIR="$PWD/.mpl-cache" .venv/bin/python -m chmm_repro plot --data results/chmm/data/diagnostic.npz --run results/chmm/new_pilot --out results/chmm/new_figures
```

## 材料

- [阶段报告 PDF](deliverables/CHMM_阶段报告.pdf) 与 [Word](deliverables/CHMM_阶段报告.docx)
- [实现验收记录](docs/local_reproduction_report.md) 与 [方法规范](docs/local_reproduction_plan.md)
- `chmm_repro/`：实现；`configs/`：配置；`tests/`：自动验证
- `results/chmm/pilot/`：未收敛的小规模诊断原始输出
- `results/chmm/data/`：固定数据及统计；`results/chmm/figures/`：诊断图
- `results/chmm/benchmark.json`：参考尺寸性能测量

主种子为5003。正式参考配置与诊断配置分别管理。未完成的正式采样大型权重未收入此仓库。本仓库只整理小项目；文档中对完整论文准备阶段材料的历史链接可能不可用。后续仍需完成平衡态验收、步长复核及正式理论与数值对照。
