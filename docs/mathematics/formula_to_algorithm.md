# Formula-to-Algorithm Specification

2026-12-10。这里只交付可实施规格、伪代码和小规模数学验证；没有创建正式训练框架。公式表达式、变量定义、维度、假设、原式与核验状态见 [Formula Registry](formula_registry.md)，每个 Formula ID 与下面 Algorithm ID 相互对应。

## 共享计算契约

输入为 float64 数组、已验证配置和数据哈希；输出为数值结果、状态、残差、诊断及来源记录。所有 inverse 符号在实现中替换为 Cholesky solve，logdet 用 `2Σlog diag(L)`。仅数学验证脚本可用显式 inverse 对比。训练损失 half-sum，测试 half-mean；无 bias；erf 的定义固定。

每个模块先解释数学意义（见对应 F 条目），再实现、单测、独立验证。非法形状、NaN、非正定、非法 covariance、负后验方差必须产生可追踪失败状态；禁止静默 clip 或丢点。

## Route A：Theoretical Solver

|Algorithm ID / purpose|Formula / source|Input → Output（维度）|Pseudocode / numerical method|Time / memory|Boundary / verification|
|---|---|---|---|---|---|
|A1 Gram|F08 / SM21–22|Xs:Ps×d,Xt:Pt×d,Xτ:Pτ×d → Cs,Ct,Cst及测试块|`C_ab=matmul(Xa,Xb.T)/d`；共享数据后端|O((Ps+Pt+Pτ)²d)；分块内存O(Ps²+Pt²+test_batch×(Ps+Pt))|联合Gram对称PSD；手算小样本；d为投影后维度|
|A2 Coupled covariance|F09–F10 / SM92–96|λs1,λt1,γ及Gram → coefficients与两边variance|`l=lt+g; a_s=1/ls; a_st=(g/l)/ls; a_tt=(g/l)^2/ls; a_t=1/l+a_tt`|系数O(1)；块缩放O(PaPb)|用g/l避免大γ平方溢出；γ0、∞；整数replica inverse对比|
|A3 Erf kernel|F11 / SM62|cross:Pa×Pb,va:Pa,vb:Pb → K:Pa×Pb|`arg=2cross/sqrt(outer(1+2va,1+2vb)); validate; K=2/pi*asin(arg)`|O(PaPb)时空|边际方差单独传入；clip仅1e-12浮点范围；Gaussian MC对照|
|A4 Four kernels|F12 / SM32–35,48,56–62|A1/A2输出 → Ks:Ps²,Kt/Ktt:Pt²,Kst:Ps×Pt|分别调用A3；extended target用同一variance规则，缓存几何Gram|O(Ps²+Pt²+PsPt)时空|γ0时Kst=Ktt=0，跨replica对角MC；不可把Ktt当Kt|
|A5 Source action|F16 / SM46–48|Ks,ys,Ts,λs2,h,qs,bs → Ss及两条残差|`Ls=chol(TsI+qsKs); alpha=solve(Ls,ys); source_residuals(F16)`|O(Ps³)，内存O(Ps²)|qs>0,1+bs>0；无数据prior极限；有限差分|
|A6 Transfer action|F17 / SM51–55|固定source解、四核、yt、target标量 → S及缓存D,z,R|`solve_source(B,ys); chol(D); phi=logdet+trace(solve(D,R))+z@solve(D,z); S=entropy-constants-phi/h`|O(Pt³+Ps²Pt+PsPt²)；O(Ps²+Pt²+PsPt)|ab,db>0,D正定；对照长展开式；不用于完整γ导数|
|A7 SP residuals|F16/F18 / SM63–68修正|source先2标量；target后6标量 → residual向量|按F18紧凑形式；用solve构造trace contractions；analytic或自动微分均须交叉核验|与A6同阶，有限差分Jacobian乘常数|六偏导FD最大差3.37e-11；SM66修正必须生效|
|A8 Saddle root solver|F16/F18/F26|数据、核、γ路径、初值 → source解与每γ target解/诊断|先求source两方程并冻结；γ0由独立target源型方程初始化；nonlinear root；continuation；多初值检查|每步约O(Ps³+Pt³+Ps²Pt+PsPt²)，6维Jacobian常数倍；缓存source后只需target块|普通最小化不能替代stationarity；Scaled residual≤1e-8，关键点以1e-10复核，记录全部物理解及失败|
|A9 Renormalized kernels|F15 / 正文6|已验收q,r,c,四核 → Δ,D,cKst|`Delta=q*Kt-r*Ktt; D=TtI+Delta`；缓存Cholesky|O(Pt²+PsPt)，O(Pt²)|q-r>0，D正定；γ0退化独立模型；匹配effective-prior对照|
|A10 Predictive mean/variance/loss|F20 / SM70–71|fixed source/target解、扩展核、test labels → m:Pτ,Vdiag:Pτ,e:scalar|每批构造J；计算m与diagV；累加SSE和TrV；不形成Pτ²全矩阵|批量b时约O(b(Ps²+Pt²+PsPt))；O((Ps+Pt)b)|绝不只算mean-prediction loss；βτ导数对照；负方差报错|
|A11 Readout norm|F19 / SM69修正|λs2,λt2,q,r,c,bs,bt,br,bc → norm_per_unit及rescaled norm|直接用F19标量式；输出total=h*norm|O(1)|prior 1/λt2；λt2显式微分；不能误用λt1|

