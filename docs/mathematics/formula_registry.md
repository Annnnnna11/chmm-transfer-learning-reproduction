# Formula Registry：核验后的计算规范

日期：2026-12-10。正文为本地正式版 9 页，SM 为正式补充材料 15 页。以下编号取代旧准备报告的分组编号；引用 `SM (k)` 均指正式 SM。原文定位及差异见 [修正日志](formula_corrections.md)，算法字段见 [Formula-to-Algorithm Specification](formula_to_algorithm.md)。

“已核验”指在注明的假设下完成维度、代数或小规模交叉检查，不表示 replica symmetry、Gaussian equivalence 已被严格证明，也不表示已经完成神经网络实验。

## 统一符号、维度与假设

`X_a ∈ R^(P_a×d)`，每行一个样本；`y_a ∈ R^P_a`；`d=N0` 为网络实际输入维度，投影后 `d=D`；`h=N1`。`W_a ∈ R^(h×d)`，`v_a ∈ R^h`，不含 bias。下标 `a=s,t,τ` 表示源、目标训练、目标测试。温度 `T_a=1/β_a>0`，先验精度 `λ_a,l>0`，`γ≥0` 只耦合隐藏层。所有理论计算使用 float64。

`C_s,C_t,C_τ` 为各自方阵，`C_st` 为 `Ps×Pt`，测试交叉块依此类推。`I` 为单位阵，`1` 为全一向量，不能混用。范数对矩阵是 Frobenius 范数。

除明确列出的原式差异外，Original Expression 与 Verified Expression 采用同一数学式；数值验证不等于科学实验成功。

每项的 Input、Output、Pseudocode、Numerical Method、Boundary Conditions 与 Verification Method 由其 Algorithm ID 在算法文档中唯一确定。纯定义/中间推导不单独生成函数。

## F01–F07：模型、概率与观测定义

### F01 网络前向（B3；依赖：数据规范）

含义：输入经宽度归一化的隐藏层和读出层产生一个实数，分类任务依然采用平方损失。

- Original Reference / Expression：SM (1) 写 `φ=Σ_k v_k erf(Σ_i W_ki x_i)/√h`；SM (12)、(14) 明确包含输入 `1/√d`。
- Verified Expression：`H=X Wᵀ/√d`，`A=erf(H)`，`φ=A v/√h`。
- Dimensions：`H,A:P×h`，`φ:P`。
- Assumptions：标准 erf（不是 erf(z/√2)），无 bias。
- Purpose：训练、预测及核归一化共同基准。
- Verification Status：按 SM (12) 修正简写；输入先验方差 `Var(H_μk)=||x_μ||²/(d λ_1)`；数值/核检验见 validation。
- Correction Notes：C01。不得同时把 W 方差再除以 d。

### F02 损失与先验（B2/B4；依赖 F01）

含义：数据项为所有训练样本的半平方和，先验精度独立于温度。

- Original：SM (2)、(4)；正文 (1)、(2) 的先验省写了 `1/2`。
- Verified：`L_a=||y_a-φ_a||²/2`；`p0(W,v) ∝ exp[-λ_a,1 ||W||²/2-λ_a,2 ||v||²/2]`。
- Variables / Dimensions：L 标量，初始化各权重独立 `N(0,1/λ_a,l)`。
- Assumptions：训练不取样本平均；若调用 mean loss，必须乘 P 回到此定义。
- Purpose：确保 β、λ、γ 与 SM 对齐。
- Status：已核验，C02。

### F03 Quenched Gibbs 与 partition（理论定义；依赖 F02）

含义：先固定源后验，再在每个源样本条件下归一化目标后验；目标不能重加权源样本。

