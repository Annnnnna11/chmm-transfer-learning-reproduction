# ① 论文参考配置复现：历史阶段，非最终配置

## 参数为何这样选

以正式版Figure 2(b)、Appendix A及项目对版本差异的明确处置为基础：Ps=800、Pt=200、N0=500、Ds=Dt=300、N1=500、rho=.1、eta=q=1，Ts=Tt=.01、四个先验精度1、主种子5003。dt=.001来自Appendix A；目标测试10000为独立实现设置。源配置计划k=10采用Appendix A（图注为5，存在冲突）。这些是基于论文的参考实现，并非声称完全恢复了作者未公开的设置。输入ReLU、标签sign、学生erf；训练损失half-sum、测试half-mean。

[参考配置](configs/chmm_reference.json)。pilot是另一份32/16、宽度16的接口与采样诊断配置，[pilot配置](configs/chmm_diagnostic.json)，不能混作800/200结果。

## 已发布的结果

[正式运行结案报告](results/formal_rho01/report.md)、[错误堆栈](results/formal_rho01/runner_error.log)、[诊断表](results/formal_rho01/chain_diagnostics.csv)、[状态快照](results/formal_rho01/status.json)及公开观测轨迹均在本目录。四条源链各到145万步；未通过平衡态验收，目标Gate 2未开展；最终写出时NumPy bool序列化错误使流程结束，后续代码已修正。不能把错误修复理解成采样已合格。

早期pilot位于results/pilot，资源与数据检查在results相应文件。完整权重checkpoint没有全部公开，见根目录缺失清单；公开轨迹不是可恢复的全部网络状态。

## 为什么进入下一阶段

参考理论曲线尚未恢复原文冻结趋势，另外实际源链混合慢。先对理论、生成轴、宽度和先验做敏感性检查（②），再重新设计小系统和采样规则（③）。失败记录保留，不回写成成功结果。
