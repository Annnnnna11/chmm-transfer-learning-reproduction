# CHMM 探索动力学的参数依据与数学分析

## 温度与步长的证据

|来源|核验内容|本轮用法|
|---|---|---|
|正式论文 Appendix A，p. 177301-7，(A1)–(A2)|单隐藏层、erf 激活，白高斯噪声标准差为 $\sqrt{2T\eta}$，高斯先验项乘 $T$。正文明确给源和目标网络使用 $\eta=10^{-3}$，并定义 $T=1/\beta$。该段没有单独列出源温度的数值。|代码用 `dt` 对应这里的 $\eta$，避免与 CHMM 特征相关参数 $\eta_{\mathrm{feature}}$ 混淆。|
|正式论文 Fig. 2，p. 177301-4|Fig. 2(a) 图内标 $T=0.01$，(b) 是图 (a) 的两条 $\rho$ 切片。Fig. 2(b) 图注给出 $P_s=800,P_t=200,N_0=500,D_s=D_t=300$。|该温度标注为 CHMM 图面证据，源与目标均取 $0.01$ 的明确数值证据见预印本与项目登记。|
|正式论文 Fig. 4，p. 177301-8|左图给定 $q=1,\rho=0.1$，预测目标测试损失随 $T$ 和 $\gamma$ 的变化。右图标 $T=0.01,\rho=0.1$，图注对 $\rho$ 有已登记的差异。|图 4 温度扫描属于目标预测。本轮提高源温度是独立探索。|
|arXiv v1 Appendix E，p. 25，(159)–(160)|数值实验段明确列出源和目标网络 $T=10^{-2}$、$\eta=10^{-3}$。|与正式 Fig. 2 温度标注及已确认的 $T_s=T_t=0.01$ 相符。|

