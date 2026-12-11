# 实验代码入口

从仓库根目录用 `python -m experiments.<模块>` 执行。以下是代码导航，不是建议立即重跑；公开树未包含所有checkpoint，历史续跑入口有输入前提。

|研究|运行/分析脚本|
|---|---|
|①参考配置|chmm_repro.formal、chmm_repro.formal_report；通用CLI为chmm_repro|
|②理论审计|experiments.theory_audit、axis_compare、sensitivity_compare、run_theory_scan、summarize_theory_scan|
|③小系统设计|experiments.small_scale_simulation、analyze_small_scale|
|③原始B1|experiments.b1_formal、b1_analysis、b1_report|
|③方法比较|experiments.slow_mixing、analyze_slow_mixing、slow_mixing_report|
|③最终连续实验|experiments.final_b1_entry、final_b1、final_b1_report|

核心数学模型只有一套chmm_repro。所有研究实际结果与状态分别见studies；historical_前缀为辅助分析函数，不是最终运行默认入口。
