# CHMM迁移学习：三个阶段的独立复现研究

**最终执行版本是第③部分 B1小规模模拟。第①部分800/200是早期参考配置，不是最终运行参数。**
最终执行已结束，但整体结果仍为 **Diagnostic Only（仅供诊断，未完成整体平衡态验收）**。

## 先找最终结果

- [最终模拟完整报告](studies/03_small_scale_simulation/results/final_b1/final_simulation_report.md)
- [最终结论与局限](studies/03_small_scale_simulation/results/final_b1/final_research_summary.md)
- [最终参数与采样规则](studies/03_small_scale_simulation/README.md)
- [最终理论—模拟完整精度CSV](studies/03_small_scale_simulation/results/final_b1/final_theory_comparison.csv)
- [最终采样诊断CSV](studies/03_small_scale_simulation/results/final_b1/final_sampling_diagnostics.csv)
- [最终图表](studies/03_small_scale_simulation/results/final_b1/figures/)

## 三项平级研究

|研究|参数锚点|目的与结局|
|---|---|---|
|[① 论文参考配置复现](studies/01_reference_reproduction/README.md)|Ps/Pt=800/200，N1=500|根据论文与明确补全尝试复现；源采样未通过，运行因写入错误结束|
|[② 理论审计与参数敏感性](studies/02_theory_and_sensitivity/README.md)|固定800/200，扫描宽度与四项先验|排查原图趋势差异，完成72点理论敏感性；不是最终模拟|
|[③ 最终小规模模拟](studies/03_small_scale_simulation/README.md)|Ps/Pt=40/10，N1=100，Method C|重新设计B1及采样规则，完成最终连续流程；结果Diagnostic Only|

三阶段N0=500、D=300（早期pilot另有缩小配置）。不能拿第①配置解释第③结果。②的理论数值验收不等于③的平衡态验收。

![最终B1理论与数值对照，Diagnostic Only](studies/03_small_scale_simulation/results/final_b1/figures/06_theory_vs_simulation.png)

## 为什么改变方向

[研究演变](docs/research_evolution.md)记录两条原因：参考参数下理论趋势未完全恢复论文，以及Langevin后验混合慢。理论敏感性排查前者，尺度重订和辅助采样处理后者；没有为拟合原图筛选结果。

## 代码与数据

仅保留一套[核心代码](chmm_repro/)、[实验脚本](experiments/)与[测试](tests/)，各阶段配置分别存放。固定共享数据位于[data](data/)。[复核与运行说明](docs/reproducibility.md)。大型未发布checkpoint的范围见[缺失清单](docs/provenance/omitted_artifacts.csv)。历史路径见[迁移映射](docs/provenance/path_mapping.csv)。

原论文：[PRL 134,177301 (2025)](https://doi.org/10.1103/PhysRevLett.134.177301)。本仓库为独立局部重实现，不是作者代码。完整论文准备材料在[独立准备仓库](https://github.com/Annnnnna11/transfer-learning-reproduction-preparation)。当前目录不发布个人要求、授权原文或聊天记录。
