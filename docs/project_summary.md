# CHMM 耦合 Langevin 动力学与迁移学习理论验证 — 项目总结

## 1. 项目主题与定位

本项目是对 *Physical Review Letters* **134**, 177301 (2025)（*Statistical Mechanics of Transfer Learning in Fully Connected Networks in the Proportional Limit*）的**独立局部复现**，聚焦其中与**数据建模**和**随机过程**最紧密的核心切片：

- **数据建模**：在 **Correlated Hidden Manifold Model (CHMM)** 下，通过潜变量与特征矩阵列替换比例 $\rho$ 构造可控相关性的源任务与目标任务。
- **随机过程与模拟**：构建单隐藏层 `erf` 网络的源任务 Gibbs 后验与固定源权重条件下的耦合目标 Gibbs 后验，采用 Euler–Maruyama 离散化（$dt = 0.001$）运行 **Overdamped Langevin 动力学**采样，并对采样链进行平衡态统计诊断。
- **独立理论验证**：在相同固定数据实例上，独立求解比例极限（$P/N_1$ 有限）下的 Replica 对称鞍点方程与重整化核，将理论预测的测试损失（half-MSE）和读出层平方范数与数值模拟结果进行定量对照。

---

## 2. 核心实现模块

代码主体位于 `chmm_repro/`，理论计算路径与数值模拟路径严格隔离，共同加载带 SHA-256 校验的同一份数据实例：

| 模块 | 核心功能 | 对应验证与测试 |
|---|---|---|
| `config.py` / `data.py` | 配置管理、派生随机流（Master Seed `5003`）、CHMM 数据生成（`ReLU` / `sign`、列替换 $\rho$）、NPZ 归档与数据泄漏检查 | `tests/test_data.py` |
| `model.py` / `sampling.py` | 单隐藏层 `erf` 前向传播、Gibbs 能量与梯度（含 $T_t\gamma\|W_t-W_s\|_F^2/2$ 耦合项）、Langevin 更新器、精确冻结分支及断点续跑（checkpoint） | `tests/test_model.py` |
| `theory.py` | 输入 Gram 矩阵、四类 `erf` 核（$K_s, K_t, K_{st}, K_{tt}$）、源/迁移有效作用量、六方程鞍点求根与重整化预测 | `tests/test_theory.py` |
| `diagnostics.py` / `experiments.py` | `ACF`、`IAT`、`Bulk ESS`、`rank-normalized split R-hat`、`MCSE` 计算；4D 冻结解析基准、步长收敛测试及分层统计汇总 | `tests/test_diagnostics.py` |
| `plots.py` / `__main__.py` | 从保存的轨迹与 JSON 重绘诊断与对照图像；提供 `generate` / `pilot` / `benchmark` / `plot` CLI 入口 | 端到端集成试跑 |

---

## 3. 当前验证进展

1. **单元测试与数学自洽性**：`tests/` 下 **13 项自动化测试全部通过**；理论求解器在 $\gamma \in \{0, 1, \text{freeze}\}$ 上最大缩放残差 $\le 1.31 \times 10^{-15}$。
2. **CHMM 数据统计验证**：参考规模实例（$P_s/P_t=800/200, N_0=500, D=300, \rho=0.1$）实测生成矩阵交叉矩为 `0.90262`（理论期望 `0.90`，$+0.74\,\text{SE}$），类别平衡且无训练/测试泄漏。
3. **随机过程算子与解析基准**：在 4D 冻结读出基准（`8192` 独立终点）上，Euler–Maruyama 采样在 `5 SE` 内与精确离散高斯后验一致，协方差 RMSE 随步长减半呈 $O(dt)$ 收敛（`2.50e-6` $\to$ `1.25e-6` $\to$ `6.25e-7`）。
4. **端到端诊断与当前阶段**：缩小规模的短链试跑（$P_s/P_t=32/16, N_1=16, \rho=0.5$）准确检出采样未达平衡（$\text{ESS}=5.1\text{–}6.4 < 400$，$\hat{R}=1.676\text{–}2.278 > 1.01$），解释了短链与理论之间的偏差（$\text{RMSE}=0.1899$）。目前正在基于 `configs/chmm_reference.json` 推进参考规模的长链平衡态采样实验。

---

## 4. 仓库结构与快速复现

```text
.
├── chmm_repro/          # 核心实现（数据、SDE/Langevin、理论求解、诊断与绘图）
├── configs/             # 实验配置文件（diagnostic 与 reference 规模）
├── tests/               # 13 项自动化单元测试
├── docs/                # 文献核对、公式推导、算法规格、验收与进度文档
├── results/chmm/        # 已保存的数据实例、基准测试、诊断指标与图像
├── requirements.lock    # 锁定的 Python 依赖（Python 3.12.16）
└── README.md            # 运行入口说明
```

**基础复现命令：**

```sh
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m chmm_repro generate --config configs/chmm_diagnostic.json --data results/chmm/data/diagnostic.npz --out results/chmm/data/diagnostic_stats
.venv/bin/python -m chmm_repro pilot --config configs/chmm_diagnostic.json --data results/chmm/data/diagnostic.npz --out results/chmm/pilot
MPLCONFIGDIR="$PWD/.mpl-cache" .venv/bin/python -m chmm_repro plot --data results/chmm/data/diagnostic.npz --run results/chmm/pilot --out results/chmm/figures
```
