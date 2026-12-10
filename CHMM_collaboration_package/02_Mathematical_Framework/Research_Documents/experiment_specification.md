# Experiment Specification

日期2026-12-10。此文档预注册科学问题、控制组、输出和代价，尚未执行正式实验。[参数登记](experiment_parameters.md)、[数据规范](dataset_specification.md)、[验收标准](acceptance_criteria.md) 为共同依赖。所有缺项补全均使用已声明的独立设置，不能据此声称完全恢复作者条件。

## 通用实验合同

每个实验固定 data_instance_id、source_posterior_id、config_hash、公式修正版本。保存全网格数值、失败点、solver残差、原始观测及各随机层级统计。理论与数值使用同一 X/y；测试输入可以用于评估核块，但测试标签不能参与训练或选取参数。原图曲线若无数字数据，只做带数字化误差的图像对比，不将视觉接近称为定量成功。

核心复现：一隐藏层 erf，优先CHMM两条ρ切片和γ0/冻结基线、真实任务的少量配对点。完整复现：正式Fig.1b/1c/2a/2b/3/4。Fig.1(a) 为框架示意。正式范围限于其余 Fig.1–4 面板，深层、线性回归和 Large-P 留档。

## E01：Figure 1(b)，真实数据上的理论/实验

- Scientific Objective / Hypothesis：固定真实数据实例下，F20预测测试half MSE，F19预测readout norm，有限宽神经网络后验观测应在有限宽与采样误差内接近。
- Related Equations / Algorithms：F01–F20、F21；A1–A11/B1–B12。
- Dataset：C-EMNIST、C-CIFAR，Ps800/Pt100，任务类别见数据规范。
- Fixed Parameters：Appendix指定width500/raw784、width1000/RF400；相应λt2=1、10，Ts=Tt=.01缺项回退，其他λ按参数登记。
- Independent Variables / Sweep：γ∈[0,20]；理论步长.25，数值0,1,2,5,10,20；精确冻结另行计算。
- Dependent Variables：half MSE、norm/h、λt2 norm/h、solver residual、posterior MCSE/ESS。
- Control Groups：γ0 scratch、冻结；预处理映射与D300作为独立矛盾敏感性对照。
- Repetitions：同一数据实例源后验k5，条件目标initial200样本且须诊断达标；3个独立数据实例为稳健性，不混入原图SD。
- Expected Output：每任务loss/norm双图、理论曲线、source间SD散点、单独MCSE表及raw数据。
- Validation Criteria：A/B模块通过；abs/relative discrepancy与联合SE均报告，按验收标准判断；参数冲突导致差异仍须如实报告。
- Computational Cost：source核Ps³及每γ target与cross contractions；source只解一次。训练代价见资源表；先用 γ=0、1、10 做资源测量和代表性诊断。
- Potential Failure Modes：输入尺度未知、RF分母导致近零特征、SD定义误用、目标未平衡、错误的λ/norm convention。

## E02：Figure 1(c)，温度—耦合—readout正则

- Objective / Hypothesis：温度、γ与λt2共同改变泛化；不预设所有数据都有相同最优γ。
- Equations：F12/F16–F20，纯理论A路线。
- Dataset：固定C-EMNIST；width1000，Ps800/Pt100 与 RF400 为独立补全，两组 λt2 使用同一数据实例及投影矩阵。
- Fixed：source Ts=.01、source解固定；λt2=1与10各一面板；其他见登记。
- Variables：Tt geomspace(.01,2,31)，γ含0加geomspace(.1,8,31)；两维使用真实数值坐标。
- Observables：eτ、optimal γ、residual/branch状态。
- Controls：γ0、冻结。不跟随目标T重新训练/求解源。
- Repetitions：主固定实例，3个数据实例做稳健性；不将k5作为理论网格平均的必然要求。
- Output：2个loss heatmap、对应残差图、mask标记失败区域，不插值填假成功点。
- Acceptance：数值误差≤1e-4变化；局部网格加密后的最优区域稳定；科学效应按预注册标准。
- Cost：每λ 31×32个target roots，γ continuation缓存source；不做同规模网络训练。
- Failure：温度极低D病态、分支跳转、预处理未明确、参数组合与Fig.1b混淆。

## E03：Figure 2(a)，任务相似性相图

- Objective / Hypothesis：ρ和γ共同决定正/负迁移，`Δe(ρ,γ)=e(ρ,γ)-e(ρ,0)`。
- Equations：F12/F16–F20/F22–F24；A全路线。
- Dataset：CHMM，Ps800/Pt200/N0=500（用户确认的例外）、Ds=Dt300；主列替换，fx/fy按前置文献。
- Fixed：width500、λs1/λs2/λt1/λt2=1为独立补全；T=.01；η_feature=q_teacher=1为补全。
- Variables：ρ 0:.05:1、γ0:.25:12；边界ρ局部步长.01；相同随机矩阵通过嵌套替换构造不同ρ，保存具体mask。
- Observables：Δe、e、norm、optimal γ、数值残差。
- Controls：每ρ独立γ0和冻结；N0=784 与输入行替换作为首轮后候选对照。
- Repetitions：主固定generator；3个独立generator实例稳健性，扩展到10以评估边界不确定性（若边界需要）。
- Output：迁移loss差相图、正/负/不确定区域、边界误差；Δe<0才是改善，不反转颜色含义。
- Acceptance：γ0差值为0（≤1e-10数值误差），paired不确定性下分类；不要求构造出原图相同边界。
- Cost：21×49个target roots/实例，source固定一次；生成/核随ρ更新。
- Failure：错误替换轴、不同ρ重新抽所有机制、对γ0采用不同test、将数值噪声称为相界。

