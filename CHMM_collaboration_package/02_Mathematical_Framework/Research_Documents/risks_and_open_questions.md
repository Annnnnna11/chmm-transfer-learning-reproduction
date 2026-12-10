# 风险决策与验证登记

2026-12-10。13 项人工决策均已确认。Mitigated 表示控制方案已确定。Verification status 单独记录证据和待执行事项。决策原文见 [最终决策](final_preparation_decisions.md)。

|ID|Decision status|Verification status|Module|Potential impact|Reopen trigger|Required action|
|---|---|---|---|---|---|---|
|R01|Mitigated|参考配置实装并核对，敏感性不在本轮局部范围|Configuration / Experiment Runner|缺失精度和宽度影响数值可比性|主图出现稳定差异或科学问题依赖补全值|默认未指定精度为1、宽度500。视情况逐一比较精度0.5/1/2、宽度250/500/1000且固定样本数、η_feature和q_teacher的.8/1，保留主配置|
|R02|Mitigated|预处理已锁定，真实数据运行待模块验收|Dataset and Preprocessing / F21|输入尺度影响核和 erf 饱和程度|核尺度或真实数据趋势异常|检查 Letters、[0,1]、灰度及28×28双线性插值、±1和抽样。其他尺度、插值、中心化与生成函数仅留候选|
|R03|Mitigated|参考 CHMM N0=500，固定实例已保存及重载核验|Configuration / Dataset and Preprocessing|CHMM维度和投影配对改变曲线|出现新原文证据或稳定数值偏差|Fig.1(b) 按Appendix，Fig.2/4取500，Fig.3原图784。保留相反配对、D300及CHMM784为候选|
|R04|Mitigated|列替换比例、期望交叉矩及教师边界已通过实际生成模块检查，Fig.4 不在当前运行范围|CHMM Generator / F22–F25 / E06|扰动轴和统计单位影响任务关联与相图|同一 q 的配对异常、q=1不一致或相图显著偏差|采用列替换及ρ=.1。固定生成机制与输入，跨q、γ复用20个教师噪声，仅更新两组目标标签。行替换、ρ=1、完整任务重复留作候选|
|R05|Mitigated|V_eff 已重推并核对；匹配先验对照待 Fig.3 主图之后|Kernel and Covariance / Theoretical Observables / F26|耦合可改变有效先验方差|宽度极限仍有随γ变化且需解释|以γ=0、λt1=1/V_eff构造只用目标任务的理论对照，其他条件固定，区分隐式正则与源依赖贡献|
|R06|Accepted + Deferred|作用量驻点与目标观测导数已检查；完整自由能延后|Theoretical Solver / Transfer Effective Action / F04、F05、F17、C09|省略项限制完整自由能、隐藏层范数与权重距离导数|理论与模拟不一致，或数值与趋势显著偏离原文|采用方案A并核查省略项的依赖，必要时重推，再判断是否构成偏差。数值模型仍用 Ttγ‖Wt−Ws‖²/2，源后验保持 quenched|
|R07|Accepted|采用 Gaussian Equivalence、RS 和比例极限；正式比较待执行|Source Theory / Transfer Effective Action / F13–F18|有限宽度、非典型数据及理论近似产生偏差|公式、数据、代码、求解和采样误差排除后仍有偏差|记录适用条件并分析有限规模。RSB、Large-P 和额外大规模理论检验留在范围之外|
|R08|Mitigated|实际求解器在诊断 γ=0、1、冻结通过双向/多初值复核，正式参考规模验收待执行|Theoretical Solver / Saddle-point Solver / F16、F18、F26|多根或不合格解造成伪相界|残差超限、双向分支不一致、非物理解|continuation 双向扫描，关键点和异常处多初值。残差≤1e-8，代表点1e-10对照。保留物理解与失败日志，按理论条件选择，分支难区分则并列报告|
|R09|Mitigated|实际梯度及冻结高斯基准通过，端到端短链 ESS/R-hat 未通过，有限耦合步长结果待复核|Numerical Simulation / Langevin Dynamics / Posterior Sampling / F05–F07、F27|混合不足或离散偏差使模拟失真|平衡诊断、ESS、MCSE或步长复核失败|保留源诊断轨迹与实验抽取配置，目标按固定源分别诊断。dt=.001，代表点 .0005，必要时 .00025，保持相当物理时间。burn-in 10万起、初始上限100万，按ESS与MCSE延长采样|
|R10|Accepted|本地三份PDF与登记哈希一致|Configuration and Reproducibility / Validation and Reporting|版本更换会改变公式与参数证据|获得新正式更正或文件哈希变化|固定现有文献及来源，记录旧 HTTP 401，当前验收采用本地正式更正版|
|R11|Accepted|四层评价与误差记录已定义；原图比较待结果|Plotting and Comparison / Validation and Reporting|作者数据或条件缺失限制定量比较|观测量或原图数字化精度不可比|记录作者条件缺口和数字化误差。图像数据只用于对照。按面板报告成功、部分或未复现|
|R12|Mitigated|独立依赖已锁定，参考规模 CPU microbenchmark 已测，正式预算等待明确授权|Configuration and Reproducibility / Experiment Runner|时间、内存、显存和中断恢复影响执行|设备精度不合格、预算变化或需启动高成本工作|锁定独立环境，用γ=0、1、10做benchmark，报告预计耗时、设备、内存及显存、数量，取得高成本运行授权。保存随机状态与采样进度|
|R13|Accepted + Deferred|扩展公式已留档；F27 解析矩和独立离散链验证通过，端到端短冻结链未达到混合要求|Theoretical Extensions / Formula Registry / Posterior Sampling|扩展归一化可能污染核心验证|未来新增扩展范围，或冻结采样偏离 F27|扩展保留原式与问题，暂缓修正和实现。固定隐藏层用基本贝叶斯线性回归独立验证|

