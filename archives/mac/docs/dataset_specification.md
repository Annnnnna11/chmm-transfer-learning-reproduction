# Dataset Specification

2026-12-10。这里只制定下载、预处理及生成规范，不下载大规模数据、不训练模型。原文事实与独立补全分开记录；所有变换结果供理论与实验两条路线共同使用。

## 来源与版本

- EMNIST 使用 **EMNIST Letters** split；2025 Appendix 只称 EMNIST，按其引用的 CHMM 前置论文 §4.1/Appendix D 补全 Letters。官方来源：[NIST EMNIST](https://www.nist.gov/itl/products-and-services/emnist-dataset)。下载官方 IDX archive 与 mapping，保存 URL、抓取日期、archive SHA256、映射文件和 loader 版本。Letters 是合并大小写的 26 类；本项目不把全部样本误称纯大写。
- CIFAR 使用 **CIFAR-10 Python version**，原始 train/test split 与 meta：[数据发布页](https://www.cs.toronto.edu/~kriz/cifar.html)。保留 batches.meta 作为类别编号的权威映射；论文 1-based 编号在加载后减一，避免 class 10 越界。
- CHMM 基本生成结构来自正式 Appendix A4–A9。缺少的 fx、fy、teacher 分布，按 [CHMM 原文 §2.1](https://arxiv.org/html/2106.05418v2#S2.SS1) 补为 ReLU、sign、iid 标准 Gaussian；属于前置文献补全，不能说 2025 文中显式给定。若后续作者信息不同，保留当前版本另建配置，不覆盖。

## C-EMNIST 任务

|任务|+1 类组|-1 类组|
|---|---|---|
|source|A,B,E,L|C,H,J,S|
|target|A,B,F,L|C,H,I,S|

来源：正式 Appendix A p.7。正负号本身为独立 convention，两路线一致即可；全局反转标签的平方误差不变，不能只反转一个任务。按 mapping 文件映射字母，不能假定所有 split 使用同一整数编码。

- 使用原始 train 构建源/目标训练，原始 test 构建目标测试。主方案源/目标训练对共享类别使用不重叠 raw IDs；原文未规定重叠，记录为 independent choice，并保留允许重叠的对照。严禁测试图像出现在任何训练任务。
- 无替换均衡抽样：先平衡宏类，再尽量平衡各字母；无法整除时按已固定的类别顺序分配余数。Ps=800 时每字母100；Pt=100 时每宏类50，各字母12或13；Pt=200 时每字母25。
- 原图28×28；核验 loader orientation，将方向变换写入 metadata，并输出样本拼图检查。统一转 float64，像素除255到[0,1]。该范围从前置论文的数据说明补全，2025 未说明是否额外中心化。
- 主方案保留 [0,1] 像素尺度，不额外中心化或增强。其他尺度和中心化仅列为首轮之后的候选对照。

## C-CIFAR 任务

|论文编号（1-based）|loader编号|类别|
|---|---|---|
|1,2,3,4|0,1,2,3|airplane, automobile, bird, cat|
|5,6,7,8|4,5,6,7|deer, dog, frog, horse|
|9,10|8,9|ship, truck|

source +1={airplane,automobile,bird,cat}，-1={deer,dog,frog,horse}；target 用 truck 替换 airplane、ship 替换 deer。来源：Appendix A；类别名由原始 meta 核验。

- 原始32×32 RGB，先按固定线性亮度 `0.2989 R+0.5870 G+0.1140 B` 灰度，再 bilinear resize 到28×28，除255。权重、插值及执行顺序为 Independent Implementation Settings，需记录库版本；不做随机增强。
- 原始 train/test 隔离、分层无替换抽样、同任务测试共享预处理、共享类别 raw ID 重叠策略同上。
- 主方案固定为 `[0,1]`。记录灰度转换权重、插值实现及其库版本，其他设置留作首轮后的候选。

## 随机特征预处理

按 Appendix 优先：Fig.1b N1=500 使用784维原图，N1=1000 使用投影到400维的数据。图内 legend/图注有相反记载，见版本差异表。

固定一次 `F_rf∈R^(400×784)`，iid N(0,1)，对三套数据使用 `Xhat=erf(X F_rfᵀ/784)`；网络 forward 与 Gram 的 d 均改为400。原始维度和模型维度分别存为 raw_input_dim/model_input_dim。不得把投影 F_rf 与 CHMM 生成 Fs 混为同一矩阵。投影分母固定按 A3 取 784。Fig.1(c) 的 RF400 和 800/100 样本量为用户确认的独立补全，两种读出精度共享同一预处理和数据。

## CHMM：批量运算与随机流

`F_s:N0×Ds`，`θ_s:Ds`，`C_lat,s:Ps×Ds`；`X_s=ReLU(C_lat,s F_sᵀ/√Ds)`，`y_s=sign(C_lat,s θ_s/√Ds)`。零值标签按 +1 处理，连续 Gaussian 下概率为零，规则仍需明确。

Fig.2/4 的主生成参数为 Ps=800、Pt=200、N0=500、Ds=Dt=300。目标生成步骤如下。

1. 抽 F_s、θ_s；抽独立 F_new、θ_new。
2. `m=floor(ρ Ds)`，共享 latent 维度排序固定；主方案替换前 m 个 **列**，其余为 `η_feature Fs+√(1-η_feature²) Fnew`。
3. `θt=q_teacher θs+√(1-q_teacher²)θnew`。主相似性扫描 η_feature=1、q_teacher=1；两个参数由用户确认，非1取值仅在主实验完成后考虑。
4. 独立抽 `C_lat,t:Pt×Dt` 和 `C_lat,τ:Pτ×Dt`，同一个 F_t、θ_t 分别生成目标训练和测试。
5. 不再强制每幅 CHMM 输入中心化或标准化；生成式已经包含 √D。任何额外变换均建立单独实验分支。

变维：保留 min(Ds,Dt) 个 latent 特征列与 teacher 分量，增加的列和分量独立 Gaussian；生成分母分别用 √Ds、√Dt。组合变维与 teacher 扰动时先建立共享/新增维度，再扰动共享分量；核心 Fig.2 不需要组合变维。

**轴歧义的对照**：备选 F_t 按 `floor(ρN0)` 个输入行替换、其余行扰动，其他随机流和 latent 固定；这代表输入坐标扰动而非 latent 特征替换。两模型分别命名 `latent_columns`、`input_rows`，结果不混合。按字面只替换前 floor(ρDs) 行会使替换比例随 N0 改变，仅在版本审计中保留，不作为 ρ 的主语义。

## 精确重建与泄漏检查

主种子 5003。通过 SeedSequence 分离 `dataset/source_latent/target_latent/test_latent/features/teacher/projection/network/source_chain/target_chain`，保存每条 seed 的派生 key。跨 γ 使用同一数据实例与源样本；不要为了让曲线更平滑重抽数据。

保存 compressed NPZ（float64 数组）、JSON metadata（来源、task ID、raw IDs、类别映射、transform、seed、形状、数据文件哈希）。不只保存 seed：浮点库、RNG 版本与抽样次序也影响重建。检查 raw train/test ID 交集为零；CHMM latent 文件不同且 task generator ID 相同。数据实例配置 SHA256 与所有实验输出绑定。

CHMM 初始 Pτ=10000，固定同一生成机制并以其中预先固定的 2000 条与全量做 Monte Carlo 误差检查。真实图像使用完整的官方目标测试池。核心稳健性另做 3 组独立数据实例，与固定单实例及源后验配置间波动分别报告。记录源目标训练 raw ID 交集数量和所用重叠策略。

## Figure 4 右图教师扰动

固定源任务及教师、源数据、目标生成矩阵、目标训练和测试 latent，以及由 latent 得到的输入。用单独随机流预生成并保存 `noise: (20,300)` 的独立标准高斯向量。在每个 q 对第 j 行计算 F24 的目标教师，并以同一教师生成对应目标训练标签和测试标签。每个 j 的标签在全部 γ 上复用，固定源理论解可缓存。q=1 时 20 个目标教师与两组标签均逐元素相同。每个 (q,γ) 输出 20 次理论损失的均值。若有求解失败，保留原记录并将该点标为待处理，不擅自以少于 20 次的平均替代。
