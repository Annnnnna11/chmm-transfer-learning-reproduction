# 复现准备阶段最终验收报告

2026-12-10。**准备阶段通过验收，具备进入核心模块实现的条件。** 13 项用户决策已同步，用主种子 5003 运行的 31 项小规模检查全部通过。目前没有技术问题阻塞模块实现。按本轮授权，交付止于准备验收与实现交接。正式理论扫描、神经网络采样和论文结果比较留待后续。

## 范围与最终配置

范围为单隐藏层 erf 全连接网络、single-instance Franz–Parisi 理论，以及正式 Fig.1–4 的数值面板。Fig.1(a) 为示意图。理论求解和 Langevin 模拟分别计算，共享数据实例。采用现有正式更正版、正式 SM 和 arXiv v1 及其已核验的 SHA-256。来源优先级为 Appendix → SM → 正文及图注 → arXiv → 前置文献，明确的用户例外优先，公式按推导自洽性核对。

|面板|最终主配置|
|---|---|
|Fig.1(b)|C-EMNIST、C-CIFAR，Ps/Pt=800/100。N1=500 用784维原图且 λt2=1，N1=1000 用 RF400 且 λt2=10。共享投影 `erf(Fx/784)`，k=5。理论 γ=0 至20、步长 .25。初始模拟点为 0、1、2、5、10、20 及冻结|
|Fig.1(c)|C-EMNIST，N1=1000，λt2=1、10。Ps/Pt=800/100 与 RF400 为独立补全，两个面板共用数据与投影。Tt=geomspace(.01,2,31)，γ=0 加 geomspace(.1,8,31)|
|Fig.2(a/b)|CHMM，Ps/Pt=800/200，N0=500，Ds=Dt=300，N1=500，η_feature=q_teacher=1。γ=0 至12、步长 .25。2(a) ρ=0 至1、步长 .05，以每个 ρ 自身的 γ=0 为差分基准。2(b) ρ=.1/.5，代表性模拟 γ=0、1、2、5、10 及冻结，k=10|
|Fig.3|C-EMNIST 原图784维，Ps/Pt=800/100，λt2=1。宽度500、1000、2000、5000、10000、30000、100000。理论 γ=0 至20、步长 .25。范数按 λt2 的先验极限，另存总量、每单元平均及图用缩放值|
|Fig.4|CHMM，Ps/Pt=800/200，N0=500，Ds=Dt=300，N1=500，ρ=.1，η_feature=1。两图 γ=0 加 geomspace(.1,7,31)。左图 q=1，Tt=geomspace(.01,2,31)。右图 Tt=.01，q=.3 至1、步长 .025。固定任务结构、数据与输入，20个教师噪声跨 q、γ 复用，仅更新目标训练及测试标签|

全局 seed=5003，未指定精度默认1、宽度500。Ts 固定 .01，目标温度除扫描外为 .01。αs/αt 由样本数和宽度计算。γ=0 为独立目标模型，冻结采用独立分支。真实图像用完整官方目标测试池。CHMM 初始测试量10000，并做2000与10000的误差对照。独立稳健性采用三组数据实例，与源后验配置间标准差分开。

已覆盖先前的主种子、CHMM 主维度、真实测试池截取方式及 Fig.4 扰动含义。Fig.1(b) 的相反宽度配对与 D300、CHMM784维、行替换和 Fig.4 的 ρ=1 / 完整任务重复保留为候选。全部参数和来源见[参数登记](experiment_parameters.md)与[版本差异](version_differences.md)。

## 风险决定与模块

|最终状态|编号及归属|
|---|---|
|Mitigated|R01 配置、R02 预处理、R03 配置与数据、R04 CHMM、R05 核与理论观测、R08 鞍点求解、R09 Langevin 与后验诊断、R12 环境与实验执行|
|Accepted|R07 源理论与迁移作用量、R10 文献版本与复现配置、R11 绘图及比较|
|Accepted + Deferred|R06 迁移作用量完整自由能项，R13 理论扩展。R13 的固定特征解析基准已列为核心冻结验证工具|

[风险登记](risks_and_open_questions.md)分别给出每项决策状态、验证状态、影响、重开触发条件与所需操作。R08 的正式物理分支及精度检查、R09 的正式采样验收、R12 的环境锁定和预算评估均待执行。

