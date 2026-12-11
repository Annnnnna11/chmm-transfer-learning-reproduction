"""Render a bounded formal run from its committed artifacts."""
import csv
from datetime import datetime
import json
from pathlib import Path
import platform
import time
from zoneinfo import ZoneInfo

import numpy as np

from .platform_support import peak_rss_bytes
from .config import write_json
from .diagnostics import acf
from .formal_chains import diagnostics, load_trace, read_status
from .plots import data_plots

RESUME = 'OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 MPLCONFIGDIR="$PWD/.mpl-cache" .venv/bin/python -m chmm_repro.formal --root studies/01_reference_reproduction/results/formal_rho01'
METRIC_TITLES = {"energy":"Regularized energy","train_loss":"Training loss (half sum)",
                 "test_loss":"Test loss (half mean)","hidden_sq_norm":"Hidden squared norm",
                 "readout_mean_sq":"Readout mean square","source_distance_sq":"Distance to fixed source squared"}
COLORS = ("#146681","#ca652a","#467848","#79508e")


def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def local(timestamp):
    return datetime.fromtimestamp(timestamp, ZoneInfo("Asia/Hong_Kong")).strftime("%Y-%m-%d %H:%M:%S %Z")


def fmt(value, digits=4):
    return "—" if value is None else f"{value:.{digits}g}"


def _collect(root):
    reports={}
    for folder in sorted(root.iterdir()):
        if not folder.is_dir():
            continue
        checkpoints=[(i,read_status(folder,i)) for i in range(4) if (folder/f"chain_{i}/latest.npz").exists()]
        if not checkpoints:
            continue
        report=read(folder/"diagnostics.json",{})
        dt=report.get("dt",.0005 if folder.name.endswith("_half") else .001)
        if report.get("accepted"):
            details=report.copy()
        elif len(checkpoints)==4:
            details=diagnostics(folder,report.get("burn_steps",round(100/dt)),dt,group=folder.name)
        else:
            details={"accepted":False,"status":"incomplete","observables":{},"dt":dt}
        details["checkpoint_steps"]={str(i):s["step"] for i,s in checkpoints}
        details["checkpoint_seconds"]={str(i):s["seconds"] for i,s in checkpoints}
        details["checkpoint_failures"]={str(i):s["failure"] for i,s in checkpoints if s["failure"]}
        details["status_label"]=("Failed Validation" if details["checkpoint_failures"] else
                                 "Accepted Formal Result" if details.get("accepted") else
                                 "Diagnostic Only" if details.get("required_observables") else "Incomplete")
        reports[folder.name]=details
    return reports


