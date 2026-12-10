# CHMM 局部论文复现

本项目实现该论文的 CHMM 数据生成、单隐藏层耦合 Langevin、条件后验诊断及独立理论求解。Figure 2(b) 提供对照方式。当前结果来自小规模诊断和参考尺寸的性能测量。完整论文准备成果见 [研究文档索引](docs/README.md)。

## 环境与入口

在项目根目录创建 Python 3.12 环境。实际验证版本为 3.12.16，依赖版本固定在 requirements.lock。

```sh
uv venv --python 3.12.16 .venv
uv pip sync --python .venv/bin/python requirements.lock
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
.venv/bin/python -m unittest discover -s tests -v
```

```sh
.venv/bin/python -m chmm_repro generate --config configs/chmm_diagnostic.json --data results/chmm/data/diagnostic.npz --out results/chmm/data/diagnostic_stats
.venv/bin/python -m chmm_repro pilot --config configs/chmm_diagnostic.json --data results/chmm/data/diagnostic.npz --out results/chmm/pilot
MPLCONFIGDIR="$PWD/.mpl-cache" .venv/bin/python -m chmm_repro plot --data results/chmm/data/diagnostic.npz --run results/chmm/pilot --out results/chmm/figures
```

参考配置 `configs/chmm_reference.json` 可用于生成数据和执行短时 `benchmark`。它保留论文尺寸与用户确认的参数。每条链在 NPZ checkpoint 中保存步数、权重、RNG 状态和已保留轨迹。固定采样计划下重跑同一路径会恢复进度。在 Python API 中可增加保留样本预算并延续原链。选择新输出目录可保留原运行证据。

## 结果

- [局部复现代码验收](docs/local_reproduction_report.md)
- [配置和公式交接](docs/local_reproduction_plan.md)
- [小规模理论与模拟数值](results/chmm/pilot/comparison.csv)
- [参考尺寸 microbenchmark](results/chmm/benchmark.json)
- [诊断图与统计输出](results/chmm/figures/)

## 正式参考运行（ρ=0.1）

正式结果单独保存在 [formal_rho01](results/chmm/formal_rho01/)，历史 pilot 保留。监督程序把最新阶段、各链已保存步数和剩余计算预算写到 [status.json](results/chmm/formal_rho01/status.json)。每条链的 latest.npz 记录模型、随机数状态、观测轨迹和已提交的数据分片。运行结束后，同一目录生成 report.md、诊断统计和图像，并更新研究进度与风险登记。

监督程序中断后，可在原预算内从项目根目录恢复。并发启动第二个监督程序会被文件锁拒绝。

```sh
OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 MPLCONFIGDIR="$PWD/.mpl-cache" .venv/bin/python -m chmm_repro.formal --root results/chmm/formal_rho01
```

若原启动的四条源链在首次 150000 步检查之前全部停止，应先确认后台工作进程已退出，再以 `--bootstrap-finished` 续跑现有 checkpoint。此选项与普通续跑共用原截止时间。