- Original：正文 (1)–(3)，SM (3)–(7)。
- Verified：`p_s(θ_s)=Z_s^-1 exp[-β_s L_s-λ_s,1||W_s||²/2-λ_s,2||v_s||²/2]`；`p_t(θ_t|W_s)=Z_t(W_s)^-1 exp[-β_t L_t-λ_t,1||W_t||²/2-λ_t,2||v_t||²/2-γ||W_t-W_s||²/2]`；`f=E_s log Z_t/h`。
- Replica：`log Z_t=lim_(n→0) ∂_n Z_t^n`，`Z_n=∫dθ_s e^-U_s ∏_(a=1)^n ∫dθ_a e^-U_t(θ_a|W_s)`；`f=lim ∂_n Z_n/(h Z_s)`。
- Dimensions：partition、f 标量；replica 是解析延拓工具。
- Assumptions：未归一化 Gaussian prior 的约定用于 λ 导数；若改用归一化 prior，须恢复归一化常数的导数。
- Status：定义核验；replica 延拓与 RS 的适用性是理论假设。

### F04 观测量导数（理论定义；依赖 F03）

含义：Gibbs 指数中参数前的负号决定导数符号。

- Original：SM (8)–(10) 及其后测试误差定义。
- Verified：`E L_t/Pt=-(h/Pt)∂_βt f`；`E||v_t||²=-2h ∂_λt,2 f`；`E||W_t-W_s||²=-2h ∂_γ f`；测试半 MSE `eτ=-(h/Pτ)∂_βτ f|0`。
- Dimensions：损失/范数均标量；训练 L 是和，e 是平均。
- Assumptions：源后验参数固定；γ 导数需要完整 f，不能对删去 γ 相关常数的作用量求导。
- Status：已核验，C03、C09。

### F05 Langevin 能量与更新（B4/B5；依赖 F02–F03）

含义：噪声 `√(2Tdt)` 对应不变密度 `exp(-E/T)`。

- Original：Appendix A (A1)、(A2)；(A2) 没有列目标 coupling。
- Verified：`E_s=L_s+T_s(λ_s,1||W_s||²+λ_s,2||v_s||²)/2`；`E_t=L_t+T_t(λ_t,1||W_t||²+λ_t,2||v_t||²+γ||W_t-W_s||²)/2`。
- Update：`θ' = θ-dt ∇E+√(2Tdt) ξ`，`ξ∼N(0,I)`，`∇Wt E_t=∇Wt L_t+T_t λ_t,1 W_t+T_t γ(W_t-W_s)`。
- Dimensions：梯度、θ、ξ 同形；只更新目标 θ，W_s 固定。
- Status：独立重推已核验，C04；离散时间不保证精确后验，须步长敏感性与平衡诊断。

### F06 实验观测（B10/B11；依赖 F01）

- Original：SM (2)、(69)、(70)，正文 Fig.1b/Fig.3。
- Verified：每个后验样本 `eτ(θ)=Σ_μ(yτμ-φτμ(θ))²/(2Pτ)`，`n_v=||v||²/h`；绘图若标 `λ_t,2〈v²〉` 则画 `λ_t,2 n_v`。
- Purpose：先对每个样本算 loss，再平均；禁止只用平均预测算 MSE。
- Status：已核验，C07/C08；同时保存 raw SSE、half MSE、MSE 方便比较，不混称。

### F07 统计汇总（B12；依赖 F06）

- Original：Appendix A 的 k 个源平衡态抽取；误差条定义见 Fig.1/2。
- Verified：对源抽样 j，先求条件目标采样均值 `e_j`；再 `bar_e=Σ_j e_j/k`，`s_e²=Σ_j(e_j-bar_e)²/(k-1)`。原图 SD 条使用 s_e，MCSE 单独报告；相关源样本先按 ESS 或分块修正。
- Dimensions：j 属于固定数据实例下源后验抽样，不是新数据重复。
- Status：统计定义已核验；具体链诊断采用独立实现设置。

## F08–F15：Gaussian 耦合与四核

### F08 输入 Gram（A1；依赖 F01 的 d）

含义：描述同一隐藏单元在不同样本上的 Gaussian 协方差来源。

