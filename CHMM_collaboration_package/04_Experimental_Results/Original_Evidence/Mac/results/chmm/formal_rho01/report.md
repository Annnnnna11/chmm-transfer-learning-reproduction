# CHMM 正式运行报告

13 小时预算起于 2026-12-10 05:30:52 HKT，计算截止 2026-12-10 17:30:52 HKT，报告截止 2026-12-10 18:30:52 HKT。

实际墙钟 7.790 小时，四链并行工作进程累计墙钟 30.411 小时。结果约占 10.844 GiB。工作进程计时为墙钟。运行使用本机 CPU、float64、各链单 BLAS 线程。

Gate 1 为 Incomplete，Gate 2 为 Incomplete，配对完成的源配置 k=0。
结束原因为 TypeError: Object of type bool is not JSON serializable。

## 采样与步长

|群组|保存的各链步数|共同 burn-in|测试损失 bulk ESS|测试损失 R-hat|测试损失 MCSE|状态|
|---|---|---:|---:|---:|---:|---|
|source|1450000, 1450000, 1450000, 1450000|6.75e+05|10.53|1.333|0.009881|Diagnostic Only|

所有观测与各链前后窗口均值见 [chain_diagnostics.csv](chain_diagnostics.csv) 和 [final_diagnostics.json](final_diagnostics.json)。不同固定源的链分别诊断。

步长对照尚未形成合格的对应时间窗口。

## 理论与模拟

|条件|观测|理论|模拟|跨源 SD|条件 MCSE|差值|状态|
|---|---|---:|---:|---:|---:|---:|---|
|0|test_loss|0.6261|—|—|—|—|Incomplete|
|0|readout_mean_sq|1.842|—|—|—|—|Incomplete|
|1|test_loss|0.6172|—|—|—|—|Incomplete|
|1|readout_mean_sq|2.042|—|—|—|—|Incomplete|
|freeze|test_loss|0.6757|—|—|—|—|Incomplete|
|freeze|readout_mean_sq|3.33|—|—|—|—|Incomplete|

- test_loss 指标使用 0 个条件，配对 k=0，MAE=—，RMSE=—。
- readout_mean_sq 指标使用 0 个条件，配对 k=0，MAE=—，RMSE=—。

理论通过 3 个条件，代表点复核最大 scaled residual 为 3.331e-16。求根与分支保留在 [theory.json](theory.json)。

本轮没有可配对的正式平衡态证据。独立理论检查与采样轨迹不足以判定论文的迁移学习结论。

## 恢复与剩余预算

各链 latest.npz 保存权重、完整诊断轨迹、采样进度、随机数状态和原始样本分片清单。续跑沿用 budget.json 的原始截止时间。

```sh
OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 MPLCONFIGDIR="$PWD/.mpl-cache" .venv/bin/python -m chmm_repro.formal --root results/chmm/formal_rho01
```

按最慢源链实测，四条源链各再运行 50000 步约需 0.26 小时墙钟。最终需求取决于 IAT 和 ESS。原计算截止后新增预算需另行确认。

实际输出见 [figures/](figures/)、[resource_usage.json](resource_usage.json) 和 [progress.jsonl（包外原始材料）](../../../../../../08_Reproducibility/omitted_sources.md#item-33)。
