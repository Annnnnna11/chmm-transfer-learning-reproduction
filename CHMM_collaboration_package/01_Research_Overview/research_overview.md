# CHMM 小规模系统独立复现研究概述

原论文为 Statistical Mechanics of Transfer Learning in Fully Connected Networks in the Proportional Limit，PRL 134,177301 (2025)，DOI: https://doi.org/10.1103/PhysRevLett.134.177301 。研究关心可控任务相关性下，有限宽网络的迁移性能与比例极限统计力学预测是否一致。

本项目目标是完成小规模系统的数据、理论求解、后验数值模拟、统计诊断与对照流程，不是完整复现原论文全部主图。CHMM通过共享/替换生成特征和教师相关构造任务；ReLU生成输入，sign生成标签，学生网络用erf。两路线共享固定数据与模型约定，理论独立求鞍点，模拟独立采样网络权重。

阶段依次为准备和公式核验、初始试跑、Windows理论趋势/轴定义/参数敏感性、Mac固定比例系统、原Langevin慢混合诊断、正交OU与刷新、最终B1连续实验与统计。全部核心流程已执行并保存证据；最终整体采样未通过严格验收，因此正式平衡态理论验证尚未完成。完整历史不利结果保留。

Windows来源固定为 research/theory-analysis 提交86c0cc8792ca538411099ed2884b12463fe3a10c；Mac来源为本次本地成果快照。两平台结果不是同一次运行，不合并成独立重复样本。