- Original：SM (21)、(22)；(22) 末项错误重复 μ。
- Verified：`C_ab=X_a X_bᵀ/d`，元素 `Σ_i x_a,μi x_b,νi/d`。
- Dimensions：`Pa×Pb`；联合 Gram 半正定。
- Status：维度、对称性已核验，C01。

### F09 复制精度与逆（A2，验证用；依赖 F03）

含义：展开每个 `||W_a-W_s||²` 后，源对角增加 nγ，目标对角增加 γ。

- Original：SM (16) 少了对角位移；SM (92) 正确，(93) 前定义的 c 不一致。
- Verified：令 `l=λ_t,1+γ`，`c_n=λ_s,1 l+n γ λ_t,1`，`Λ_n=[[λ_s,1+nγ,-γ1ᵀ],[-γ1,lI_n]]`；
  `Λ^-1_ss=l/c_n`，`Λ^-1_sa=γ/c_n`，`Λ^-1_ab=δ_ab/l+γ²/(l c_n)`；
  `logdet Λ=(n-1)log l+log c_n`。
- Dimensions：`(n+1)²`。Assumptions：n 正整数用于矩阵验证；n→0 用解析式。
- Status：直接矩阵求逆/行列式验证最大误差 <9e-16，C05。

### F10 n→0 的 preactivation 协方差（A2；依赖 F08–F09）

含义：给定源 Gaussian 权重，目标由共享源项与独立噪声项组成。

- Original：SM (59)–(61)，(92)–(96)。
- Verified：`a_s=1/λ_s,1`，`a_st=γ/(l λ_s,1)`，`a_t=1/l+γ²/(l²λ_s,1)`，`a_tt=γ²/(l²λ_s,1)`。
- Covariances：源 `a_s C_s`；目标同 replica `a_t C_t`；跨任务 `a_st C_st`；不同目标 replica `a_tt C_t`（包括 μ=ν）。
- Variances：跨任务核的边际方差分别取 `a_s diag C_s` 与 `a_t diag C_t`；Ktt 的两个边际方差都取 `a_t diag C_t`。
- Status：已核验，C06；不能用矩形 Cst 的“对角”代替边际方差。

### F11 Erf 核算子（A3；依赖 F10）

含义：两个零均值 Gaussian 隐变量经 erf 后乘积的期望。

- Original：SM (62)。
- Verified：`E(c,u,v)=2/π asin[2c/√((1+2u)(1+2v))]`，其中 c 是交叉协方差，u,v 是两个变量各自方差。
- Input：矩阵 c 与两边方差向量；Output：同形核矩阵。
- Assumptions：`u,v≥0`，`c²≤uv`；仅容许浮点级 clip，不能掩盖非法协方差。
- Status：解析与 Monte Carlo 一致；跨 replica 对角 MC z=0.559，C06。

### F12 四核（A4；依赖 F10–F11）

- Original：SM (32)–(35)、(48)、(56)–(62)。
- Verified：`Ks=E(a_s Cs,a_s diag Cs,a_s diag Cs)`；`Kt=E(a_t Ct,a_t diag Ct,a_t diag Ct)`；`Kst=E(a_st Cst,a_s diag Cs,a_t diag Ct)`；`Ktt=E(a_tt Ct,a_t diag Ct,a_t diag Ct)`。
- Dimensions：Ks:Ps²，Kt/Ktt:Pt²，Kst:Ps×Pt；测试扩展采用同一生成式。
- Boundary：γ=0 时 Kst=Ktt=0；γ→∞ 时 a_t=a_tt=a_st=a_s=1/λs1，以共同源权重方差计算各自数据的核，且 Ktt=Kt。λs1=λt1 是冻结端点与 γ=0 的目标先验方差相同的条件。
- Status：已核验；(61) 按字面构造单一协方差方阵再套(62)会错算 Ktt 对角。

### F13 Replica symmetry 与有限 n 作用量（理论定义；依赖 F09/F12）

