# 数据字典

UTF-8 BOM CSV保留原文件数字字符串精度；新算的alpha仅由原整数相除。NA为原文件缺失/不适用，非零。每行source_file及source_row追溯原表；异构原表按字段并集保存，不可把不同schema同名列静默混用。重复理论锚点保留来源，不是独立实验。

## experiment_index.csv
11行。数值来自对应原CSV/JSON配置；来源字段与原始证据目录对应。

|字段|定义、单位与适用范围|
|---|---|
|`order`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`experiment`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`original_objective`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`method`|A原Euler；B正交精确OU；C正交独立刷新；F27固定特征解析|
|`main_result`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`limitations`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`evidence_path`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`configuration`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`influence_on_next`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
## experiment_parameters.csv
78行。数值来自对应原CSV/JSON配置；来源字段与原始证据目录对应。

|字段|定义、单位与适用范围|
|---|---|
|`experiment`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`source_file`|相对原研究根目录的文件路径|
|`instance`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`ps`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`pt`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`test`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`n0`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`latent`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`rho`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`eta_feature`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`q_teacher`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`width`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`alpha_s`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`alpha_t`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`seed`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`source_temperature`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`target_temperature`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`source_hidden_precision`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`source_readout_precision`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`target_hidden_precision`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`target_readout_precision`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`dt`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`dt_scope`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`case`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`lambda_s1`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`lambda_s2`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`lambda_t1`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`lambda_t2`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`gamma`|耦合精度；freeze为冻结端点|
## final_theory_simulation_comparison.csv
16行。数值来自对应原CSV/JSON配置；来源字段与原始证据目录对应。

|字段|定义、单位与适用范围|
|---|---|
|`source_platform`|来源平台，不是独立重复编号|
|`source_file`|相对原研究根目录的文件路径|
|`source_row`|原CSV行号（含表头）|
|`label`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`gamma`|耦合精度；freeze为冻结端点|
|`method`|A原Euler；B正交精确OU；C正交独立刷新；F27固定特征解析|
|`classification`|整体条件等级；不能由单项status覆盖|
|`loss`|每测试样本后验平均半平方损失|
|`readout_mean_sq`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`predictive_mean_error`|总体预测均值half-MSE损失贡献|
|`connected_variance`|条件预测方差half损失贡献|
|`source_variance`|跨源条件预测均值方差half损失贡献|
|`source_variance_estimable`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`conditional_mcse`|固定源内采样MCSE汇总|
|`source_sd`|条件均值的跨源标准差|
|`source_se`|跨源名义均值标准误；源未验收时非可靠总体误差|
|`k`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`draws`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`theory_loss`|同配置理论损失|
|`theory_gain`|理论scratch损失减理论条件损失|
|`signed_error`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`absolute_error`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`relative_error`|绝对损失差/理论损失绝对值|
|`loss_lower`|标称损失区间下端，适用范围见interval_type|
|`loss_upper`|标称损失区间上端|
|`interval_type`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`gain`|同配置scratch损失减本条件损失；正为改善|
|`gain_lower`|标称收益区间下端|
|`gain_upper`|标称收益区间上端|
|`gain_relative`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`gain_evidence`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`compute_seconds`|实际计算秒数；缺失不推算|
## loss_decomposition.csv
19行。数值来自对应原CSV/JSON配置；来源字段与原始证据目录对应。

|字段|定义、单位与适用范围|
|---|---|
|`source_platform`|来源平台，不是独立重复编号|
|`source_file`|相对原研究根目录的文件路径|
|`source_row`|原CSV行号（含表头）|
|`label`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`gamma`|耦合精度；freeze为冻结端点|
|`predictive_mean_error`|总体预测均值half-MSE损失贡献|
|`connected_variance`|条件预测方差half损失贡献|
|`source_variance`|跨源条件预测均值方差half损失贡献|
|`loss`|每测试样本后验平均半平方损失|
## numerical_simulation_results.csv
22行。数值来自对应原CSV/JSON配置；来源字段与原始证据目录对应。