### A8 具体求根与分支规则

```text
read verified dataset/config
Ks = source_kernel(Xs, lambda_s1)
solve_source: find root of F16 using q_s>0 and b_s=1/(lambda_s2*q_s)-1
save source_solution and hash; never update it in target loop
for target temperature (source temperature fixed):
    solve uncoupled target equations at gamma=0
    initial target = (q_t, r=0, c=0, b_t, b_r=0, b_c=0)
    for gamma ascending:
        rebuild only gamma-dependent kernels
        root = damped Newton / trust-region root(F18, previous_solution)
        if invalid or no convergence: halve continuation step; try documented alternative seeds
        record all roots, residuals, Cholesky status, norm, prediction covariance
        run descending continuation on the same grid; compare branches
    run multi-start at key and anomalous points; keep physically valid roots
        if branch is not uniquely selected: keep candidates, mark unresolved, do not average roots
```

共轭约束可用 `1+b_s=exp(a_s)`、`d_b=exp(a_t)` 保证；`q-r=1/(λt2 d_b)>0` 可用于变量消元。初步实现保留六条残差用于可审计性，消元版仅在与六维结果一致后使用。残差按 `max(1,各等式左右项的尺度)` 缩放；接受标准须同时检查原始与缩放残差。

多根选择不能只看某个 action 数值最大/最小：replica 的积分轮廓、局部稳定性及continuation来源均需说明。首选与γ0物理解连续的分支；若分支转折或不同方向不一致，报告而不是平滑。RS 稳定性不在本次有限差分验证的证明范围。

## Route B：Neural Network Simulator

|Algorithm ID / purpose|Formula / source|Input → Output（维度）|Pseudocode / numerical method|Time / memory|Boundary / verification|
|---|---|---|---|---|---|
|B1 Dataset construction|F21–F25 / Appendix A3–A9|raw IDs或task seeds、Ps/Pt/Pτ,N0,Ds/Dt → Xs/Xt/Xτ,y及metadata|见Dataset Specification；先固定任务机制，后独立latent；共享RF矩阵|CHMM O(Pa N0 Da)，内存O(PaN0+N0Da)；分批test|替换列/行分支命名；检查Shape、边界ρ0/1、q±1、η0/1及泄漏|
|B2 Initialization|F02 / SM4|λ1,λ2,h,d,RNG → W:h×d,v:h|`W=normal()/sqrt(lambda1);v=normal()/sqrt(lambda2)`|O(hd)时空|方差按λ，不再除d；冻结特征时只初始化readout|
|B3 Forward|F01 / SM12|X:P×d,W:h×d,v:h → pred:P|`H=X@W.T/sqrt(d);A=erf(H);pred=A@v/sqrt(h)`|O(Phd)，O(Ph+hd)|无bias；erf导数2exp(-H²)/sqrtπ；手算与FD梯度|
|B4 Energy/gradient|F02/F05 / Appendix A2补全|train data,θ,T,λ,γ,Ws固定 → E:scalar,gradient:θ shape|`half_sum_loss + T/2*(prior_norms+gamma*distance)`；autodiff|同forward/backward；O(Ph+hd)|γ只耦合W，不耦合v；source梯度不含target；FD交叉验证|
|B5 Langevin|F05 / Appendix A1|θ,∇E,T,dt,RNG → θ_next同形|`theta-dt*grad+sqrt(2*T*dt)*normal()`，full batch|每步O(Phd)，内存O(Ph+hd)|标量OU精确离散方差、dt减半；T=0不作后验采样验证|
|B6 Source posterior|F03/F05 / Appendix A|source data/config → k个Ws、链轨迹、ESS|4链独立init；burn-in；诊断；按平衡采样规则取k；保存Ws和链状态|步数S时O(S Ps hd)；checkpoint O(khd)|target完全不参与；source hash对所有γ不变；k抽样独立性必须诊断|
|B7 Target init|F03/F26 / 正文fine-tuning描述|fixed Ws,λt2,RNG,γ → Wt,vt|γ>0时Wt=Ws.clone；γ0主基线独立prior初始化；vt独立prior|O(hd)|初始化不改变平衡分布；可用不同init诊断混合；不复制源readout|
|B8 Coupled training / baselines|F05/F26/F27|target data,Ws,γ或freeze → target chain|γ0独立训练；有限γ执行B5；freeze仅更新v、W=Ws精确固定|有限γ每步O(Pt hd)，freeze预缓存A后O(Pt h)|不以极大γ模拟冻结；不使用SGD/Adam代替采样；记录刚性dt约束|
|B9 Target posterior|F05/F07|已burn-in链 → retained posterior samples与diagnostics|初始记录间隔1000。按条件链估计IAT、ESS和MCSE，不足则延长；逐样本调用B10/B11|M次test O(M Pτ hd)；在线累计避免保存所有v,W|平衡、Rhat、ESS、步长偏差分别合格；不以loss plateau代替诊断|
|B10 Experimental test loss|F06|每个target posterior sample,Xτ,yτ → half_mean_loss|分批forward；`sum((y-pred)^2)/(2Pτ)`；再对posterior求均值|O(Pτ hd)，内存test_batch×h|同时保存均值预测与样本variance用于decomposition核验|
|B11 Experimental norm|F06|v:h → sum(v²)/h及λt2倍数|直接sum，float64 accumulator|O(h)，O(1)额外内存|prior限值与理论F19对比；raw和rescaled分别命名|
|B12 Hierarchical aggregation|F07|条件target samples、source draws、data repeats → mean,SD,MCSE,CI|先target内平均，再source间SD；data重复另层统计；paired γ loss differences|O(total observations)；表格/分块统计|source posterior SD不等于data repeat SD，不把相关M个样本当独立样本|