- Original：SM (36)–(45)。
- Verified：Q 的 ss、sa、aa、ab 分别是 `q_s,c,q,r`，共轭分别为 `b_s,b_c,b_t,b_r`；重整核 `Kcal_ab=Q_ab K_ab`；`Σ=B^-1+Kcal`。
- `S_n=-d logdetΛ1-logdetΛ2+Σ_ab√(λ_a,2 λ_b,2) Q_ab barQ_ab-logdet(I+barQ)-[logdet(BΣ)+yᵀΣ^-1y]/h`。
- `Z_n≈∫dQ dbarQ exp(h S_n/2)`。Σ: `(Ps+nPt)²`，Q:`(n+1)²`。
- Status：结构核验；Gaussian equivalence 和 RS 为近似/假设。正文指数因子与 SM 的约定以 SM 的 h/2 为准。

### F14 Gaussian 块消元（中间推导；依赖 F13）

- Original：SM (72)–(89)、(97)–(102)。
- Verified：对 `F=[[A,B,...],[Bᵀ,C+Δ,C,...],...]`，
  `logdetF=logdetA+(n-1)logdetΔ+logdet[Δ+n(C-Bᵀ A^-1 B)]`；
  `yrepᵀF^-1yrep=ysᵀA^-1ys+n(yt-BᵀA^-1ys)ᵀ[Δ+n(C-BᵀA^-1B)]^-1(yt-BᵀA^-1ys)`。
- Purpose：展开 n→0 直接得到 F17 的数据项，避免抄写长矩阵式。
- Dimensions：A:Ps²，B:Ps×Pt，Δ,C:Pt²。
- Status：Schur complement 推导；矩阵不交换时 `δ(A^-1)=-A^-1(δA)A^-1`，不能写成 `-A^-2 δA`。

### F15 核重整化（A9；依赖 F12、F16–F18）

- Original：正文 (6)，SM (40)、(49)、(50)。
- Verified：源训练 covariance `Σs=T_s I+q_s Ks`；目标 connected kernel `Δ=q Kt-r Ktt`，`D=T_t I+Δ`；跨任务重整项 `c Kst`。
- Purpose：连通块用于线性求解；不能把 `q Kt` 独自当成完整迁移预测核。
- Status：已核验；D 必须正定，q,r,c 不可任意取值后声称物理成立。

## F16–F20：作用量与鞍点

### F16 Source action 与两条源方程（A5/A7；依赖 F12）

含义：先独立确定源后验的序参量，后续目标计算始终保持其固定。

- Original：SM (46)–(48)，未显式给出两条源 SP 方程。
- Verified：`Σs=T_s I+q_s Ks`；`Ss=λ_s,2 q_s b_s-log(1+b_s)-[logdet(β_s Σs)+ysᵀΣs^-1ys]/h-d logλ_s,1-logλ_s,2`。
- Equations：`λ_s,2 q_s=1/(1+b_s)`；`h λ_s,2 b_s=Tr(Σs^-1 Ks)-ysᵀΣs^-1 Ks Σs^-1ys`。
- Dimensions：q_s,b_s 标量；1+b_s>0，Σs 正定。
- Status：从 action 独立微分，有限差分最大差 2.16e-11。没有源→目标→再更新源的迭代。

### F17 Transfer action 的稳定等价式（A6；依赖 F12/F15/F16）

含义：将 source 信息编码为目标标签位移与 covariance 修正，以简化微分。

- Original：SM (51)–(55)；原式 ΨL 第一项 `ytᵀ D^-1 ytᵀ` 末尾转置不能成立，应为列向量 yt。
- Definitions：`A=Σs^-1`（实现用 solve）；`B=Kst`；`u=BᵀAys`；`z=yt-c u`；`R=r Ktt-c² Bᵀ A B`；`d_b=1+b_t-b_r`，`a_b=1+b_s`。
- Verified：`S=E-PsiDelta-Φ/h`，
  `E=2√(λ_s,2 λ_t,2)b_c c+λ_t,2(b_t q-b_r r)-log d_b-(b_r-b_c²/a_b)/d_b`；
  `Φ=logdet(β_t D)+Tr(D^-1 R)+zᵀD^-1z`；
  `PsiDelta=d[log l+λ_t,1 γ/(l λ_s,1)]+logλ_t,2`。
