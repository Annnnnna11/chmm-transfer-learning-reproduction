# 代码、结果与复核

仓库根目录只有一套chmm_repro科学核心与experiments实验脚本。同名Mac和顶层核心逐字节比对一致后合并。Python3.12.16，依赖requirements.lock。无默认“最终”等于参考800/200的入口：各研究README明确实际配置；旧参考CLI保留但在帮助文本标注历史参考用途。

```sh
uv venv --python 3.12.16 .venv
uv pip sync --python .venv/bin/python requirements.lock
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m chmm_repro --help
```

实验脚本现在通过 `python -m experiments.<module>` 调用。它们包括历史运行编排，调用final_b1可能启动采样；查阅结果不需要执行脚本。此次重构没有运行新模拟。

结果CSV、JSON、NPZ与历史日志保持原始字节，代码中的运行路径调整到studies。原始metadata的文件路径及哈希属于历史环境，不是当前路径散列。公开数据归档为data/reference.npz，诊断归档为data/diagnostic.npz；实际缺失及大文件范围见provenance/omitted_artifacts.csv。最终报表的部分生成程序依赖未公开预测块，无法在只有公开汇总的条件下完整重新计算，不宣称全checkpoint恢复。

Markdown引用已转换到新路径；未随公开仓库分发的原始材料以明确历史引用文本标示，不留下伪装可用的链接。完整准备规范与历史个人要求不属于当前公开研究树。

旧的大规模编排与最终连续实验从本地未公开checkpoint续接，不能在公开汇总上直接续跑。单元测试使用临时小实例检查基础模块，不运行研究参数扫描。最终程序入口为experiments.final_b1_entry，理论敏感性入口为experiments.run_theory_scan；仅查阅最终结果无需启动它们。
