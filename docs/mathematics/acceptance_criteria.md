# 实验验收标准与运行前检查

2026-12-10。下列数值是本项目预注册的 **Independent Implementation Settings**，不是论文给出的阈值。若调整，记录原因和调整前后的全部结果，不能看完曲线后为“成功”而放宽。

## 数学与模块正确性

|检查|初始验收阈值|失败后的处理|
|---|---|---|
|shape/finite/数据泄漏|完全满足；train/test raw ID交集为空|停止受影响模块，修复数据或shape|
|SPD/Gram|对称误差≤1e-12相对尺度；eigmin≥-1e-10×max(1,eigmax)|浮点级误差可记录对称化，明显负值不得clip|
|erf covariance|c²≤uv且u,v≥0；arg越界≤1e-12才允许clip|检查边际variance与cross covariance|
|FD梯度/action|相对或绝对误差≤1e-6；步长1e-4/1e-5/1e-6稳定|重新推导，排除消减和病态；不把误差压低视作证明理论假设|
|Gaussian MC核|差值≤5MCSE；不只检查一组variance|增加样本、多组协方差，包括跨replica对角|
|linear solve|relative residual≤1e-10，默认jitter0|检查condition，float64；若jitter>1e-10尺度则标invalid|
|source/target saddle|scaled residual∞≤1e-8，代表点用1e-10复核，原始残差同时保存|缩小continuation步长、多初值、记录failed/ambiguous|
|physical branch|qs>0，q-r>0，1+bs>0，db>0；D、Σs正定；norm≥0、predictive variance≥-1e-10尺度|不平均多根；转折/不稳定记风险，不能只选最好loss|
|zero coupling|Kst/Ktt=0；c=r=bc=br≈0≤1e-10；target不依赖source labels|检查precision、Ktt对角、SM66修正|
|predictive loss|SM70展开与bias+variance差≤1e-8；βτ导数一致|检查测试归一化与源位移项|
|prior/lazy limits|无数据norm/h=1/λ2；固定P增h达到E05阈值|复查求解与适用条件。匹配有效先验对照在 Fig.3 主图之后执行|

R08 正式扫描必须做同网格双向 continuation，在关键点和异常处使用多个初值。保存所有满足物理约束的候选解及分支切换，不按测试损失选根。冻结时核对 F26 的解析协方差与非负损失及平方范数。

## 后验采样与离散误差

源采用4条独立链，目标在同一固定源配置下按需开展多链诊断。监控能量、训练损失、读出范数、距离及预测摘要。split-Rhat≤1.01（适用时）、关键观测 ESS≥400 为初始标准，另记录 IAT、MCSE。条件目标链禁止跨不同固定源配置合并计算 ESS。源诊断轨迹与 Fig.1(b) 的5个、Fig.2(b) 的10个源配置分别管理。先汇总每个固定源下的目标后验，再计算源配置间标准差画误差棒。数据实例和教师扰动分别另报。

初始 burn-in 100000 步，诊断失败逐步延长至初始上限 1000000，仍失败则标未平衡。初始记录间隔1000步，依据 IAT、自相关及成本调整，同时保留诊断轨迹。初始目标样本200仅为预算，按条件 ESS 和 MCSE 增量。主步长 dt=.001，代表点检查 .0005，必要时 .00025。比较保持相当物理时间（步数×dt）与合格采样质量。代表性 loss/norm 均值变化初始门槛为 `max(2 combined_MCSE, 1% observable_scale)`。冻结分支逐个固定源用 F27 解析后验核对预测均值、预测方差、损失及读出范数。

## 科学比较与成功表述

1. **理论–实验**：逐点报告差值、合成MCSE、absolute/relative error及RMSE；初始定量门槛 `|差|≤max(.02, .05×|理论值|, 3合成MCSE)`。若MCSE过大，先要求MCSE≤max(.005,1% observable_scale)，不能用巨大误差条通过验收。原图SD不能直接作为mean的SE，必须区分。
2. **迁移改善**：相同数据/source下配对Δe；只有95%CI上界小于 `-δ` 才标“有证据改善”，下界大于δ标“恶化”，否则“不确定/小效应”。预注册 practical δ=.005 half MSE；同时显示原始连续Δe，不把阈值内区域说成严格零迁移。
3. **相图与多比较**：主报告显示置信区间/不确定区域；若做显著性命题集合，采用bootstrap同时区间或多重比较校正，方法在运行前固定，不按显著性挑点。
4. **原论文定量复现**：需数据处理/参数来源完整，或对未给信息的敏感性显示结论稳定；图像数字化误差加入比较。按下方四层分别报告。
5. **有限宽模型偏差**：理论属于比例极限且基于Gaussian/RS，有限h偏差并非必然是代码错。正确记录数据、参数、求解、采样误差后再评估理论偏差。

阈值给出可审计初始门槛，不保证本论文所有数据都能达到；未达到时报告失败并解释，不降低门槛凑结果。

## 配置与审计最低要求

保存run_id、data/config/formula版本哈希、随机流、依赖版本、Python/BLAS/GPU信息、Git commit（若无Git写not_available）、开始结束时间、原始样本或可重建checkpoint、solver轨迹、失败原因。科学参数来源状态禁止为空；数值失败点保留mask，不插值当成理论成功。

## 四层结论与面板指标

|层次|依据|
|---|---|
|Mathematical Reproduction|核、能量、矩阵维度、驻点、归一化及边界满足小规模独立验证|
|Theoretical Validation|同一数据实例的理论预测与通过采样验收的模拟比较，使用上节预先给出的误差门槛|
|Qualitative Reproduction|比较面板科学趋势及符号、端点关系、最优区域，报告不确定性|
|Quantitative Reproduction|在定义与尺度可对齐的点比较精确数值，报告 MAE/RMSE 或适当指标及来源、数字化、采样和数据实例不确定性|

|面板|预先比较的量与判据|
|---|---|
|1(b)|分别对 loss 和图用范数，比较共用 γ 点的理论与模拟误差，以及原图数字化后的 MAE/RMSE。并列报告源 SD 与模拟 MCSE|
|1(c)|两 λt2 面板的低损失区、最优 γ 和热图排序。记录网格加密后的变化及数据补全对绝对量的限制|
|2(a)|每个 ρ 的 γ=0 差分为0至浮点容忍度。按预注册 δ 和配对不确定性区分改善、恶化及不确定区域|
|2(b)|分别检验两条 ρ 切片的有限耦合相对 scratch 和冻结的配对差，以及理论–模拟误差|
|3|固定 P 检查 Qs/Qt 向各自先验限值收敛，Qst/Qtt 趋零，读出范数按 λt2。分别保存总量、每单元均值与图用缩放值|
|4|左图比较温度下低损失与最优 γ 区域。右图比较 q 变化趋势，q=1 的20个教师、标签须相同，并保存每次扰动对应结果|

正式理论曲线须过 R08，正式模拟须过 R09。预算和授权按 R12。当前 31 项准备检查通过，正式验收项目保留在 风险登记（历史引用：`risks_and_open_questions.md`；未随本研究树分发，见根目录 docs/provenance） 与 实现交接（历史引用：`config_specification.md`；未随本研究树分发，见根目录 docs/provenance）。
