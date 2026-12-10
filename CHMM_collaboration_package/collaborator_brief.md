# 合作者交接说明

我们研究CHMM相关任务上的单隐藏层erf网络，比较统计力学理论预测与耦合Gibbs后验的数值采样。目标是小规模完整研究流程，不是复现整篇论文所有实验。

已有工作覆盖公式核验、数据结构、Windows理论趋势与敏感性、Mac有限系统及后验采样诊断。B1保留alpha=0.4/0.1以对应宽度2000的理论诊断，但输入/潜在维度不缩小。原Langevin长链存在慢混合，数学分解发现不影响训练损失的正交Gaussian块；最终Method C在观测时解析刷新该块，计算更快且改善其相关性，训练相关权重与读出仍Euler。

最终有限耦合收益点估计约+0.016865，冻结约−0.012594，与理论方向一致。可以用于论文的是流程、数学因子分解、正确性验证、参数敏感性与效率比较，以及明确标为Diagnostic Only的对照。不能写成“已严格验证理论”“已证明正迁移”或“所有链已平衡”。冻结F27的固定源条件通过也不代表源后验通过。

从README和研究概述开始；数学框架给出定义与逐式文档；05_Final_Data为完整精度表和字段字典；06_Figures为可直接选用的已有图；09_Writing_Support是论文和展示的证据索引。无需先逐条阅读日志，遇到细节再追溯04_Experimental_Results/Original_Evidence。

项目代码仓库：https://github.com/Annnnnna11/chmm-transfer-learning-reproduction 。Windows理论固定分支research/theory-analysis；本包公开归档分支archive/chmm-collaboration-2026-12-11。完整准备工作仓库：https://github.com/Annnnnna11/transfer-learning-reproduction-preparation 。归档分支中的本包是研究快照，不会自动随其他分支更新。复跑命令见08_Reproducibility；本次只整理，没有启动任何模拟，也未向合作者发送消息。
