# CHMM B1 最终连续数值模拟

香港时间 2026-12-11T00:21:20+08:00 启动，最后汇总用时 61.1 分钟，授权总上限 240 分钟。完成 5 组 γ=1 条件样本集合，完成 5 组固定源 F27。保持 N₀=500、N₁=100、Pₛ=40、Pₜ=10、Dₛ=Dₜ=300、ρ=.1、T=.01、η=q=1、四项先验精度为 1、dt=.001、float64 及种子 5003。CHMM 输入使用 ReLU、标签使用 sign，网络采用 erf。比例 αₛ=.4、αₜ=.1。测试集为源 256、目标 10,000。时间离散误差沿用此前未解决的判定。

## 方法决策与恢复

- source 选择 **C**。同硬件、同墙钟，按关键量 ESS/s 的预定汇总得分为 A 1.00，B 1.18，C 37.77。
- scratch 选择 **C**。同硬件、同墙钟，按关键量 ESS/s 的预定汇总得分为 A 1.00，B 1.01，C 33.71。
- gamma1 选择 **C**。同硬件、同墙钟，按关键量 ESS/s 的预定汇总得分为 A 1.00，B 1.21，C 20.40。

源/无迁移恢复匹配方法的最新兼容 checkpoint 的权重与随机数状态。历史轨迹保持独立，本轮新增窗口才用于诊断与采样。新的 γ=1 源条件均各自初始化原先验分散链，旧固定源链不继承。源条件按四条源样本链的固定时间分位选择，重复链的间隔与 IAT 一并记录。

## 阶段与后续样本

| 组 | 方法 | 历史步/链 | 新增演化步/链 | 新增采样步/链 | 采样测试 R-hat | bulk ESS | 名义 ESS/s | 判定 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| source | C | 1,000,000 | 3,000,000 | 1,000,000 | 1.0047 | 555.6 | 3.49 | Diagnostic Only |
| gamma1_01 | C | 0 | 3,000,000 | 1,000,000 | 1.0680 | 44.6 | 0.48 | Diagnostic Only |
| gamma1_00 | C | 0 | 3,000,000 | 1,000,000 | 1.0261 | 144.3 | 1.54 | Diagnostic Only |
| gamma1_03 | C | 0 | 3,000,000 | 1,000,000 | 1.0741 | 43.6 | 0.40 | Diagnostic Only |
| gamma1_02 | C | 0 | 3,000,000 | 1,000,000 | 1.0056 | 175.0 | 2.21 | Diagnostic Only |
| scratch | C | 1,000,000 | 3,000,000 | 1,000,000 | 1.0199 | 250.3 | 2.74 | Diagnostic Only |
| gamma1_04 | C | 0 | 3,000,000 | 1,000,000 | 1.0485 | 60.9 | 0.53 | Diagnostic Only |

每次 50 万步检查均记录原因、预算、诊断值与下一批耗时。等长比较使用连续两个 50 万步窗口。达到上限后按授权转入独立记录的后续样本，后续样本自身重新验收。上表为未合并历史轨迹的采样判定。

[逐次决策](final_sampling_decisions.csv) · [全部诊断](final_sampling_diagnostics.csv) · [阶段时间](final_runtime_summary.csv) · [轨迹（包外原始材料）](../../../../../../08_Reproducibility/omitted_sources.md#item-15) · [R-hat](figures/02_rhat.png) · [ESS](figures/03_bulk_ess.png) · [ACF](figures/04_acf.png) · [效率](figures/05_efficiency.png) · [工作量](figures/09_runtime.png)

## 理论比较与局限性

| 数据层级 | γ | 方法 | 测试损失 | 理论损失 | 绝对误差 | 相对误差 | 条件 MCSE | 源间 SD |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Diagnostic Only (final_gamma0) | 0 | C | 0.651189 | 0.647477 | 0.003711 | 0.57% | 0.002147 | — |
| Diagnostic Only (final_gamma1) | 1 | C | 0.634324 | 0.629578 | 0.004746 | 0.75% | 0.001753 | 0.005491 |
| Conditional Sampling Passed (final_freeze) | freeze | F27 | 0.663782 | 0.659469 | 0.004313 | 0.65% | 0.000000 | 0.020204 |
| Diagnostic Only (historical_original) | 0 | A | 0.648133 | 0.647477 | 0.000655 | 0.10% | 0.006252 | — |
| Diagnostic Only (historical_original) | 1 | A | 0.631656 | 0.629578 | 0.002078 | 0.33% | 0.012046 | — |
| Conditional Sampling Passed (historical_frozen_langevin) | freeze | A | 0.659752 | 0.659469 | 0.000283 | 0.04% | 0.000960 | — |

| 条件 | 理论收益 | 本轮收益 | 区间下限 | 区间上限 | 判断 |
| --- | ---: | ---: | ---: | ---: | --- |
| 0 | 0.000000 | 0.000000 | 0.000000 | 0.000000 | Unresolved |
| 1 | 0.017899 | 0.016865 | 0.006584 | 0.027146 | Unresolved |
| freeze | -0.011992 | -0.012594 | -0.038379 | 0.013192 | Unresolved |

[详细理论对照](final_theory_comparison.md) · [研究总结](final_research_summary.md)

## 可复现性

测试 21 项通过。保护校验检查 79 个历史文件，变化数 0。NPZ 中同时保存已有迭代数与本轮新增步数，记录方法、权重表示、两组随机数状态及固定源哈希。源采样阶段每 10,000 步保留完整权重；目标每 1,000 步计算完整目标测试预测，并以 10,000 步区块记录预测矩及代表权重。

[实验清单](final_experiment_manifest.json) · [执行日志](final_run_log.md) · [源配置](source_selection.json) · [断点重放核验](continuation_verification.json)

```sh
MPLCONFIGDIR=.mpl-cache .venv/bin/python -m tools.final_b1_report
```
