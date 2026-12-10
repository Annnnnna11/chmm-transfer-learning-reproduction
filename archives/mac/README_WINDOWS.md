# CHMM Windows / WSL 迁移指南

通过 RustDesk 把 `CHMM_Windows_Code.zip`、`CHMM_Windows_Experiment_State.zip` 及各自的 `.zip.sha256` 文件传到 Windows。两个 ZIP64 包都从项目相对路径开始。用支持 ZIP64 的工具把两包解压到**同一个项目根目录**，最终该目录内应同时存在 `chmm_repro/`、`configs/`、`results/chmm/formal_rho01/`。不要分别套一层目录。文件系统应支持超过 4 GiB 的单文件。状态包约 11.72 GB，解压前为 ZIP、解压副本和未来新 checkpoint 留足空间。保留 Mac 上的原始数据。

## 校验

Windows PowerShell 在两个 ZIP 所在目录执行：

```powershell
foreach ($z in 'CHMM_Windows_Code.zip', 'CHMM_Windows_Experiment_State.zip') {
    $want = ((Get-Content ("${z}.sha256") -Raw).Trim() -split '\s+')[0]
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $z).Hash -ne $want) { throw "SHA-256 mismatch: $z" }
}
```

WSL 在两个 ZIP 所在目录执行：

```sh
sha256sum -c CHMM_Windows_Code.zip.sha256 CHMM_Windows_Experiment_State.zip.sha256
```

在解压后的项目根目录配置环境后运行 `tools/verify_migration.py` 来逐文件核对内容。校验清单描述的是传输快照。正式续跑会新增分片及更新状态，完成初次核验后应保留原 ZIP 作为历史快照。

## Windows 原生 Python

准备 64 位 Python 3.12 和 Windows Python Launcher。打开项目根目录。各入口只使用独立虚拟环境和 CPU。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup_windows.ps1
.\.venv\Scripts\python.exe -X utf8 tools/verify_migration.py
.\.venv\Scripts\python.exe -X utf8 -m chmm_repro.migration
.\.venv\Scripts\python.exe -X utf8 -m chmm_repro.migration_benchmark --output migration_windows.json
```

## WSL Ubuntu

准备 Python 3.12 与对应 venv 模块。建议把两包解压到 WSL 自己的 Linux 文件系统（如 `~/chmm`），以免大量小分片的 I/O 受跨文件系统开销影响。同一个目录若切换操作系统，重建对应平台的 `.venv` 或使用另一份解压目录。

```sh
bash setup_wsl.sh
.venv/bin/python tools/verify_migration.py
.venv/bin/python -m chmm_repro.migration
.venv/bin/python -m chmm_repro.migration_benchmark --output migration_wsl.json
```

Microbenchmark 测 1/4 进程及每进程 1/2 BLAS 线程、目标及冻结更新、理论求解、临时 checkpoint I/O 和各工作进程峰值内存。对比四链每链增加 50000 步的墙钟与 Mac 实测约 0.26 小时。项目使用 NumPy/SciPy 的 float64 CPU 后端，GPU 加速需要另立实现方案。Win/WSL 测试需在目标机器执行。恢复核验额外可用 `-m chmm_repro.migration --full` 检查所有 NPZ 样本数组。恢复测试只在临时目录执行两步。

## 正式续跑命令

在 Mac 运行已经停止且目标机器核验通过后，仅在一个环境启动。下面的 6 小时为**示例预算**，含 1 小时报告预留，需替换为用户实际授权的值。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\resume_windows.ps1 -TotalHours 6 -BlasThreads 1
```

```sh
CHMM_BLAS_THREADS=1 bash resume_wsl.sh --new-total-hours 6
```

也可择一使用 Windows 的 `-ComputeDeadline` 或 WSL 的 `--new-compute-deadline` 指定带 UTC 偏移的未来 ISO-8601 **计算截止时间**，程序在其后额外预留 1 小时用于报告。若同一次续跑中途停止，省略新预算参数则沿用现有截止时间。只有明确传入新预算参数才创建新的预算记录。原始 `budget.json` 与实验 manifest 继续保留。当前执行状态记录在 `results/chmm/formal_rho01/status.json`。

## 兼容性与待办

用现有 `latest.npz` 及其引用的分片继续运行。正式 checkpoint 的身份与 NumPy 2.5.4、原始数据及签名源码一致。不要让 Git 或编辑器改写签名文件的换行符。旧日志及环境描述中的 Mac 绝对路径是历史记录，恢复没有引用它们。不同架构、BLAS 后端和线程配置可有浮点舍入差异。核验要求是状态可读、精确恢复已保存的权重和 PCG64 状态，并验证目标环境后续的数值行为。建议避免同步软件或杀毒软件长时间锁住 checkpoint 文件。跨平台的一次原子替换若因共享冲突失败，保留旧的已提交 checkpoint，解除占用后按同一预算恢复。

当前四条源链均到 1450000 步，仍需通过 Gate 1。先完成源诊断，再进行固定源 γ=1、半步长验证。通过后才执行 Gate 2。已完成的三点独立理论保留。冻结趋势偏差继续排查冻结极限、核矩阵、归一化、鞍点分支、数据实例与 R06 省略项，不通过调参逼近论文。

本地锁定环境为 Python 3.12.16、NumPy 2.5.4、SciPy 1.18.1、Matplotlib 3.11.2，全部依赖见 `requirements.txt`。安装使用目标平台 wheel。[NumPy 发布文件](https://pypi.org/project/numpy/2.5.4/#files) · [SciPy 发布文件](https://pypi.org/project/scipy/1.18.1/#files)