def _csv(root,reports,comparison):
    names=["group","chain","steps","burn","used_draws","metric","group_rhat","group_bulk_ess",
           "group_raw_ess","group_mcse","group_iat_steps","chain_acf_lag1","early_mean","late_mean","status"]
    with (root/"chain_diagnostics.csv").open("w",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=names)
        writer.writeheader()
        for group,d in reports.items():
            for index,steps in d["checkpoint_steps"].items():
                labels,traces,_=load_trace(root/group,int(index))
                burn=d.get("burn_steps",round(100/d["dt"]))
                used=traces[(traces[:,0]>burn)&(traces[:,0]<=d.get("common_end_step",steps))]
                for name in METRIC_TITLES:
                    if name not in labels or not np.isfinite(traces[0,labels.index(name)]):
                        continue
                    observable=d.get("observables",{}).get(name,{})
                    window=d.get("windows",{}).get(name,{})
                    values=used[:,labels.index(name)]
                    curve=acf(values,1) if len(values)>=2 else None
                    writer.writerow({"group":group,"chain":index,"steps":steps,"burn":burn,"used_draws":len(used),"metric":name,
                                     "group_rhat":observable.get("rhat"),"group_bulk_ess":observable.get("bulk_ess"),
                                     "group_raw_ess":observable.get("raw_ess"),"group_mcse":observable.get("mcse"),
                                     "group_iat_steps":observable.get("iat_steps"),
                                     "chain_acf_lag1":None if curve is None else curve[1],
                                     "early_mean":window["early_means"][int(index)] if window else None,
                                     "late_mean":window["late_means"][int(index)] if window else None,
                                     "status":d["status_label"]})
    rows=comparison.get("rows",[])
    if rows:
        with (root/"comparison.csv").open("w",newline="") as stream:
            writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def _figures(root,data,reports,comparison):
    import matplotlib.pyplot as plt
    out=root/"figures"
    out.mkdir(exist_ok=True)
    data_plots(data,out)

    def export(fig,name):
        fig.savefig(out/f"{name}.png",dpi=160)
        plt.close(fig)

    for group in ("source","source_00_gamma_1","source_00_gamma_1_half"):
        if group not in reports:
            continue
        info=reports[group]
        metrics=list(METRIC_TITLES) if group!="source" else list(METRIC_TITLES)[:-1]
        fig,axes=plt.subplots(2,3,figsize=(13,6.4),layout="constrained")
        fig.suptitle(f"CHMM reference · {group} · {info['status_label']}",fontweight="bold")
        dt=info["dt"]
        for a,key in zip(axes.flat,metrics):
            for i in info["checkpoint_steps"]:
                labels,t,_=load_trace(root/group,int(i))
                a.plot(t[:,0]*dt,t[:,labels.index(key)],label=f"chain {int(i)+1}",color=COLORS[int(i)],lw=1)
            if info.get("burn_steps"):
                a.axvline(info["burn_steps"]*dt,color="#777",ls="--",lw=.8,label="burn-in cutoff")
            a.set(title=METRIC_TITLES[key],xlabel="Physical time")
        if len(metrics)<len(axes.flat):
            axes.flat[-1].set_visible(False)
        axes.flat[0].legend(frameon=False,fontsize=7)
        export(fig,f"{group}_traces")

        primary=("test_loss","readout_mean_sq")
        if all(info.get("observables",{}).get(key,{}).get("mean") is not None for key in primary):
            fig,ax=plt.subplots(1,2,figsize=(9,3.8),layout="constrained")
            fig.suptitle(f"Post-burn ACF · {group} · {info['status_label']}",fontweight="bold")
            for a,key in zip(ax,primary):
                for i in info["checkpoint_steps"]:
                    labels,t,_=load_trace(root/group,int(i))
                    post=t[(t[:,0]>info["burn_steps"])&(t[:,0]<=info["common_end_step"]),labels.index(key)]
                    arr=acf(post,100)
                    if arr is not None:
                        a.plot(np.arange(len(arr))*1000*dt,arr,color=COLORS[int(i)],label=f"chain {int(i)+1}")
                a.set(title=METRIC_TITLES[key],xlabel="Physical-time lag",ylabel="Autocorrelation")
                a.legend(frameon=False,fontsize=7)
            export(fig,f"{group}_acf")

    step=read(root/"step_comparison.json",{})
    if step.get("comparison"):
        fig,axes=plt.subplots(1,2,figsize=(8.5,3.6),layout="constrained")
        for ax,key in zip(axes,("test_loss","readout_mean_sq")):
            point=step["comparison"].get(key,{})
            if "signed_half_minus_main" in point:
                ax.errorbar([0],point["signed_half_minus_main"],yerr=point["ci95_half_width"],fmt="o",capsize=4)
                ax.axhspan(-point["tolerance"],point["tolerance"],alpha=.12,color="green")
                ax.set(xticks=[],title=f"{METRIC_TITLES[key]} · {point['status']}",
                       ylabel="Half-step minus main, 95% MC interval")
        export(fig,"step_comparison")

    moments=sorted(root.glob("source_*_freeze/frozen_comparison.json"))
    if moments:
        fig,axes=plt.subplots(1,2,figsize=(8.5,3.6),layout="constrained")
        for a,key in zip(axes,("test_loss","readout_mean_sq")):
            for path in moments:
                row=read(path)
                a.scatter(row["exact"][key],row["simulation"][key],color=COLORS[0 if row["accepted"] else 1])
            lo=min(a.get_xlim()[0],a.get_ylim()[0])
            hi=max(a.get_xlim()[1],a.get_ylim()[1])
            a.plot([lo,hi],[lo,hi],ls="--",color="#777",lw=1)
            a.set(title=METRIC_TITLES[key],xlabel="F27 exact",ylabel="Langevin estimate")
        export(fig,"freeze_validation")

    if any(r["theory"] is not None for r in comparison.get("rows",[])):
        fig,axes=plt.subplots(1,2,figsize=(9,4),layout="constrained")
        fig.suptitle("Formal theory and accepted simulation estimates" if comparison["actual_paired_k"]
                     else "Reference theory · formal simulation comparison unavailable",fontweight="bold")
        for ax,key in zip(axes,("test_loss","readout_mean_sq")):
            rows=[r for r in comparison["rows"] if r["metric"]==key]
            for i,row in enumerate(rows):
                if row["theory"] is not None:
                    ax.scatter(i-.08,row["theory"],color=COLORS[0],marker="s",label="theory" if i==0 else None)
                if row["status"]=="Accepted Formal Result":
                    ax.errorbar(i+.08,row["simulation"],yerr=row["source_sd"],fmt="o",color=COLORS[1],
                                label="simulation ± source SD" if i==0 else None,capsize=4)
            ax.set(xticks=range(len(rows)),xticklabels=[str(r["gamma"]) for r in rows],title=METRIC_TITLES[key],
                   xlabel="Coupling branch")
            if ax.get_legend_handles_labels()[0]:
                ax.legend(frameon=False)
        export(fig,"theory_comparison")


