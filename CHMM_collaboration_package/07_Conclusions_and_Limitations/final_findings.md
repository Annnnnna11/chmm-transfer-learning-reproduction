# 最终研究结论

1. **数值实验支持**：固定reference-0生成结构、标签与latent泄漏检查通过；交叉矩0.90262与期望0.9相容。来源：Original_Evidence/Mac/results/chmm/data/reference_stats/data_statistics.json。
2. **理论数值求解支持**：Windows完整敏感性12配置72点通过R08。宽度2000时冻结收益为正，有限gamma=5更优；四项先验单因素改变未反转冻结收益。来源：Windows/full_parameter_sensitivity_rho01及theoretical_predictions.csv；未恢复原图所有趋势。
3. **研究设计依据**：B1的40/10与宽度100保持alpha=0.4/0.1，与参考数据量宽度2000理论诊断一致，便于预算内采样；N0、D未同比缩小。来源：small_scale/design.json、small_scale_simulation_report.md。
4. **数值诊断支持**：原Langevin源与scratch长链仍慢混合，大步长有稳定风险。来源：B1_formal、exploratory_dynamics原报告。
5. **数学推导支持**：训练正交块Gaussian可独立刷新；OU解释这一块的长相关。来源：数学框架与独立推导。该解释不是整网全部慢混合的证明。
6. **方法实验支持**：A/B/C比较显示C改善正交块混合和等墙钟效率。不同观测量改善不同，综合效率不可拿某个测试损失的最大倍数代替。见sampling_efficiency_comparison.csv和slow_mixing报告。
7. **诊断性结果支持**：最终C源、scratch及五个gamma1固定源四链均完成新增300万演化+100万收集。源与聚合条件仍Diagnostic Only；测试损失单项通过不代表整组验收。见final_sampling_diagnostics.csv。
8. **诊断性结果支持**：gamma0模拟损失0.6511888434111617，理论0.6474773865604307；gamma1模拟0.6343241804178781，理论0.629578260341188；冻结0.6637823744243753，理论0.6594688896082159。完整精度以最终对照CSV为准。
9. **尚未解决**：gamma1收益点估计+0.016864662993283597，理论+0.017899126219242723；冻结收益−0.012593531013213588，理论−0.01199150304778518。方向相同且理论落在标称区间内，但区间受未平衡及源样本限制，不能据此判定正/负迁移的平衡态证据。
10. **固定源条件验证支持**：F27冻结条件可解析计算，固定源条件通过不意味着源抽样或跨源整体通过。最终所有迁移方向的gain_evidence均Unresolved。

以上各项图表见06_Figures/figure_index.md，最终对照图06_theory_vs_simulation、07_transfer_gain及08_loss_decomposition；历史结果保留在04_Experimental_Results。本包不声称完整原论文定量复现成功。

## 行列替换独立对照
Windows三组配对实例的行/列替换均未恢复原Figure2(b)冻结最优趋势。行替换减轻冻结劣化，但仍不如各自scratch基线。来源：Original_Evidence/Windows/results/chmm/data_structure_audit_rho01/data_structure_discrepancy_report.md及theoretical_predictions.csv。它只排查了替换轴与两次额外实例，不排除其他来源。