- Dimensions：D,R:Pt²，u,z:Pt；S 标量；a_b,d_b>0。
- Status：与 SM (51)–(55) 按代数展开一致；省掉的源核 O(n) 项不影响目标序参量、目标读出 λt2、βτ 导数，但不能用于计算完整 γ/隐藏层精度导数，见 C09。

### F18 六条 Transfer SP 方程（A7/A8；依赖 F17）

含义：求 action 的驻点，而不是将 action 当普通训练 loss 最小化。

- Original：SM (63)–(68)。令 `P=D^-1`，`V=P(R+zzᵀ)P`，`G=P-V`，`a=√(λ_s,2 λ_t,2)`。
- Verified：
  1. `a c+b_c/(a_b d_b)=0`；
  2. `λ_t,2 q=1/d_b-(b_r-b_c²/a_b)/d_b²`；
  3. `λ_t,2 r=-(b_r-b_c²/a_b)/d_b²`；
  4. `h a b_c=-c Tr(P Bᵀ A B)-uᵀPz`；
  5. `h λ_t,2 b_t=Tr(G Kt)`；
  6. `h λ_t,2 b_r=-Tr(V Ktt)`。
- Original discrepancy：SM (66) 最后一项多了 c；本式展开后线性项是 `-ysᵀ A B P yt`。
- Dimensions：六个标量残差；所有 trace 乘积维度相容。
- Boundary：γ=0 给 c=r=b_c=b_r=0，目标两条方程退化为独立 source 型；h→∞ 固定 P 的数据项消失时 b=0、q=1/λt2、r=c=0。
- Status：六个 action 偏导均经有限差分验证，最大差 3.37e-11；C10。

### F19 读出范数（A11；依赖 F17–F18）

含义：在鞍点由 envelope theorem 对 λt2 显式微分，得到每隐藏单元范数。

- Original：SM (69) 左侧印为 `h〈||v||²〉`。
- Verified：`〈||v_t||²〉/h=1/λt2+r b_r-q b_t-√(λs2/λt2)c b_c`。
- Derivation：`f≈S*/2+不含λt2项`，故 normalized norm=`-∂_λt2 S*`。
- Boundary：无数据时右侧 1/λt2，总范数 h/λt2。
- Status：λ 导数验证误差 4.40e-11，C07；Fig.3 应使用读出精度 λt2，而非隐藏层 λt1。

### F20 后验预测均值、方差和 test loss（A10；依赖 F15–F18）

含义：预测误差同时包含后验波动和均值的偏差。

- Original：SM (70)–(71)，按其右侧为测试半平方和；需要除 Pτ 才与 SM 第一页每样本定义一致。
- Extend：将目标训练和测试按行连接为 e；计算 `Δe=q Kt,e-r Ktt,e`、`Be=Ks,e`、`Re=r Ktt,e-c² Beᵀ A Be`；`J=[-D^-1 Δtτ; Iτ]`。
- Verified：`mτ=Δτt D^-1 yt+c Jᵀ Beᵀ A ys`；
  `Vτ=Δττ-Δτt D^-1 Δtτ+Jᵀ Re J`；
  `eτ=[||yτ-mτ||²+Tr Vτ]/(2Pτ)`。
- Dimensions：J:`(Pt+Pτ)×Pτ`，mτ:Pτ，Vτ:Pτ²。
- Verification：展开 J Jᵀ 即 SM (71)；误差展开与 SM (70) 差 8.89e-16；虚拟 βτ 微分差 2.05e-12。
- Status：代数已核验，C08；只在物理鞍点/RS 假设下用于理论预测，负方差必须报错，不能 clip 成零制造结果。

