"""Finalize the B1 continuous run from archived subsequent samples."""
import csv
from datetime import datetime,timedelta,timezone
from pathlib import Path
from time import time

from experiments.final_b1 import ROOT,PILOT,PREVIOUS,COLUMNS,DT,DIAG,APPROX,STRICT,read,load_trace,load_case,diagnose_window,classify
from experiments.b1_analysis import theoretical
import numpy as np
from scipy.stats import t
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from chmm_repro.config import sha256,write_json
from chmm_repro.diagnostics import acf
from chmm_repro.formal_chains import save_npz
from chmm_repro.model import frozen_posterior,frozen_observables

COND="Conditional Sampling Passed"
PALETTE=("#176882","#a85825","#597b35","#76598c")
OK=(APPROX,STRICT)


def table(name,rows):
    with (ROOT/name).open("w",encoding="utf8",newline="") as handle:
        if not rows:
            return
        writer=csv.DictWriter(handle,fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
        writer.writeheader()
        writer.writerows(rows)


def moment(record,y):
    begin,end=record.get("collection_start",0),record.get("new_end",0)
    first,second=np.zeros(len(y)),np.zeros(len(y))
    n=0
    for file in (ROOT/"checkpoints"/record["group"]).glob("chain_*/prediction_*.npz"):
        step=int(file.stem.split("_")[1])
        if begin<step<=end:
            with np.load(file,allow_pickle=False) as cp:
                first+=cp["first"]
                second+=cp["second"]
                n+=int(cp["count"])
    if not n:
        return None
    mean=first/n
    var=np.maximum(second/n-mean**2,0)
    d=record["collection_metrics"]
    loss=.5*np.mean((mean-y)**2+var)
    np.testing.assert_allclose(loss,d["test_loss"]["mean"],rtol=1e-12,atol=1e-12)
    return {"mean":mean,"variance":var,"loss":loss,"norm":d["readout_mean_sq"]["mean"],
            "mcse":d["test_loss"].get("mcse"),"n":n}


def freeze(entry,data,cfg):
    started=perf_counter_time()
    assert sha256(entry["path"])==entry["sha256"]
    with np.load(entry["path"],allow_pickle=False) as cp:
        fixed=cp["hidden"]
    mean,cov=frozen_posterior(data.xt,data.yt,fixed,cfg.target)
    stats=frozen_observables(data.x_test,data.y_test,fixed,mean,cov)
    save_npz(ROOT/"moments"/f"freeze_{entry['index']:02d}.npz",readout_mean=mean,readout_cov=cov,
             prediction_mean=stats["prediction_mean"],prediction_variance=stats["prediction_variance"])
    return {"mean":stats["prediction_mean"],"variance":stats["prediction_variance"],"loss":stats["test_loss"],
            "norm":stats["readout_mean_sq"],"mcse":0.,"n":0,"seconds":perf_counter_time()-started}


def aggregate(tag,gamma,moments,y,status,method):
    means=np.stack([x["mean"] for x in moments])
    mean=means.mean(axis=0)
    connected=np.mean([x["variance"] for x in moments],axis=0)
    source=means.var(axis=0)
    losses=np.asarray([x["loss"] for x in moments])
    sd=float(losses.std(ddof=1)) if len(losses)>1 else None
    mcse=[x["mcse"] for x in moments]
    within=np.linalg.norm(mcse)/len(mcse) if None not in mcse else None
    save_npz(ROOT/"moments"/f"{tag}.npz",prediction_mean=mean,
             connected_variance=connected,source_variance=source)
    row={"label":tag,"gamma":gamma,"method":method,"classification":status,
         "loss":losses.mean(),"readout_mean_sq":np.mean([x["norm"] for x in moments]),
         "predictive_mean_error":.5*np.mean((mean-y)**2),"connected_variance":.5*connected.mean(),
         "source_variance":.5*source.mean(),"source_variance_estimable":gamma==0 or len(moments)>1,
         "conditional_mcse":within,"source_sd":sd,"source_se":None if sd is None else sd/np.sqrt(len(moments)),
         "k":0 if gamma==0 else len(moments),"draws":sum(x["n"] for x in moments)}
    np.testing.assert_allclose(row["loss"],row["predictive_mean_error"]+row["connected_variance"]+
                               row["source_variance"],rtol=1e-12,atol=1e-12)
    return row


def comparison(groups,selected,models,cfg,data):
    details=[]
    final=[]
    gamma1=[]
    freezes=[]
    accepted=[]
    source_ok=groups.get("source",{}).get("classification") in OK and all(
        e["source_classification"] in OK for e in selected)
    if "scratch" in groups and (m:=moment(groups["scratch"],data.y_test)):
        g=groups["scratch"]
        final.append(aggregate("final_gamma0",0,[m],data.y_test,g["classification"],g["method"]))
    for entry in selected:
        n=entry["index"]
        desc=f"{n:02d}"
        f=freeze(entry,data,cfg)
        freezes.append(f)
        details.append({**aggregate(f"freeze_{desc}_conditional","freeze",[f],data.y_test,COND,"F27"),
                        "compute_seconds":f["seconds"]})
        g=groups.get(f"gamma1_{desc}")
        if not g or not (m:=moment(g,data.y_test)):
            continue
        status=g["classification"]
        if status in OK and entry["source_classification"] not in OK:
            status=COND
        details.append(aggregate(f"gamma1_{desc}_conditional",1,[m],data.y_test,status,g["method"]))
        gamma1.append((g["method"],m))
        accepted.append(g["classification"])
    if gamma1:
        status=(STRICT if all(a==STRICT for a in accepted) and groups["source"]["classification"]==STRICT else APPROX
                ) if source_ok and len(gamma1)==len(selected)==5 and all(a in OK for a in accepted) else DIAG
        final.append(aggregate("final_gamma1",1,[m for _,m in gamma1],data.y_test,status,gamma1[0][0]))
    if freezes:
        status=groups["source"]["classification"] if source_ok and len(freezes)==5 else COND
        final.append(aggregate("final_freeze","freeze",freezes,data.y_test,status,"F27"))
    baseline=next((r for r in final if r["gamma"]==0),None)
    theory_map={m["gamma"]:m for m in models}
    history=read(PREVIOUS/"comparison.json")
    historical=[]
    for row in history["conditions"]:
        if row["gamma"] in (0,1):
            historical.append({"label":"historical_original","method":"A","gamma":row["gamma"],
                               "loss":row["loss"],"classification":DIAG,"conditional_mcse":row["mcse"],
                               "source_sd":None,"source_se":None,"k":row["k"],"gain":row.get("gain"),
                               "readout_mean_sq":row["readout"],"interval_type":"historical diagnostic"})
    for row in history["freeze_checks"]:
        historical.append({"label":"historical_frozen_langevin","method":"A","gamma":"freeze",
                           "loss":row["Langevin_loss"],"classification":COND,
                           "conditional_mcse":row["loss_nominal_mcse"],"source_sd":None,"source_se":None,"k":1,
                           "readout_mean_sq":row["Langevin_norm"],"interval_type":"different historical source"})
    for row in final+details+historical:
        pred=theory_map[row["gamma"]]
        diff=row["loss"]-pred["loss"]
        row.update(theory_loss=pred["loss"],theory_gain=pred["gain"],signed_error=diff,
                   absolute_error=abs(diff),relative_error=abs(diff)/pred["loss"])
        if row["label"].startswith("final_"):
            point=row["loss"]
            mc=row["conditional_mcse"]
            se=row["source_se"] or 0.
            if mc is not None:
                multiple=t.ppf(.975,row["k"]-1) if row["k"]>1 else 1.96
                half=multiple*np.hypot(mc,se)
                row.update(loss_lower=point-half,loss_upper=point+half,
                           interval_type="approximate" if row["classification"] in OK else "diagnostic")
                if baseline and baseline["conditional_mcse"] is not None:
                    gain=baseline["loss"]-point
                    half_gain=multiple*np.linalg.norm([mc,se,baseline["conditional_mcse"]])
                    if row["gamma"]==0:
                        half_gain=0.
                    row.update(gain=gain,gain_lower=gain-half_gain,gain_upper=gain+half_gain,
                               gain_relative=100*gain/baseline["loss"],gain_evidence="Unresolved")
                    if row["classification"] in OK and baseline["classification"] in OK and row["gamma"]!=0:
                        row["gain_evidence"]="Positive" if gain-half_gain>.005 else (
                            "Negative" if gain+half_gain<-.005 else "Unresolved")
    return final,details,historical


def save(fig,name,output=None):
    directory = ROOT/"figures" if output is None else output
    directory.mkdir(parents=True,exist_ok=True)
    fig.savefig(directory/f"{name}.png",dpi=155)
    plt.close(fig)


def render_figures(groups,final,models,runtime,histories=None,output=None):
    names=[n for n in ("source","scratch",*[f"gamma1_{i:02d}" for i in range(5)]) if n in groups]
    if histories is None:
        histories={n:load_trace(n) for n in names}
    fig,axs=plt.subplots(len(names),1,figsize=(9,2.4*len(names)),squeeze=False,layout="constrained")
    for n,axis in zip(names,axs.flat):
        record=groups[n]
        trace=histories[n]
        for lane,row in enumerate(trace):
            historic=record["batches"][0]["lanes"][lane]["historical"]
            axis.plot(row[:,0]+historic,row[:,COLUMNS.index("test_loss")],color=PALETTE[lane],lw=.65,label=f"Chain {lane+1}")
        axis.axvspan(record["collection_start"]+historic,record["new_end"]+historic,color="#c1d1de",alpha=.55)
        axis.set(title=f"{n} · {record['classification']}",xlabel="Cumulative iteration",ylabel="Half MSE")
    axs[0,0].legend(ncol=4,frameon=False)
    save(fig,"01_test_trajectories",output)
    obs=("test_loss","energy","parallel_sq_norm","readout_mean_sq")
    for key,title,filename in (("rhat","Rank-normalized split R-hat","02_rhat"),
                               ("bulk_ess","Bulk ESS","03_bulk_ess")):
        fig,axes=plt.subplots(2,2,figsize=(10,7),layout="constrained")
        for metric,axis in zip(obs,axes.flat):
            for i,n in enumerate(names):
                r=groups[n]
                historical=r["batches"][0]["lanes"][0]["historical"]
                points=[(d["new_step"]+historical,d["metrics"][metric].get(key)) for d in r["decisions"]
                        if d["metrics"][metric].get(key) is not None]
                if points:
                    axis.plot(*zip(*points),"o-",ms=3,label=n,color=plt.cm.tab10(i))
                m=r["collection_metrics"].get(metric,{}).get(key)
                if m is not None:
                    axis.scatter(historical+r["new_end"],m,marker="D",color=plt.cm.tab10(i))
            axis.axhline(1.05 if key=="rhat" else 100,color=".5",ls="--",lw=.6)
            axis.set(title=metric.replace("_"," "),xlabel="Cumulative iteration",ylabel=title)
        axes[0,0].legend(ncol=2,frameon=False,fontsize=7)
        fig.suptitle("Dots: evolution windows · diamonds: subsequent collection only")
        save(fig,filename,output)
    fig,axes=plt.subplots(2,2,figsize=(10,7),layout="constrained")
    for metric,axis in zip(obs,axes.flat):
        for i,n in enumerate(names):
            r=groups[n]
            traces=histories[n]
            mask=(traces[0,:,0]>r["collection_start"])&(traces[0,:,0]<=r["new_end"])
            for lane,row in enumerate(traces):
                values=row[mask,COLUMNS.index(metric)]
                curve=acf(values,min(200,len(values)//3)) if len(values)>8 else None
                if curve is not None:
                    axis.plot(np.arange(len(curve))*DT*1000,curve,color=plt.cm.tab10(i),alpha=.45,
                              lw=.8,label=n if lane==0 else None)
        axis.set(title=metric.replace("_"," "),xlabel="Physical lag (active clock for C)",ylabel="Collection ACF")
    axes[0,0].legend(frameon=False,fontsize=7)
    save(fig,"04_acf",output)
    pilot=read(PILOT/"diagnostics.json")
    selection=read(ROOT/"final_experiment_manifest.json")["methods"]
    fig,axes=plt.subplots(1,3,figsize=(12,4),layout="constrained")
    for role,axis in zip(("source","scratch","gamma1"),axes):
        chosen=selection[role]["selected"]
        for j,method in enumerate(("A",chosen)):
            vals=[next((r["ess_per_wall_second"] for r in pilot if (r["role"],r["method"],r["comparison"],r["metric"])==
                       (role,method,"same_wall",metric)),np.nan) for metric in obs]
            axis.bar(np.arange(len(vals))+(j-.5)*.32,vals,.32,label=method)
        axis.set(title=role,xticks=np.arange(len(obs)),xticklabels=[m.replace("_"," ") for m in obs],
                 ylabel="Diagnostic ESS/s")
        axis.tick_params(axis="x",rotation=35)
    axes[0].legend(frameon=False)
    save(fig,"05_efficiency",output)
    gamma=[0,1,"freeze"]
    index={g:i for i,g in enumerate(gamma)}
    for field,title,filename in (("loss","Test loss (half MSE)","06_theory_vs_simulation"),
                                 ("gain","Transfer gain","07_transfer_gain")):
        fig,axis=plt.subplots(figsize=(8,4.3),layout="constrained")
        axis.scatter(range(3),[next(r[field] for r in models if r["gamma"]==g) for g in gamma],
                     marker="D",label="Saved theory",color=PALETTE[0])
        for j,r in enumerate(final):
            if r.get(field) is None:
                continue
            lower,upper=r.get(field+"_lower"),r.get(field+"_upper")
            error=None if lower is None else [[r[field]-lower],[upper-r[field]]]
            axis.errorbar(index[r["gamma"]]+.12,r[field],yerr=error,fmt="o" if r["classification"] in OK else "x",
                          capsize=4,color=PALETTE[1],label="Simulation / F27" if j==0 else None)
            if r["classification"] not in OK:
                axis.annotate("conditional" if r["classification"]==COND else "diagnostic",
                              (index[r["gamma"]]+.12,r[field]),xytext=(6,5),textcoords="offset points",fontsize=8)
        if field=="gain":
            axis.axhline(0,color=".5",lw=.65)
        axis.set(xticks=range(3),xticklabels=["γ=0","γ=1","freeze"],ylabel=title)
        axis.legend(frameon=False,title="Intervals nominal for diagnostic rows")
        save(fig,filename,output)
    fig,axis=plt.subplots(figsize=(10,4.5),layout="constrained")
    items=[("Theory",r) for r in models if r["gamma"] in gamma]+[(r["classification"],r) for r in final]
    bottom=np.zeros(len(items))
    for k,label,color in zip(("predictive_mean_error","connected_variance","source_variance"),
                             ("Mean prediction error","Connected variance","Between-source variance"),PALETTE):
        values=np.array([r[k] for _,r in items])
        axis.bar(range(len(items)),values,bottom=bottom,label=label,color=color)
        bottom+=values
    axis.set(xticks=range(len(items)),xticklabels=[f"{s}\n{r['gamma']}" for s,r in items],ylabel="Half MSE")
    axis.legend(frameon=False)
    save(fig,"08_loss_decomposition",output)
    fig,axes=plt.subplots(1,2,figsize=(10,4.4),layout="constrained")
    for axis,field,title in zip(axes,("seconds","new_steps"),("Batched wall seconds","New iterations per chain")):
        categories=names+["freeze_F27"]
        bottom=np.zeros(len(categories))
        for phase,col in zip(("evolution","collection","analytic"),PALETTE):
            values=[sum(x[field] for x in runtime if (x["group"],x["phase"])==(n,phase)) for n in categories]
            axis.bar(range(len(categories)),values,bottom=bottom,label=phase,color=col)
            bottom+=values
        axis.set(xticks=range(len(categories)),xticklabels=categories,ylabel=title)
        axis.tick_params(axis="x",rotation=40)
    axes[0].legend(frameon=False)
    save(fig,"09_runtime",output)


def generate():
    (ROOT/"figures").mkdir(exist_ok=True)
    plan=read(ROOT/"final_experiment_manifest.json")
    groups={p.stem:read(p) for p in (ROOT/"groups").glob("*.json") if read(p).get("finished")}
    selected=read(ROOT/"source_selection.json")
    cfg,data=load_case("B1")
    models=theoretical(cfg,data)
    for model in models:
        model["predictive_mean_error"]=model.pop("mean_prediction_error")
    began=perf_counter_time()
    final,details,historical=comparison(groups,selected,models,cfg,data)
    freeze_seconds=sum(r.get("compute_seconds",0) for r in details)
    runtime=[{"group":"freeze_F27","phase":"analytic","method":"F27","seconds":freeze_seconds,"new_steps":0}]
    decisions=[]
    stats=[]
    raw=[]
    for name,g in sorted(groups.items()):
        trajectories=load_trace(name)
        entire=diagnose_window(trajectories,100000,g["collection_start"])
        stats.extend({"group":name,"phase":"full_evolution_sensitivity","new_end":g["collection_start"],
                      "metric":key,"classification":classify(entire),**value} for key,value in entire.items())
        for phase in ("evolution","collection"):
            batches=[r for r in g["batches"] if r["phase"]==phase]
            if batches:
                runtime.append({"group":name,"phase":phase,"method":g["method"],
                                "seconds":sum(b["batch_seconds"] for b in batches),
                                "historical_step":batches[0]["lanes"][0]["historical"],
                                "new_steps":sum(b["new_end"]-b["start"] for b in batches)})
        for d in g["decisions"]:
            decisions.append({"group":name,**{k:v for k,v in d.items() if k not in ("metrics","same_window_changes")},
                              "test_rhat":d["metrics"]["test_loss"].get("rhat"),"test_ess":d["metrics"]["test_loss"].get("bulk_ess"),
                              "equal_window_changes":d["same_window_changes"]})
            stats.extend({"group":name,"phase":"evolution","new_end":d["new_step"],"metric":k,
                          "classification":d["classification"],**v} for k,v in d["metrics"].items())
        collection_wall=sum(b["batch_seconds"] for b in g["batches"] if b["phase"]=="collection")
        stats.extend({"group":name,"phase":"collection","new_end":g["new_end"],"metric":k,
                      "classification":g["classification"],"collection_batch_wall_seconds":collection_wall,
                      "ess_per_batch_wall_second":v["bulk_ess"]/collection_wall
                      if collection_wall and v.get("bulk_ess") is not None else None,**v}
                     for k,v in g["collection_metrics"].items())
        for lane,trace in enumerate(trajectories):
            raw.extend({"group":name,"lane":lane,"phase":"evolution" if row[0]<=g["collection_start"] else "collection",
                        **dict(zip(COLUMNS,row))} for row in trace)
    table("final_sampling_diagnostics.csv",stats)
    table("final_sampling_decisions.csv",decisions)
    table("final_trajectories.csv",raw)
    table("final_theory_comparison.csv",final+details+historical)
    table("final_loss_decomposition.csv",[
        {k:r[k] for k in ("label","gamma","predictive_mean_error","connected_variance","source_variance","loss")}
        for r in ([{"label":"theory",**m} for m in models]+final+details)])
    render_figures(groups,final,models,runtime)
    changed=[p for p,digest in plan["protected_sha256"].items() if sha256(p)!=digest]
    validated=read(PILOT/"slow_mixing_validation_tests.json")
    current=read(ROOT/"test_regression.json")
    assert validated["passed"] and current["passed"]
    assert not changed,changed
    runtime.append({"group":"analysis","phase":"report","method":"analysis",
                    "seconds":max(0.,perf_counter_time()-began-freeze_seconds),"new_steps":0})
    table("final_runtime_summary.csv",runtime)
    write_json(ROOT/"final_summary.json",{"groups":list(groups),"source_classification":groups.get("source",{}).get("classification"),
               "conditions":final,"conditional":details,"historical":historical,"protected_changed":changed,
               "historical_files_checked":len(plan["protected_sha256"]),"test_results":current,
               "elapsed_seconds":time()-plan["budget"]["started"],"selected_sources":len(selected),
               "completed_gamma1_sources":sum(r["label"].startswith("gamma1_") for r in details)})
    return groups,final,details,historical,runtime,plan


def perf_counter_time():
    from time import perf_counter
    return perf_counter()


def zh(value,digits=6):
    return "—" if value is None else f"{value:.{digits}f}"


def reports(groups,final,details,historical,runtime,plan):
    summary=read(ROOT/"final_summary.json")
    total=summary["elapsed_seconds"]
    sources=summary["selected_sources"]
    finite=summary["completed_gamma1_sources"]
    hkt=timezone(timedelta(hours=8))
    started=datetime.fromtimestamp(plan["budget"]["started"],hkt).isoformat(timespec="seconds")
    rows=["| 数据层级 | γ | 方法 | 测试损失 | 理论损失 | 绝对误差 | 相对误差 | 条件 MCSE | 源间 SD |",
          "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for r in final+historical:
        rows.append(f"| {r['classification']} ({r['label']}) | {r['gamma']} | {r['method']} | {zh(r['loss'])} | "
                    f"{zh(r['theory_loss'])} | {zh(r['absolute_error'])} | {100*r['relative_error']:.2f}% | "
                    f"{zh(r.get('conditional_mcse'))} | {zh(r.get('source_sd'))} |")
    gains=["","| 条件 | 理论收益 | 本轮收益 | 区间下限 | 区间上限 | 判断 |",
           "| --- | ---: | ---: | ---: | ---: | --- |"]
    for r in final:
        gains.append(f"| {r['gamma']} | {zh(r['theory_gain'])} | {zh(r.get('gain'))} | {zh(r.get('gain_lower'))} | "
                     f"{zh(r.get('gain_upper'))} | {r.get('gain_evidence','Unresolved')} |")
    main_title="# B1 最终理论与数值对照"
    text=[main_title,"",
          "理论使用归档的完整精度 R08 B1 点。历史原始 Langevin 的 γ=1 与冻结使用另一诊断源状态。"
          "历史值与本轮跨源均值的差异同时反映源状态变化、采样与时间窗口，不能归因于采样方法。",
          "",*rows,*gains,"",
          "区间将条件 MCSE 与组间均值误差按平方和合并，组间自由度采用 k−1。未平衡、源状态相关或条件源不足时，"
          "区间只描述诊断性不确定性。正迁移与负迁移必须在相应采样层级通过验收，且区间越过 ±.005 实际效应界。",
          "",
          "误差分解使用预测均值 half MSE、给定源的平均预测方差一半以及条件预测均值的跨源经验方差一半。"
          "跨源 SD 与 MCSE 分别报告，前者包含有限条件样本噪声；单个源点的跨源分量不具备总体估计含义。",
          "",
          "[完整数值 CSV](final_theory_comparison.csv) · [分解 CSV](final_loss_decomposition.csv) · "
          "[理论对照](figures/06_theory_vs_simulation.png) · [迁移收益图](figures/07_transfer_gain.png) · "
          "[损失分解图](figures/08_loss_decomposition.png)"]
    (ROOT/"final_theory_comparison.md").write_text("\n".join(text)+"\n",encoding="utf8")
    accepted=[r for r in final if r["classification"] in OK]
    evidence=[r for r in final if r.get("gain_evidence") in ("Positive","Negative")]
    if final:
        all_errors=[r["absolute_error"] for r in final]
        formal_errors=[r["absolute_error"] for r in accepted]
        errors=f"本轮各有数值的聚合条件共 {len(final)} 项，描述性 MAE={np.mean(all_errors):.6f}、RMSE={np.sqrt(np.mean(np.square(all_errors))):.6f}。"
        if formal_errors:
            errors+=f"合格样本条件 {len(accepted)} 项的 MAE={np.mean(formal_errors):.6f}、RMSE={np.sqrt(np.mean(np.square(formal_errors))):.6f}。"
        else:
            errors+="正式层级的 MAE 和 RMSE 留空。"
        text.extend(["",errors])
        (ROOT/"final_theory_comparison.md").write_text("\n".join(text)+"\n",encoding="utf8")
    research=["# B1 最终研究总结","",
              f"完成源、无迁移目标、{finite} 组固定源 γ=1 条件及 {sources} 组 F27 条件的流程中可计算部分。"
              f"源样本判定为 {summary['source_classification']}。聚合数值条件达到严格或近似标准的有 {len(accepted)} 个。",
              "",
              "数学上，训练输入正交空间与活跃空间可在固定源 Gibbs 后验中因子化。Method C 可在记录时精确刷新该块；"
              "活跃权重和读出仍用 dt=.001 的 Euler 更新，其离散偏差与慢混合需单独控制。此前对照的改善主要来自正交刷新及较便宜的活跃更新。",
              "",
              ("获得统计支持的迁移方向："+"、".join(f"γ={r['gamma']} {r['gain_evidence']}" for r in evidence)+"。"
               if evidence else "当前合格样本与区间没有提供可以判定的正迁移或负迁移方向。相关点估计与理论差异见对照表。"),
              "",
              "B1 的比例与历史 N₁=2000 理论诊断相同，宽度及样本量更小。有限规模、单一数据实例、"
              "源配置相关性、后验混合、Euler 误差及理论近似均可能贡献差异。固定源 F27 准确性独立于源总体采样质量。"
              "本轮保留此前的步长不确定性。",
              "", "[对照与区间](final_theory_comparison.md) · [上一轮方法验证](../slow_mixing/slow_mixing_validation_report.md)"]
    for r in final:
        if r["gamma"]==0 or r.get("gain") is None:
            continue
        sign="同向" if np.sign(r["gain"])==np.sign(r["theory_gain"]) else "反向"
        inside=(r.get("loss_lower",float("-inf"))<=r["theory_loss"]<=r.get("loss_upper",float("inf")))
        research.extend(["",f"γ={r['gamma']} 的本轮收益点估计 {r['gain']:+.6f}，理论 "
                         f"{r['theory_gain']:+.6f}，两者{sign}。理论损失位于本轮损失标称区间"
                         f"{'内' if inside else '外'}。此记录按 {r['classification']} 层级解释。"])
    (ROOT/"final_research_summary.md").write_text("\n".join(research)+"\n",encoding="utf8")
    report=["# CHMM B1 最终连续数值模拟","",
            f"香港时间 {started} 启动，最后汇总用时 {total/60:.1f} 分钟，授权总上限 240 分钟。完成 {finite} 组 γ=1 条件样本集合，"
            f"完成 {sources} 组固定源 F27。保持 N₀=500、N₁=100、Pₛ=40、Pₜ=10、Dₛ=Dₜ=300、ρ=.1、T=.01、"
            "η=q=1、四项先验精度为 1、dt=.001、float64 及种子 5003。CHMM 输入使用 ReLU、标签使用 sign，网络采用 erf。"
            "比例 αₛ=.4、αₜ=.1。测试集为源 256、目标 10,000。时间离散误差沿用此前未解决的判定。",
            "",
            "## 方法决策与恢复",""]
    for role,e in plan["methods"].items():
        report.append(f"- {role} 选择 **{e['selected']}**。同硬件、同墙钟，按关键量 ESS/s 的预定汇总得分为 "+
                      "，".join(f"{m} {s['score']:.2f}" for m,s in e["evidence"].items())+"。")
    report+=["",
             "源/无迁移恢复匹配方法的最新兼容 checkpoint 的权重与随机数状态。历史轨迹保持独立，本轮新增窗口才用于诊断与采样。"
             "新的 γ=1 源条件均各自初始化原先验分散链，旧固定源链不继承。源条件按四条源样本链的固定时间分位选择，重复链的间隔与 IAT 一并记录。",
             "",
             "## 阶段与后续样本",
             "",
             "| 组 | 方法 | 历史步/链 | 新增演化步/链 | 新增采样步/链 | 采样测试 R-hat | bulk ESS | 名义 ESS/s | 判定 |",
             "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |"]
    for name,g in groups.items():
        historic=g["batches"][0]["lanes"][0]["historical"] if g["batches"] else 0
        d=g["collection_metrics"].get("test_loss",{})
        elapsed=sum(b["batch_seconds"] for b in g["batches"] if b["phase"]=="collection")
        speed=d["bulk_ess"]/elapsed if elapsed and d.get("bulk_ess") is not None else None
        report.append(f"| {name} | {g['method']} | {historic:,} | {g['collection_start']:,} | {g['collection_steps']:,} | "
                      f"{zh(d.get('rhat'),4)} | {zh(d.get('bulk_ess'),1)} | {zh(speed,2)} | {g['classification']} |")
    report += ["","每次 50 万步检查均记录原因、预算、诊断值与下一批耗时。等长比较使用连续两个 50 万步窗口。"
               "达到上限后按授权转入独立记录的后续样本，后续样本自身重新验收。上表为未合并历史轨迹的采样判定。",
               "",
               "[逐次决策](final_sampling_decisions.csv) · [全部诊断](final_sampling_diagnostics.csv) · "
               "[阶段时间](final_runtime_summary.csv) · [轨迹](figures/01_test_trajectories.png) · [R-hat](figures/02_rhat.png) · "
               "[ESS](figures/03_bulk_ess.png) · [ACF](figures/04_acf.png) · [效率](figures/05_efficiency.png) · [工作量](figures/09_runtime.png)",
               "",
               "## 理论比较与局限性","",*rows,*gains,"",
               "[详细理论对照](final_theory_comparison.md) · [研究总结](final_research_summary.md)",
               "",
               "## 可复现性","",
               f"测试 {summary['test_results']['tests_run']} 项通过。保护校验检查 {summary['historical_files_checked']} 个历史文件，变化数 0。"
               "NPZ 中同时保存已有迭代数与本轮新增步数，记录方法、权重表示、两组随机数状态及固定源哈希。"
               "源采样阶段每 10,000 步保留完整权重；目标每 1,000 步计算完整目标测试预测，并以 10,000 步区块记录预测矩及代表权重。",
               "", "[实验清单](final_experiment_manifest.json) · [执行日志](final_run_log.md) · [源配置](source_selection.json) · "
               "[断点重放核验](continuation_verification.json)",
               "", "```sh","MPLCONFIGDIR=.mpl-cache .venv/bin/python -m experiments.final_b1_report","```"]
    (ROOT/"final_simulation_report.md").write_text("\n".join(report)+"\n",encoding="utf8")
    log=["# 最终执行记录","",f"启动 {started}。全部组串行调度，每组最多四条并行 CPU 链，每 worker 单 BLAS 线程。",""]
    for name,g in groups.items():
        log.append(f"- {name}。{g['evolution_reason']}，结束新增步 {g['new_end']:,}，总状态 {g['classification']}。")
    log+=["","[逐批日志](execution.log) · [运行决策](final_sampling_decisions.csv) · [资源](final_runtime_summary.csv)"]
    (ROOT/"final_run_log.md").write_text("\n".join(log)+"\n",encoding="utf8")


if __name__=="__main__":
    reports(*generate())
