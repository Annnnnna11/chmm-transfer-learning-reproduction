# ② 理论审计与参数敏感性：独立分析阶段

主要在Windows运行，平台不是另一个科学模型。固定reference-0：Ps=800、Pt=200、N0=500、D=300、rho=.1、T=.01、种子5003。此阶段没有把理论求解冒称为神经网络后验模拟。

|分析|作用|结果入口|
|---|---|---|
|理论趋势审计|检查耦合核、作用量及与原图差异|[theory audit](results/theory_audit_rho01/)|
|行列替换|三组配对实例检查轴解释|[报告](results/data_structure_audit_rho01/data_structure_discrepancy_report.md)|
|早期宽度/读出对照|建立敏感性锚点|[报告](results/parameter_sensitivity_rho01/parameter_sensitivity_report.md)|
|完整敏感性|12配置、72理论点，gamma=0,1,2,5,10,freeze|[报告](results/full_parameter_sensitivity_rho01/full_parameter_sensitivity_report.md)、[CSV](results/full_parameter_sensitivity_rho01/theory_points.csv)|

宽度为250/500/1000/2000，源/目标隐藏与读出先验精度分别单因素检查0.5/1/2。具体固定量、扫描和版本哈希以每目录design.json为准；这里不提供一个容易被误当最终模拟的默认配置。

72点通过局部R08数值检查，但没有证明理论近似严格正确。宽度2000、固定800/200时alpha_s=.4、alpha_t=.1，冻结收益转正，有限gamma=5更优；单因素先验和行列替换未恢复原图全部趋势。

后续③B1选择40/10、宽度100以保留这组alpha并降低成本；N0与D仍500/300，不是所有维度同比缩小。该选择用于可诊断的小规模流程，不是拟合原曲线。