## E04：Figure 2(b)，scratch/fine-tune/freeze对比

- Objective / Hypothesis：ρ=.1与.5两切片，在部分条件下有限γ优于两端，而不是宣称所有条件都如此。
- Equations：同E03，加F05/F06/F07/F26和B全路线。
- Dataset/Fixed：同E03；target样本200；source后验k=10取Appendix，图注k5舍弃。
- Independent Variables：γ理论0:.25:12；实验0,1,2,5,10,freeze；另逐步加密最优附近，不改变数据。
- Observables：half MSE主图；范数作为审计辅助输出，不因正式Fig.2删除norm子图而忽略其验证价值。
- Controls：γ0 independent target，有限γ initialized Ws，freeze仅采样readout。
- Repetitions：源k10、条件target样本诊断；3个数据实例另报。
- Output：理论曲线/实验散点/SD、两端paired differences及CI。
- Acceptance：按联合误差与效应量；支持或不支持命题均记录；不得选不同种子制造有限γ优势。
- Cost：每ρ每source多条target链；先最少γ0/1/freeze验证，再扩展。
- Failure：大γ刚性、把训练起点近似当后验、源后验被目标反传改变、误用Adam。

## E05：Figure 3，宽度与lazy limit

- Objective / Hypothesis：固定样本量增大h，order parameters趋prior、source-dependent重整效应减弱；区分coupling引起的effective-prior变化。
- Equations：F16–F20/F26。
- Dataset：C-EMNIST raw784；Ps800/Pt100；数据实例对所有h完全相同。
- Fixed：Ts=Tt=.01；未给出的λ均设1并标独立；source与target每个h重新求解source，再固定求target。
- Variables：h=500,1000,2000,5000,10000,30000,100000；γ0:.25:20及freeze。
- Observables：test loss、norm/h及其λt2倍数、qs/q/r/c及conjugates、最优γ/relative gain。
- Controls：主实验检查 γ=0 与冻结端点及先验极限。待 Fig.3 主图完成后单独执行 R05 的 matched-effective-prior 理论对照。
- Repetitions：理论固定实例；3数据实例稳健性；大h不做网络模拟。
- Output：测试损失与图用缩放范数曲线、序参量极限表。另存总平方范数与每单元平均平方范数。默认 λs2=λt2=1 时 Qs、Qt 趋于1，Qst、Qtt 趋于0。
- Acceptance：h增大时与解析极限的偏差趋小（不强求每点单调）；最大h norm相对prior≤1%、序参量相对各自先验极限的差异≤1%，超限记录并复查；此阈值为独立验收，不来自论文。
- Cost：核尺寸由P而非h决定，计算h=1e5只改标量，不实例化1e5宽网络。
- Failure：误把N1当kernel维度、λt1/λt2错位、把所有γ的正则效应都称“无迁移”。

## E06：Figure 4，两类相图

- Objective / Hypothesis：目标温度或teacher correlation影响γ收益。
- Equations：F17–F20/F22/F24。
- Dataset/Fixed：CHMM，Ps800/Pt200，N0=500，Ds=Dt=300，N1=500，η_feature=1，Ts=.01，未指定精度为1。用户确认的补全字段见参数登记。
- Variables：左Tt∈[.01,2]、γ∈[0,7]，q_teacher=1；右q_teacher∈[.3,1]、γ∈[0,7]，Tt=.01。网格见参数登记。
- ρ选择：左右均取 .1。caption ρ=1 仅留候选，暂不运行。
- Repetitions：右图固定源任务、教师和数据，固定目标生成矩阵、训练及测试 latent 和输入。预生成 20 个教师噪声向量，跨 q、γ 复用。每个 q 更新目标训练和测试标签并计算 20 次理论损失。q=1 时 20 个教师须完全相同。完整任务重复仅留候选。
- Observables/Controls：eτ、Δe、optimal γ；γ0/freeze，20个扰动使用配对γ比较。
- Output：两类相图及右图 20 次损失均值，另存逐次结果与状态。教师扰动间波动与源后验 k 分开。
- Acceptance：数值收敛、网格加密、paired效应；验证 q=1 的教师和标签一致性。
- Cost：左面板为31×32点，右面板为29×32点并各含20个扰动；source kernel/action可缓存。
- Failure：rho语义错误、source/target teacher重新抽样未保留q相关、把扰动数当posterior ESS。

## 资源估算与先执行顺序

float64主配置Ps800/Pt200：Ks约5.12MB，Kt约.32MB，Kst约1.28MB；Cholesky与solve需要若干倍额外空间。test不形成10000²矩阵（单矩阵约800MB），按batch128累加trace与SSE。此为数组容量估算，不是测得峰值内存。

source dense分解约O(800³)，target约O(200³)，cross contraction约O(800²×200)。几千点相图需要缓存source分解，先小网格探测收敛再加密。根迭代次数与BLAS不同，未经benchmark不报具体运行小时。

神经网络h500,d784时W约3.14MB；Ps800的hidden activation约3.2MB，梯度/临时buffer另计。单source forward约Ps×h×d=3.136e8 multiply-accumulates，backward另增常数倍；100000步已约3.136e13 MAC，仅source一条链即昂贵。优先GPU（若可用），先小规模采样诊断和少数γ；不在当前准备阶段启动。

执行门槛见配置规范。模块测试后进行 smoke test、microbenchmark 和 pilot。正式理论扫描优先于正式神经网络复现。R05 和其他敏感性对照排在对应主图完成之后。
