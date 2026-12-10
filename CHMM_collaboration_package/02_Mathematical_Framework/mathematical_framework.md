# 数学框架与来源边界

原论文模型与理论：正式正文Eq.(1)–(6)、Appendix A、SM；内部逐式出处、维度和修正见 Research_Documents/formula_registry.md、formula_corrections.md。以下是导航摘要，不替代登记表。

## 数据与学生网络（原模型及明确的实现约定）
潜变量 $c\sim\mathcal N(0,I_D)$，$F\in\mathbb R^{N_0\times D}$，输入与标签为
$$x=\operatorname{ReLU}(Fc/\sqrt D),\quad y=\operatorname{sign}(c^T\theta/\sqrt D).$$
替换前 $\lfloor\rho D\rfloor$ 个特征列；未替换部分按 $\eta F_s+\sqrt{1-\eta^2}\Xi$ 相关，教师 $\theta_t=q\theta_s+\sqrt{1-q^2}\xi$。训练及测试latent独立，目标生成矩阵与教师共用。
$$f_\Theta(x)=\frac1{\sqrt{N_1}}\sum_i v_i\operatorname{erf}(w_i^Tx/\sqrt{N_0}),\quad L=\tfrac12\sum_\mu(y_\mu-f_\Theta(x_\mu))^2.$$
比例参数 $\alpha_s=P_s/N_1,\alpha_t=P_t/N_1$。B1为40/10样本、宽度100，alpha为0.4/0.1，与800/200、宽度2000相同；输入和潜在维度仍500/300，故不是全尺寸同比缩小。

## Gibbs与离散动力学（原理论、经独立核验的归一化）
$$p_s(W_s,v_s\mid D_s)\propto e^{-L_s/T_s-\lambda_{s1}\|W_s\|^2/2-\lambda_{s2}\|v_s\|^2/2}.$$
源后验不依赖目标数据。固定源条件下
$$p_t(W,v\mid D_t,W_s)\propto\exp[-L_t/T_t-\lambda_{t1}\|W\|^2/2-\lambda_{t2}\|v\|^2/2-\gamma\|W-W_s\|^2/2].$$
能量 $U_t=L_t+T_t[\lambda_{t1}\|W\|^2+\lambda_{t2}\|v\|^2+\gamma\|W-W_s\|^2]/2$，
$$d\Theta=-\nabla U\,dt+\sqrt{2T}\,dB,\qquad\Theta_{n+1}=\Theta_n-h\nabla U(\Theta_n)+\sqrt{2Th}\xi_n.$$
Euler存在离散偏差；训练损失用求和，测试用每样本半平方损失。

## 理论计算（原论文、独立修正式见登记）
Gram $C=XX^T/N_0$。联合高斯预激活协方差为$C_{ij}$时，
$$K_{ij}=\frac2\pi\arcsin\frac{2C_{ij}}{\sqrt{(1+2C_{ii})(1+2C_{jj})}}.$$
耦合Gaussian协方差生成$K_s,K_t,K_{st},K_{tt}$，源作用量先求驻点，再对迁移作用量六变量求$\nabla S=0$，并非普通最小化。完整作用量、六方程、核重整化和预测均值/方差见F08–F20、F26及formula_to_algorithm.md；保留原式与修正依据。
$$\epsilon=\frac1{2P_\tau}\sum_a[(y_a-m_a)^2+V_{aa}],\qquad G(\gamma)=\epsilon(0)-\epsilon(\gamma).$$
正收益表示改善；原文部分相图采用相反符号的损失差，不混用。

## F27固定特征条件Gaussian（本项目独立补充推导）
令设计矩阵$A_{\mu i}=\operatorname{erf}(x_\mu^Tw_i/\sqrt{N_0})/\sqrt{N_1}$。
$$H=\beta A^TA+\lambda_2 I,\quad\Sigma_v=H^{-1},\quad\mu_v=\beta H^{-1}A^Ty.$$
实际用分解与solve，不显式求逆。测试设计矩阵$A_*$给出$m=A_*\mu_v,V=A_*\Sigma_vA_*^T$。它只验证固定源特征的条件后验，不验证源总体采样。

## 正交分解与OU（本项目独立分析及辅助方法）
$Q,U$分别张成训练输入行空间与其正交补，$W=AQ^T+BU^T$，$XU=0$。训练损失只依赖$(A,v)$。固定源时，正交块独立Gaussian，精度$k=\lambda_1+\gamma$，中心$M=\gamma W_sU/k$，源情形$\gamma=0$。
$$dB=-Tk(B-M)dt+\sqrt{2T}\,d\mathcal B,\quad B'=M+e^{-Tkh}(B-M)+\sqrt{(1-e^{-2Tkh})/k}\xi.$$
B方法保留OU时间相关；C在观测时直接取$B=M+\xi/\sqrt k$。C改变完整轨迹时间相关结构，active部分仍Euler并有离散偏差。完整推导见orthogonal_ou_derivation.md。C不是原论文原始动力学，也不能自动改善读出层。

## 诊断及误差分解
$IAT=1+2\sum_{l\ge1}\rho_l$，$ESS\approx MN/IAT$，$MCSE\approx s/\sqrt{ESS}$；实现采用截断、rank-normalized bulk ESS，不能用简单公式替代实际计算。split R-hat比较分裂链间和链内方差，使用rank/folded处理，取相应最大值；tail ESS仅在已有文件提供时保留。门槛包括R-hat≤1.01、ESS≥400及漂移/MCSE等检查，单观测量通过不等于整组通过。

全方差分解为条件方差的源平均加条件均值的跨源方差。汇总损失拆成总体预测均值half-MSE、条件预测方差一半及跨源预测方差一半。最终CSV这三项已经按损失贡献缩放，不应再次除2；有限源数量的经验分解与无偏总体估计并非同义。
