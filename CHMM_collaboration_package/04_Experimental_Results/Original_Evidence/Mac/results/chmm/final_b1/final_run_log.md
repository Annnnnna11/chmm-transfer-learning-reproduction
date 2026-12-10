# 最终执行记录

启动 2026-12-11T00:21:20+08:00。全部组串行调度，每组最多四条并行 CPU 链，每 worker 单 BLAS 线程。

- source。evolution step or time limit; collect，结束新增步 4,000,000，总状态 Diagnostic Only。
- gamma1_01。evolution step or time limit; collect，结束新增步 4,000,000，总状态 Diagnostic Only。
- gamma1_00。evolution step or time limit; collect，结束新增步 4,000,000，总状态 Diagnostic Only。
- gamma1_03。evolution step or time limit; collect，结束新增步 4,000,000，总状态 Diagnostic Only。
- gamma1_02。evolution step or time limit; collect，结束新增步 4,000,000，总状态 Diagnostic Only。
- scratch。evolution step or time limit; collect，结束新增步 4,000,000，总状态 Diagnostic Only。
- gamma1_04。evolution step or time limit; collect，结束新增步 4,000,000，总状态 Diagnostic Only。

[逐批日志（包外原始材料）](../../../../../../08_Reproducibility/omitted_sources.md#item-16) · [运行决策](final_sampling_decisions.csv) · [资源](final_runtime_summary.csv)

首次汇总遇到理论预测均值误差列名差异。统一字段映射后从原有轨迹重新生成报告和图表，采样没有重跑。运行入口为 `MPLCONFIGDIR=.mpl-cache .venv/bin/python -m tools.final_b1_entry`。[最终文件核验](final_verification.json)