def _doc_append(path, content):
    heading="## 正式参考尺寸运行结案（ρ=0.1）"
    if path.exists():
        text=path.read_text().split(f"\n{heading}",1)[0].rstrip()
        temp=path.with_name(f".{path.name}.tmp")
        temp.write_text(text+"\n\n"+heading+"\n\n"+content.strip()+"\n")
        temp.replace(path)


def finalize(root,config,data,budget,gates,comparison):
    reports=_collect(root)
    _csv(root,reports,comparison)
    write_json(root/"final_diagnostics.json",reports)
    try:
        _figures(root,data,reports,comparison)
    except Exception as error:
        (root/"figure_error.txt").write_text(f"{type(error).__name__}: {error}\n")
    theory=read(root/"theory.json",{})
    source=reports.get("source",{})
    source_steps=source.get("checkpoint_steps",{})
    seconds=sum(sum(d["checkpoint_seconds"].values()) for d in reports.values())
    elapsed=time.time()-budget["started_unix"]
    size=sum(x.stat().st_size for x in root.rglob("*") if x.is_file())
    clocks={"elapsed_seconds":elapsed,"sum_worker_wall_seconds":seconds,"results_bytes":size,
            "remaining_compute_seconds":max(0,budget["compute_deadline_unix"]-time.time()),
            "controller_max_rss_bytes":peak_rss_bytes()}
    write_json(root/"resource_usage.json",clocks)
    lines=[
        "# CHMM 正式运行报告","",
        f"本次预算起于 {local(budget['started_unix'])}，计算截止 {local(budget['compute_deadline_unix'])}，"
        f"报告截止 {local(budget['report_deadline_unix'])}。","",
        f"实际墙钟 {elapsed/3600:.3f} 小时，四链并行工作进程累计墙钟 {seconds/3600:.3f} 小时。"
        f"结果约占 {size/2**30:.3f} GiB。工作进程计时为墙钟。运行使用本机 CPU、float64、各链单 BLAS 线程。","",
        f"Gate 1 为 {gates['gate1']}，Gate 2 为 {gates['gate2']}，配对完成的源配置 k={comparison['actual_paired_k']}。",
        f"结束原因为 {gates.get('reason','运行达到交接节点')}。","",
        "## 采样与步长","",
        "|群组|保存的各链步数|共同 burn-in|测试损失 bulk ESS|测试损失 R-hat|测试损失 MCSE|状态|",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for group,d in reports.items():
        metric=d.get("observables",{}).get("test_loss",{})
        lines.append(f"|{group}|{', '.join(map(str,d['checkpoint_steps'].values()))}|{fmt(d.get('burn_steps'))}|"
                     f"{fmt(metric.get('bulk_ess'))}|{fmt(metric.get('rhat'))}|{fmt(metric.get('mcse'))}|{d['status_label']}|")
    lines += ["","所有观测与各链前后窗口均值见 [chain_diagnostics.csv](chain_diagnostics.csv) 和 "
              "[final_diagnostics.json](final_diagnostics.json)。不同固定源的链分别诊断。",""]
    step=read(root/"step_comparison.json",{})
    if step.get("comparison"):
        for key,val in step["comparison"].items():
            lines.append(f"- {key} 的半步长差值 {fmt(val.get('signed_half_minus_main'))}，合成 MCSE "
                         f"{fmt(val.get('combined_mcse'))}，状态 {val['status']}。")
    else:
        lines.append("步长对照尚未形成合格的对应时间窗口。")
    lines += ["","## 理论与模拟","",
              "|条件|观测|理论|模拟|跨源 SD|条件 MCSE|差值|状态|",
              "|---|---|---:|---:|---:|---:|---:|---|"]
    for row in comparison.get("rows",[]):
        lines.append(f"|{row['gamma']}|{row['metric']}|{fmt(row['theory'])}|{fmt(row['simulation'])}|"
                     f"{fmt(row['source_sd'])}|{fmt(row['conditional_mcse'])}|{fmt(row['signed_error'])}|{row['status']}|")
    lines += [""]
    for metric,e in comparison.get("error_metrics",{}).items():
        lines.append(f"- {metric} 指标使用 {e['condition_count']} 个条件，配对 k={e['paired_source_k']}，"
                     f"MAE={fmt(e['mae'])}，RMSE={fmt(e['rmse'])}。")
    points=[p for p in theory.get("points",[]) if p.get("status")=="accepted"]
    checks=[a["scaled_residual"] for a in theory.get("attempts",[])
            if a["method"]=="tolerance_check" and "scaled_residual" in a]
    lines += ["",f"理论通过 {len(points)} 个条件，代表点复核最大 scaled residual 为 {fmt(max(checks) if checks else None)}。"
              "求根与分支保留在 [theory.json](theory.json)。"]
    if comparison.get("actual_paired_k",0)==0:
        lines += ["","本轮没有可配对的正式平衡态证据。独立理论检查与采样轨迹不足以判定论文的迁移学习结论。"]
    else:
        meets=[]
        for row in comparison["rows"]:
            if row["status"]!="Accepted Formal Result":
                continue
            available_mcse=row.get("conditional_mcse") or 0
            sd=row.get("source_sd")
            combined=float(np.hypot(available_mcse,sd/np.sqrt(row["source_k"]) if sd else 0))
            tol=max(.02,.05*abs(row["theory"]),3*combined)
            meets.append(row["absolute_error"]<=tol)
        lines += ["",f"理论–模拟差异在预设阈值内的观测有 {sum(meets)}/{len(meets)} 项。"
                  "原文趋势的判定以已接受条件和不确定性为限。"]
    lines += ["","## 恢复与剩余预算","",
              "各链 latest.npz 保存权重、完整诊断轨迹、采样进度、随机数状态和原始样本分片清单。"
              "续跑沿用当前预算截止时间。历史 budget.json 保持原样。","",
              "```sh",RESUME,"```",""]
    if source_steps and min(source_steps.values(),default=0)>0:
        rate=max(source["checkpoint_seconds"][i]/steps for i,steps in source_steps.items() if steps>0)
        lines.append(f"按最慢源链实测，四条源链各再运行 50000 步约需 {50000*rate/3600:.2f} 小时墙钟。"
                     "最终需求取决于 IAT 和 ESS。当前计算截止后需要显式设置新预算。")
    lines += ["","实际输出见 [figures/](figures/)、[resource_usage.json](resource_usage.json) 和 [progress.jsonl](progress.jsonl)。"]
    (root/"report.md").write_text("\n".join(lines)+"\n")
    pointer=f"正式运行结果见 [运行报告](../{root}/report.md)。"
    summary=(f"墙钟 {elapsed/3600:.3f} 小时。Gate 1 为 {gates['gate1']}，Gate 2 为 {gates['gate2']}，"
             f"配对 k={comparison['actual_paired_k']}。{gates.get('reason','')}。{pointer}")
    _doc_append(Path("studies/01_reference_reproduction/results/runtime_report.md"),summary)
    _doc_append(Path("studies/01_reference_reproduction/results/runtime_progress.md"),summary)
    _doc_append(Path("studies/01_reference_reproduction/results/runtime_cautions.md"),
                f"R08 实例理论验收通过 {len(points)} 个条件。R09 的 Gate 1 状态为 {gates['gate1']}，"
                f"R12 资源记录在正式运行目录。13 项风险处理决定继续保留。{pointer}")
