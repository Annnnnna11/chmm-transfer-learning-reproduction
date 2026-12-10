# 实验配置与执行顺序规范

这是后续实现的配置schema说明，尚未创建正式实验脚本或启动训练。数值取值以 [参数登记](experiment_parameters.md) 为准。

## 配置字段与不可变约束

```yaml
schema_version: 1
experiment_id: E04
scope: independent_reimplementation
formula_convention: verified_2026_12_10
sources:
  parameter_precedence: [published_appendix, published_sm, published_main_caption, arxiv, prior_literature]
  value_provenance_required: true
dataset:
  kind: CHMM
  instance_id: required
  samples: {source: 800, target: 200, test: 10000}
  raw_input_dim: 500
  model_input_dim: 500
  latent_dim: {source: 300, target: 300}
  fx: relu
  fy: sign
  feature_axis: latent_columns
  rho: 0.1
  eta_feature: 1.0
  q_teacher: 1.0
  raw_array_sha256: required_after_generation
network:
  width: 500
  activation: erf
  bias: false
  input_scaling: inverse_sqrt_model_dim
  output_scaling: inverse_sqrt_width
posterior:
  source_temperature: 0.01
  target_temperature: 0.01
  source_precision: {hidden: 1.0, readout: 1.0}
  target_precision: {hidden: 1.0, readout: 1.0}
  gamma: 1.0
  frozen_features: false
  quenched_source: true
  prior_exponent_half: true
sampler:
  method: full_batch_langevin
  step_size: 0.001
  initial_burn_in: 100000
  max_initial_burn_in: 1000000
  initial_sampling_interval: 1000
  initial_ess_threshold: 400
  representative_step_checks: [0.0005, 0.00025]
  initial_target_samples: 200
  source_draws: 10
  diagnostic_chains: 4
numerics:
  dtype: float64
  root_scaled_tolerance: 1.0e-8
  representative_root_tolerance: 1.0e-10
  cholesky_jitter: 0
randomness:
  master_seed: 5003
  separate_streams: true
reporting:
  train_loss: half_sum_squared_error
  test_loss: posterior_expected_half_mean_squared_error
  norm: readout_squared_norm_per_hidden_unit
  error_bars: std_across_source_posterior_draws
  store_mcse_separately: true
```

此样例中非原文参数仍须逐字段附 `source/status/rationale`（可引用参数登记的键）；示例值不意味着作者全部使用这些值。具体实现应拒绝 missing provenance，不能把样例直接当成全图作者设置。

冻结分支用 `frozen_features: true`，禁止用JSON不支持的Infinity；该分支忽略有限γ更新隐藏层。αs/αt由Ps/Pt与width派生。投影分支额外记录RF matrix hash、原始d、D及A3分母，不能同时在模型层再按raw d归一化。

## 模块实现与依赖

编号用于交接与异常定位，具体文件名在实现时按实际项目结构确定。当前项目包含文档、文献和准备验证脚本。

