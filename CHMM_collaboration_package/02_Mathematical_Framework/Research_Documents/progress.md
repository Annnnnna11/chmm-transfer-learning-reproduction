# 复现进度

## 2026-12-09：规范与文档归档

- 已将用户提供的完整 Prompt 保存为根目录 `AGENTS.md`，并补充文档维护约定。
- 已建立公式、实验参数、研究决策与进度文档及索引。
- 保留既有 `preparation_report.md`，其自述状态为“准备阶段进行中”，不是完整准备工作的验收版本。本次未重新核验其论文信息。
- 本次未开展公式推导、实验代码编写或神经网络训练。

## 旧版计划（历史）

按 `AGENTS.md` 第 14 节继续准备工作：核验原始资料、完善公式与数据规范、核对参数、记录版本差异、形成算法框架与准备报告。具体待办见准备报告第 9 节。完成准备工作并由用户确认后，再进入具体公式推导、算法设计与代码实现。

## 2026-12-09：更新准备阶段授权

已保存用户完整决策指令，更新 AGENTS.md 来源判定与执行权限，并建立公式修正记录。旧文档中的逐项批准要求由最新授权覆盖。此项仅完成规范更新，尚不代表已完成附件要求的全部文献、数学和算法核验；正式实现阶段的前置条件仍未满足。

## 2026-12-09：第一轮准备交付（历史）

已把原初步准备报告修订为当前报告；完成26组核心公式登记、12项修正/差异记录、A/B算法规格、数据与参数规范、六组实验规格、文献版本差异、验收阈值、资源/配置/执行顺序和风险登记。正式9页、SM15页、arXiv26页已渲染浏览，核心公式放大核验。

已执行19项小规模数值检查并通过，包括source/target action微分、微型网络gradient、复制Gaussian/Erf MC、预测loss导数和微型鞍点continuation。结果及复跑脚本保存在validation/。

第一轮交付为准备文档与临时数学验证。后续覆盖的配置和阶段状态见下节。

## 2026-12-10 准备阶段验收通过

13项用户决策已同步，主种子5003、CHMM 500维、几何网格、完整官方测试池和教师扰动规则已统一。完成31项准备验证，保留脚本和结果。不存在技术上阻止下一阶段模块实现的问题，当前停在授权交接。正式全网格、采样质量、环境锁定与资源测量属于下一阶段的门槛，见[实现计划](config_specification.md)。

## 2026-12-10 CHMM 局部复现实施

完成两条独立计算路径、固定数据、31项准备检查中的局部相关内容向13个代码测试的迁移、断点恢复、小规模试跑和参考尺寸资源测量。冻结解析基准和理论三点通过局部检查。端到端短链采样未达 R09。当前交付阶段及最小正式实验预算见[验收报告](local_reproduction_report.md)。正式高成本运行仍需明确授权。

## 2026-12-10 参考尺寸正式运行启动

按本轮授权启动四条独立源链，沿用已保存的参考 CHMM 实例。独立理论三点已通过数值验收。13 小时墙钟预算与 checkpoint 保存在 [formal_rho01（包外原始材料）](../../08_Reproducibility/omitted_sources.md#item-2)。实时状态见 [status.json](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/formal_rho01/status.json)。后续目标采样受 Gate 1 验收约束。

## 正式参考尺寸运行结案（ρ=0.1）

墙钟 7.790 小时。Gate 1 为 Incomplete，Gate 2 为 Incomplete，配对 k=0。TypeError: Object of type bool is not JSON serializable。正式运行结果见 [运行报告](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/formal_rho01/report.md)。

## Windows / WSL 迁移准备

Mac 正式运行停止于四条源链各 1,450,000 步。源码已修复在写出训练损失诊断时触发的 NumPy bool 序列化错误。针对最新轨迹，在共同 burn-in 700,000 步之后重算，源链仍未通过 R09。Gate 1 尚未通过，Gate 2 尚未开始。独立理论结果与全部样本分片留存。迁移、校验、性能测量及明确预算续跑步骤见 [Windows / WSL 指南（包外原始材料）](../../08_Reproducibility/omitted_sources.md#item-3)。

## 2026-12-10 正式 Gate 1 暂停与动力学探索

完成独立的 7 个源网络诊断条件、13 条轨迹，主计算约 36 分钟。四条延长轨迹各 50,000 步，基准 `dt=.001` 两条延长链测试损失 R-hat 为 1.976、bulk ESS 为 2.77。整网检查显示 `dt=.01` 在四个旧状态均越过局部线性稳定界，`dt=.005` 接近稳定上限。`dt=.002` 仅保留为诊断候选，两个步长减半对照的平稳偏差均未确定。正式配置、实验目录和验收标准保留。完成有限 γ 与冻结端点的核、鞍点、归一化及 R06 排查。阶段结束后停在探索报告，Gate 1 保持暂停，Gate 2 尚未启动。[探索报告](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/exploratory_dynamics/exploratory_dynamics_report.md)

## 2026-12-10 固定比例小规模模拟

固定四组嵌套 CHMM 子集，24 个理论点全部通过 R08。B1/B2 完成源和独立 γ=0 的两种步长短链，共 32 条轨迹。固定特征 F27 基准通过，整网 dt=.002 偏差和平衡态仍待验收。原正式结果保留，下一轮正式预算等待确认。[小规模模拟报告](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/small_scale/small_scale_simulation_report.md)

## 2026-12-10 B1 正式授权运行结案

源网络和独立 γ=0 目标网络各四链由 20,000 步延续至 2,000,000 步，仍未通过 R09。源与 γ=1 的相同物理时间步长减半对照均未确定平稳偏差。固定一份未验收的源端点，冻结四链达到 4,000 万步并通过条件后验与 F27 校验，测试损失分别为 0.659752 和 0.659139。有效正式源配置为 0，迁移收益及正式理论误差保持未定。原配置及历史结果哈希一致。[B1 运行报告](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/B1_formal/B1_full_simulation_report.md)

## 2026-12-11 正交 OU 与独立刷新对照

完成 B1 源、γ=0 和固定源 γ=1 的三方法四链对照及 21 项正确性与回归测试。独立正交刷新显著改善正交块混合及等墙钟效率，活跃观测量仍限制正式平衡。完整曲线及不确定性见[慢混合验证](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/slow_mixing/slow_mixing_validation_report.md)。最终连续实验按新增授权在独立目录运行。

## 2026-12-11 B1 最终连续实验结案

全部采用 Method C。源、独立 γ=0 和五个固定源 γ=1 条件各为四条链，每链新增 300 万演化步与 100 万收集步。五份源配置均另作 F27 解析。相关整组采样属于诊断层级，冻结结果通过固定源条件验证。有限耦合和冻结的收益点估计分别为 +0.016865、−0.012594，方向与 B1 理论一致，尚不能作为平衡态结论。测试 21 项通过，28 个 checkpoint 可恢复。运行结束并保存方法对照、全部图表和统计。[最终报告](../../04_Experimental_Results/Original_Evidence/Mac/results/chmm/final_b1/final_simulation_report.md)
