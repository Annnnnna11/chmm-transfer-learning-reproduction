"""Render the B1 final report from persisted results without starting any sampling."""
from datetime import datetime, timezone, timedelta
import time

from experiments.b1_formal import ROOT, read


def formatted(value, digits=5):
    return "—" if value is None else f"{value:.{digits}f}"


def walls(seconds):
    seconds=int(seconds)
    return f"{seconds//3600} 小时 {seconds%3600//60} 分 {seconds%60} 秒"


def main():
    plan=read(ROOT/"manifest.json")
    stage=read(ROOT/"stages.json")
    result=read(ROOT/"comparison.json")
    verification=read(ROOT/"verification.json")
    state=stage["primary"]
    lines = ["""# B1 CHMM 完整数值模拟与理论验证报告

## 研究范围、数据与算法

本实验独立复现 *Statistical Mechanics of Transfer Learning in Fully Connected Networks in the Proportional Limit* 的 CHMM 与耦合 Langevin 部分。B1 固定 N₀=500、N₁=100、Dₛ=Dₜ=300、Pₛ=40、Pₜ=10、ρ=.1、η=q=1、Tₛ=Tₜ=.01、四项先验精度为 1、float64 和主种子 5003。比例 (αₛ,αₜ)=(.4,.1) 与此前 N₁=2000 的理论诊断相同，训练样本量与宽度均为其 1/20。本实验衡量有限规模上的比例极限理论精度，原论文实验尺寸的复现另行评价。

直接复用 reference-0 已保存的数据和预登记 B1 训练行。源和目标训练标签分别有 21/40、5/10 个 +1。目标测试集 10,000 条，源 holdout 256 条。保持 ReLU/sign 数据模型和 erf 网络。此前的 R08 理论点与逐样本预测原样复用，未重新拟合或求根。[配置](../small_scale/B1/config.json) · [训练行索引](../small_scale/B1/train_indices.json) · [Figure A 数据](figure_A_data.png) · [数据与公式哈希](manifest.json)

Gibbs 势能由训练 half sum、温度加权高斯先验与目标隐藏层耦合项组成。以 γ=1 为例，固定源隐藏层 Wₛ，目标能量添加 Tₜγ‖Wₜ−Wₛ‖²/2。Euler–Maruyama 更新使用当前全批量梯度和独立高斯噪声，单步漂移 −dt∇U，扩散标准差 √(2Tdt)，物理时间为步数乘 dt。γ=0 后验独立于源。freeze 分支严格固定隐藏层，F27 独立求解 Gaussian 读出后验。所有损失与预测方差分量采用每测试样本 half MSE 的统一尺度。[公式](../../../docs/mathematics/formula_registry.md) · [R09](../../../docs/mathematics/acceptance_criteria.md)

基准的四条源链和四条 γ=0 链直接读入历史 20,000 步权重及 PCG64 状态，已有轨迹按统一 1,000 步网格保留。新轨迹每 1,000 步记录，10,000 步原子保存状态。目标预测按区块累计一阶和二阶矩。抽取源配置时先固定链编号和时间位置，要求同一链的重复抽取至少间隔两倍关键观测量 IAT。烧入从物理时间 100 起，在预定检查点有至少两项持续漂移时按规则增加，物理上限 1,000。每次窗口的诊断均保留。步长减半使用相同物理窗口，并要求合格采样下的 95% 合成 MCSE 区间落在 ±1% 容忍区间内。

## 平衡诊断与阶段状态
"""]
    lines += ["| 条件 | dt | 链末步数 | burn-in 步数 | 物理终点 | 保留观测/链 | 测试损失 R-hat | bulk ESS | 物理 IAT | 名义 MCSE | 状态 |",
              "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |"]
    records=dict(state)
    records.update(stage.get("half",{}))
    condition_files=sorted(ROOT.glob("*_conditions.json"))
    for path in condition_files:
        c=read(path)
        records[path.stem+" γ=1"]=c["gamma1"]
        if c.get("gamma1_half"):
            records[path.stem+" γ=1 half"]=c["gamma1_half"]
        records[path.stem+" freeze"]=c["freeze_langevin"]
        stage.setdefault("step_checks",{})[path.stem+"_gamma1"]=c["gamma1_step"]
    for name,d in records.items():
        metric=d.get("metrics",{}).get("test_loss",{})
        dt=d.get("dt") or (.0005 if name in stage.get("half",{}) else .001)
        title="源 holdout" if name=="source" else "目标 γ=0" if name=="scratch" else name
        lines.append(f"| {title} | {dt} | {d['end']:,} | {d['burn']:,} | {d['end']*dt:g} | "
                     f"{metric.get('draws_per_chain','—')} | {formatted(metric.get('rhat'),4)} | "
                     f"{formatted(metric.get('bulk_ess'),2)} | {formatted(metric.get('iat_physical'),3)} | "
                     f"{formatted(metric.get('mcse'),6)} | {d['status']} |")
    for group,d in state.items():
        metrics=d.get("metrics",{})
        keys=[k for k in ("train_loss","test_loss","energy","hidden_sq_norm","readout_mean_sq")]
        vals=", ".join(f"{k} {formatted(metrics.get(k,{}).get('bulk_ess'),2)}" for k in keys)
        lines.append(f"\n{group} 最终共同窗口的各项 bulk ESS 为 {vals}。")
    if (ROOT/"orthogonal_dynamics.json").exists():
        lines.append("\nB1 的源、目标训练输入秩为 40、10。源与 γ=0 模型的每个隐藏单元分别有 460、490 个训练输入正交方向，其梯度只含先验项。Euler 更新在这些方向严格为 Gaussian AR(1)，系数 a=1−Tλdt。平稳平方范数的自相关为 a^(2k)，物理 IAT 为 dt(1+a²)/(1−a²)，约为 100。两组测试输入的平方能量中约 59.5%、71.3% 落在相应正交空间。这个结构解释隐藏层范数可慢于训练损失；测试损失的实际 IAT 仍由观测确定。")
        lines.append("\n按各链平稳、正交范数 IAT 为 100 的工作量参照，四链 ESS 400 对应每链约 1,000 万粗步或 2,000 万半步。该参照只覆盖这项平方观测量。已测速度下，单组充分的配对计算即可能超过本轮预算。两组基准推进到 200 万步检查点之后停止无证据支持的延长，将资源用于半步和条件验证。[结构计算](orthogonal_dynamics.json) · [资源调整依据](stage_limits.json)")
    lines += ["""
各条件在同一 Gibbs 后验下独立计算联合诊断。诊断失败时 IAT、MCSE 和 ESS/s 用于描述轨迹，无法稳定外推正式样本量。Figure B 的虚线标示该组最后登记的 burn-in。Figure C 的每个点对应已保存窗口，具体起止点见 CSV。[步数轨迹](figure_B_steps.png) · [物理时间轨迹](figure_B_time.png) · [源诊断](figure_C_source.png) · [无迁移诊断](figure_C_scratch.png) · [轨迹 CSV](trajectories.csv) · [诊断 CSV](diagnostics.csv)
""",
             "## 步长减半与预测比较"]
    for key,check in stage.get("step_checks",{}).items():
        values=check.get("metrics",{})
        differences="；".join(f"{name} 粗减细 {formatted(v['difference'],6)}，合成名义 MCSE "
                              f"{formatted(v['nominal_combined_mcse'],6)}" for name,v in values.items())
        lines.append(f"- {key} 步长验收状态为 {check['status']}。{differences}。")
    if (ROOT/"figure_H_step_bias.png").exists():
        lines.append("\n[等物理时间步长偏差](figure_H_step_bias.png) · [计算性能与名义效率](figure_H.png)")
    curvature_path=ROOT/"final_curvature.json"
    if curvature_path.exists():
        curvature=read(curvature_path)
        max_product=max(x["dt_times_upper_bound"][str(x["dt"])] if str(x["dt"]) in x["dt_times_upper_bound"]
                        else x["dt"]*x["rayleigh_certified_upper_bound"] for x in curvature)
        lines.append(f"\n在实际非冻结 checkpoint 检查的整网最大正曲率上界中，dt κ 最大为 {max_product:.4f}。这些状态有局部正曲率稳定裕量。整网长期步长偏差仍以对照采样验收为准。[整网曲率与有限差分复核](final_curvature.json)")
    lines += ["", "| γ | 模拟损失 | 理论损失 | 模拟收益 | 输出层均方 | 条件 MCSE | 源间 SD | 有效源配置数 | 状态 |",
              "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |"]
    for r in result["conditions"]:
        lines.append(f"| {r['gamma']} | {formatted(r['loss'],6)} | {formatted(r['theory_loss'],6)} | "
                     f"{formatted(r.get('gain'),6)} | {formatted(r['readout'],6)} | {formatted(r['mcse'],6)} | "
                     f"{formatted(r['source_sd'],6)} | {r['k'] if r['gamma']==0 or r['status']=='Accepted' else 0} | {r['status']} |")
    lines.append("\n诊断表中的 γ=1 和冻结若来自同一未验收源状态，仅描述给定该状态的条件后验。F27 的目标条件 MCSE 为零。跨源均值和方差需由平衡源配置估计，单个诊断状态不能用于该推断。γ=0 共享一个基准。点估计的收益符号不构成正式迁移证据。")
    if result["formal_count"]:
        lines.append(f"\n正式误差汇总使用 {result['formal_count']} 个合格条件。测试损失 MAE {formatted(result['mae'],6)}，RMSE {formatted(result['rmse'],6)}。")
    else:
        lines.append("\n没有可纳入正式 MAE/RMSE 的条件，指标留空。")
    lines.append("\n测试预测分解按 ½mean[(E[f]−y)²]、½mean[Eₛ Var(f|s)] 和 ½mean[Varₛ(E[f|s])] 计算。有限源配置的跨源方差按经验混合分布定义。理论连通项由已存鞍点的条件协方差计算，总方差减连通项给出跨源部分。模拟预测矩由实际保存区块合并。通过验收的迁移收益报告条件 MCSE、源间 SD 及区间。判断使用实际效应界 ±.005。")
    lines.append("\n[理论表及损失分解](theory.csv) · [理论与模拟](figure_D.png) · [迁移收益](figure_E.png) · [损失分解](figure_F.png) · [逐条件比较](comparison.csv)")
    lines+=["","## 冻结解析验证"]
    for check in result["freeze_checks"]:
        lines.append(f"- {check['tag']} 的 F27 测试损失为 {check['F27_loss']:.6f}，Langevin 为 {check['Langevin_loss']:.6f}，名义 MCSE {check['loss_nominal_mcse']:.6f}。"
                     f"预测均值与方差 RMSE 分别为 {check['predictive_mean_rmse']:.6f}、{check['predictive_variance_rmse']:.6f}，"
                     f"独立模拟校验{'通过' if check['validated'] else '尚未验收'}。"
                     f"固定特征线性更新的精确 Euler 损失偏差为 {check['exact_euler_test_loss_bias']:.3e}。")
    if result["freeze_checks"]:
        lines.append("\n[Figure G 冻结验证](figure_G.png) · [冻结条件统计](frozen_validation.csv)")
    else:
        lines.append("本轮没有可报告的冻结 Langevin 比较窗口。")
    hk=timezone(timedelta(hours=8))
    started=datetime.fromtimestamp(plan["started_unix"],hk).isoformat(timespec="seconds")
    total=time.time()-plan["started_unix"]
    lines+=["","## 资源、结论与续跑",
            f"香港时间 {started} 启动预算，到报告生成经过 {walls(total)}。使用 Mac CPU，每进程一个 BLAS 线程。基准组四链并行，同期源半步组使用两个 worker，早期冻结诊断使用一个 worker。计算截止和报告截止写入 manifest，分别保留 3 小时 40 分钟和 4 小时总上限。17 项原有自动化测试通过，另核对了源与无迁移各一条代表链从 20,000 到 21,000 步的权重恢复及五项观测。原数据、公式和历史结果的保护文件检查有 {len(verification['changed_inputs'])} 项哈希变化。[哈希校验](verification.json) · [续跑校验](resume_verification.json) · [运行环境](environment.json)",
            "本轮只能按照实际通过的条件评价 B1 的有限规模理论。与较宽系统或原论文曲线的差异同时可能受有限规模、共享数据实例和理论近似影响。未达到平衡态或未确认步长偏差的轨迹用于诊断，相关迁移科学结论保持未定。",
            "全部 checkpoint 位于各组的 chain_0 至 chain_3 下。latest.npz 含权重、PCG64 状态和完整观测轨迹。每个文件保存到最近一个已提交的 10,000 步区块。预算到期后续跑需明确新的授权和独立审计的续跑预算。以下命令重新分析已保存轨迹，本身不启动计算。",
            "```sh","MPLCONFIGDIR=.mpl-cache .venv/bin/python -m experiments.b1_analysis",
            ".venv/bin/python -m experiments.b1_report","```"]
    (ROOT/"B1_full_simulation_report.md").write_text("\n".join(lines)+"\n",encoding="utf-8")


if __name__=="__main__":
    main()
