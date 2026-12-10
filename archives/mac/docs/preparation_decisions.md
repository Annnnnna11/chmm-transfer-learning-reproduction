# 复现准备阶段：决策确认与继续执行指令

针对上一阶段报告中提出的矛盾、缺失信息及剩余待办事项，现作出以下决策。请按照这些决策继续自主完成复现准备工作，无须针对已经明确授权的事项再次请求确认。

## 一、实验参数与文献矛盾的处理原则

已经确认论文正文、图像、图注与 Appendix 之间存在部分不一致。

对于实验参数、数据预处理方式及实验条件的差异，统一优先采用正式发表版本 Appendix 中的参数和实验描述。

具体包括但不限于：

- Figure 1(b) 中网络宽度与数据预处理方式的对应关系。
- 随机特征投影维度 D=300 与 D=400 的差异。
- Figure 2 中源网络后验采样次数 k=5 与 k=10 的差异。
- Figure 2 中输入维度 N0 的不同记载。
- 其他图注与 Appendix 之间的实验参数差异。

如果 Appendix 本身缺少相应信息，则依次参考正式 Supplemental Material、正文及图注、arXiv 版本和相关前置文献。

所有被采用和舍弃的参数均需记录来源、选择依据及潜在影响，不需要因为这些已明确处理原则的问题再次暂停工作。

对于 Figure 3 的权重范数、Figure 4 的扰动参数等涉及数学定义或实验含义的问题，不应机械地按照上述优先级替换，而应结合数学推导及上下文进行判断。

## 二、数学公式缺失、错误及不对应问题

对于论文中的公式缺失、符号不一致、归一化差异、矩阵维度不匹配及公式之间无法对应的问题，优先参考正式 Appendix 和 Supplemental Material 中的完整推导。

如果经过核对，能够确定原公式存在错误、遗漏或表达不完整，请自主尝试通过数学推导进行补充或修正。

重点核对以下问题：

1. 神经网络输入层是否包含 1/sqrt(N0) 的缩放因子。
2. 高斯先验指数中的 1/2 因子。
3. 源网络与目标网络的精度矩阵及其对角元素。
4. 权重耦合项及其相关导数的符号。
5. 输出层权重范数的定义及归一化因子。
6. 理论测试损失是否需要按测试样本数量取平均，以及是否包含 1/2 因子。
7. CHMM 生成矩阵的维度、特征替换轴及索引范围。
8. Langevin Dynamics 中温度、正则化和耦合项之间的关系。
9. Effective Action、Saddle-point Equations 和 Generalization Error 之间的数学一致性。

修正公式时，应采用以下方法进行验证：

- 从基本数学定义重新推导。
- 检查矩阵及张量维度。
- 检查公式之间的代数一致性。
- 检查 gamma=0、gamma→∞ 等特殊条件。
- 检查无限宽极限下的理论行为。
- 必要时使用符号微分、有限差分或小规模数值计算进行验证。

特别注意：源网络后验必须保持 quenched，即不应因为目标网络的耦合而改变。精度矩阵及有效作用量的推导需要保留这一条件。

对于目标网络 Langevin Dynamics 中的耦合项，应从 Gibbs Posterior 重新推导目标能量函数。若采用噪声尺度 sqrt(2T·dt)，且 Gibbs 指数中的耦合项为 gamma/2·||Wt-Ws||²，则目标能量函数中的对应耦合项应为 T·gamma/2·||Wt-Ws||²。

该表达式需要经过独立推导确认，而不是直接视为 Appendix A2 中已经给出的公式。

对于所有修正或补充，建立 Formula Correction Log，记录：

- 原始公式及来源。
- 存在的问题。
- 完整推导过程。
- 修正后的公式。
- 验证方法与验证结果。
- 修正依据及可信程度。
- 对后续算法和实验结果的影响。

能够通过数学推导解决的问题，请自主解决并继续工作，不需要逐项等待我的批准。

对于暂时无法唯一确定的问题，保留候选解释及其适用条件，不得将未经验证的推测标记为已确认公式。最终在阶段性报告中集中向我汇报。

## 三、建立 Formula-to-Algorithm Specification

逐公式完整表达式、变量定义、矩阵维度及依赖关系的整理工作，直接沿用此前确定的数据生成和数学公式算法化方案。

不需要重新设计整体技术路线，也不需要再次进行大范围的方案讨论。

以下内容作为本阶段的实施基准。

### 3.1 数据及数据生成算法

按照此前讨论中的“三、明确数据及数据生成算法”开展工作。

