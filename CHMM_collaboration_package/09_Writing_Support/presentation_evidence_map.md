# Presentation证据路线

1. 研究问题：用研究概述说明有限宽迁移预测和独立验证需求。
2. 模型：数学框架中的ReLU/sign CHMM、erf学生与Gibbs条件后验；参数表说明B1。
3. 流程：固定数据→独立理论/模拟→诊断→统计→有条件结论。不要将两路径一致数据等同于排除全部误差。
4. 困难：原Langevin轨迹、ACF、R-hat/ESS图；B1历史报告。
5. 分析与方法：OU分解推导、A/B/C效率图与平行/正交诊断；展示ESS/s与计算吞吐的区别。
6. 最终结果：06_theory_vs_simulation、07_transfer_gain；final_theory_simulation_comparison.csv。
7. 解释：08_loss_decomposition与Windows宽度/先验图；明确有限系统与参数敏感性。
8. 结论页：方法改善、诊断性同向、整体未平衡；final_findings与research_limitations。

所有图的确切文件路径及适用用途见06_Figures/figure_index.md。不得删去Diagnostic Only或把标称区间称为可靠平衡态置信区间。
