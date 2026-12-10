# 实验时间线

顺序按历史报告与进度记录；目的来自当时报告，不以最终成功与否改写。

## 1. CHMM结构验证
目的：检验生成矩阵、相关性、标签与数据泄漏。方法：生成统计与结构检查。结果：交叉矩0.90262，期望0.9；固定实例可追溯。限制：同一实例不是多数据集稳健性。原始证据：`04_Experimental_Results/Original_Evidence/Mac/results/chmm/data/reference_stats/data_statistics.json`。配置及具体后续决策见该原报告。

## 2. 初始理论与模拟
目的：建立独立理论和模拟路径及端到端诊断。方法：短链与理论三点。结果：理论残差通过；短链未平衡。限制：差值仅作诊断。原始证据：`04_Experimental_Results/Original_Evidence/Mac/results/chmm/pilot/comparison.csv`。配置及具体后续决策见该原报告。

## 3. 理论趋势差异审计
目的：排查与原图趋势不同的来源。方法：核、作用量与耦合扫描审计。结果：见该目录原报告。限制：不以调参拟合原曲线。原始证据：`04_Experimental_Results/Original_Evidence/Windows/results/chmm/theory_audit_rho01`。配置及具体后续决策见该原报告。

## 4. 行列替换对照
目的：核查CHMM替换轴解释的影响。方法：行替换与列替换理论对照。结果：见原始对照表。限制：属于定义敏感性，不自动替代主配置。原始证据：`04_Experimental_Results/Original_Evidence/Windows/results/chmm/data_structure_audit_rho01`。配置及具体后续决策见该原报告。

## 5. 宽度及先验敏感性
目的：检查R01参数缺项及尺度效应。方法：12配置72理论点。结果：全部通过R08；宽度2000冻结收益可转正。限制：理论结果非模拟验收。原始证据：`04_Experimental_Results/Original_Evidence/Windows/results/chmm/full_parameter_sensitivity_rho01`。配置及具体后续决策见该原报告。

## 6. 固定比例小系统
目的：评估有限资源下可验证的系统尺寸。方法：A1/A2/B1/B2，24理论点及短链。结果：24理论点通过；B1作为后续系统。限制：保持alpha不等于全维度同比缩小。原始证据：`04_Experimental_Results/Original_Evidence/Mac/results/chmm/small_scale`。配置及具体后续决策见该原报告。

## 7. B1原始Langevin
目的：在预算内检验源及目标后验。方法：四链，步长减半与F27。结果：源与scratch各200万步仍未通过。限制：固定源冻结通过不代表源合格。原始证据：`04_Experimental_Results/Original_Evidence/Mac/results/chmm/B1_formal`。配置及具体后续决策见该原报告。

## 8. 动力学及慢混合分析
目的：解释慢相关并检查大步长可行性。方法：局部稳定性与能量、权重诊断。结果：大步长存在稳定风险。限制：不能仅增步长求快。原始证据：`04_Experimental_Results/Original_Evidence/Mac/results/chmm/exploratory_dynamics`。配置及具体后续决策见该原报告。

## 9. A/B/C对照
目的：验证正交分解并比较等步数及等墙钟效率。方法：Euler、精确OU、独立刷新。结果：C改善正交块和计算效率。限制：活跃与读出仍慢。原始证据：`04_Experimental_Results/Original_Evidence/Mac/results/chmm/slow_mixing`。配置及具体后续决策见该原报告。

## 10. 最终B1连续实验
目的：完成给定预算内演化、留样及条件对照。方法：C；源、scratch、五个固定源gamma1；F27。结果：每链新增300万演化+100万收集。限制：全部整体结果Diagnostic Only。原始证据：`04_Experimental_Results/Original_Evidence/Mac/results/chmm/final_b1`。配置及具体后续决策见该原报告。

## 11. 最终统计及理论对照
目的：汇总条件与跨源误差及迁移收益。方法：MCSE、跨源统计与误差分解。结果：有限耦合与冻结点估计方向同理论。限制：不足以认定平衡态迁移方向。原始证据：`04_Experimental_Results/Original_Evidence/Mac/results/chmm/final_b1/final_theory_comparison.csv`。配置及具体后续决策见该原报告。