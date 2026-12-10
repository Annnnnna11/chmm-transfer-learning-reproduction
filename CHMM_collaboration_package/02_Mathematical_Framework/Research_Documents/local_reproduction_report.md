# CHMM 局部复现代码实现验收

**代码实施、小规模验证和资源评估已完成。** 13 个自动测试通过。诊断实例的理论求解在 γ=0、1 和冻结三个条件下通过双向延拓、多初值和残差复核。冻结读出层通过独立解析基准。实际端到端试跑的源链和目标条件链均未达到 R09，当前理论–模拟差值只用于定位问题。正式平衡态验证停在预算与运行授权交接节点。

## 执行范围与交付

范围是单隐藏层 erf 网络在 CHMM 下的理论与耦合 Langevin 验证，采用 Figure 2(b) 的比较方式。复用 F01–F20、F22–F24、F26–F27 和 C01–C11 的适用公式。准备阶段的完整实验和扩展文档保留。参考尺寸为 Ps/Pt=800/200、N0=500、Ds=Dt=300、N1=500、Pτ=10000。主种子为5003，温度和四个先验精度沿用最终确认值。缩小的单实例采用 Ps/Pt=32/16、N0=12、D=8、N1=16、Pτ=512、ρ=.5，用另一份配置和实例标识管理。

