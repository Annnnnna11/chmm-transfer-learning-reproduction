# Experiment Parameter Registry

2026-12-10 最终验收版。用户明确确认的例外优先，其他参数采用优先级：正式 Appendix → 正式 SM → 正文及图注 → arXiv → 前置文献。涉及数学定义时按独立推导处理。表中“独立设置”均为 **Independent Implementation Settings**，不属于作者原始设置。采纳/舍弃的证据见 [版本差异](version_differences.md)。

|Parameter|Symbol|Value / scan|Experiment|Source|Status|Sensitivity / Notes|
|---|---|---|---|---|---|---|
|source samples|Ps|800|Fig.1b/2/3|正式图注|原文明确|影响 αs|
|target samples|Pt|100|Fig.1b/3|正式图注|原文明确|影响 αt|
|target samples|Pt|200|Fig.2/4|正式图注|原文明确|Fig.4 Ps 未单列，使用800属独立补全|
|width|N1|500,1000|Fig.1b|Appendix A +图内|原文明确|λt2配对保留图内1、10|
|preprocess mapping|—|N1=500: raw784; N1=1000: RF400|Fig.1b|Appendix A p.7–8|用户规则选定|舍弃图注相反配对；不保证复得图内数值|
|projection dimension|D|400|Fig.1b projected|Appendix A|用户规则选定|舍弃图注300；另保留300敏感性|
|RF denominator|—|784（不带根号）|RF branch|A3 PDF|原文明确|采用原式，源、目标和测试共用同一矩阵|
|input dimension|N0|500|Fig.2/4 CHMM|用户最终确认，Fig.2图注提供500|已确认主配置|784仅保留候选对照|
|input dimension|N0|784|Fig.3|Appendix A|已确认主配置|C-EMNIST原图|
|latent dimensions|Ds,Dt|300,300|Fig.2|正式Fig.2图注|原文明确|理论与数值必须共用|
|source posterior draws|k|5|Fig.1b|Appendix A|原文明确|是源平衡配置数，不是数据重复|
|source posterior draws|k|10|Fig.2b|Appendix A|用户规则选定|舍弃图注5；报告有效样本量|
|perturbation realizations|k_perturb|20|Fig.4 right|Fig.4图注给出次数，用户确认统计单位|已确认实现方案|预生成20个教师噪声向量，跨q和γ复用，只更新目标训练/测试标签|
|readout precision|λt2|1 for width500;10 for width1000|Fig.1b|图内legend|原文明确|预处理按Appendix而非legend projected字样|
|readout precision|λt2|1,10|Fig.1c|图内标题|原文明确|宽度均1000|
|temperature|Ts,Tt|.01，目标温度扫描点覆盖Tt|全部主实验|用户确认，依据兼见arXiv v1 p.25 Appendix E及Fig.2a|已确认主配置|Ts固定.01|
|step size|dt|1e-3|all simulation|Appendix A1后|原文明确|代表点用0.0005，必要时0.00025，并保持相当物理时间|
|feature substitution|ρ|.1,.5|Fig.2b|正式图注|原文明确|按latent列为主，行替换为对照|
|ρ scan|ρ|0:.05:1|Fig.2a|图轴0–1；步长独立|范围读图/网格独立|边界附近局部加密 .01|
|coupling|γ|0:.25:12|Fig.2a/b|图轴约0–12；网格独立|范围读图/网格独立|包含0,1,2,5,10及冻结基线|
|coupling|γ|0:.25:20|Fig.1b/3|图轴0–20，用户确认网格|主配置|Fig.1b 初始模拟点0,1,2,5,10,20及冻结，Fig.3只跑理论|
|temperature map|Tt|geomspace(.01,2,31)|Fig.1c/4 left|图轴；网格独立|范围读图/网格独立|含 Ts=.01，温度逐点独立记录|
|coupling map|γ|0 plus geomspace(.1,8,31)|Fig.1c|图轴；网格独立|范围读图/网格独立|以真实数值绘图，不复制等距tick布局|
|coupling map|γ|0 plus geomspace(.1,7,31)|Fig.4|图轴；网格独立|范围读图/网格独立|局部最优位置加密|
|teacher correlation|q_teacher|.3:.025:1|Fig.4 right|图轴；步长独立|范围读图/网格独立|右图共29个q点|
|feature substitution|ρ|.1（左右）；1为候选|Fig.4|图内标题及用户确认|已确认主配置|ρ=1暂不运行|
|teacher correlation|q_teacher|1|Fig.4 left|图内标题|原文明确|保持source与target教师一致|
|target temperature|Tt|.01|Fig.4 right|图内标题|原文明确|源Ts独立固定|
|width sweep|N1|500,1000,2000,5000,10000,30000,100000|Fig.3|图内colorbar|原图离散值|大宽度只跑理论，不分配大网络|
|other precisions|λs1,λs2,λt1|1,1,1|未指定处|本项目补全|独立设置|.5,1,2敏感性；不得描述为作者确认值|
|other readout precision|λt2|1|Fig.2/3/4未明确处|本项目补全|独立设置|.5,1,2；Fig.3范数极限按λt2|
|other width|N1|500|Fig.2/4|用户确认及全局缺项默认|独立设置|250,500,1000候选，首轮之后评估；改变width时固定P|
|latent dimensions|Ds,Dt|300,300|Fig.4|用户确认的Independent Implementation Settings|独立设置|N0见已确认CHMM主配置|
|source/target samples and preprocessing|Ps,Pt,RF|800,100,RF400|Fig.1c|用户确认的Independent Implementation Settings|独立设置|两λt2面板共用数据及RF；正文1(c)未给出这些值|
|source samples|Ps|800|Fig.4|用户确认的Independent Implementation Settings|独立设置|与Pt200及N0=500组成用户确认的主配置|
|feature correlation|η_feature|1|Fig.2/4|用户确认的独立设置|独立设置|.8,1对照；与dt变量分开|
|teacher correlation|q_teacher|1|Fig.2|用户确认的独立设置|独立设置|.8,1对照|
|generator functions|fx,fy|ReLU,sign|CHMM|CHMM前置文献§2.1|文献补全|另erf/sign作为未确定性敏感性，不改主任务|
|teacher prior|—|N(0,I)|CHMM|CHMM前置文献§2.1|文献补全|不强制样本norm固定|
|test size|Pτ|CHMM初始10000；真实图像为完整官方目标测试池|all|用户最终确认|独立设置|CHMM用同一生成机制检查2000与10000；真实图像不截断|
|initial burn-in|—|100000 steps per chain|simulation|独立设置|诊断驱动|非自动停止条件；失败则倍增，最多暂定1e6后报告未平衡|
|posterior thinning|—|initial1000 steps|simulation|独立设置|诊断驱动|按IAT、自相关与采样成本调整；另保存诊断轨迹|
|target posterior draws|M|initial200 retained per source|simulation|独立设置|诊断驱动|按每个固定源条件的ESS与MCSE增加，初始ESS标准400|
|chains|—|4 source chains；按需进行同一源条件下的target多链诊断|simulation|独立设置|独立设置|源诊断轨迹与用于作图的k组配置分别管理|
|independent data repeats|R_data|核心3；原图固定实例另报|core robustness|独立设置|独立设置|原图SD仍按source k定义；不同随机层级不混合|
|master seed|—|5003|all|用户最终确认|已确认|派生独立随机流并保存实际数据数组和采样索引|
|precision|—|float64|all core|独立设置|独立设置|将来float32必须独立验证|
|root tolerance|—|scaled residual∞≤1e-8|theory|独立设置|独立设置|容忍度1e-10敏感性，见验收规范|
|Cholesky jitter|—|默认0；必要≤1e-10×mean diagonal并记录|theory|独立设置|独立设置|不能靠大jitter掩盖非正定分支|
|storage|—|NPZ+JSON+CSV|all|独立设置|独立设置|原始样本、metadata、失败点均保留|

比例参数始终从配置计算 `αs=Ps/N1`、`αt=Pt/N1`，不重复手填。γ=∞ 使用冻结分支而不是一个任意“很大”的数。

这些设置使候选复现方案可执行，但缺少作者设置的面板只能声称“声明设置下的独立检验”。定量原图复现是否成立，必须等待敏感性与实验结果；不能在准备阶段宣布成功。
