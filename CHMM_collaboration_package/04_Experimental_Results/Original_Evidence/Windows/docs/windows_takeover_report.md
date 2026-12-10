# CHMM Windows 迁移接管与性能验证

2026-12-10（北京时间）

**迁移接管通过。** Windows 和 WSL 各通过 17 项测试，四条正式源链及 2,219 个分片验证通过。后续若获计算授权，推荐用 **WSL2 Ubuntu、四个链进程、每进程四个 BLAS 线程**。以临时 checkpoint 的端到端短测外推，四链各继续 50,000 步约需 20.08 分钟，约为本机 Windows 原生吞吐的 1.21 倍、Mac 历史正式吞吐的 0.78 倍。源测试损失 R-hat 仍为 1.328、bulk ESS 为 10.67，Gate 1 未通过。

项目局部复现 *Statistical Mechanics of Transfer Learning in Fully Connected Networks in the Proportional Limit*（Physical Review Letters 134, 177301, 2025）。本次接管范围是现有 CHMM 实例、耦合 Langevin 采样诊断和独立理论求解。

## 迁移与完整性

项目根目录为 `<project or local environment>`。两份归档在其父目录，使用 Python `zipfile` 的 ZIP64 支持解压到同一根目录。根目录同时包含 `chmm_repro/`、`configs/`、`docs/`、`tests/`、`results/chmm/data/`、`results/chmm/pilot/` 和 `results/chmm/formal_rho01/`。包内路径保持原有层级。

|归档|压缩包 SHA-256|逐文件核验|
|---|---|---:|
|`CHMM_Windows_Code.zip`|`c4ddedae5b6de353a4cb0f81a4ce66f51296fb1373fc630abd4817a307697360`|69/69|
|`CHMM_Windows_Experiment_State.zip`|`bb7be6bd96876c2b914e36db6bb294b8e392574a52e714f5d23299247cad4ca0`|2332/2332|