[实施规范](local_reproduction_plan.md)列出公式、修正、算法、代码和验证的对应关系。代码位于 `chmm_repro/`，入口和复跑命令见[项目 README（包外原始材料）](../../08_Reproducibility/omitted_sources.md#item-4)。一条路径从固定数据计算 Gram、四个 erf 核、源作用量、迁移作用量、鞍点、预测均值和方差。另一条路径独立计算源链、固定源条件链、采样诊断和统计。两条路径分别加载同一 NPZ 文件，保存相同 SHA-256。

|工作|模块与证据|
|---|---|
|配置、随机流、保存与重载|`config.py`、`data.py`、`tests/test_data.py`。数据归档及随机流见[数据目录（包外原始材料）](../../08_Reproducibility/omitted_sources.md#item-5)|
|Gibbs/SDE、梯度、Langevin 和冻结|`model.py`、`sampling.py`、`tests/test_model.py`。复跑或延长采样预算可恢复训练状态、随机过程和观测轨迹|
|理论求解与观测|`theory.py`、`tests/test_theory.py`。训练、测试和跨 replica 块使用各自边际方差，F20 按测试块计算，不分配全量 Pτ²|
|诊断、统计及实验|`diagnostics.py`、`experiments.py`、`tests/test_diagnostics.py`。按固定源配置分别计算 rank-normalized split R-hat、IAT、ESS、MCSE，保留跨源标准差|
|可复核输出|`plots.py` 从保存的数据、轨迹及 JSON 重绘。[诊断图目录（包外原始材料）](../../08_Reproducibility/omitted_sources.md#item-6)包括数据分布和协方差、轨迹及 burn-in、ACF、解析冻结、步长比较和理论对照|

## CHMM 数据验收

参考实例在 300 个潜在特征中替换 30 列。生成矩阵的总体交叉矩期望为 `η_feature × (1−floor(ρD)/D)=0.9`，实测 0.90262，约高出 0.74 个标准误。替换列相关为 0.00162，保留列相关为 1。源和测试 latent 元素的经验方差分别为 0.99725 和 1.00113。目标训练输入的均值和方差分别为 0.39864 和 0.34097。输入协方差已按训练及测试分别保存。教师在 q=1 时相同。目标训练正负类为 99/101，独立测试为 4934/5066。

源、目标训练和目标测试使用独立 latent 随机流，训练与测试共享目标的生成矩阵和教师。所有 latent 分区的重复行检查通过。生成矩阵交叉矩、教师相关、latent 协方差和最终输入协方差分别记录。[参考数据统计](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/data/reference_stats/data_statistics.json) · [参考数据分布图](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/figures/data_reference-0.png)

## 随机过程与平衡态诊断

数据损失、先验及 Tγ 耦合梯度均通过有限差分或分量检查。冻结直接固定第一层并采样读出。独立的四维冻结基准在三个步长上从各自的解析离散平稳分布初始化，实际执行 Euler 更新，每个步长取得 8192 个独立终点。读出均值/协方差、预测均值/方差、测试损失和范数均在预定的 5 个标准误内与解析离散值一致。精确离散协方差相对连续 Gibbs 的 RMSE 随步长减半从 2.50e-6 降至 1.25e-6，再降至 6.25e-7。这个试验核验转移与观测，先验初始化的混合仍由端到端链诊断判断。[冻结证据](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/pilot/frozen_step_validation.json)

端到端诊断使用四条源链、预定规则抽取的两个诊断源配置，以及每个固定源、每种条件四条目标链。主步长每链 burn-in 24000 步，加 36000 步记录期，两段物理时间为 24 与 36。γ=1 的一个固定源另以 dt=.0005 执行同等物理时间，包含4条链。该预算单独标为诊断并沿用正式阈值 ESS≥400、R-hat≤1.01。轨迹、采样权重、断点和失败标记已保存。

|链组|测试损失 bulk ESS|测试损失 R-hat|测试损失 MCSE|
|---|---:|---:|---:|
|源|6.4|1.676|.0154|
|γ=1，固定源0，dt=.001|5.1|2.278|.0314|
|γ=1，固定源0，dt=.0005|5.8|1.851|.0246|
|冻结，固定源0|5.2|2.238|.0221|

源链 burn-in 后的测试损失前半段链均值为 0.317–0.332，后半段升至 0.362–0.404。读出范数仍在漂移。两个步长的 γ=1 测试损失相差 .0112，合成 MCSE 约 .0398。两组链均未达到采样标准，步长偏差结果待复核。在先验初始化的冻结试跑中，固定源0的解析测试损失为 .4536，短链为 .3756，解析和采样的读出均方分别为 4.6674 和 2.9498。已归档一阶、二阶矩及预测误差。[采样诊断数据](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/figures/diagnostics.csv) · [采样诊断图](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/figures/posterior_diagnostics.png)

## 理论与短链对照

三点理论根的最大 scaled residual 为 1.31e-15。冻结求根的早期开端出现非正定试探矩阵，采用正尺度坐标保持协方差合法，并在耦合权重占比上增加纯数值延拓桥接。冻结核本身使用解析极限。每个保留候选验证物理约束、预测方差和范数，选择依据是双向和多初值所得根的一致性。[理论记录](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/pilot/theory.json)

|γ|理论测试损失|短链测试损失|跨源 SD|条件均值 MCSE|理论／短链读出均方|
|---|---:|---:|---:|---:|---:|
|0|.69559|.44680|.00443|.02045|2.85198 / 2.16988|
|1|.67197|.46656|.01603|.01706|3.08386 / 2.21290|
|冻结|.44242|.37812|.00359|.01357|5.15382 / 2.56340|

基于短链的测试损失 MAE=0.17283、RMSE=0.18994，精确数值见 `simulation.json`。先按固定源求条件平均，再跨源汇总。跨源标准差、条件 MCSE 和仅名义上的源均值误差分别存档。当前一个诊断实例的差异优先检查 R09 的混合与离散误差。R08 在本例的数值检查已通过，R06 省略项仍按规则保留为后续排查项，R07 有限宽和理论假设待采样误差控制后判断。Figure 2(b) 的数字化比较留待正式尺寸合格结果。[逐点差值 CSV](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/pilot/comparison.csv) · [理论对照图](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/figures/theory_comparison.png)

## 实际性能与最小正式方案

macOS arm64 上以 float64、CPU 和单 BLAS 线程运行。端到端小规模试跑约 30 秒。参考尺寸 microbenchmark 对每个模型测量 3 组各 50 步。源步耗时约 6.84 ms，γ=0、1、10 的目标步约 2.43、2.58、2.55 ms，冻结约 0.0093 ms。一次完整目标测试约 51–52 ms。参考数据的理论核构造约 34–36 ms，单次目标残差约 0.8–1.2 ms，10000 测试点分块预测约 0.22 s。峰值 RSS 约 355 MiB，GPU/显存用量为零。理论基准仅计时实际算子。[原始基准数据](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/benchmark.json)

建议首个正式方案固定一个参考实例，ρ=.1，使用 γ=0、1 与冻结三个条件，维持 k=10。源四链各从 100000 burn-in 步起。按诊断增补源轨迹并先验收，再抽取源配置。目标先在一份合格源配置上运行 γ=1 的四链和相当物理时间的 dt/2 对照，冻结按 F27 复核。每条件的初始 200 个目标样本分到四链。采样预算按 R09 调整。为防止在昂贵运行开始后才发现混合不足，先确认源及代表性目标的实际 IAT、ESS 和 MCSE，再推进到全部 k×3 条件。主实例通过后再安排已确认的三组独立数据稳健性检查。

|预算项目|本机单 BLAS 线程串行估算|
|---|---|
|四条源链初始预算|约 1.14 小时|
|一份固定源、γ=1 四目标链初始预算|约 .44 小时。同等物理时间 dt/2 约再 .88 小时|
|k=10 × 三条件，共 120 条条件目标链加四源链|初始估算约 9.75 小时，另计步长复核、checkpoint 和诊断后加时|
|存储及内存|全初始预算若保存全部权重，裸 float64 约 8.4 GB，另留 checkpoint、读写副本余量。建议串行评估给出至少 2 GB 可用内存、12–16 GB 可用磁盘，正式峰值需测量|

初始 200 个样本的 ESS 上限已经低于 400，所列时间是启动预算，不能据此承诺合格样本的最终耗时。若源链延长到初始上限 1000000 步，仅源 burn-in 约 7.6 小时，之后再计留样。CPU 基准已具备，GPU 可选，使用前须独立验收 float64 及性能。正式运行据 R12 需单独授权。

## 风险与阶段结论

R01–R13 决策保持。R03/R04 的 CHMM 维度与列操作已在实际代码中通过检查，R08 增加了实作后的局部分支证据，R09 保留端到端未通过的诊断，R12 增加本机实测，R13 增加解析与采样矩对照。R06 完整作用量项和 R13 扩展公式继续延后。当前有数学复现与代码验证证据，正式理论验证、原图定性或定量复现仍待合格采样和比较。[风险登记](risks_and_open_questions.md)

## 正式参考尺寸运行结案（ρ=0.1）

墙钟 7.790 小时。Gate 1 为 Incomplete，Gate 2 为 Incomplete，配对 k=0。TypeError: Object of type bool is not JSON serializable。正式运行结果见 [运行报告](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/formal_rho01/report.md)。

## B1 有限规模数值运行

复用固定比例 B1 的 CHMM 子集与 24 点小规模理论归档中的六个 B1 R08 预测。基准源链与 γ=0 目标链各达到 200 万步，测试损失 bulk ESS 分别为 29.39 和 30.09，未通过平衡态验收。源与一份诊断源的有限耦合条件完成半步对照，长期离散误差尚未确定。对同一诊断源，实际冻结 Langevin 已通过 F27 条件核验。此证据核验固定特征读出后验，源后验平均及正式迁移趋势仍待合格样本。计算、图像、预算、诊断状态及 checkpoint 见[B1 完整报告](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/B1_formal/B1_full_simulation_report.md)。

## B1 最终连续模拟与理论对照

Method C 保留精确正交条件高斯因子，并延续活跃空间的 Euler 更新。完成七组四链的演化及独立后续采样，并计算五个固定源配置的 F27 冻结结果。目标测试 half MSE 为 γ=0 的 0.651189、γ=1 的 0.634324、冻结的 0.663782。理论相应为 0.647477、0.629578、0.659469。源与平行空间、读出层慢混合限制总体后验判定。时间离散偏差沿用未确定状态。[完整理论比较与诊断区间](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/final_b1/final_theory_comparison.md)
