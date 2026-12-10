# B1 训练子空间、正交 OU 与 Gibbs 刷新

## 输入分解与梯度

设训练输入矩阵 $X\in\mathbb R^{P\times N_0}$ 的数值秩为 $r$。完整 SVD 的前 $r$ 个右奇异向量组成 $Q\in\mathbb R^{N_0\times r}$，余下向量组成 $U$。定义 $P_{\parallel}=QQ^\top$、$P_\perp=UU^\top$。两者对称且幂等，$Q^\top U=0$，和为 $I$。以行存储隐藏权重 $W$，坐标 $A=WQ$、$B=WU$，则 $W=AQ^\top+BU^\top$。

由于 $XU=0$，训练预激活为 $XW^\top/\sqrt{N_0}=(XQ)A^\top/\sqrt{N_0}$。后续 erf 和读出都仅涉及 $A,v$，所以 $L(W,v)=L(AQ^\top,v)$。同样，$\nabla_W L$ 在训练输入张成空间内，$\nabla_A L=(\nabla_W L)Q$。实现复用原计算器，将输入设为 $XQ\sqrt{r/N_0}$，抵消其内部按输入列数 $r$ 的归一化。训练及测试的能量和预测仍按原 $N_0=500$ 定义。B1 源、目标的实测秩分别为 40、10，因此每个隐藏单元分别有 460、490 个正交坐标。目标生成机制及测试数据均沿用原实例。目标的训练投影单独计算。

## 后验因子分解

一般地令 $\lambda$ 为第一层的精度，有限 $\gamma$ 时令源隐藏层 $W_s$ 固定，$A_s=W_sQ,\ B_s=W_sU$。源和无迁移取 $\gamma=0$，对应式中所有源项消失。势能为
$$
E=L(A,v)+\frac{T}{2}\left[\lambda(\|A\|^2+\|B\|^2)+\lambda_2\|v\|^2+
\gamma(\|A-A_s\|^2+\|B-B_s\|^2)\right].
$$
正交坐标变换的 Jacobian 绝对值为 1，因此 Gibbs 密度正比于 $e^{-E/T}$，在 $(A,v)$ 与 $B$ 间严格分解。配方给出 $k=\lambda+\gamma$ 和 $M=\gamma B_s/k$，从而
$$
B\mid W_s\ \sim\ \mathcal N(M,k^{-1}I).
$$
在原坐标下，每个正交权重行均值为 $\gamma W_sP_\perp/k$，协方差为 $P_\perp/k$，它在正交子空间内等于 $k^{-1}I_\perp$。不应给平行方向加入这一解析噪声。源后验由源训练数据单独定义，固定 $W_s$ 的计算仅作用于目标条件后验。本轮 $\gamma=1$ 使用未验收的历史 200 万步源端点，因而仅是给定源的条件实验。

## 精确 OU、独立刷新及 Euler 偏差

全空间各向同性 Brownian 噪声在正交变换后分成独立的两块。正交坐标满足 $dB=-Tk(B-M)dt+\sqrt{2T}\,d\mathcal B_t$。用积分因子解得
$$ B(t+h)=M+e^{-Tkh}(B(t)-M)+\sqrt{(1-e^{-2Tkh})/k}\,\xi. $$
精确步进的转移核保留 $\mathcal N(M,k^{-1}I)$。在平稳时，中心化坐标滞后 $\ell$ 的相关为 $\rho^{\ell}$，其中 $\rho=e^{-Tkh}$。零均值平方范数为 $\rho^{2\ell}$。若均值非零，未中心化范数的自协方差为 $2d k^{-2}\rho^{2\ell}+4\|M\|^2 k^{-1}\rho^\ell$，其中 $d$ 是正交坐标总数。B1 无迁移正交平方范数的连续物理 IAT 约 100，中心化坐标约 200。耦合 $\gamma=1$ 时中心化平方范数和坐标分别约 50 和 100。记录间隔为 1 个物理时间单位，实际离散记录 IAT 按其滞后几何级数换算。

原始跨一步 Euler 正交转移的系数为 $1-Tkh$，稳定时平稳方差为 $[k(1-Tkh/2)]^{-1}$。按本轮 $h=.001$，$k=1,2$ 的相对方差偏差约为 $5.0\times10^{-6}$ 和 $1.0\times10^{-5}$。Method B 精确推进该分量，去掉这项偏差，仍保留 OU 的物理慢相关。Method C 在需要完整权重或测试预测的时刻直接重抽 $B=M+\xi/\sqrt{k}$。由于 active 更新与 $B$ 独立，记录间的正交样本独立，且每次与当次 active 状态具有正确的因子结构。两个记录之间无需生成正交随机量。C 的步数乘 $h$ 仅表示 active Euler 的物理时间，连续 OU 的完整时间路径另由 B 表示。

## 方法的共同限制

A 使用既有完整 Euler–Maruyama。B 与 C 在 $(A,v)$ 上仍使用它的边际更新，因正交 Gaussian 创新投影后仍各向同性，三种方法在精确算术下沿用同一 active 转移律。若 active Euler 的离散不变分布记为 $\pi_h^{\mathrm{act}}$，B/C 相应保留 $\pi_h^{\mathrm{act}}\otimes\mathcal N(M,k^{-1}I)$。只有连续 active 核或其他经批准的无偏 active 采样器才能把这一结论提升到完整连续 Gibbs 后验。本轮既保留 Gibbs 目标结构，也保留 active 数值离散误差。C 不会从机制上改善平行或读出分量的单位步数混合，只能通过更便宜的步进增加等时间推进量，并改进受正交噪声主导的观测。

冻结网络已有 F27 条件 Gaussian 读出验证。正交刷新不用于已冻结的隐藏层，本轮不重跑冻结分支。[原始能量与 F27](../04_Experimental_Results/Original_Evidence/Mac/docs/formula_registry.md) · [B1 历史](../04_Experimental_Results/Original_Evidence/Mac/results/chmm/B1_formal/B1_full_simulation_report.md) · [新增实测正确性记录](../04_Experimental_Results/Original_Evidence/Mac/results/chmm/slow_mixing/slow_mixing_validation_tests.json)

