# Formula Correction Log

2026-12-09。本记录区分排版修正、独立推导和不能唯一恢复的作者设置。2026-12-09 段落中的数值为当时检查证据，当前运行及决策见最后一节。公式的含义、变量、维度和算法引用统一见 [Formula Registry](formula_registry.md)。数值证据见 [验证结果](../../04_Experimental_Results/Original_Evidence/Mac/docs/validation/results.json)，可用 [验证脚本（包外原始材料）](../../08_Reproducibility/omitted_sources.md#item-7) 重跑。结论只针对本地版本，不代表作者认可的 erratum。

## C01 输入缩放与 Gram 下标

**原式与问题**：SM p.1 (1) 无输入 √N0；p.2 (12)、(14) 有。SM p.3 (22) 写 `x_a,μi x_b,μi`，与左侧 μν 不匹配。

**推导**：设 Wij 独立零均值、方差 1/λ。若 hμ=Σ_i Wi xi/√d，则 `E hμhν=(Σ_i xμi xνi)/(dλ)`，恰是 SM (21)/(48) 所需 Cs/λ。无 √d 时 covariance 多 d 倍，erf 饱和程度与核会改变；除非另行把权重方差改为 1/(dλ)，但 SM (4) 不采用这一约定。

**修正**：F01 带 √d；F08 使用 ν。维度与先验检验相符。可信程度：高。影响：所有 forward、Gram、核与正则尺度。

## C02 Gaussian prior 的 1/2

**原式**：正文 μ∝exp(-λ||θ||²)，SM (4) 为 exp(-λ||θ||²/2)，Appendix A2 为 Tλ||θ||²/2。

**推导**：标准 Gaussian 精度 λ 的密度 ∝exp(-λw²/2)，`Ew²=1/λ`；`E=Tλw²/2` 与温度 T 的 Langevin 给出同一密度。若去掉 1/2，方差会变 1/(2λ)。

**处理**：按 SM 与 Appendix 采用 1/2；不把两个 λ 数值当同一 convention。可信程度高。影响：初始化、能量、核、范数先验极限。

## C03 coupling 导数符号与平均定义

**原式**：SM p.1 (10) 写 `+2h∂γf`；(8) 右侧含 1/P，但左侧写〈L〉。

**推导**：对固定源 W_s，`∂γ logZ_t=Z_t^-1∫(-||Wt-Ws||²/2)e^-U=-〈distance²〉/2`。外层源测度与 γ 无关，可将导数移入期望，故 `distance²=-2h∂γf≥0`。同理 β 导数给半平方和，再除 P 才是每样本 loss。

**修正**：采用 F04 的负号与 e=L/P。可信程度高。后续不得由删去 γ 相关项的 action 计算 distance（C09）。

## C04 Langevin coupling 的温度

**原式**：Appendix A1 噪声 √(2Tdt)，A2 只有先验，无目标 coupling。

**完整推导**：连续 SDE `dθ=-∇E dt+√(2T)dB` 的 Fokker–Planck 为 `∂tp=∇·(p∇E+T∇p)`。取 p∝exp(-E/T) 得 `p∇E+T∇p=0`。将 SM (3) 的目标指数 `-L/T-λ1||W||²/2-λ2||v||²/2-γ||Wt-Ws||²/2` 与 -E/T 对齐，逐项乘 T，唯一得到 F05 的 `Tγ distance²/2`。其 Wt 导数是 `Tγ(Wt-Ws)`；源网络不接收该梯度。

**验证**：标量二次势下 ULA 方差精确为 `(T/a)/(1-a dt/2)`，与递推计算差 4.81e-15，说明 dt 有偏，不能仅靠噪声形式声称达到精确 Gibbs。可信程度高。影响：少乘 T 会把实际 γ 放大为 γ/T。

## C05 复制精度矩阵与 c_n

**原式**：SM (16) 对角为 λs1,λt1；(92) 为 λs+nγ、λt+γ，但 (93) 前 c 写 λtλs-nγ²。

**推导**：展开 `λs ws²/2+Σ_a[λt wa²/2+γ(wa-ws)²/2]` 得 F09 的 Λ。令 l=λt+γ，Schur complement `s=λs+nγ-nγ²/l=λs+nγλt/l`。所以 `c_n=l s=λs l+nγλt`，`detΛ=l^n s=l^(n-1)c_n`；逆的 ss=l/c_n，sa=γ/c_n，target block=`I/l+γ²11ᵀ/(l c_n)`。

n→0 展开 `logdetΛ=logλs+n[log l+γλt/(λs l)]+O(n²)`，正好匹配 SM (94) 的展开。反之原 c 无法匹配。

**验证**：n=1,2,5，直接矩阵相乘与 slogdet 误差最大 8.89e-16；n→0 源方差回到 1/λs。可信程度高。影响：错误对角可能使 Λ 不正定，并错误地让源依赖目标。

## C06 跨 replica 对角核

**原式**：SM (61) 用 δμν 将矩阵对角写为目标自身 variance；若把它当成所有 μν 交叉 covariance 再套 (62)，Ktt(μ,μ) 与 Kt(μ,μ) 相同。

**推导**：n→0 Gaussian covariance 可表示 `wt^a=(γ/l)ws+ε_a`，`ws∼N(0,1/λs)`、`ε_a∼N(0,1/l)` 独立。故同一数据 μ 在不同 replica a≠b 的 variance 都为 `u=a_t Cμμ`，但相互 covariance 是 `c=a_tt Cμμ`。输入 erf 二元期望应为 `2/π asin[2c/(1+2u)]`，不能把分子替换为 u。

**修正**：Ktt 的 numerator 全矩阵用 a_tt Ct，包括对角；denominator 的两边方差用 a_t diagCt。Cst 也是矩形 cross-covariance，必须另传源/目标边际方差。

**验证**：λs=1.3、λt=.8、γ=2.1、Cμμ=1；正确值 .20949026，错误自核 .40920498，240000 个 Gaussian 样本估计 .20905538±.00078364（1 SE）。γ=0 时正确 Ktt=0，错误对角非零。可信程度高；不推断作者代码是否也犯此错。影响：所有 transfer action、预测和 saddle。

## C07 范数因子与 Fig.3 精度层号

**原式**：SM (69) 左侧 `h〈||v||²〉`；Fig.3 图注先验写 1/λt1，但正文讨论写 1/λt2。

**推导**：`log Z≈h S*/2`，`〈||v||²〉=-2∂λ log Z=-h ∂λ S*`。F17 中 λt2 的显式项为 `2√λs2λt2 b_c c+λt2(b_t q-b_r r)-logλt2`，微分后除 h 即 F19。无数据时 b=0，独立 h 维 Gaussian 的总平方范数为 h/λt2，因此原左侧按普通 Euclidean 范数解释不成立。

**修正**：左侧应为 `〈||v||²〉/h`；图注的层号按 readout 定义取 λt2。若原文对 ||v|| 有非常规归一化须单独说明，本项目固定普通范数不混用。有限差分误差 4.40e-11；可信程度高。

## C08 测试半平方和、平均与预测方差

**原式**：SM (70) 是 trace 与向量范数之和，没有 1/Pτ，第一节却定义每样本 eτ；所有项含 1/2。

**推导**：条件均值 m 下，`E||y-f||²=||y-m||²+Tr Cov(f)`。把 F20 的 m、V 展开，令 `M=JJᵀ`，出现 `r Tr(M Ktt)/2-c² Tr(A Be M Beᵀ)/2+c² ysᵀA Be M BeᵀAys/2-c ysᵀA Be M ye`，与 (70) 一致。故 (70) 右侧是 E Lτ，总和；每样本除 Pτ。若报告普通 MSE 再乘 2。

**独立导数检查**：测试 inverse temperature b 加入 `B=diag(βt I,b I)`，令 `H=(I+BΔe)^-1 B`。`Φ(b)=logdet(I+BΔe)+Tr(H Re)+zeᵀH ze`；在 b=0 微分给总 test loss 的两倍。数值导数/2 与 F20 总 loss 差 2.91e-11，与展开式差 2.22e-16。可信程度高。影响：忽略 variance 可人为降低理论误差。

## C09 非交换矩阵与被省略的源项

**原式**：SM (100) 写 `Σs^-1-n q_s Σs^-2 δKs`，并说明不影响 transfer order parameters 而丢弃 O(n) 源核项。

**推导**：由 `A A^-1=I` 微分得 `d A^-1=-A^-1(dA)A^-1`。除非 δKs 与 Σs 交换，不能写为 Σs^-2 δKs。正确首阶为 `-n q_s Σs^-1 δKs Σs^-1`。

源核 δKs 来自 n 依赖的 Λ^-1_ss，其系数可依赖 γ、λt1，但不依赖目标 q,r,c 或测试 βτ、读出 λt2。因此删除它仍可求本项目 F18–F20；不能由剩余 action 得绝对 free entropy 或 γ/λt1 导数。未实现这些隐藏层观测，记录为边界而不是静默忽略。可信程度高。

## C10 SM (66) 最后一项多余的 Qst

**原式**：SM p.7 (66) 最后一项为 `-c ysᵀ A B P yt`。

**完整推导**：从 (54)/(55) 的数据项 Φ 写为 `logdetD+rTr(PKtt)-c²Tr(PBᵀAB)+(yt-c u)ᵀP(yt-c u)`。D 不依赖 c，故 `∂cΦ=-2cTr(PBᵀAB)-2uᵀP(yt-c u)`。熵对 c 导数为 `2√λs2λt2 b_c`，驻点给 `h√λs2λt2 b_c=-cTr(PBᵀAB)+c uᵀPu-uᵀPyt`。线性项没有 c。

**验证**：六个作用量偏导最大差 3.30e-11。固定随机小矩阵反例中，正确 RHS=1.88392303，原式 RHS=.38384571。可信程度高。影响：错误公式会改变 γ continuation 分支，尤其 c≈0 时抹去源标签线性信号。

## C11 CHMM 特征轴与维度符号

**原式**：Appendix A4 采用 F:N0×Ds，A6 却按 Ds 范围的行 i 替换，A8–A9 又用 Ls,Lt。

**推导**：单样本 `F c` 要求 F:N0×Ds。一个 latent feature 是 F 的一列；变更 latent 维度只能增删列。CHMM 前置文献使用行 latent `c F`，其 F:Ds×N0，替换其行转置后对应本项目列。

**处理**：主方案采用列替换、Ds/Dt 统一符号；保留“输入行替换 floor(ρN0)”作为不同几何扰动对照。不能宣称唯一恢复 2025 作者实现。Shape 与维度扩展的数值检查已通过。主方案自洽可信程度高，作者实际轴可信程度中。

## C12 不应擅改的 A3 与 Fig.4

A3 的分母经 PDF 视觉核对确实是 N0，并非提取遗漏根号。采用原式，√N0 仅作敏感性对照。Fig.4 图内两幅均标 ρ=.1，图注又写 source perturbation ρ=1；这涉及实验含义而不是纯参数冲突。主配置遵循图内 .1，另列 1 对照，k=20 的“realizations”与后验样本 k 不是同一统计单位，不强行合并。

## 核验边界

本轮完成核心一隐藏层计算式的代数与小规模验证。没有证明 Gaussian equivalence/RS 精确性；没有对正式网络开展实验；没有验证所有鞍点分支物理稳定性；深层与线性回归归一化另列非核心风险。所有结论均以本记录的 convention 为条件。

## 2026-12-10 最终验收补充

C11 的列替换已成为 R04 确认的主方案。C12 中 Fig.4 左右采用 ρ=.1，右图 20 次只重复目标教师噪声。原始措辞和候选对照继续作为版本记录。

R06 确认采用 C09 的简化 Transfer Effective Action。省略项对目标序参量、目标读出精度与虚拟测试温度的偏导为零这一条件决定其核心适用范围。数值能量仍按 C04 保留 Ttγ 耦合。若观察到显著偏差，按风险表复核该依赖条件及省略项。

F26 已独立核对有效先验方差，F27 列出冻结读出层解析基准。旧数值见历史段落，当前复跑采用 seed 5003，见 [验证记录](../../04_Experimental_Results/Original_Evidence/Mac/docs/validation/README.md)。