## F21–F26：数据与极限

### F21 随机特征投影（B1；依赖：原图预处理）

含义：Appendix 中固定随机 Gaussian 投影经激活后产生 D 维网络输入。

- Original / Verified：Appendix (A3) 明确为 `Xhat=erf(X Fᵀ/d_raw)`，F:D×d_raw，Fij∼N(0,1)。分母是 d_raw，没有根号。
- Purpose：共享同一 F 变换源、目标、测试；后续网络输入 d=D。
- Status：视觉核验原式，忠实保留；`1/√d_raw` 仅作为有标记敏感性对照，不擅称修正式。

### F22 CHMM 批量生成（B1；依赖：F23–F25 任务生成机制）

含义：同一生成特征和 teacher 定义任务，latent 的不同抽样定义不同数据集。

- Original：Appendix (A4)–(A5)。
- Verified：`X_a=f_x(C_lat,a F_aᵀ/√D_a)`，`y_a=f_y(C_lat,a θ_a/√D_a)`；F_a:N0×D_a，C_lat,a:Pa×D_a，θ_a:D_a。
- Assumptions：F、latent 的原始元素标准 Gaussian；teacher 标准 Gaussian 及 fx=ReLU、fy=sign 按 CHMM 前置文献补全，见 Dataset Specification 的来源状态；不是 2025 正文明确给出的取值。
- Test：训练和测试共享 F_t,θ_t，但 latent 独立，不能重新抽 F_t 作为同任务测试。
- Status：维度与批量表达式已核验。

### F23 特征替换/扰动（B1；依赖 F22 的布局）

- Original：Appendix (A6) 写按 i≤ρDs 替换行，但 F 定义为 N0×Ds。
- Verified 主方案：按 latent 特征列 j，`m=floor(ρDs)`；`Ft[:, :m]=Fnew[:, :m]`，其余列 `η Fs+√(1-η²)Fnew`。
- Assumptions：Ds=Dt；0≤ρ≤1，|η|≤1；ρ表示特征比例。变量 η_feature 与 Langevin dt 分开命名。
- Alternative：按输入行替换 `floor(ρN0)` 行，代表输入坐标扰动；这是另一数据模型，保留对照，不与主方案混用。
- Status：主方案由 CHMM 前置文献 latent×input 布局转置得到；2025 作者实际使用轴仍无法从无代码资料唯一确定，C11。

### F24 Teacher 扰动（B1；依赖 F22）

- Original / Verified：Appendix (A7)，`θt=q_teacher θs+√(1-q_teacher²) θnew`；θnew∼N(0,I)，|q_teacher|≤1。
- Dimensions：同一 D；变维时先用 F25 再对共享维度扰动，组合顺序必须写入配置。
- Status：维度与 Gaussian 方差一致；不强行归一化样本向量使 cosine 精确等于 q。

### F25 Intrinsic dimension 修改（B1；依赖 F22）

- Original：Appendix (A8)–(A9) 混用 Ls,Lt 与 Ds,Dt 并按行操作。
- Verified：令 m=min(Ds,Dt)，`Ft[:,:m]=Fs[:,:m]`，新列 iid Gaussian；`θt[:m]=θs[:m]`，新分量 iid Gaussian。各任务用自己的 √D_a。
- Dimensions：Ft:N0×Dt，θt:Dt；输入维度 N0 不变。
- Status：维度核验；属于扩展对照，不作为 Fig.2 主实验必需步骤。

### F26 冻结与无限宽（B8/A8；依赖 F03/F12/F18）