见 [正式论文 PDF](https://doi.org/10.1103/PhysRevLett.134.177301)、[APS 论文页](https://journals.aps.org/prl/abstract/10.1103/PhysRevLett.134.177301)、[arXiv v1 PDF 第 25 页](https://arxiv.org/pdf/2407.07168v1#page=25) 和 实验参数登记（历史引用：`../../../docs/experiment_parameters.md`；未随本研究树分发，见根目录 docs/provenance）。参考实例继续使用原配置和已保存的 CHMM 数据。`dt` 候选与升温候选来自本轮授权。参考配置（历史引用：`../../../configs/chmm_reference.json`；未随本研究树分发，见根目录 docs/provenance）

## 连续 Gibbs 后验和离散更新

令 $\theta=(W,v)$、$L_s=\tfrac12\sum_{\mu=1}^{P_s}(f_\mu-y_\mu)^2$，先验精度矩阵 $\Lambda=\operatorname{diag}(\lambda_{s1}I,\lambda_{s2}I)$。根据 (A2)，实现使用 $U_T(\theta)=L_s(\theta)+T\theta^\top\Lambda\theta/2$。据 (A1)，令 $h=\mathrm{dt}$，得到 Euler–Maruyama 更新及其连续极限。

$$
\theta_{n+1}=\theta_n-h[\nabla L_s(\theta_n)+T\Lambda\theta_n]+\sqrt{2Th}\,\xi_n,
\qquad
d\theta_t=-\nabla U_T(\theta_t)\,dt+\sqrt{2T}\,dB_t.
$$

$$
\pi_T(\theta)\propto e^{-U_T(\theta)/T}
=\exp\!\left[-L_s(\theta)/T-\theta^\top\Lambda\theta/2\right].
$$

将 $\nabla \pi_T=-\pi_T\nabla U_T/T$ 代入 Fokker–Planck 通量 $-\pi_T\nabla U_T-T\nabla \pi_T$ 即得零。在正温度、正先验精度下密度可归一化。训练误差力 $-\nabla L_s$ 在给定状态不随 $T$ 变化，先验恢复力 $-T\Lambda\theta$ 与 $T$ 成正比，扩散的坐标方差率为 $2T$。升温削弱数据似然在平稳密度中的权重，可能促进越过某些能量障碍，也改变各区域的平衡权重。不同温度观测的 $U_T$ 包含不同系数的先验能量，因此应同时报告 $L_s$、范数与 $U_T$。若高温用作初始化，降回 $T=0.01$ 后须从该温度的演化与诊断重新开始；高温轨迹仅描述自身后验的过渡行为。见 F03/F05 公式登记（历史引用：`../../../docs/formula_registry.md`；未随本研究树分发，见根目录 docs/provenance） 与 模型实现（历史引用：`../../../chmm_repro/model.py`；未随本研究树分发，见根目录 docs/provenance）。

固定 $T$、$n$ 步到达物理时间 $t=nh$。较大的 $h$ 以更少的梯度计算到达同一物理时间，同时增大每步的确定性移动、噪声和离散化偏差。相同步数、相同物理时长、相同墙钟分别回答单步进展、连续动力学的近似程度及资源效率。相同随机种子下按更新步对齐的标准正态数仅用于配对比较，若要在不同网格上使用同一布朗路径，应聚合相应细网格增量。见 采样实现（历史引用：`../../../chmm_repro/sampling.py`；未随本研究树分发，见根目录 docs/provenance）、[Higham 的 Euler–Maruyama 数值分析](https://epubs.siam.org/doi/10.1137/S0036144500378302)。

## 曲率、稳定性与可能的慢模

在固定权重处，完整网络能量的 Hessian 可写为

$$
H_T=J^\top J+\sum_{\mu=1}^{800}(f_\mu-y_\mu)\nabla^2 f_\mu+T\Lambda,
$$

其中 $J$ 是对网络全部参数的训练预测 Jacobian。$J^\top J$ 为半正定，秩最多 800，而参考网络有 250500 个可变参数。残差乘预测 Hessian 的项可能带符号。因此存在少数大曲率训练方向与大量弱约束方向的机制，实际方向仍由完整 Hessian、路径和观测量共同决定。对向量 $u$，可从实现的全梯度计算 $H_Tu\approx[\nabla U_T(\theta+\epsilon u)-\nabla U_T(\theta-\epsilon u)]/(2\epsilon)$，检查两个差分尺度的收敛，并在代表权重位置估计谱极端。仅用 $J^\top J$ 会漏掉不定曲率，方向抽样或 Lanczos 给出的局部估计也不能提供全局稳定界。相当小的梯度范数可能出现在曲率很大的驻点附近，梯度范数和局部曲率因而需分别记录。

局部正曲率 $\kappa$ 的线性模式在 EM 下以 $1-h\kappa$ 收缩，需 $0<h\kappa<2$ 方可得到稳定二阶矩。靠近 $h\kappa=2$ 会发生符号交替、方差膨胀。负曲率方向反映该区域的梯度流本身在局部扩张，不能仅据此判定数值发散。随权重而变的最高曲率能使一个在初始权重处稳定的步长在其他位置变得不稳定。有限性与短时间稳定检查须结合能量、梯度和各层范数，并以步长减半检验偏差。见 [Higham 的线性稳定性分析](https://epubs.siam.org/doi/10.1137/S0036144500378302)。

### 四组实际权重处的曲率界

令 $X_0=X/\sqrt{N_0}$、$C=X_0X_0^\top$、$z=X_0W^\top$、$r=f-y$，定义 $A_{ij}=\phi(z_{ij})/\sqrt{N_1}$、$B_{ij}=v_j\phi'(z_{ij})/\sqrt{N_1}$，其中 $\phi=\operatorname{erf}$。整网 Jacobian 的训练空间 Gram 矩阵为 $JJ^\top=AA^\top+C\odot(BB^\top)$。残差 Hessian 按神经元分块。第 $j$ 块的隐藏子块范数有上界 $b_j=\|C\|_2\max_i|r_i v_j\phi''(z_{ij})|/\sqrt{N_1}$，交叉块为向量 $c_j=X_0^\top(r\odot\phi'(z_{:j}))/\sqrt{N_1}$。因读出–读出子块为零，该对称块的算子范数不超过 $(b_j+\sqrt{b_j^2+4\|c_j\|^2})/2$。取各块最大值 $B_R$ 即得 $\lambda_{\max}(H_T)$ 的区间 $[\lambda_{\max}(JJ^\top)-B_R+T\lambda_{\min}(\Lambda),\,\lambda_{\max}(JJ^\top)+B_R+T\lambda_{\max}(\Lambda)]$。

对完整 Hessian 的解析矩阵向量乘积，沿估计方向与 $\epsilon=10^{-4},10^{-5}$ 的整网梯度中心差分核对，相对差不超过 $1.05\times10^{-11}$。设 $\mu$ 为该单位方向的 Rayleigh 商，$s=\|H_Tu-\mu u\|$，$b$ 为 $H_T$ 第二大特征值的上界。Weyl 不等式给出 $b\le 48.59$ 的取值，四个权重处均有 $\mu>b$。由谱分解可得 $\mu\le\lambda_{\max}(H_T)\le\mu+s^2/(\mu-b)$。四个 $s$ 都低于 $4.3\times10^{-10}$，故下表的有效数字可用于局部稳定判断。

|145 万步状态|能量梯度范数|$\lambda_{\max}(JJ^\top)$|$\lambda_{\max}(H_T)$|$0.005\lambda_{\max}(H_T)$|
|---|---:|---:|---:|---:|
|源链 0|7.025|376.121|376.185|1.881|
|源链 1|6.104|367.279|367.357|1.837|
|源链 2|6.023|352.420|352.543|1.763|
|源链 3|5.942|355.352|355.435|1.777|

步长 0.01 在四个状态的 $h\lambda_{\max}$ 为 3.525–3.762，超过局部线性正曲率稳定上限。步长 0.005 局部满足正模稳定条件，最硬方向的更新系数为负且接近 −1。套用局部二次模型公式，该方向的离散化方差膨胀因子约为 8.43–16.80，体现该步长的精度风险。步长 0.002 的 $h\lambda_{\max}$ 为 0.705–0.752，原步长 0.001 为 0.353–0.376。局部正曲率稳定只约束这些位置的硬模，先验主导的软模仍可能长期相关。较大步长的全局稳定性或采样偏差须结合对应轨迹与解析对照判断。[计算入口](../../../../experiments/historical_checkpoint_curvature_bound.py)、[原始谱界与输入哈希](checkpoint_curvature_bound.json)

## 高斯先验与固定特征的解析对照

只有高斯先验时，单坐标为 Ornstein–Uhlenbeck 过程。若 $a=T\lambda$、初值 $X_0=x_0$，则 $E[X_t\mid x_0]=e^{-at}x_0$，$\operatorname{Var}(X_t\mid x_0)=\lambda^{-1}(1-e^{-2at})$。平稳方差为 $1/\lambda$，$X$ 的平稳 ACF 为 $e^{-at}$，中心化 $X^2$ 的 ACF 为 $e^{-2at}$。$T=0.01,\lambda=1$ 时，这两个观测量的指数松弛时间分别是 100 和 50 物理时间单位。在 $T=0.05,0.1,0.2$ 时，相应时间为 20/10、10/5、5/2.5。此处先验平稳分布与 $T$ 无关，是 $L_s=0$ 的特殊情形。

对一般正曲率的二次势，置 $q=1-h\kappa$。EM 的平稳 AR(1) 方差和线性观测的积分自相关时间可从几何级数求得。

$$
\operatorname{Var}_{h}(X)=\frac{2Th}{1-q^2}=\frac{T}{\kappa}\frac{1}{1-h\kappa/2},
\qquad \tau_{\mathrm{int,step}}=1+2\sum_{k\ge 1}q^k=\frac{1+q}{1-q}.
$$

对中心化平方观测，公式中的 $q$ 替为 $q^2$。在 $T\lambda=0.01$ 的纯先验线性观测上，$h=0.001$ 的 $\tau_{\mathrm{int,step}}=199999$，$h=0.01$ 时为 19999，对应约 200 物理时间单位。候选步长对纯先验平稳方差的相对上偏为 $1/(1-0.01h/2)-1$，在 $h=0.001,0.002,0.005,0.01$ 时约为 0.0005%、0.001%、0.0025%、0.005%。完整网络局部存在比纯先验大得多的曲率方向，且可能经历非线性和跨区域转换，纯先验结果不能用作网络混合时间或步长的验收依据。

固定某一真实源权重 $W$ 后，令 $A=\operatorname{erf}(XW^\top/\sqrt{N_0})/\sqrt{N_1}$，则读出条件能量的曲率矩阵为 $H=A^\top A+T\lambda_{s2}I$。连续 Gibbs 的均值和协方差为 $m=H^{-1}A^\top y$、$S=T H^{-1}$。若 $H=Q\operatorname{diag}(\kappa_i)Q^\top$ 且全部 $h\kappa_i<2$，EM 平稳均值仍为 $m$，协方差为 $S_h=Q\operatorname{diag}[T/(\kappa_i(1-h\kappa_i/2))]Q^\top$。对测试特征矩阵 $A_\star$，样本数为 $P_\star$，两者的半 MSE 差为 $\operatorname{tr}(A_\star(S_h-S)A_\star^\top)/(2P_\star)$，读出平均平方差为 $\operatorname{tr}(S_h-S)/N_1$。已知的离散平稳参考可区分步长偏差与随机采样误差。这个条件高斯对照仅检验对应的固定特征动力学，完整源网络仍需独立同物理时间的步长对照和稳态验收。见 F27 公式登记（历史引用：`../../../docs/formula_registry.md`；未随本研究树分发，见根目录 docs/provenance） 和 预先约定的验收标准（历史引用：`../../../docs/acceptance_criteria.md`；未随本研究树分发，见根目录 docs/provenance）。

## 历史正式轨迹的读数

四条已保存源链各 1,450,000 步。在迁移审计使用的 700,000 步共同截断后，共同比较窗口的物理时间为 700–1450。读取正式存档得到以下诊断。源测试损失使用参考实例保存的 256 个源任务留出样本，目标测试集的样本数为 10000。IAT 已按每千步一条记录及 $h=0.001$ 换算至物理时间。

|观测量|Rank/folded split $\widehat R$|Bulk ESS|Raw IAT 物理时间|MCSE|
|---|---:|---:|---:|---:|
|训练半平方和|1.010|443.03|6.78|0.01175|
|源测试半 MSE|1.328|10.67|288.60|0.00987|
|Gibbs 能量|1.193|18.48|169.93|0.98017|
|隐藏层平方范数|1.180|20.45|152.96|182.70412|
|读出层平均平方范数|1.369|9.61|311.01|0.03452|

四条源链测试损失前半窗均值约为 0.6312、0.6047、0.6210、0.6104，后半窗为 0.6128、0.6079、0.6601、0.5858。训练损失与各层范数及测试预测混合在不同时间尺度上，单看训练损失会漏掉后两者。从 $n$ 步可算物理时间，而在多链尚未稳定的情况下 IAT、ESS、MCSE 属诊断性读数，不能作为可靠的平衡态样本误差或剩余用时的线性外推。正式报告的另一次估计采用了 675,000 步窗口，故略有差异。见 [迁移审计](../../../01_reference_reproduction/results/formal_rho01/migration_audit.json) 与 [正式报告](../../../01_reference_reproduction/results/formal_rho01/report.md)。

## 探索统计的解读

对达到近似平稳的观测 $g$，记录间隔 $m$ 步时，$\tau_{\mathrm{int}}=1+2\sum_{k\ge 1}\rho_g(k)$ 的单位是记录次数，换算到物理时间应乘 $mh$。若 IAT 可估，均值的 $\mathrm{ESS}\approx N/\tau_{\mathrm{int}}$，$\mathrm{MCSE}\approx s_g/\sqrt{\mathrm{ESS}_{\text{raw}}}$；rank-normalized bulk ESS 与 raw ESS 分别服务于中心混合与均值误差。单位墙钟 ESS 另受观测计算、线程和并发影响。单条链或混合温度、步长的链组无法提供有意义的多链 $\widehat R$。短窗长于主要自相关尺度、不同初始状态逐步同意且前后窗口稳定，才适合对 ESS/s 和 MCSE 作定量解释。交叉越障、不同观测的慢模、步长引入的误差需要各自的证据。见 [Vehtari 等关于 rank-normalized split R-hat 与 ESS 的分析](https://arxiv.org/abs/1903.08008) 和 项目诊断实现（历史引用：`../../../chmm_repro/diagnostics.py`；未随本研究树分发，见根目录 docs/provenance）。