### Burn-in、平衡与自相关伪代码

```text
for independent chain:
    run initial burn-in 100000 steps, store downsampled diagnostics
    compute split-Rhat, autocorrelation and effective sample size
    inspect energy, training loss, readout norm, distance and selected predictive summaries
    if burn-in diagnostics fail: extend burn-in up to initial ceiling of 1000000
    if still not equilibrated: mark not equilibrated and preserve the diagnostic log
    if ESS or MCSE fails: extend post-burn-in sampling per fixed source
    retain posterior samples only after declared burn-in
repeat representative settings with dt/2, and dt/4 when needed
keep comparable physical time (step count times dt) and sampling quality
if numerical bias exceeds MC uncertainty/tolerance: lower dt for that setting
```

大γ时梯度刚性约 `Tt(λt1+γ)`，单看 prior 线性部分需 `dt*Tt*(λt1+γ)<2`，而真实数据 Hessian 可能要求更小步长。该条件只是必要参考，不是完整稳定性保证。

## 依赖顺序与模块验收

B1/A1共同数据 → A2/A3/A4核与B2/B3前向 → B4/B5能量采样验证 → A5源鞍点 → A6/A7/A8目标鞍点 → A9/A10/A11观测 → B6–B9后验 → B10–B12统计 → 核心CHMM切片 → 真实任务 → 全图扫描。每个箭头的前项通过独立验证才实现后项。

理论路线不能从训练网络提取一个经验kernel后冒充完全独立的理论预测；神经网络结果也不能用于拟合序参量使理论贴合。

## 当前验证状态

已执行：precision inverse/logdet、erf跨replica对角MC、source action微分、六个transfer action微分、readout λ导数、test虚拟温度导数、SM70展开、CHMM shapes、OU离散方差及γ/宽度代数边界。详见验证JSON。

本轮另已完成微型网络梯度FD、整数replica块消元及微型source/target求根。待正式模块实现后：求根器在全扫描上的分支与残差、完整γ0/冻结实验、后验平衡与步长偏差、多数据实例统计。它们属于后续实现与实验验收，不得把本轮代数检查代称完整实验验证。

## R06、R08、R09 与冻结基准

A6 使用用户确认的简化作用量。省略项的影响范围见 F17/C09，差异排查时按 R06 复查。B4 仍采用 F05 完整目标能量。

理论冻结用 F26 的解析系数计算核与驻点，数值冻结直接赋 `W_t=W_s` 并固定。使用 F27 对固定源配置后的读出层给出独立解析基准。源诊断轨迹与正式 k 组源配置分别保存。每个固定源配置分别估计条件目标链的 ESS 与 MCSE，允许合并同一条件下的独立链。先对目标后验求条件均值，再计算源配置间均值和标准差。数据实例、目标教师扰动和源配置之间的波动分别报告。

模块级接口、验收、风险及执行顺序见 配置与实现计划（历史引用：`config_specification.md`；未随本研究树分发，见根目录 docs/provenance）。公式到风险的主要映射为 F01–F07 → R06/R09，F08–F15 → R02/R05/R07/R08，F16–F20 → R06/R07/R08/R11，F21–F25 → R02–R04，F26 → R05/R08，F27 → R09/R13。