|字段|定义、单位与适用范围|
|---|---|
|`source_platform`|来源平台，不是独立重复编号|
|`source_file`|相对原研究根目录的文件路径|
|`source_row`|原CSV行号（含表头）|
|`label`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`gamma`|耦合精度；freeze为冻结端点|
|`method`|A原Euler；B正交精确OU；C正交独立刷新；F27固定特征解析|
|`classification`|整体条件等级；不能由单项status覆盖|
|`loss`|每测试样本后验平均半平方损失|
|`readout_mean_sq`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`predictive_mean_error`|总体预测均值half-MSE损失贡献|
|`connected_variance`|条件预测方差half损失贡献|
|`source_variance`|跨源条件预测均值方差half损失贡献|
|`source_variance_estimable`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`conditional_mcse`|固定源内采样MCSE汇总|
|`source_sd`|条件均值的跨源标准差|
|`source_se`|跨源名义均值标准误；源未验收时非可靠总体误差|
|`k`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`draws`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`theory_loss`|同配置理论损失|
|`theory_gain`|理论scratch损失减理论条件损失|
|`signed_error`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`absolute_error`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`relative_error`|绝对损失差/理论损失绝对值|
|`loss_lower`|标称损失区间下端，适用范围见interval_type|
|`loss_upper`|标称损失区间上端|
|`interval_type`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`gain`|同配置scratch损失减本条件损失；正为改善|
|`gain_lower`|标称收益区间下端|
|`gain_upper`|标称收益区间上端|
|`gain_relative`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`gain_evidence`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`compute_seconds`|实际计算秒数；缺失不推算|
|`metric`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`theoretical`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`simulation`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`signed_sim_minus_theory`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`absolute_difference`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`nominal_source_se`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`theory_status`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`sampling_passed`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`interpretation`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
## runtime.csv
16行。数值来自对应原CSV/JSON配置；来源字段与原始证据目录对应。

|字段|定义、单位与适用范围|
|---|---|
|`source_platform`|来源平台，不是独立重复编号|
|`source_file`|相对原研究根目录的文件路径|
|`source_row`|原CSV行号（含表头）|
|`group`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`phase`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`method`|A原Euler；B正交精确OU；C正交独立刷新；F27固定特征解析|
|`seconds`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`new_steps`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`historical_step`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
## sampling_diagnostics.csv
1499行。数值来自对应原CSV/JSON配置；来源字段与原始证据目录对应。

|字段|定义、单位与适用范围|
|---|---|
|`source_platform`|来源平台，不是独立重复编号|
|`source_file`|相对原研究根目录的文件路径|
|`source_row`|原CSV行号（含表头）|
|`group`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`phase`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`new_end`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`metric`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`classification`|整体条件等级；不能由单项status覆盖|
|`status`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`accepted`|本行诊断验收布尔值，不一定代表整组|
|`draws_per_chain`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`n_chains`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`mean`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`conditional_sd`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`rhat`|rank/folded split R-hat，无量纲|
|`rank_rhat`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`folded_rhat`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`bulk_ess`|bulk有效样本数|
|`raw_ess`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`iat`|按记录间隔计的IAT|
|`iat_steps`|以更新步数表示的IAT|
|`rank_iat`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`mcse`|对应观测量均值的Monte Carlo标准误|
|`window_change`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`lane_means`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`drift_ok`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`mcse_ok`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`iat_physical`|以dt乘步数表示的IAT|
|`ess_per_active_wall_second`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`collection_batch_wall_seconds`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`ess_per_batch_wall_second`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`role`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`method`|A原Euler；B正交精确OU；C正交独立刷新；F27固定特征解析|
|`comparison`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`end_step`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`elapsed_wall_seconds`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`physical_time`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`burn`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`draws_total`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`tail_ess`|tail有效样本数；未计算则NA|
|`lane_mean_min`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`lane_mean_max`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`lane_standard_deviations`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`mean_late_minus_early`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`drift_nominal`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`ess_per_wall_second`|该观测量ESS/实际墙钟秒|
|`leave_one_chain_out_ess`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`nominal`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`ess_speedup`|单观测量效率倍数；不是多观测量综合评分|
|`ess_ratio`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`speedup_sensitivity_min`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`speedup_sensitivity_max`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`case`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`dt`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`physical_end`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
## sampling_efficiency_comparison.csv
1008行。数值来自对应原CSV/JSON配置；来源字段与原始证据目录对应。