需要完成以下内容：

#### C-EMNIST

- 确认 EMNIST 原始数据来源和版本。
- 按照 Appendix 构建 Source Task 和 Target Task。
- 完成类别筛选、二分类标签映射、图像预处理及数据抽样规范。
- 明确随机特征投影的适用条件。

#### C-CIFAR

- 确认 CIFAR-10 数据来源和类别编号。
- 按照 Appendix 构建源任务及目标任务。
- 明确灰度转换、图像缩放、归一化和随机特征投影方法。

#### CHMM

根据 Appendix A4–A9 建立完整的数据生成算法，包括：

- Source Generative Features。
- Source Latent Variables。
- Source Input Generation。
- Source Teacher Vector。
- Source Label Generation。
- Target Feature Perturbation。
- Target Feature Substitution。
- Target Teacher Perturbation。
- Intrinsic Dimension Modification。
- Target Training Dataset。
- Independent Target Test Dataset。

将单样本数学公式转换为批量矩阵运算，明确所有输入、输出及中间变量的 Shape。

重点验证 F_s、F_t、C_s、C_t、教师向量和输入数据之间的矩阵维度关系。

目标训练集与目标测试集必须共享同一生成机制和教师向量，但使用独立采样的潜在变量。

对于 CHMM 特征替换轴的歧义，参考 Appendix、Supplemental Material 及 CHMM 原始文献进行核对。如果仍然无法唯一确定，则保留两种候选算法，并设计后续对照实验。

### 3.2 神经网络数值实验算法

按照此前讨论中的“四、将数学公式转化为算法”开展工作。

需要建立以下算法模块：

1. 单隐藏层全连接神经网络前向传播。
2. 高斯先验及权重初始化。
3. Erf 激活函数。
4. 源任务损失函数。
5. 目标任务损失函数。
6. 权重正则化。
7. Source-target Coupling。
8. Langevin Dynamics。
9. Burn-in。
10. Equilibrium Diagnosis。
11. Source Posterior Sampling。
12. Target Posterior Sampling。
13. Training from Scratch。
14. Fine-tuning。
15. Feature Freezing。
16. Experimental Test Loss。
17. Experimental Readout Weight Norm。
18. Statistical Aggregation。

网络前向传播采用以下矩阵计算形式作为待核验的实现基准：

    H = X @ W.T / sqrt(N0)
    A = erf(H)
    prediction = A @ v / sqrt(N1)

训练算法采用原文中的 Langevin Dynamics：

    theta_next = theta - lr * gradient
                 + sqrt(2 * T * lr) * GaussianNoise

损失函数、温度、先验、耦合强度及正则化参数必须与统计力学理论保持一致。

完整迁移学习算法应包含源网络训练、源网络后验采样、不同耦合条件下的目标网络训练，以及最终测试损失和权重范数的统计。

需要区分以下三个条件：

- gamma=0：独立训练。
- 有限正 gamma：带源权重约束的目标网络训练。
- gamma→∞：冻结源特征提取层。

不得使用普通 SGD 或 Adam 替代原文的 Langevin Dynamics。

### 3.3 理论数值求解算法

同时沿用此前确定的理论求解器路线，建立以下模块：

1. Input Covariance / Gram Matrix。
2. Coupled Gaussian Covariance。
3. Erf Kernel。
4. Source Kernel。
5. Target Kernel。
6. Source-target Kernel。
7. Target-target Replica Kernel。
8. Source Effective Action。
9. Transfer Effective Action。
10. Source Saddle-point Equations。
11. Target Saddle-point Equations。
12. Numerical Saddle-point Solver。
13. Renormalized Kernel。
14. Posterior Predictive Mean。
15. Posterior Predictive Variance。
16. Theoretical Test Loss。
17. Theoretical Readout Weight Norm。

输入协方差采用以下计算形式：

    C_s = X_s @ X_s.T / N0
    C_t = X_t @ X_t.T / N0
    C_st = X_s @ X_t.T / N0

Erf Kernel 从高斯变量联合分布的解析期望进行计算。

有效作用量及鞍点方程需要以正式 Supplemental Material 为基础重新核对，并采用数学上等价且数值稳定的计算形式。

源任务序参量应先独立求解，再作为已知条件求解目标任务序参量。

理论求解需要明确区分普通函数最小化与鞍点方程求根。

优先考虑以下数值方法：

- Linear System Solve。
- Cholesky Decomposition。
- Log Determinant。
- Automatic Differentiation。
- Nonlinear Root Finding。
- Continuation Method。
- Float64 Precision。

