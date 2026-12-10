# 文献版本、图像与矛盾记录

核对日期2026-12-10。参数按用户已确认的 Appendix 优先规则处理；数学问题按推导自洽处理。结论针对保存的版本，不将本项目修正冒称官方 erratum。

## 本地资料与外部核验

|资料|本地文件|版本/页数|核验结论|
|---|---|---|---|
|正式论文（含 End Matter Appendix A/B）|`../PhysRevLett.134.177301.pdf`|PRL134,177301；9页；标记2025-10-23 corrected|正式Appendix不是SM；正文p.7–8为A，p.8–9为B|
|正式SM|`../references/supplementary_material_1.pdf`|15页，公式1–152|核心一隐藏层推导p.1–9；线性回归p.10–12；深层p.12–15|
|arXiv|`../references/arxiv_2407.07168v1.pdf`|2407.07168v1；2024-07-09；26页|p.1–9主体/参考文献；p.10–26附录；编号不同|

文件指纹沿用 `references/SHA256SUMS`，本次重新计算校验通过。外部 [APS页面](https://journals.aps.org/prl/abstract/10.1103/PhysRevLett.134.177301) 确认2025-04-30发表以及2025-10-23补入 Note added in proof 和引用的更正；[arXiv页面](https://arxiv.org/abs/2407.07168) 列出v1。此前直接下载返回 HTTP 401。按 R10 固定现有正式更正版及其 SHA-256，网站文件的字节级比对已从验收条件移除。

## 逐页视觉核对范围

正式9页、SM15页、arXiv26页已全部渲染并逐页浏览。综览图位于 `tmp/pdfs/{pub,sm,arxiv}_sheet_*.jpg`；关键SM6、7、9页、正式图与Appendix使用单页图放大核对。总览覆盖不等于每个非核心深层公式均已独立证明。

|资料/页|关注内容与处理|
|---|---|
|正式1|标题、DOI、发表与更正信息、proportional limit定位|
|正式2|Fig.1所有面板、legend与caption；参数配对冲突；正文Eq1|
|正式3|quenched source定义、replica/action与四核；均为固定数据实例|
|正式4|CHMM描述、Fig.2 heatmap/曲线及N0、k、rho冲突|
|正式5|Fig.3宽度色条、loss/norm纵轴与先验精度层号；Note added in proof|
|正式6|参考文献：kernel renormalization、Gaussian equivalence、Franz–Parisi|
|正式7|更正说明；Appendix A1–A3、Langevin、k、任务类别和RF配对|
|正式8|A4–A9 CHMM维度/扰动；Fig.4图内rho与caption不一致；Appendix B开头|
|正式9|深层B1–B3为conjecture，排除核心范围|
|SM1|Eq1缩放、2–7概率定义、8–10导数符号与平均|
|SM2|符号和Eq12的完整输入缩放；replica说明|
|SM3|16对角、21–22 Gram下标；18仅有编号而表达式缺失|
|SM4|readout积分、four kernels、Gaussian approximation假设|
|SM5|36–45 RS、有限n作用量、h/2指数 convention|
|SM6|source/transfer action及covariance、erf解析核|
|SM7|SP63–68、norm69、test70–71；核心修正见C06–C10|
|SM8|72–89 block Schur恒等式与n展开|
|SM9|90–96 Gaussian精度/积分，97–102 determinant与quadratic；c_n与非交换矩阵问题|
|SM10|103–113线性回归：输入/√N与Nλ约定另有不一致，不混入核心|
|SM11|114–120线性观测；深层121开始，标为扩展|
|SM12|线性Fig.S1；deep122–126缺1/2等不一致，不作核心实现|
|SM13|127–137首层积分和递归，部分排版符号错误，扩展|
|SM14|138–146深层mean-field近似，非核心|
|SM15|147–152深层readout/action与参考文献，保留conjecture状态|
|arXiv1–4|标题/摘要/模型与主action；图1布局与正式版不同|
|arXiv5–6|图2只有曲线及Q子图；图3无限宽；没有正式Fig.2a/1c/4相图|
|arXiv7–9|参考文献编号与正式版不同，无后加Note及相应引用|
|arXiv10–14|SM1–45对应arXiv7–51，输入缩放、精度问题也存在；arXiv24有积分式而SM18缺失|
|arXiv15–19|SM46–102对应52–108；source/transfer/SP/norm/test以及c_n问题延续|
|arXiv20–21|SM103–120对应109–126；arXivFig.4是线性回归，不能对照正式Fig.4|
|arXiv22–25|SM121–152对应127–158；深层conjecture；p.25开始数值Appendix E|
|arXiv26|E.1任务与RF；CHMM只有文字说明；A4–A9式为正式版新增明确化|

## 采用与舍弃记录

|ID|对象|正式Appendix / SM|正文图注或arXiv|采用/舍弃及影响|
|---|---|---|---|---|
|V01|Fig.1b预处理|width500 raw784；width1000 RF|caption/legend projected指向width500，raw指向1000|按Appendix；不修改width与lambda的图内配对，但会改变整条数值曲线|
|V02|RF D|Appendix400|Fig.1 caption300；arXiv正文caption也300但其E.1写400|采用400；300作为预注册敏感性分支|
|V03|Fig.2 k|Appendix10|正式Fig.2 caption5；arXivE写10|采用10；原图误差条统计不一定可完全重建|
|V04|Fig.2 N0|Appendix泛称Fig.2/3为784 pixels|正式Fig.2与arXivFig.2是CHMM500维|用户最终确认 Fig.2/4 主实验取500，784仅留候选。Appendix 的784描述保留为冲突证据|
|V05|Fig.3范数|readout定义与SM69|caption1/λt1，正文1/λt2|按数学定义λt2；SM69另修normalized norm|
|V06|Fig.4 rho|A6定义rho为替换比例|图内两图.1；caption“perturbation rho=1”|按用户确认左右均取 .1，1 暂留候选。右图 20 次仅重复教师噪声，跨 q、γ 复用噪声向量|
|V07|网络输入|SM12有1/√N0|SM1、arXiv7省略|采用完整推导，C01|
|V08|先验1/2|SM4、AppendixA2有|正文简写无|采用精度约定，C02|
|V09|SM16精度|SM92和coupling展开有对角位移|SM16遗漏|独立重推C05|
|V10|c_n|SM94展开与92一致|SM93前c定义错误|独立重推C05，不机械采用错误Appendix|
|V11|Ktt对角|Gaussian replica定义SM35|SM61字面用自方差作cross diagonal|用二元Gaussian边际/交叉分离C06|
|V12|coupling导数|Gibbs负指数|SM10正号|修正负号C03|
|V13|coupling能量|SM3 gamma/2指数|AppendixA2未列coupling|补Tgamma/2，C04|
|V14|SP66|对SM54/55微分|最后线性项多Qst|去掉该Qst，C10|
|V15|SM69因子|λ导数与Gaussian prior|左侧N1乘范数|改为范数除N1，C07|
|V16|test loss|SM第一页每样本定义|SM70右侧总和|除Pτ；保留1/2，C08|
|V17|CHMM轴|A4矩阵N0×Ds|A6按Ds范围替换行|列为主、行做不同模型对照，C11|
|V18|温度固定值|正式Appendix无统一T|arXivE p.25明确T=.01|缺项回退采用.01，温度相图显式覆盖目标T|
|V19|正式新增图|正式1c、2a、4为相图|arXiv无对应图；arXiv4是线性回归|不按图号机械对应；线性图转为SM Fig.1|

|V20|Fig.1(c) 面板专属数据配置|未指定此面板样本数及投影配置|Fig.1 caption 将800/100置于1(b)说明|采用用户确认的独立补全 Ps800/Pt100/RF400；两 λt2 共用实例|
|V21|Fig.3 λt2 具体值|相关内容规定读出范数和先验关系|图注的层号冲突见 V05，未给 λt2 的数值|采用默认1；Q 的先验限值随实际读出精度派生|

## 前置知识与阅读用途

- Gaussian integral、Schur complement、矩阵微分：直接重推精度、block action与SP；核心推导已在修正日志给出。
- [Williams, Computing with Infinite Networks](https://proceedings.neurips.cc/paper/1996/hash/ae5e3ce40e0404a45ecacaaf05e5f735-Abstract.html)：erf核的来源；本项目另做Gaussian MC验证。
- [CHMM前置论文](https://arxiv.org/html/2106.05418v2)：核对§2.1生成式/特征轴、§4.1与Appendix D的EMNIST Letters说明。其Adam/logistic训练不是本项目采样算法，绝不照搬。
- [Pacelli等比例极限框架](https://arxiv.org/abs/2209.04882)：核重整化和Gaussian近似的研究定位；本项目一隐藏层计算使用本论文正式SM，不将深层近似视作定理。
- Franz–Parisi、quenched disorder、replica symmetry：依赖关系是源后验固定→log partition的replica→RS→source与transfer action分离。未证明RS稳定性；仅把这一假设列为适用条件。

前置文献用于解决具体缺项，没有把前置论文全部实验条件移植到2025实验。