## 异常问题单

每项记录 run/config/data/formula 哈希、面板、参数点、失败现象、预期、证据文件、风险与模块编号、已排除项、候选原因、下一项检查和结案依据。保留失败点、物理分支与切换历史，原主配置作为对照。

依次检查文献及编号 → 数据与类别映射 → 维度、定义和归一化 → 核及作用量 → 求根残差与分支 → Langevin 能量、梯度、温度和噪声 → 采样质量与步长偏差 → 观测、统计和绘图 → 作者缺项 → 理论近似与有限规模。排查报告必须回看与现象相关的 R05–R09。风险是否为实际原因由复查证据决定。

本轮实作关闭了数据接口、梯度、微型鞍点和固定特征解析基准的实现核验。13 项人工风险决策保持，证据及仍需执行的阶段见[局部复现代码验收](local_reproduction_report.md)。

## 正式参考尺寸运行结案（ρ=0.1）

R08 实例理论验收通过 3 个条件。R09 的 Gate 1 状态为 Incomplete，R12 资源记录在正式运行目录。13 项风险处理决定继续保留。正式运行结果见 [运行报告](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/formal_rho01/report.md)。

## 迁移交接

R09 保持原验收条件。145 万步状态重新诊断后，源链未通过，继续 Gate 1。R12 基于迁移后本地 Microbenchmark 重新估算剩余预算。运行前检查 NumPy 版本、原始数据与源码签名、BLAS 线程及 NTFS 文件共享。冻结理论差异继续按冻结极限、核矩阵、归一化、鞍点分支、数据实例和 R06 省略项逐步排查，参数及模型保持不变。

## 2026-12-10 源网络动力学探索

- **R09。** Gate 1 按最新授权暂停。四个旧源状态的整网最大局部曲率为 352.54–376.18，`dt=.01` 在这些状态超过 Euler 局部正曲率稳定界，`dt=.005` 接近该界。`dt=.002` 保留为独立诊断候选，整网平稳离散偏差尚待判定。正式配置保持 `dt=.001, Ts=.01`，保留原验收门槛。
- **R06/R08。** 同实例双向延拓、核连续性、冻结标量消元和目标观测量导数检查通过。有限 γ 连续趋向当前冻结预测。当前 R06 省略项对本轮目标鞍点、测试损失和读出范数没有偏导贡献。数据实例及理论近似的解释仍待合格源后验及正式目标对照。
- **R12。** 本轮 CPU 探索采用独立、不可因阶段切换而重计的 90 分钟上限，正式预算和原 checkpoint 保留。

[探索结果与风险证据](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/exploratory_dynamics/exploratory_dynamics_report.md)

## 2026-12-10 B1 有限规模运行

- **R09。** B1 源/目标训练秩为 40/10。训练输入正交空间的先验动力学为精确 Gaussian AR(1)，平方范数的物理 IAT 约为 100。源和 γ=0 的 200 万步窗口仍未达到 ESS 与 R-hat 联合要求。两种整网步长对照维持未定。
- **R13。** 一份未验收源端点上的冻结 Langevin 条件后验通过原有统计与 F27 校验。该结果只覆盖所给端点。
- **R12。** 依据实测耗时、现有短窗漂移及正交方向的解析工作量，完成 200 万步后停止主链延长。余下工作优先用于同物理时间步长减半和冻结条件核验，实际用时低于授权上限。
- **R07/R11。** B1 的所有迁移点保持诊断标签，没有正式理论–模拟 MAE/RMSE 或原论文趋势判定。

[本轮数据、诊断和文件证据](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/B1_formal/B1_full_simulation_report.md)

## 2026-12-11 B1 最终连续实验

R09 原严格阈值保留。用户授权的本轮近似阈值只用于最终 B1 分级，所有非冻结数值组的联合标准仍未通过。R13 的五组 F27 仅验证给定源条件，整体源后验仍缺乏验收。R07、R11 的解释限于一个有限规模实例。R12 预算及超参约束已通过结果和哈希核对，最终运行结束。[最终结果及风险证据](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/final_b1/final_simulation_report.md)