|字段|定义、单位与适用范围|
|---|---|
|`source_platform`|来源平台，不是独立重复编号|
|`source_file`|相对原研究根目录的文件路径|
|`source_row`|原CSV行号（含表头）|
|`role`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`method`|A原Euler；B正交精确OU；C正交独立刷新；F27固定特征解析|
|`comparison`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`metric`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`end_step`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`elapsed_wall_seconds`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`physical_time`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`burn`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`draws_total`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`status`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`accepted`|本行诊断验收布尔值，不一定代表整组|
|`draws_per_chain`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`n_chains`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`mean`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`conditional_sd`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`rhat`|rank/folded split R-hat，无量纲|
|`rank_rhat`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`folded_rhat`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`bulk_ess`|bulk有效样本数|
|`raw_ess`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`iat`|按记录间隔计的IAT|
|`iat_steps`|以更新步数表示的IAT|
|`rank_iat`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`mcse`|对应观测量均值的Monte Carlo标准误|
|`tail_ess`|tail有效样本数；未计算则NA|
|`iat_physical`|以dt乘步数表示的IAT|
|`lane_mean_min`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`lane_mean_max`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`lane_means`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`lane_standard_deviations`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`mean_late_minus_early`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`drift_nominal`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`ess_per_wall_second`|该观测量ESS/实际墙钟秒|
|`leave_one_chain_out_ess`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`nominal`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`ess_speedup`|单观测量效率倍数；不是多观测量综合评分|
|`ess_ratio`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`speedup_sensitivity_min`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`speedup_sensitivity_max`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`parallel_batch_seconds`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`lane`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`updates`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`seconds_per_update`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`seconds_per_reconstruction`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`seconds_per_observation`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`peak_rss_bytes`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
## theoretical_predictions.csv
153行。数值来自对应原CSV/JSON配置；来源字段与原始证据目录对应。

|字段|定义、单位与适用范围|
|---|---|
|`source_platform`|来源平台，不是独立重复编号|
|`source_file`|相对原研究根目录的文件路径|
|`source_row`|原CSV行号（含表头）|
|`case`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`width`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`alpha_s`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`alpha_t`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`lambda_s1`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`lambda_s2`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`lambda_t1`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`lambda_t2`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`gamma`|耦合精度；freeze为冻结端点|
|`status`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`test_loss`|每测试样本后验平均半平方损失|
|`gain`|同配置scratch损失减本条件损失；正为改善|
|`readout_mean_sq`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`qs`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`bar_qs`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`qt`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`qtt`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`qst`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`bar_qt`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`bar_qtt`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`bar_qst`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`mean_squared_error_half`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`variance_half`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`connected_variance_half`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`source_and_cross_replica_variance_half`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`predictive_variance_max`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`cross_replica_variance_half`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`source_schur_subtraction_half`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`unscaled_mean_JKttJ_diag`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`unscaled_mean_projected_source_solve_diag`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`target_term_half_mse_at_joint_saddle`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`target_residual_source_signal_cross_term`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`source_signal_half_square`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`source_label_to_test_label_bilinear`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`source_label_to_test_projected_bilinear`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`posterior_source_signal_signed_alignment_before_Qst`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`scaled_residual`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`target_solve_seconds`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`extra_validation_seconds`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`instance`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`axis`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`gain_vs_gamma0`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`q_t`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`q_tt`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`q_st`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`bar_q_t`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`bar_q_tt`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`bar_q_st`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`q`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`r`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`c`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`bt`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`br`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`bc`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`residual_inf`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`grid_size`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`transfer_gain`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`source_q`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`source_bar_q`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`q_t_minus_q_tt`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`q_source_times_q_t_minus_q_st_sq`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`q_tt_minus_q_st_sq_over_q_source`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`source_conjugate_scale`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`target_conjugate_scale`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`connected_train_kernel_min_eigenvalue`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`effective_train_covariance_min_eigenvalue`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`source_conditioned_replica_train_covariance_min_eigenvalue`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`max_abs_Kt_minus_Ktt`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`predictive_variance_min`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`readout_sq_norm`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`readout_scaled_sq`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`variance_min`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`connected_kernel_min_eig`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`root`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`predictive_mean_loss`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`predictive_variance_half`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`label`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`method`|A原Euler；B正交精确OU；C正交独立刷新；F27固定特征解析|
|`classification`|整体条件等级；不能由单项status覆盖|
|`loss`|每测试样本后验平均半平方损失|
|`predictive_mean_error`|总体预测均值half-MSE损失贡献|
|`connected_variance`|条件预测方差half损失贡献|
|`source_variance`|跨源条件预测均值方差half损失贡献|
|`source_variance_estimable`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`conditional_mcse`|固定源内采样MCSE汇总|
|`source_sd`|条件均值的跨源标准差|
|`source_se`|跨源名义均值标准误；源未验收时非可靠总体误差|
|`k`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`draws`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`theory_loss`|同配置理论损失|
|`theory_gain`|理论scratch损失减理论条件损失|
|`signed_error`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`absolute_error`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`relative_error`|绝对损失差/理论损失绝对值|
|`loss_lower`|标称损失区间下端，适用范围见interval_type|
|`loss_upper`|标称损失区间上端|
|`interval_type`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`gain_lower`|标称收益区间下端|
|`gain_upper`|标称收益区间上端|
|`gain_relative`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`gain_evidence`|原始同名字段，定义/公式/单位依source_file对应原报告及生成脚本；不同源scope不合并。未确认定义不得用于跨实验比较。|
|`compute_seconds`|实际计算秒数；缺失不推算|

