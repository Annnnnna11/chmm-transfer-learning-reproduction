# B1 最终理论与数值对照

理论使用归档的完整精度 R08 B1 点。历史原始 Langevin 的 γ=1 与冻结使用另一诊断源状态。历史值与本轮跨源均值的差异同时反映源状态变化、采样与时间窗口，不能归因于采样方法。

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

区间将条件 MCSE 与组间均值误差按平方和合并，组间自由度采用 k−1。未平衡、源状态相关或条件源不足时，区间只描述诊断性不确定性。正迁移与负迁移必须在相应采样层级通过验收，且区间越过 ±.005 实际效应界。

误差分解使用预测均值 half MSE、给定源的平均预测方差一半以及条件预测均值的跨源经验方差一半。跨源 SD 与 MCSE 分别报告，前者包含有限条件样本噪声；单个源点的跨源分量不具备总体估计含义。

[完整数值 CSV](final_theory_comparison.csv) · [分解 CSV](final_loss_decomposition.csv) · [理论对照](figures/06_theory_vs_simulation.png) · [迁移收益图](figures/07_transfer_gain.png) · [损失分解图](figures/08_loss_decomposition.png)

本轮各有数值的聚合条件共 3 项，描述性 MAE=0.004257、RMSE=0.004278。正式层级的 MAE 和 RMSE 留空。
