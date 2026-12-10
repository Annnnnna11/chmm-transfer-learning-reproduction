# CHMM 局部复现实施规范

依据 [本轮授权](local_reproduction_request.md) 与 [准备验收](preparation_report.md)，执行范围为 Appendix A4–A7 的 CHMM、Eq. (1) 与 A1–A2 的 Langevin、正文 Eq. (1)–(6) 和 SM 的单隐藏层理论。Figure 2(b) 提供对照方式。完整论文的参数、扩展和风险记录留档。R05 匹配先验对照及正式大规模采样在本轮运行范围之外。

实现顺序为环境和数据 → Gibbs 模型与更新 → 理论和模拟两条路径 → 自动测试、smoke test 和 microbenchmark → 最小正式方案交接。两条计算路径通过同一个 NPZ 文件与 SHA-256 对齐。两边各自计算可观测量，源理论解与源网络样本也分别产生。诊断配置以小数据和短链验证实现接口，始终适用原诊断阈值。参考配置保留已确认的论文规模，生成数据和短时测量获得授权。

|链路|公式与修正|实现|验收|
|---|---|---|---|
|CHMM 固定实例 → 两路线|F22–F24，C11|data.py|分布与列替换统计、两端、独立 latent、同一数据哈希|
|网络 → Gibbs → Euler–Maruyama|F01–F06，C01/C02/C04|model.py、sampling.py|独立有限差分、噪声系数、源固定、恢复状态一致|
|固定特征条件后验|F27，R13|model.py、experiments.py|精确高斯矩、有限步长与 Gibbs 两种目标、实际采样比较|
|Gram → 耦合核 → 驻点 → 观测|F08–F20/F26、C05–C10|theory.py|PSD、驻点有限差分、解析端点、双向与多初值、SM (70) 对照|
|条件后验与误差统计|F06/F07、R09|diagnostics.py、experiments.py|固定源内诊断、跨源 SD、条件 MCSE、独立数据层级|
|执行与图像|R08/R09/R11/R12|__main__.py、plots.py|输出原始值和失败记录、预算实测、从存档重绘|

## 随机过程与代码约定

状态为 $\Theta=(W,v)$，$W\in\mathbb R^{h\times N_0}$、$v\in\mathbb R^h$。源与无耦合目标从对应高斯先验独立初始化。有限正耦合目标从固定源第一层初始化，读出层从自己的先验初始化。冻结状态只包含可变的读出层，预测使用原样保存的源第一层。

训练损失 $L=\|y-\operatorname{erf}(XW^\top/\sqrt{N_0})v/\sqrt h\|^2/2$。源能量 $U_s=L_s+T_s(\lambda_{s1}\|W_s\|^2+\lambda_{s2}\|v_s\|^2)/2$，目标能量还含 $T_t\gamma\|W_t-W_s\|^2/2$。条件 Gibbs 后验密度与 $e^{-U_t/T_t}$ 成比例。源后验独立于目标数据及 $\gamma$。冻结条件下，第一层相关能量为常数，采样仅更新 $v$。

连续过程 $d\Theta=-\nabla U\,dt+\sqrt{2T}\,dB$，各可变坐标用独立标准布朗运动。Fokker–Planck 通量为 $-p\nabla U-T\nabla p$。在平滑、可归一化且无穷远无边界通量的条件下，令 $p\propto e^{-U/T}$ 即得到零通量。平稳性描述从该分布出发的保持性。收敛性涉及任意初始分布趋近目标。遍历性涉及长期路径平均与分布平均的对应。有限时间混合质量由多条链及不同观测量分别检查。

离散条件转移的均值为 $\Theta-\Delta t\nabla U$，协方差为 $2T\Delta t I$。每步使用独立 Gaussian 增量。冻结读出层为线性递推，令 $H=\beta A^\top A+\lambda_2 I$。若 $M=I-\Delta t T H$ 的谱半径小于1，离散链的协方差满足 $S=MSM^\top+2T\Delta t I$。在 $H$ 特征方向，其相对 Gibbs 方差多一个 $1/(1-\Delta t T H_i/2)$ 因子。本轮用明确隔离的固定特征试验评估这一误差，普通非线性链以相当物理时间步长对照和 R09 诊断为准。
