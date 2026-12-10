# 研究决策记录

## 2026-12-09：文档组织

依据：用户明确要求。根目录 `AGENTS.md` 保存完整 Prompt 与长期规范，`docs/` 分别维护公式、参数、决策和进度。既有准备报告保留。

## 待研究决策

既有准备报告第 7–9 节包含待核验歧义与候选技术方案，目前均不视为获批。逐项核验后使用以下字段记录：决策编号、问题、来源、候选方案、理论一致性、优缺点、成本、验证方法、推荐理由、用户确认及日期、影响范围。


## 2026-12-09：来源优先级与自主推导授权

用户最新完整指令见 [准备阶段决策](preparation_decisions.md)。实验参数优先正式 Appendix；公式优先推导自洽。原式存在问题时独立重推并记录依据，不机械照搬。此前“所有候选均待批准”的表述被本授权覆盖；已明确事项不再逐项确认。尚未核验的具体数值或公式仍不能标为已确认。

公式修正记录保存于 [Formula Correction Log](formula_corrections.md)。

## 2026-12-09：历史准备决策（被最终指令覆盖的值仅作记录）

- D01：按正式Appendix选择Fig.1预处理映射/D400、Fig.2 k10（该版旧维度已作废）；图注值保留对照，见版本差异V01–V04。
- D02：统一SM精度先验与网络sqrt归一化；训练half-sum、测试posterior-expected half-mean；理论与实验共用convention。
- D03：从Gibbs独立补目标Tγ能量项，复制精度与kernel对角重推，修正SM66与69；证据见Correction Log，不称官方更正。
- D04：CHMM使用N0×Ds布局并主按列替换；前置文献补ReLU/sign/Letters和teacher Gaussian；行替换为不同模型对照，不混用。
- D05：A3忠实保留/N0；Fig.4主rho.1、rho1对照；未确定的含义集中登记而非静默确认。
- D06：source先独立求根并冻结；target驻点求根，Cholesky/solve/float64/continuation，不能普通最小化action。
- D07：预测包含后验variance；新增matched-effective-prior基线区分隐式正则与source-dependent迁移。
- D08：工程初值及未给出的候选实验参数全部标Independent Implementation Settings；预注册阈值和敏感性，见参数与验收规范。
- D09：保留仅用于数学验证的小脚本，无正式训练框架；19项检查通过，微型root可执行性不代表全图物理解已验证。
- D10：当前不申请整套正式实验阶段批准。不可唯一恢复的作者信息及环境限制已列风险；没有反复请求已经授权的单项确认。

## 2026-12-10 最终用户决策

已按[原文](final_preparation_decisions.md)同步全部13项决策。执行值、揭示的冲突和覆盖理由分别以[参数登记](experiment_parameters.md)、[版本记录](version_differences.md)和[风险登记](risks_and_open_questions.md)为准。

主 seed 为5003。Fig.2/4取N0=500，Fig.1(b)保持Appendix的投影配对，Fig.1(c)采用标记为独立补全的800/100和RF400。Fig.4固定数据结构，右图只重复目标教师扰动。接受现有正式更正版作为文献基准。R06的简化作用量与R13的扩展范围保持延后，独立冻结解析基准已登记。
