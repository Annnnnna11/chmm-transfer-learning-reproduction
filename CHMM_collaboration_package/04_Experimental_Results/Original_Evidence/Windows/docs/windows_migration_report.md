# Windows / WSL 迁移核验

源链异常发生在保存诊断时。共同 burn-in 为 700000 步时，train_loss.accepted 为 numpy.bool_，其类型名显示为 bool。统一 JSON 编码器将 NumPy 布尔、整数、浮点及数组转换为对应 JSON 类型，拒绝 NaN、Infinity 和未知类型。回归确认无效值不会覆盖既有 JSON。状态进度日志也使用同一编码器。

全部四个正式 latest.npz 的步数为 1450000，权重均为有限 float64，PCG64 状态可加载，轨迹各 1451 行。2219 个分片的全部权重载荷和顺序均已读验，各链包含 1450 份每千步的归档样本，包含 burn-in。核对配置、数据、模块及 NPZ 身份签名，未发现恢复依赖的绝对路径。使用正式链 0 的临时副本，将两步连续运行与一步、落盘、重开后再一步比较，权重、轨迹和 RNG 位级相同。正式文件未被改写，也未重跑先前步数。原版诊断 JSON 与最新重算的状态分别存放。重新评价无需重新计算先前采样。当前共同窗口中，测试损失 R-hat=1.328、bulk ESS=10.67，读出均方 R-hat=1.369、bulk ESS=9.61。Gate 1 未通过，Gate 2 未启动。

Mac 上 17 项测试通过。独立运行的 spawn Microbenchmark、目标和冻结分支、理论求解及 checkpoint I/O 均已短测。现有不可变 manifest 验证成功。Windows 原生锁分支及实际 Win/WSL 运行有待目标机验证。恢复保持数学模型、全精度、R-hat 与 ESS 阈值和门控。配置可选择 BLAS 线程，未更换科学计算框架。

代码包包括源码、配置、测试、工具、公式与算法文档、R01–R13、参考文献和双平台脚本。状态包包括参考 CHMM 数据、Mac 实测 benchmark、正式日志与历史预算、全部四链 checkpoint 和分片、理论预测、数据统计及历史 pilot。两包内部各有逐文件 SHA-256，另有各自整包 SHA-256 文件。原始 Mac 结果保留。下一阶段步骤见 [Windows / WSL 指南（包外原始材料）](../../../../08_Reproducibility/omitted_sources.md#item-34)，冻结理论差异仍列为独立排查。
