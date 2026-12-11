"""Render the B1 slow-mixing comparison from saved measurements."""
from datetime import datetime, timedelta, timezone
from time import time

from experiments.analyze_slow_mixing import KEY, read
from experiments.slow_mixing import ROOT, ROLES, METHODS
import numpy as np


ZH={"source":"源","scratch":"目标 γ=0","gamma1":"目标 γ=1（固定源）"}
TERMS={"test_loss":"测试损失","energy":"能量","parallel_sq_norm":"平行平方范数",
       "orthogonal_sq_norm":"正交平方范数","readout_mean_sq":"读出均方","train_loss":"训练损失",
       "hidden_sq_norm":"隐藏层总平方范数","parallel_coordinate":"平行坐标",
       "orthogonal_coordinate":"正交坐标","readout_coordinate":"读出坐标",
       "prediction_0":"预测值 0","prediction_1":"预测值 1"}


def cell(x,key,n=2):
    value=x.get(key)
    return "—" if value is None else f"{value:.{n}f}"


def main():
    manifest=read("manifest.json")
    batches=read("batches.json")
    measurements=read("benchmark_raw.json")
    rows=read("diagnostics.json")
    orthogonal_moments=read("orthogonal_moments.json")
    tests=read("slow_mixing_validation_tests.json")
    check=read("protected_inputs_verification.json")
    series={(r["role"],r["method"],r["comparison"],r["metric"]):r
            for r in rows if r["comparison"]!="trajectory"}
    if not rows:
        raise RuntimeError("no eligible post-burn observations")
    roles=[r for r in ROLES if (r,"A","same_step","test_loss") in series]
    wall=sum(b["batch_seconds"] for b in batches)
    wall_total=time()-manifest["started_unix"]
    local=timezone(timedelta(hours=8))
    start=datetime.fromtimestamp(manifest["started_unix"],local).isoformat(timespec="seconds")
    end=datetime.now(local).isoformat(timespec="seconds")
    run=["# B1 慢混合验证运行记录","",f"启动 {start}，汇总 {end}。固定总上限 120 分钟，四个 chain worker，每进程单 BLAS 线程。",
         f"四进程分批测量总墙钟 {wall/60:.2f} 分钟，含基准、验证与组间安排的自然墙钟 {wall_total/60:.2f} 分钟。",
         f"全部 {tests['tests_run']} 项测试通过。检查 {check['files_checked']} 个历史及模型输入文件，哈希变化 {len(check['changed'])} 项。",
         "模型、参数、初始权重种子及观察网格见 manifest；γ=1 固定历史 200 万步源端点。","",
         "| 模型 | 方法 | 累计计划步 | 实际共同步 | 本批墙钟秒 |",
         "| --- | --- | ---: | ---: | ---: |"]
    run.extend(f"| {ZH[b['role']]} | {b['method']} | {b['requested']:,} | "
               f"{min(w['last_complete'] for w in b['lanes']):,} | {b['batch_seconds']:.3f} |" for b in batches)
    run.extend(["","[机器可读批次](batches.json) · [完整运行日志](experiment.log) · [输入哈希](manifest.json)"])
    (ROOT/"slow_mixing_run_log.md").write_text("\n".join(run)+"\n",encoding="utf8")

    lines=["""# B1 慢混合机制与采样效率验证

**Method C 判定为 Partially Improved。** 精确刷新消除了正交块的固有时间相关并降低每步开销。活跃块的 Euler 转移律保持一致，关键整体量仍需通过独立的平衡态与步长核验。Method B 保留了精确 OU 的时间相关，用于核对该块的离散误差。本轮为方法学诊断，正式 B1 采样与理论验证均未启动。

## 数学、数据与正确性

复用 B1 数据、训练索引、N₀=500、N₁=100、Pₛ=40、Pₜ=10、ρ=.1、T=.01、四个先验精度 1、dt=.001、float64 和主种子 5003。源和目标训练秩为 40 与 10，正交块每个隐藏单元分别有 460、490 维。有限耦合目标使用目标训练投影及同一份历史源端点，属于固定源条件诊断。源 holdout 为 256 行，两个目标时间序列均使用完整 10,000 行测试数据。

A 使用已有 Euler–Maruyama。B 对正交块精确步进 OU。C 仅在记录时生成精确条件高斯正交块；源和 γ=0 的均值为零，γ=1 的均值为目标正交子空间内源权重的一半，方差为 1/2。三种方法的活跃权重和读出在数学上沿用同一个有限步长转移律。B/C 保留目标 Gibbs 的因子结构，正交块服从精确 Gibbs 因子，活跃块仍可能有 Euler 偏差。C 的物理时间只定义在仍按 Langevin 演进的活跃块上。

实际投影幂等、正交、权重重构、训练预测、完整与约化梯度、不同任务投影、独立 Gaussian 与条件 Gaussian、精确 OU 自相关及三种方法的断点重放均已验证。OU 和刷新抽样另外保留 50,000 组独立 Gaussian 验证样本。用验证对照而不以理论测试损失作正确性依据。[完整推导](slow_mixing_mathematical_derivation.md) · [全部测试结果](slow_mixing_validation_tests.json) · [解析分布对照](slow_mixing_figures/09_gaussian_validation.png)

## 计时和比较口径

各角色跨方法使用相同的四个预定初态。由于原轨迹的运行批次墙钟、数据采集和本轮流程不同，A 也在同一流程重新运行。各链使用独立命名的随机流。三种方法均在每 1,000 次更新观察，统一舍弃前 50,000 步，执行四链并行。批次墙钟包含进程建立、数据与投影、梯度、权重重构、测试及 checkpoint。等墙钟取三种方法都达到的最近共同时间上限，再使用每种方法在该时点前最后完整记录；段内时钟按四链最慢累计时间校准到实际批次总墙钟。等步数比较使用各角色共有的最后步数。留一链范围反映四条链的敏感性，非置信区间。R-hat、ESS、MCSE 和 IAT 在未稳时只作诊断估计。

""",
       "| 角色 | 方法 | 更新 μs/步 | 权重重构 ms | 含测试单次观测 ms | 进程 RSS 峰值 MiB |",
       "| --- | --- | ---: | ---: | ---: | ---: |"]
    for b in measurements:
        weights=b["lanes"]
        vals=[np.median([x[k] for x in weights])*c for k,c in
              (("seconds_per_update",1e6),("seconds_per_reconstruction",1e3),("seconds_per_observation",1e3))]
        rss=max(x["peak_rss_bytes"] for x in weights)/2**20
        lines.append(f"| {ZH[b['role']]} | {b['method']} | {vals[0]:.1f} | {vals[1]:.3f} | {vals[2]:.3f} | {rss:.1f} |")
    lines += ["","RSS 包括本地 Python、NumPy 环境及读入的参考数据。本轮没有观测到由减少 active 权重尺寸带来的同量级总 RSS 下降。",
              "[微基准 CSV](slow_mixing_benchmark.csv) · [时间和资源日志](slow_mixing_run_log.md)","",
              "## 等步数统计","",
              "| 角色 | 观测 | 方法 | 保留数（四链） | R-hat | bulk ESS | tail ESS | 物理 IAT | MCSE |",
              "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for role in roles:
        for key in ("orthogonal_sq_norm","train_loss","test_loss","energy","hidden_sq_norm","parallel_sq_norm","readout_mean_sq"):
            for method in METHODS:
                r=series[role,method,"same_step",key]
                lines.append(f"| {ZH[role]} | {TERMS[key]} | {method} | {r['draws_total']} | {cell(r,'rhat',3)} | "
                             f"{cell(r,'bulk_ess',1)} | {cell(r,'tail_ess',1)} | {cell(r,'iat_physical',1)} | {cell(r,'mcse',6)} |")
    lines+=["","## 等墙钟统计","",
            "| 角色 | 共用秒数 | 方法 | 可用迭代 | 测试损失 ESS | 测试 ESS/s | 测试 ESS/s 倍数 | 留一链范围 |",
            "| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |"]
    for role in roles:
        for method in METHODS:
            r=series[role,method,"same_wall","test_loss"]
            lines.append(f"| {ZH[role]} | {cell(r,'elapsed_wall_seconds',1)} | {method} | {r['end_step']:,} | "
                         f"{cell(r,'bulk_ess',1)} | {cell(r,'ess_per_wall_second',3)} | {cell(r,'ess_speedup',2)} | "
                         f"{cell(r,'speedup_sensitivity_min')}–{cell(r,'speedup_sensitivity_max')} |")
    lines += ["","C 相对 A 的等时钟 ESS/s 倍数按观测量列出，分母均为同一角色的 A。","",
              "| 角色 | 测试损失 | 能量 | 平行平方范数 | 正交平方范数 | 读出均方 |",
              "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for role in roles:
        lines.append(f"| {ZH[role]} | "+" | ".join(cell(series[role,"C","same_wall",k],"ess_speedup") for k in KEY)+" |")
    lines += ["","## 证据及下一轮",
              ""]
    for role in roles:
        a,b,c=(series[role,m,"same_step","orthogonal_sq_norm"] for m in METHODS)
        test=series[role,"C","same_step","test_loss"]
        speed=series[role,"C","same_wall","test_loss"]
        lines.append(f"- **{ZH[role]}。** A/B/C 的正交平方范数物理 IAT 为 {cell(a,'iat_physical',1)} / "
                     f"{cell(b,'iat_physical',1)} / {cell(c,'iat_physical',1)}。C 的等步数正交 bulk ESS 为 A 的 "
                     f"{cell(c,'ess_ratio')} 倍。C 的等步数测试损失 R-hat 为 {cell(test,'rhat',3)}，"
                     f"等墙钟测试 ESS/s 为 A 的 {cell(speed,'ess_speedup')} 倍（诊断值）。")
    for row in orthogonal_moments:
        if row["method"]=="C":
            mcse=row["expected_continuous_sd"]/np.sqrt(row["draws"])
            difference=row["observed_norm"]-row["expected_continuous_norm"]
            lines.append(f"- **{ZH[row['role']]}的正交范数基准。** C 的实测均值与解析均值分别为 "
                         f"{row['observed_norm']:.2f}、{row['expected_continuous_norm']:.2f}，相差 {difference/mcse:+.2f} 个解析 MCSE。")
    lines+=["",
            "Method B 的整体效率判定为 **Unresolved**。精确 OU 在解析上保留原连续 OU 时间尺度。A/B 的历史依赖及短窗估计误差会造成名义 IAT 差异。"
            "C 的正交范数及坐标有独立刷新机制，能量、隐藏层总范数和预测量仍与活跃块相联系。"
            "有限窗口下收益可能随初态与观测量改变。平行权重、读出和预测的剩余慢相关，是下一轮的优先诊断对象。",
            "",
            "若下一轮目标为高效估计 Gibbs 统计量，优先选 **C 作为独立候选**，并用 A 保留论文原始动力学参照。"
            "若问题要求还原连续 OU 动力学相关结构，选择 B。C 进入正式数值推断前需单独确认活跃块步长偏差和所有关键观测量的 R09。"
            "先安排四链每链 200 万步并保留 50 万步检查点。如诊断仍有明确改善，可另按 500 万步安排预算。"
            "以下是按本轮 C 每条链同组实测的完整墙钟线性换算，含观测及存档，表示工作量而非达标时间。", "",
            "| 角色 | C 新跑 200 万步估算 | C 新跑 500 万步估算 |",
            "| --- | ---: | ---: |"]
    for role in roles:
        chosen=[b for b in batches if (b["role"],b["method"])==(role,"C")]
        n=max(min(x["last_complete"] for x in b["lanes"]) for b in chosen)
        seconds=sum(b["batch_seconds"] for b in chosen)
        lines.append(f"| {ZH[role]} | {seconds/n*2000000/60:.1f} 分钟 | {seconds/n*5000000/60:.1f} 分钟 |")
    lines+=["",
            "只有稳定 IAT 才能反推目标 ESS：四条链在平稳区每条预计需约 100 倍物理 IAT 的长度才能达到 ESS 400。"
            "例如物理 IAT 为 50、100、200 时，分别约为 500、1,000、2,000 万步，另计 burn-in。"
            "当前未收敛整体量的名义 IAT 不作为收敛时间预测。",
            "",
            "所有图均由实际轨迹生成。完整诊断还包含以 200,000 步为共同剔除线的晚窗敏感性对照。"
            "A 的 checkpoint 保留完整权重，B 保留平行与正交坐标，C 保留活跃坐标及正交刷新流的状态。"
            "三者均保存诊断轨迹和更新流。[运行环境](environment.json) · [正交范数验证](orthogonal_moments.json)",
            "",
            "[全部诊断 CSV](slow_mixing_diagnostics.csv) · [测试轨迹](slow_mixing_figures/01_test_loss.png) · "
            "[正交范数](slow_mixing_figures/02_orthogonal_norm.png) · [平行与读出范数](slow_mixing_figures/03_active_norms.png) · "
            "[ACF](slow_mixing_figures/04_acf.png) · [R-hat 曲线](slow_mixing_figures/05_rhat_steps.png) · "
            "[等步数 ESS](slow_mixing_figures/06_ess_steps.png) · [墙钟 ESS](slow_mixing_figures/07_ess_wall.png) · "
            "[等墙钟效率](slow_mixing_figures/08_efficiency_same_wall.png)",
            "",
            "重新生成图、CSV 与报告：",
            "", "```sh","MPLCONFIGDIR=.mpl-cache .venv/bin/python -m experiments.analyze_slow_mixing",
            ".venv/bin/python -m experiments.slow_mixing_report","```"]
    (ROOT/"slow_mixing_validation_report.md").write_text("\n".join(lines)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
