# Mac 最终归档报告

## 工作区、基线与整合

原 Mac 实验目录位于与目标 GitHub 项目不同的课程代码仓库。归档在独立 clone 中完成，基于目标仓库 `main` 的 `0f1c6f3219923dc5bc6f1f9b73dc7218bcfc0b1b`。该基线已包含 Windows 理论研究 PR #1。归档分支为 `research/mac-final-simulation`。

Mac 快照位于 `archives/mac/`，内部保持原 Python 模块、配置、实验及文档的相对布局。根目录 README 加入最终成果入口；现有 Windows 理论、迁移、测试代码和数据路径保留。两个工作树有 131 个同名且字节一致的纳入文件，另有 9 个同名版本不同的文件，分开归档并保留历史语义。[逐文件对照](overlap_with_windows.csv) · [Mac 目录索引](README.md)

## 公开成果与本地留存

归档纳入初始 pilot、500 宽历史失败诊断、步长与温度探索、小规模配置和 B1 原始完整运行、A/B/C 方法对照及最终 B1。最终结果中的有限耦合和无迁移数值仍属 Diagnostic Only，F27 只验证给定源权重的冻结条件。理论及模拟的损失误差、收益、采样统计和原始图像均与原归档相连。[最终报告](results/chmm/final_b1/final_simulation_report.md) · [理论对照](results/chmm/final_b1/final_theory_comparison.csv)

参考 CHMM NPZ 在 Windows 树已有相同的 SHA-256，Mac 快照使用同一个公共数据副本。大型续跑权重、粒度较密的完整 CSV、迁移 ZIP 和未授权的出版物保留本地。最终结果和方法验证公开保存去掉权重及随机状态的无损标量记录，以及复核需要的预测矩和小型固定源状态。归档文档修复了跨目录和文献引用，清理了本机绝对路径与未公开作者元数据。[上传清单](upload_file_manifest.csv) · [23,676 项本地文件与哈希](excluded_artifacts_manifest.csv) · [复制记录](archive_copy_audit.json)

## 检查与限制

只运行轻量单元测试、文件完整性检查和从存档数据重绘。没有重跑研究模拟或理论扫参。现有根目录测试 17 项通过，Mac 归档测试 21 项通过。逐个核验预测比较表、标量轨迹和来源 SHA-256，并使用公开数据重绘最终实验及 A/B/C 对照图。归档重绘的 19 张图逐像素一致。核验 355,509 行标量记录与来源 checkpoint 一致。标准 Markdown 相对链接检查通过。上传清单记录新增与更新文件的 SHA-256，清单自身的校验栏留空。[完整核验结果](archive_validation.json) · [归档链接修订记录](documentation_link_audit.json)

## GitHub 交接

Mac 数据与代码归档提交为 `f5472201d4c088bad573668e0a1a4e6a127fbaca`。归档分支已推送，等待在 [草稿 PR #2](https://github.com/Annnnnna11/chmm-transfer-learning-reproduction/pull/2) 审阅。后续文档提交记录此链接并更新上传清单。