## 本次核对发现与处理

1. Fig.1(c) 的说明没有单列样本量和预处理，Fig.3 的说明给出了范数先验关系但没有找到单列的 λt2 具体数值。分别使用用户确认的独立补全和默认 λt2=1。几何网格用 `geomspace`，已检查端点、点数和相邻比例。
2. 旧文档的 784 维 CHMM 主配置与本次例外冲突，已改为500。真实图像测试池由旧的默认上限改为完整官方目标测试池。文献字节级比对的旧前置要求按 R10 移除。
3. FIG.4 右图需要明确教师噪声的复用、目标标签的更新范围和统计单位。共用输入、逐次重算两组标签，且 q=1 的教师和标签均已验证相同。
4. 固定隐藏层后的理论核极限和给定源配置的精确读出后验属于不同层次。F26 给出理论解析系数，F27 从 Gaussian 线性回归推导条件读出后验，用于核验正式冻结采样。
5. R05 的匹配先验对照已移出主实验，保留在 Fig.3 完成之后。R06 的省略项仅在其不影响核心驻点和目标观测导数的条件下采用。数值目标能量保留 Ttγ 耦合。

## 验证与阶段门槛

已有验证以 seed 5003 重跑，覆盖复制矩阵、跨 replica 核、作用量及观测量微分、Langevin 梯度、CHMM 维度和微型求根。新增检查覆盖有效先验方差、冻结读出层解析矩与精确抽样、离散步长方差偏差、Fig.4 扰动和几何网格。目标作用量导数最大差约 3.4e-11，微型目标鞍点最大残差约 4.5e-14。脚本、误差和阈值见[验证记录](../../04_Experimental_Results/Original_Evidence/Mac/docs/validation/README.md)。

正式排序为环境与依赖锁定 → 14 个模块实现及单测 → smoke test → γ=0、1、10 microbenchmark → pilot → 正式理论复现 → 正式数值复现 → 结果比较 → 必要的敏感性分析。模块接口、维度、上下游、单测、风险及各阶段完成标准列在[实现交接](config_specification.md)。正式理论以 R08 的双向扫描、多初值与物理约束验收为门槛。正式模拟以 R09 的条件链诊断、ESS、MCSE 和相当物理时间的步长复核为门槛。高成本实验需要实测预算及单独授权。

[验收标准](acceptance_criteria.md)将 Mathematical Reproduction、Theoretical Validation、Qualitative Reproduction 与 Quantitative Reproduction 分别判定。本轮只验收准备工作与已有数学证据。作者缺项按已确认配置管理，环境、资源测量、正式分支、采样和比较均有明确的后续验收节点。

## 实际更新文件

|更新位置|主要改动|
|---|---|
|`AGENTS.md`、[决策原文](final_preparation_decisions.md)、[研究决策](research_decisions.md)|记录最终优先级、授权边界与历史覆盖|
|[参数](experiment_parameters.md)、[版本差异](version_differences.md)、[风险](risks_and_open_questions.md)|同步主配置、原文证据与 R01–R13|
|[公式](formula_registry.md)、[修正](formula_corrections.md)、[算法](formula_to_algorithm.md)|保留推导，补充有效先验和冻结解析基准，更新求根与采样|
|[数据](dataset_specification.md)、[实验](experiment_specification.md)、[配置](config_specification.md)|明确真实图像与 CHMM 数据、面板网格、扰动规则及模块接口|
|[验收](acceptance_criteria.md)、[进度](progress.md)、[文档索引](README.md)、本报告|四层验收、阶段状态及实施路线|
|[验证说明](../../04_Experimental_Results/Original_Evidence/Mac/docs/validation/README.md)、[脚本（包外原始材料）](../../08_Reproducibility/omitted_sources.md#item-8)、[结果](../../04_Experimental_Results/Original_Evidence/Mac/docs/validation/results.json)、[运行输出](../../04_Experimental_Results/Original_Evidence/Mac/docs/validation/run_output.json)、[审计](../../04_Experimental_Results/Original_Evidence/Mac/docs/validation/document_audit.json)|切换 seed、复跑已有检查、新增 12 项一致性检查及文件审计|