理论测试损失必须包含后验预测方差，不能简单地以平均预测值与真实标签之间的 MSE 代替。

上述内容是已经确定的算法实现路线，但其中具体公式仍须进行独立数学核验，不得因为此前讨论已经给出某种表达式，就将其直接认定为正确结果。

### 3.4 统一的公式与算法登记规范

针对每一个需要实现的公式，建立以下字段：

- Formula ID。
- Original Reference。
- Original Expression。
- Verified Expression。
- Variable Definitions。
- Matrix / Tensor Dimensions。
- Mathematical Assumptions。
- Formula Dependencies。
- Computational Purpose。
- Algorithm ID。
- Input。
- Output。
- Pseudocode。
- Numerical Method。
- Boundary Conditions。
- Verification Method。
- Verification Status。
- Correction Notes。

特别强调公式之间的依赖关系，确保后续能够按照计算顺序直接实现算法。

对于纯理论定义或中间推导公式，说明其作用即可，不需要机械地将每个公式转换成独立函数。

## 四、剩余待办事项的自主执行授权

除上述已经明确决策的内容外，上一阶段报告中提出的其他复现准备事项，均授权你自主完成。

包括但不限于：

- 逐页视觉核验正式论文、Supplemental Material 和 arXiv PDF。
- 核对公式图像及数学符号。
- 提取原文各图像的坐标轴、参数和实验条件。
- 建立正式版与 arXiv 版本的逐项差异表。
- 阅读必要的前置文献。
- 建立数据下载与预处理规范。
- 完善全部实验参数及其来源登记。
- 建立实验配置规范。
- 设计缺失参数的候选设置。
- 比较不同候选方案的计算成本。
- 设计敏感性分析。
- 确定数值验证方法。
- 建立运行前验收阈值。
- 评估计算资源需求。
- 明确理论计算与数值实验的模块依赖关系。
- 完善项目执行顺序。

对于论文未明确给出、但不涉及核心理论改变的工程参数，可以自主选择合理的初始设置。

例如：

- 随机种子。
- 数值计算精度。
- 求解器容忍误差。
- 参数扫描步长。
- 初始 Burn-in 步数。
- 后验采样间隔。
- 文件存储格式。
- 日志记录方式。

这些参数应明确标记为 Independent Implementation Settings，并说明选择依据和后续调整条件。

不得将自行设定的参数描述为作者原始实验设置。

## 五、本阶段交付要求

请在现有项目及文档的基础上继续更新，不要重复建立已经存在的文件，也不要无必要地重新组织整个项目。

本阶段结束时，应完成以下交付内容：

1. 完整的复现准备报告。
2. Formula Registry。
3. Formula Correction Log。
4. Formula-to-Algorithm Specification。
5. Dataset Specification。
6. Experiment Parameter Registry。
7. Experiment Specification。
8. 正式论文、Appendix、Supplemental Material 与 arXiv 差异记录。
9. 实验验收标准。
10. 尚未解决的问题及风险登记。
11. 后续代码实现的模块依赖关系和执行顺序。

上述文档应保存在当前项目的相应目录中，并建立清晰的交叉引用。

对于之前已经完成的内容，应进行补充、修订和验证，而不是从头重复分析。

## 六、执行权限与阶段边界

本阶段允许你自主完成文献核验、数学推导、公式修正、算法设计、参数确认、伪代码编写及必要的小规模验证性计算。

对于能够解决的问题，不要因为存在多个候选方案而停止整体工作。应优先通过文献、数学推导或验证性计算进行判断。

对于确实无法解决的问题，应记录其影响，并继续完成不受影响的其他任务。

当前仍处于 Reproduction Preparation 和 Formula-to-Algorithm Specification 阶段。

允许使用临时脚本进行数学验证，但暂不进入正式项目代码的大规模实现，也不开始完整的神经网络训练及正式复现实验。

请继续执行所有剩余准备工作，无须再次向我确认本指令中已经授权的事项。

完成后，集中向我汇报：

- 本阶段完成的工作。
- 新增及更新的文件。
- 最终采用的实验参数。
- 已解决的数学公式问题。
- 自主补充或修正的公式及其依据。
- 尚未解决的关键问题。
- 独立实现过程中作出的重要技术决策。
- 当前是否已经满足进入正式代码实现阶段的全部前置条件。

只有在全部准备工作完成、核心数学公式得到核验，并且复现方案具备可执行性之后，再提交进入正式代码实现阶段的申请。请不要在此之前反复请求阶段批准。

现在基于现有项目状态继续执行。