|模块|接口（输入 → 输出）与公式|上游 → 下游|单元验证与完成标准|风险|
|---|---|---|---|---|
|1 Configuration and Reproducibility|面板配置、seed、文献指纹 → 已校验参数、派生随机流、运行标识。α=样本数/宽度|参数登记 → 2–14|核对缺项来源、网格端点，固定 5003 可重建序列，分支之间随机流可审计|R01/R03/R10/R12|
|2 Dataset and Preprocessing|原始文件、类别与索引 → X: P×d、y: P、索引与哈希。F21|1 → 4/5/12|类别映射、shape、跨任务重叠记录及 train/test 隔离。RF 多数据集共用矩阵|R02/R03|
|3 CHMM Generator|配置、Gaussian 随机流 → X: P×N0、y: P、生成矩阵和教师。F22–F25|1 → 4/5/12|列替换与变维边界、latent 隔离、q=1 的 20 教师和标签一致|R03/R04|
|4 Neural Network and Gibbs Energy|X: P×d、W: h×d、v: h、固定 W_s → ŷ: P、标量能量与同形梯度。F01–F05|1、2/3 → 10/11|两层缩放、有限差分、Tγ、半平方和、源权重保持固定|R06/R09|
|5 Kernel and Covariance|Xs/Xt/Xτ、λ、γ分支 → Ps²、Pt²、Ps×Pt 及测试块。F08–F15/F26|1、2/3 → 6/7/9|Gaussian MC、对称/PSD、γ=0 及解析冻结极限|R02/R05/R07/R08|
|6 Source Theory|Ks、ys: Ps、Ts、h、λs2 → 两个序参量与 Σs 的分解。F16|5 → 7/8/9|两条驻点方程有限差分，源解不随 γ/Tt/目标数据变化|R07/R08|
|7 Transfer Effective Action|固定源解与目标核、标签和六个标量 → 标量作用量、目标块、六维残差。F17/F18|5/6 → 8/9|六导数与有限差分一致，SM(66) 修正及 R06 依赖条件可追溯|R06/R07/R08|
|8 Saddle-point Solver|源两维及目标六维方程、扫描路径 → 合格候选根、分支及失败日志。F16/F18/F26|6/7 → 9/12|双向 continuation，关键点 multi-start，按 R08 验收|R08|
|9 Theoretical Observables|已验收根、测试核与 yτ → 均值/方差、测试损失、三类范数。F06/F19/F20/F26|5/6/8 → 12/13|虚拟温度导数、非负观测、三种范数一致，测试分块与小矩阵全量结果一致|R05/R06/R08/R11|
|10 Langevin Dynamics|参数及同形梯度、T、dt、RNG → 下一状态。F05|4 → 11|OU 递推、步长检查、冻结第一层精确不变|R06/R09|
|11 Posterior Sampling and Diagnostics|链状态、固定源样本、观测 → 条件汇总、诊断轨迹与 checkpoint。F05–F07/F27|4/10 → 12/13|固定源内 ESS/MCSE，冻结与解析后验核对，恢复后随机轨迹一致|R09/R12/R13|
|12 Experiment Runner|已验收模块、面板配置／数据 → 原始观测、缓存、逐点状态及运行清单|1–11 → 13/14|共享相同数据实例，两路线独立。按配置恢复且失败点可重跑|R01/R04/R08/R09/R12|
|13 Plotting and Comparison|保存的观测、原图对照 → 图、误差指标及各统计层级汇总。F06/F07/F19/F20|9/11/12 → 14|只凭保存数据重绘，核对 Fig.2 基准、三类范数和不能合并的误差棒|R03/R05/R11|
|14 Validation and Reporting|公式/测试证据、诊断、比较、资源清单 → 分层结论及异常登记|1–13 → 阶段验收|四层评价独立、失败及未复现点可追溯，预算和相关授权有记录|R01–R13|

理论和模拟可在获得模块实现授权后分别开展小规模验证。配置分为主实验、候选对照和诊断三类。随机流分别覆盖抽样、特征、教师、网络初始化、Langevin 噪声、配置提取和数据实例。checkpoint 保存模型状态、随机数生成器状态、完整配置和采样/网格进度。设备与依赖版本随结果归档。

## 阶段门槛

|顺序|进入下一阶段前检查|
|---|---|
|环境搭建|模块实现获授权，创建独立环境与依赖锁定文件，确认 float64 及所用设备支持的算子|
|模块实现 → 单元测试|按上表完成接口、维度、依赖、边界和公式测试|
|Smoke test|用小任务走通理论与模拟数据关联、γ=0/有限γ/冻结及保存后重绘|
|Microbenchmark|代表点 γ=0、1、10，实测耗时、CPU/GPU、内存和显存，据此拟定运行量与预算|
|Pilot|理论通过代表点 R08，模拟通过代表点 R09。高成本运行前单独提交预计运行时间、设备、内存/显存及实验数量并取得明确授权|
|正式理论复现|理论网格通过 R08，各分支和失败点保留，先产出理论结果|
|正式数值复现|相应面板先通过 R09，保留条件链诊断与源配置间统计|
|比较|按四层验收和面板指标报告，差异进入问题单|
|敏感性分析|在对应主图完成后选择必要候选。R05 的匹配先验理论对照在 Fig.3 主图之后进行|

准备阶段已通过验收。本轮交接停在模块实现授权之前。

## 依赖与资源

正式环境计划：Python、NumPy、SciPy、PyTorch、Torchvision、Matplotlib、Pandas、PyYAML、Pytest，固定实际安装版本和BLAS/GPU信息。当前可用的bundled Python3.12.16/NumPy2.3.5足以运行本次临时验证；此解释器没有SciPy，系统python3也没有NumPy。因此当前不能声称正式求解/训练依赖已就绪。正式代码阶段再创建可重复环境并锁版本，不在准备期擅自安装完整栈。

成本量级见实验规格；未经本机benchmark不承诺运行时长。按batch128处理test，source分解与核跨γ缓存，禁止实例化Fig.3最大宽度网络。