- Original：正文 (1)、Fig.3 及其讨论。
- Verified：γ=0 为独立目标；有限 γ 条件后验；γ→∞、固定 T_t>0 时 Wt=Ws，读出重新采样。固定 Ps/Pt、h→∞ 时由 F18 得 c=r=0、q=1/λt2，但此时 Kt 仍可能随 γ（通过 prior variance a_t）改变。
- Critical qualification：若 λs1=λt1，则 a_t 在 γ=0 与 γ→∞ 两端相同，中间未必相同；只证明跨任务标签/特征学习贡献消失，不应将任意有限 γ 的 prior 方差变化也断言消失。按 R05，在 Fig.3 主图之后执行 matched-effective-prior 理论对照。条件是每个源权重在相应极限趋于 `N(0,1/λs1)`。由全方差公式，`V_eff=1/l+(γ/l)^2/λs1`，`l=λt1+γ`。对照取 `γ=0, λt1_matched=1/V_eff`，只使用目标任务且保持其余配置。例：两层隐藏精度为1时 γ=1 得 0.75，两端趋于1。
- Status：代数极限已核验；原文“lazy limit 无收益”的适用解释需保留上述耦合引起的正则效应，见风险 R05。

### F27 固定隐藏层的贝叶斯读出层（B8/B9/B10/B11，R09/R13）

- Original Reference / Expression：独立解析基准，由 F01/F02/F03/F06 及正文冻结定义推出。仅在给定一份固定 W_s 时使用。
- Input：`A_t=erf(X_t W_sᵀ/√d)/√h` 为 Pt×h，`A_τ` 同理为 Pτ×h。标签为 Pt 与 Pτ 维列向量，β_t=1/T_t，读出精度 λt2>0。
- Derivation：展开 `β_t‖y_t-A_t v‖²/2+λt2‖v‖²/2`，二次系数为 `H=β_t A_tᵀ A_t+λt2 I_h`，线性项为 `-β_t vᵀA_tᵀy_t`。配方得到 `v|W_s∼N(μ,Σ)`，其中 `H μ=β_t A_tᵀy_t`、`Σ=H^-1`。
- Outputs：`mean=A_τ μ`、`Cov=A_τ Σ A_τᵀ`，`test_loss=(‖y_τ-mean‖²+Tr Cov)/(2Pτ)`。读出总平方范数期望为 `μᵀμ+Tr Σ`，每单元范数除 h，图用范数再乘 λt2。
- Method / Verification：Cholesky solve。用数据空间的 Woodbury 形式核查参数空间解析解，用精确高斯抽样核查观测，再以其为基准验收正式冻结 Langevin 采样。冻结 ULA 的离散平衡在本轮做了矩阵递推核对。正式条件链的混合与连续时间目标验收在 R09 执行。此解析基准按固定源配置使用，理论路线用 F26 的解析核极限。

## 非核心公式覆盖范围

SM (11)、(24)–(25) 的 CNN，SM (103)–(120) 的线性回归，SM (121)–(152) 与 Appendix B 的深层推导已阅读定位，分别作为扩展/验证候选，不生成核心实现。线性回归 (103)/(104) 的 X/√N 与 Nλ 约定不相容，不用于验证 F01 的绝对尺度；如后续采用应从独立线性能量重新推导。F14 仅把块矩阵恒等式用于中间交叉核验，不机械建立几十个函数。

归档位置为正式 SM pp.10–15 与正式 Appendix B，编号对应见 版本差异（历史引用：`version_differences.md`；未随本研究树分发，见根目录 docs/provenance）。保留原 PDF 作为每条原式的存档。代表性疑点包括 SM (103) 的 `0.5 Σ(y−Xw/√N)² + Nλs‖w‖²/2` 与 (104) 的 `(XᵀX+NλsI)^-1 Xᵀy` 尺度不一致，以及 (124) 将 `0.5 Σ(φ−y)²` 改写为层间表达时未保留 1/2。Appendix B (B1) 给出深层作用量猜想，(B2) 采用层级读出重整块 `K_(l+1)^ab=Q_l^ab K_l^ab`，(B3) 以 Gaussian 激活期望递归。归档问题按 R13 延后。