综合效率得分采用原slow_mixing报告预定关键观测量汇总规则，不以ess_speedup列的最大值替代。原报告、全部计算代码保留在08_Reproducibility/Code/tools。

## 同名字段通用定义补充

- `alpha_s/alpha_t`：训练样本数除隐藏宽度，无量纲；`width/N1`隐藏宽度，`ps/pt`训练样本数，`test`测试样本数，`n0`输入维度，`latent`潜在维度。
- `lambda_s1/s2/t1/t2`：源/目标隐藏层/读出层先验精度，数值越大先验方差越小。`rho`特征替换比例、`eta_feature`未替换特征相关、`q_teacher`教师相关。
- `qs/qt/qtt/qst`及`bar_`变量：公式登记F08–F20所用源/目标/跨replica/跨任务序参量及共轭；不同下划线拼写保留原schema。
- `new_end/end_step/new_steps/updates`：对应阶段新增或终点更新步数；`historical_step`历史起点，不能盲目累加不同phase的行；`burn`当前窗口舍弃步数。`physical_time`是步数乘dt；C不代表完整OU时间轨迹。
- `seconds_per_update/reconstruction/observation`：每次更新/重建/观测的实测秒；`peak_rss_bytes`常驻内存字节；`elapsed_wall_seconds/parallel_batch_seconds`四worker批次墙钟；多个worker秒数不可当墙钟求和。
- `draws_per_chain/n_chains/draws_total`：每链记录数/链数/总记录数；这些不是ESS。`rank_rhat/folded_rhat`为rank与folded诊断，`raw_ess`原变量ESS，`rank_iat`秩变量IAT。
- `conditional_sd`固定条件下观测标准差；`mean`当前观测量样本均值；`metric`决定单位；norm字段为隐藏/读出平方范数或均方，具体缩放以生成脚本为准。
- `signed_error`模拟减理论；`absolute_error`其绝对值；`relative_error`绝对差除理论绝对值。`gain_relative`为收益除scratch损失乘100的百分比。
- `score`是多关键观测量的综合效率评分；对应details_json保留原始各分量与定义，不能当作某个观测量加速倍数。
- `source_row`为原CSV行号，JSON来源时是JSON路径；`phase/comparison`指窗口/等步数/等墙钟等scope，必须和来源一起筛选。
- `connected_variance_half/source_and_cross_replica_variance_half/mean_squared_error_half`为理论误差分解的half贡献，已包含1/2。其他source/cross项可能有符号，不能解释为独立非负方差。
- `status/theory_status`仅在所处scope成立；`classification`为最终整体等级；`interval_type=diagnostic`不具有已验收平衡态总体置信解释。

新增统一表字段 `record_scope` 区分聚合与组内诊断；`details_json`为原JSON对象原精度序列化；`score_scope`说明综合评分边界。源逐组预测矩统计见final_b1原始小文件；没有保存的量标NA，未从四舍五入报告回填。
