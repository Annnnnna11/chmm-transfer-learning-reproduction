# ③ 最终小规模B1模拟：当前最终执行版本

**找最终数据请直接进入[results/final_b1](results/final_b1/)。其他子目录是解释方法选择的前置实验，不是最终结果。** 最终执行已结案，整体为Diagnostic Only。

## 最终参数（不使用①的800/200）

|参数|值|
|---|---|
|Ps / Pt / 测试集|40 / 10 / 10000|
|N0 / N1 / Ds=Dt|500 / 100 / 300|
|alpha_s / alpha_t|0.4 / 0.1|
|rho / eta / q|0.1 / 1 / 1|
|Ts / Tt|0.01 / 0.01|
|源/目标隐藏、读出先验精度|全部1|
|dt / 精度 / 主种子|0.001 / float64 / 5003|
|最终方法|Method C：正交条件Gaussian独立刷新，活跃块和读出Euler更新|
|对照|gamma=0、gamma=1（5份固定源）、freeze（同5份源的F27解析）|
|链与新增步数|每组4链，每链300万演化+100万收集|

[机器可读B1配置](configs/B1.json)。采样设计、阶段门槛、源选择、方法评分与步长未决项均记录于[最终manifest](results/final_b1/final_experiment_manifest.json)。实际最终使用5份源配置，不能把原配置计划source_configurations=10误解为已取得10份。

## 最终结果入口

- [完整模拟报告](results/final_b1/final_simulation_report.md)；[研究总结](results/final_b1/final_research_summary.md)
- [理论与模拟及不确定性](results/final_b1/final_theory_comparison.md)；[完整精度CSV](results/final_b1/final_theory_comparison.csv)
- [诊断CSV](results/final_b1/final_sampling_diagnostics.csv)；[误差分解](results/final_b1/final_loss_decomposition.csv)
- [图表](results/final_b1/figures/)；[实际运行时间](results/final_b1/final_runtime_summary.csv)

|条件|理论损失|模拟/条件解析损失|相对scratch收益点估计|
|---|---:|---:|---:|
|gamma0|0.647477|0.651189|0|
|gamma1|0.629578|0.634324|+0.016865|
|freeze|0.659469|0.663782|−0.012594|

以上表格仅展示四舍五入值，CSV保留完整精度。源及整组后验未通过验收，迁移方向仍Unresolved；F27只对给定固定源条件成立。区间是诊断性区间，点估计同向不能称严格理论验证。

## 设计与规则如何演变

1. [small_scale](results/small_scale/)：A1/A2/B1/B2嵌套子集、24理论点，选择B1。各自参数在configs对应文件。
2. [exploratory_dynamics](results/exploratory_dynamics/)：大步长稳定性与混合诊断。
3. [B1_formal](results/B1_formal/)：原始Langevin四链，源和scratch到200万步仍不合格；冻结固定源条件通过。
4. [slow_mixing](results/slow_mixing/)：正交OU推导与A/B/C比较，C改善正交块与墙钟效率，但不消除活跃/读出慢混合。
5. [final_b1](results/final_b1/)：C连续实验；按新增演化/收集窗口评价，预定严格/近似/诊断等级及固定源选择。不是把①的链直接称为最终平衡样本。

完整源权重、预测块及checkpoint未全部公开；最终表图和公开轨迹已发布。解析重绘/恢复如依赖未发布输入，不能仅凭本仓库承诺完整断点恢复。见根目录复核说明。

配置文件中的 `scope=reference` 是代码既有的“非smoke诊断配置”枚举，不表示800/200；实际尺寸以ps/pt/width为准。B1数据通过已保存reference-0的行索引取子集，[固定索引](results/small_scale/B1/train_indices.json)，不是重新生成一份40/10的独立数据。此处B1.json整理为最终实际5份源、0/1/freeze；原始扫描配置保留在results/small_scale/B1/config.json。