两个整包散列均匹配随包提供的 `.zip.sha256`。两份包内清单各自随包解压，受整包散列覆盖。归档、校验文件和历史实验状态均留存。正式实例沿用 `configs/chmm_reference.json`，包括 `ρ=.1`、`N₀=N₁=500`、`Pₛ/Pₜ=800/200`、测试集 10000、主种子 5003、源与目标温度 .01、主步长 .001。公式、R01–R13 决策和原验收标准继续适用。证据见 [迁移指南（包外原始材料）](../../../../08_Reproducibility/omitted_sources.md#item-38)、[Mac 迁移核验](windows_migration_report.md) 和 [正式实验验收标准](acceptance_criteria.md)。

## 硬件、系统和环境

|项目|实测或检测结果|
|---|---|
|CPU|AMD Ryzen 9 8945HX，16 物理核心、32 逻辑线程。Windows 接通电源并使用平衡电源方案，WSL 可见 32 逻辑 CPU|
|GPU|NVIDIA GeForce RTX 5060 Laptop GPU，8151 MiB 显存，驱动 616.56，Compute Capability 12.0。Windows 检测时可用 6743 MiB|
|CUDA|Windows 和 WSL 均通过 Driver API 初始化并枚举 1 块 GPU，驱动 API 版本 13.4。未发现 `nvcc` 工具链|
|内存|Windows 可见 15.80 GiB，采集时空闲 6.48 GiB。WSL 可见 9.7 GiB，采集时可用 8.9 GiB|
|磁盘|YMTC YMSS2ED08D25MC，1.024 TB NVMe SSD，D: 项目路径在此盘上。解压及环境配置后，D: 可用约 271 GiB，C: 可用约 233 GiB|
|Windows|Windows 11 家庭中文版，10.0.26300|
|WSL|WSL2，Ubuntu 24.04.4 LTS。Windows 正式文件在 `/mnt/d`，原生 Linux 环境使用独立目录|

Windows 使用项目内 `.venv\Scripts\python.exe`，基础 Python 位于 `.runtime/python/`。WSL 使用 `~/.local/share/chmm-windows-takeover/.venv31216/bin/python`。两端都运行 64 位 CPython 3.12.16、NumPy 2.5.4、SciPy 1.18.1 和 Matplotlib 3.11.2，全部 12 个依赖版本与 `requirements.lock` 相同，依赖一致性检查通过。Windows 缺少 `py` Launcher，采用项目内便携解释器创建并绑定虚拟环境。WSL 使用已有 uv 创建独立环境。两端的 CPython 3.12.16 来自同一 Astral 发布，安装前核对了发布资产 SHA-256。[Python 3.12.16 发布说明](https://www.python.org/downloads/release/python-31216/) · [Astral 二进制发布](https://github.com/astral-sh/python-build-standalone/releases/tag/20261026)

两端的 NumPy wheel 均使用 OpenBLAS 0.3.34.106.0（ILP64），SciPy wheel 均使用 OpenBLAS 0.3.31.dev（LP64）。本机 Windows 运行时查询确认 NumPy 和 SciPy 的单线程设置都生效，OpenBLAS 实际选用 SkylakeX 内核。BLAS 线程环境变量由控制程序传给各进程。

## 自动化测试与 checkpoint 恢复

原有 `python -m unittest discover -s tests -v` 在 Windows 和 WSL 各通过 **17/17**。覆盖 CHMM 数据与随机流、梯度和冻结解析基准、Langevin 恢复、诊断、理论、门控、NumPy JSON 类型和历史预算。日志见 [Windows 测试（包外原始材料）](../../../../08_Reproducibility/omitted_sources.md#item-39) 和 [WSL 测试（包外原始材料）](../../../../08_Reproducibility/omitted_sources.md#item-40)。

|源链|最后保存步数|轨迹行数|引用分片|归档样本|
|---:|---:|---:|---:|---:|
|0|1,450,000|1,451|559|1,450|
|1|1,450,000|1,451|554|1,450|
|2|1,450,000|1,451|547|1,450|
|3|1,450,000|1,451|559|1,450|
|合计|||**2,219**|**5,800**|

Windows 用 `chmm_repro.migration --full` 读取所有分片的权重载荷，验证每千步的顺序、形状、有限值和 float64。WSL 核验同一批已作 SHA-256 验证的文件，检查分片引用及采样顺序。四个 `latest.npz` 各自通过无 pickle 读取、PCG64 状态恢复、`(500, 500)` 隐层权重和 `(500,)` 读出权重检查。配置、数据、签名源码和正式 manifest 一致。两端均在临时副本比较连续 2 步与保存后再恢复的 1+1 步，权重、轨迹和 RNG 状态在各自后端上精确相等。[Windows 恢复审计（包外原始材料）](../../../../08_Reproducibility/omitted_sources.md#item-41) · [WSL 恢复审计（包外原始材料）](../../../../08_Reproducibility/omitted_sources.md#item-42)

数据 SHA-256 为 `a8ed258ec320f6b4aeb2c6d3d556702605fa9e8ca4c0aee1f55528c52a801f4b`，配置 SHA-256 为 `4e5a0f91d3189d7e4bb3182a81b6c239e874f46f7df50e3b645d32c6482fcb97`。理论 JSON 和六组长度为 10000 的有限预测数组完整。归档中所列历史日志与预算也通过文件散列核验，`budget.json` 的 SHA-256 为 `48992c8ba31be79da8c5ac06897a90753ddffe4ad80e669534cb3488fb2e5078`。

补测中，两端均从临时 checkpoint 续跑至 1,452,000 步，并检查新增观测与样本分片。链 0 在各自系统上用同样的 BLAS 线程配置比较连续 2,000 步和 999+1,001 步，两种方式的权重、轨迹和 PCG64 状态精确相等。跨系统比较时，PCG64 状态与步数精确相等，隐层权重、读出权重、轨迹的最大绝对差分别为 `2.22e-15`、`2.66e-15`、`2.91e-11`，均通过 `rtol=atol=1e-12` 的逐元素数值比较。首次 Windows 补测的连续组与恢复组使用不同的 BLAS 线程数，出现最大相对差约 `7e-16`。两组改用同配置的独立进程后重测通过。两端的正式 manifest 检查和各自进程锁互斥测试均通过。全部测试后再次核对 69 个代码文件与 2,332 个状态文件，散列依然匹配。[Windows 补充恢复（包外原始材料）](../../../../08_Reproducibility/omitted_sources.md#item-43) · [WSL 补充恢复（包外原始材料）](../../../../08_Reproducibility/omitted_sources.md#item-44)

## 当前采样与理论状态

**Gate 1 尚未通过，Gate 2 尚未开始，正式配对 k=0。** 使用迁移审计中的共同 burn-in 700,000 步，每链保留 750 行诊断记录。所有诊断数字对 Mac 审计值的最大绝对差分别为 Windows `1.71e-13`、WSL `9.09e-13`。历史报告曾在 675,000 步 burn-in 窗口下得到另一组统计值，两个窗口均已保留。

|关键观测量|Rank-normalized split R-hat|Bulk ESS|IAT（Langevin 步）|MCSE|
|---|---:|---:|---:|---:|
|测试损失|1.327959|10.6670|288,600|0.009870|
|读出均方|1.368672|9.6149|311,010|0.034520|
|能量|1.193094|18.4808|169,927|0.9802|
|隐层平方范数|1.179641|20.4455|152,960|182.70|
|训练损失|1.009651|443.0255|6,776|0.011749|

门槛为 R-hat ≤ 1.01、bulk ESS ≥ 400，并要求 MCSE、轨迹稳定性及原定步长验证通过。测试损失后半段的链均值横跨 0.5858–0.6601，保留窗口只有约 2.6 个测试损失 IAT、约 2.4 个读出均方 IAT。历史在约 130 万步时测试损失曾达到 R-hat 1.182、bulk ESS 15.49，之后随共同窗口变化退化到当前值。可用算力支持继续诊断，现有轨迹不足以估计达标日期。Mac 运行进度 (local archive) · [迁移审计](../results/chmm/formal_rho01/migration_audit.json)

|条件|归档理论测试损失|
|---|---:|
|γ=0|0.6261381005|
|γ=1|0.6171864456|
|freeze|0.67574299999|

冻结趋势偏差仍需独立复查冻结极限、核矩阵、归一化、鞍点分支、数据实例差异和 R06 省略的作用量项。先按已登记公式复核各项，再结合合格条件采样评价偏差。[理论归档](../results/chmm/formal_rho01/theory.json) · [R06 与冻结风险登记](risks_and_open_questions.md)

## 随包基准与 Mac 对照

两端均执行 `chmm_repro.migration_benchmark --steps 300`。源、目标与冻结使用正式参考配置和同一数据。表中每步时间取整组的计时窗口除以每链步数，四链数值已包含同批竞争。Mac 的单链数值是随包历史 microbenchmark 中位数，四链比较基准来自正式运行。

|负载|Windows|WSL|Mac 历史|
|---|---:|---:|---:|
|单源链，1 BLAS 线程|27.56 ms/步|25.66 ms/步|6.84 ms/步|
|单源链，2 BLAS 线程|22.44 ms/步|19.06 ms/步|—|
|四源链并行，1 BLAS 线程/进程|33.03 ms/步|31.95 ms/步|约 18.72 ms/步（按 50,000 步块）|
|四源链并行，2 BLAS 线程/进程|30.61 ms/步|24.54 ms/步|—|
|目标 γ=1，1 进程 × 1 线程|10.49 ms/步|6.85 ms/步|2.58 ms/步|
|冻结读出更新，1 进程 × 1 线程|27.79 µs/步|27.79 µs/步|9.30 µs/步|
|求解三个正式尺寸理论点|22.35 秒|21.27 秒|归档仅有算子分段计时|
|2.18 MB checkpoint 读取／原子写入|12.11 / 3.39 ms|20.97 / 26.49 ms（`/mnt/d`）|—|
|四链场景的单工作进程峰值 RSS（1–2 线程）|317–341 MiB|291–315 MiB|—|
|控制进程峰值 RSS|318 MiB|293 MiB|—|

随包基准的 4 进程 × 2 线程外推到每链 50,000 步，Windows 为 25.51 分钟，WSL 为 20.45 分钟。以 Mac 的正式 15.6 分钟为基准，吞吐倍数分别是 **0.61×、0.76×**。这组短测只计训练更新，最终配置另结合下述临时 checkpoint 续跑。Mac 全程四链各 1,450,000 步实测 7.790 小时。两端独立理论求解的三个状态均为 accepted。[Windows 随包基准（包外原始材料）](../../../../08_Reproducibility/omitted_sources.md#item-45) · [WSL 随包基准（包外原始材料）](../../../../08_Reproducibility/omitted_sources.md#item-46) · [Mac 随包基准](../results/chmm/benchmark.json)

### 补充测试与运行环境选择

在每组总共四条独立源链的条件下比较 1、2、4 个 CPU 进程，以及每进程 1、2、4 个 BLAS 线程。单进程及双进程按波次覆盖四链。Windows 每组 2 次、每链每次 100 步，WSL 每组 3 次、每链每次 180 步。下表是完成同量四链更新的组时间中位数，每个数值以毫秒除以每链步数表示。

|进程 × 每进程 BLAS 线程|Windows（ms/步）|WSL（ms/步）|
|---|---:|---:|
|1 × 1|108.61|93.83|
|1 × 2|89.97|66.83|
|1 × 4|78.74|56.04|
|2 × 1|65.82|48.29|
|2 × 2|50.72|35.76|
|4 × 1|35.36|27.99|
|4 × 2|31.87|22.79|
|**4 × 4**|**29.00**|**18.15**|

实测候选中，两端均以 **4 × 4** 最快，合计最多 16 个 BLAS 线程。纯更新折合每链 50,000 步为 Windows 24.16 分钟、WSL 15.12 分钟。采用同一配置从四个正式 checkpoint 的临时副本各续跑 2,000 步，测得包含进程启动、观测和样本落盘的墙钟如下。短测中的启动开销占比、观测和 CPU 热状态都会影响长块外推。[Windows 补充基准（包外原始材料）](../../../../08_Reproducibility/omitted_sources.md#item-47) · [WSL 补充基准（包外原始材料）](../../../../08_Reproducibility/omitted_sources.md#item-48)

|平台|四链各 2,000 步实测|四链各 50,000 步|相对 Mac 的吞吐|
|---|---:|---:|---:|
|Windows|58.30 秒|24.29 分钟，外推|**0.64×**|
|WSL|48.19 秒|20.08 分钟，外推|**0.78×**|
|Mac|—|15.60 分钟，历史实测|1.00×|

四个 γ=1 目标进程各用 4 线程，三次 300 步组计时的中位数为 Windows **12.94 ms/步**、WSL **7.14 ms/步**。冻结分支最慢工作进程的中位数为 Windows 31.93 µs/步、WSL 33.72 µs/步。四个冻结进程的计时窗口太短，未形成可比的重叠区间，冻结预算按包含观测和 checkpoint 的后续表现更新。[Windows 目标与冻结补测（包外原始材料）](../../../../08_Reproducibility/omitted_sources.md#item-49) · [WSL 目标与冻结补测（包外原始材料）](../../../../08_Reproducibility/omitted_sources.md#item-50)

对同一个 2.18 MB checkpoint 做 15 次热缓存读取和原子替换。读取／写入的中位数为 Windows 8.23／2.72 ms，WSL `/mnt/d` 18.04／26.40 ms，WSL 原生文件系统 1.26／1.79 ms。正式状态留在 D:，WSL 短时实际续跑已计入 `/mnt/d` 开销。按每千步记录、每五千步定期提交的频率，首批续跑可直接用现有 D: 数据。

## 剩余计算量与门控

历史运行预算为 13 小时，包含 12 小时计算和 1 小时报告预留。Mac 已使用 7.790 小时，停止时原计算截止前余约 4.21 小时。原计算截止为 2026-12-10 17:30:52，报告截止为 18:30:52，均为北京时间。后续预算由用户重新授权，续跑程序单独登记新增预算并保留原始记录。[历史预算](../results/chmm/formal_rho01/budget.json)

- Gate 1 首先从四条已有源链各 1,450,000 步继续。每链增加 50,000 步约新增 0.401 GB 裸权重，200,000 步约 1.60 GB。若按 50,000 步递增且漂移持续，约再做 600,000 步后会在 1,000,000 步 burn-in 上限的窗口下复核，约新增 4.81 GB。若仍有至少两项超 R-hat，现有监督器会报告未平衡并停止本组。
- 代表性目标条件需在固定源 0 上通过四条 γ=1 主步长链和四条半步长链。初始检查点为每链 150,000 和 300,000 步。在主步长使用初始 100,000 步 burn-in 时，150,000 步只留下四链合计 200 个观测，达不到 ESS 400。即便无自相关，至少也需推进到每主链 200,000 步、每半步链 400,000 步以覆盖所需的对应物理时间，约新增 4.81 GB 裸权重。实际步数由两组诊断及步长偏差区间决定。
- Gate 2 复用一个 γ=0 条件组和已达标的代表性 γ=1 条件组。对 k 个配对源还需运行其余 k−1 个 γ=1 条件组以及 k 个冻结组，每组四条链。先由代表性组的实际耗时及 ESS、MCSE 决定可承受规模，优先 k=10，其次用既定 k=5 子集。冻结更新虽快，还需执行全量测试观测和 F27 解析对照。Gate 2 的可用墙钟预算要等 Gate 1 复核后才能估计。

按 WSL 临时续跑测得的速度，源四链每条加 50,000 步约 20 分钟，加 200,000 步约 1.34 小时，加 600,000 步约 4 小时。四目标链进入初次 150,000/300,000 步对应窗口的纯更新时间约 0.89 小时，从零到 200,000/400,000 步约 1.19 小时，再加观测、落盘和统计。举例，若 Gate 1 最终在每主目标链 200,000 步达标，Gate 2 的 k=5 或 k=10 仅非冻结新增组的纯更新约 1.98 或 3.97 小时。这些是完成指定步数的成本，需要另计冻结、检查及任何进一步的诊断增量。

若下一轮目标是先观察源链变化，建议用户授权 **2.5–3 小时总墙钟**作为第一批预算，含 1 小时报告预留。它覆盖约四个 50,000 步源诊断块的预计成本，并留有进程与 I/O 波动余量。届时用实际时间、多个观测量和早晚窗口决定是否继续。历史轨迹中 ESS 和 R-hat 的回落使固定达标时间无法从该预算推算。

## 正式续跑命令与待决事项

取得计算授权后，在两个入口中选择一个。`AuthorizedHours` 或 `AUTHORIZED_HOURS` 表示用户实际批准的总小时数，包含 1 小时报告预留。入口复用正式目录和四条 1,450,000 步 checkpoint，按原 Gate 1／Gate 2 顺序推进。

WSL2 入口保留了迁移包原版 `resume_wsl.sh`。已核验 `~/.local/share/chmm-windows-takeover/run` 中的脚本副本与原脚本逐字节一致，并让这个目录通过符号链接访问原项目的代码、配置和 D: 正式实验状态。该目录的 `.venv` 指向 WSL 独立环境。已执行 shell 语法、CLI 帮助和正式 manifest 的只读预检。

```bash
cd ~/.local/share/chmm-windows-takeover/run
CHMM_BLAS_THREADS=4 bash resume_wsl.sh --new-total-hours "${AUTHORIZED_HOURS:?填入正式授权小时数}"
```

Windows 原生入口可在 Windows 虚拟环境所在的项目根目录中运行，作为兼容备用。推荐设置同为四个链进程和每进程四个 BLAS 线程。

```powershell
Set-Location -LiteralPath '<project or local environment>'
powershell -NoProfile -ExecutionPolicy Bypass -File .\resume_windows.ps1 -TotalHours $AuthorizedHours -BlasThreads 4
```

Windows 与 WSL 入口均访问同一套正式 checkpoint，每次只启动一个入口。续跑脚本创建独立的新增预算登记，现有 13 小时预算作为历史记录保留。

决定事项是下一批正式计算时长，以及后续是否单独授权 GPU 原型。冻结理论差异保留为独立研究待办。此次运行限于迁移核验、单元测试和临时目录短测，正式 Gate 1／Gate 2 续跑等待新授权。

## GPU 可行性

当前基准使用 CPU OpenBLAS 和 float64。GPU 驱动已可用，现有 NumPy/SciPy wheel 的矩阵运算仍在 CPU 上。NVIDIA 对 Compute Capability 12.0 列出的原生 FP64 add/mul/FMA 吞吐为每 SM 每时钟 2 个结果。源链还有逐步依赖、erf/exp、Gaussian 随机数与权重写入等成本。四链常驻显存的 FP64 原型在容量上可行，端到端收益需实测，当前无法给出可信加速倍数。[NVIDIA 指令吞吐表](https://docs.nvidia.com/cuda/cuda-c-best-practices-guide/#throughput-of-native-arithmetic-instructions)

本轮推荐先用实测最优 CPU 配置。若后续授权 GPU 原型，先使用同一参考实例、相同权重与预生成噪声，对照单步梯度和短轨迹的 float64 容差，再验证 PCG64 恢复或新 RNG 的独立统计等价性、冻结解析矩、MCSE、步长减半与可恢复 checkpoint。端到端基准应包含四并行链、随机数、观测和实际 I/O。数值验收与明显的实测提速同时满足后再考虑接入正式流程。
