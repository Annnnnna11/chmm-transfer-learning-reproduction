# 科研复现文档

长期执行规则位于项目根目录 `AGENTS.md`。完整论文准备阶段已通过验收。当前局部 CHMM 的代码、小规模验证及预算评估已交接，正式平衡态实验另行授权。

当前工作见[局部复现代码验收](local_reproduction_report.md)、[实施计划](local_reproduction_plan.md)和[用户指令](local_reproduction_request.md)。正式 Gate 1 暂停期间的计算、诊断及后续条件见[源网络随机动力学探索报告](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/exploratory_dynamics/exploratory_dynamics_report.md)。完整论文此前准备结论见[复现准备报告](preparation_report.md)。

|文档|用途|
|---|---|
|[Formula Registry](formula_registry.md)|核心公式、变量、维度、假设、依赖、原式与核验状态|
|[Formula Correction Log](formula_corrections.md)|原式问题、完整推导、修正依据及验证|
|[Formula-to-Algorithm](formula_to_algorithm.md)|A1–A11/B1–B12的输入输出、伪代码、数值方法、复杂度与验证|
|[Dataset Specification](dataset_specification.md)|真实任务预处理、CHMM批量生成、轴对照及泄漏检查|
|[参数登记](experiment_parameters.md)|采用值、扫描、来源、缺项补全和Independent Implementation Settings|
|[实验规格](experiment_specification.md)|六组实验的目标、控制组、观测、重复、成本与失败模式|
|[版本差异](version_differences.md)|逐页核对、图/公式映射、采用/舍弃理由|
|[验收标准](acceptance_criteria.md)|数学、数值、采样及科学结论的预注册门槛|
|[配置与执行顺序](config_specification.md)|schema、依赖、环境/资源前置条件|
|[风险登记](risks_and_open_questions.md)|未唯一恢复的作者设置、理论限制与后续处理|
|[数学验证记录](../../04_Experimental_Results/Original_Evidence/Mac/docs/validation/README.md)|31项小规模检查、脚本和机器可读结果|
|[研究决策](research_decisions.md)|授权、来源优先级、独立推导与选择记录|
|[复现进度](progress.md)|已完成工作、边界与下一步|
|[最终用户决策](final_preparation_decisions.md)|2026-12-10 最终确认与验收任务原文|
|[历史准备阶段指令](preparation_decisions.md)|上一轮自主执行授权，最终指令优先|

未经核验的原文信息不会标为确认；独立补全不会写成作者设置。后续修改保留配置、公式与数据版本，不为贴合原图静默改参。
