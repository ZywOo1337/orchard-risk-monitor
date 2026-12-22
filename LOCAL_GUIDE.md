# 果盾智防——面向智慧果园的病虫害风险管控系统

本项目已按“高水平数据要素竞赛作品”完成 E1—E13 全实验链真实运行。技术主线为：多源数据治理 → A0环境风险初筛 → A1环境—监测联合更新 → 苹果叶片视觉辅助证据 → B类型确认后综合诊断 → 连续风险指数 → 预测可靠度 → 人工复核 → 有限资源精准防控 → 区域—时段情景 → 系统反馈。

项目不是空框架。`results/` 内包含29张核心/辅助CSV表、18张360 dpi实验学术图与1张4×4真实叶片样本矩阵、11份逐样本预测文件、环境参数和自动实验总结；表格模型与视觉模型均已生成可加载文件。

## 已验证的核心结论

- 主数据共300条、13个字段，无缺失、无完全重复；低/中/高风险分别为144/89/67条。
- A0、A1、B在5折×10次重复分层验证中的Macro F1分别为0.9799±0.0182、0.9937±0.0116、0.9997±0.0021。
- B依赖病虫害类型确认，不能解释为提前预警；病虫害类型单变量Macro F1已达0.9395，必须严格隔离到B阶段。
- F2生物压力特征取得最高消融均值，但只比F0高0.0048；按简约容差最终推荐F0原始特征，不声称完整衍生体系显著提升。
- 人工复核最低可靠度的10%样本可捕获52.4%错误；复核20%可捕获90.5%错误。
- ±20%数值噪声下Macro F1降至0.8616；20%随机缺失下降至0.9164，高风险Recall降至0.7612。
- 留一品种时梨最困难，Macro F1为0.8771，高风险Recall为0.6957，说明随机切分高分不能替代跨域验证。
- 50轮标签置换Macro F1为0.3205±0.0317，真实A1为0.9956，经验p=0.0196；这否证明显标签直读，但不能证明原始数据生成机制没有结构性规则。
- S2“高风险+不确定中风险+阶段冲突+异常规则”候选109个，覆盖全部67个真实高风险；潜在避免191个无差别候选仅为规则情景估计，不是实测减药量。
- MobileNetV3-Small在同一dHash近重复组隔离测试集上取得Accuracy 0.9953、Macro F1 0.9959、最低类别Recall 0.9921，模型约4.23 MB；视觉模块值得升级，但仍只是辅助证据。

完整结论、证据边界与报告章节映射见 `results/experiment_summary.md`。

## 一键复现

推荐在本机现有Anaconda环境中执行：

```powershell
$env:PYTHONUTF8='1'
$env:KMP_DUPLICATE_LIB_OK='TRUE'
D:\anaconda\python.exe scripts\run_all_experiments.py
```

首次运行E11会下载官方ImageNet预训练MobileNetV3-Small权重并提取3,171张图像的深度特征；后续运行复用缓存。

各实验也可独立运行：

```powershell
D:\anaconda\python.exe scripts\run_E1_stage_increment.py
D:\anaconda\python.exe scripts\run_E2_model_comparison.py
D:\anaconda\python.exe scripts\run_E3_feature_ablation.py
D:\anaconda\python.exe scripts\run_E4_repeated_cv.py
D:\anaconda\python.exe scripts\run_E5_risk_index.py
D:\anaconda\python.exe scripts\run_E6_selective_prediction.py
D:\anaconda\python.exe scripts\run_E7_robustness.py
D:\anaconda\python.exe scripts\run_E8_leave_one_variety.py
D:\anaconda\python.exe scripts\run_E9_permutation.py
D:\anaconda\python.exe scripts\run_E10_explainability.py
D:\anaconda\python.exe scripts\run_E11_visual_comparison.py
D:\anaconda\python.exe scripts\run_E12_decision_optimization.py
D:\anaconda\python.exe scripts\run_E13_regional_scenario.py
```

所有插补、标准化、类别编码与特征构造参数均在训练折的Pipeline内部拟合。地块ID、风险标签不会进入模型；A0不读取现场监测和病虫类型，A1不读取病虫类型。

## 启动系统

```powershell
D:\anaconda\python.exe -m streamlit run app\app.py
```

Windows下优先双击 `启动果园运营系统.bat`（旧的 `启动演示系统.bat` 仍保留兼容）。启动后会自动打开 `http://localhost:8501`；黑色窗口是系统服务窗口，运行期间请保持开启，结束时在窗口中按 `Ctrl+C`。

试点运行按以下顺序操作：

1. 在“单地块研判”登记真实地块编号、果园/区域编码、采集时间和数据来源，再填写当前阶段的现场数据；
2. 核对三级概率、风险指数R、可靠度C和复核原因，确认后点击“保存到运营台账”；
3. 批量作业时，在“批量巡查任务”下载模板，填入真实采集批次，校验后写入巡查任务台账；
4. 在“巡查任务台账”按P1/P2/P3派发任务，更新责任角色和巡查—复核—处置—回访状态；
5. 在“人工复核闭环”登记现场结论。复核结果与训练数据隔离，只有经过数据治理审核才可成为后续标注候选。

系统展示：

- A0/A1/B三阶段风险概率；
- 风险指数 `R=100×(PH+0.5×PM)`；
- 预测可靠度 `C=1-H(P)/ln(3)`；
- 低可靠度与分布外输入复核；
- 50折性能、跨品种与标签置换证据；
- S0—S3资源优化与阈值敏感性；
- MobileNetV3-Small苹果叶片辅助识别；
- 洛川NASA POWER区域—时段巡查窗口。
- 本地SQLite运营台账、研判历史、批量任务入库、任务状态流转与决策追溯凭证。

真实批量数据使用方式：在“批量巡查任务”下载CSV模板，或直接使用 `templates/` 中的A0/A1模板；保持字段名不变，填写地块编号、果园/区域编码、采集时间和真实调查数据后上传。格式错误记录不会进入模型；超出训练分布但格式有效的记录会保留在队列中并强制标记人工复核。运营台账位于 `outputs/operation_db/orchard_operations.sqlite3`，P1/P2/P3默认时限可在 `settings/operation_settings.json` 中调整。系统不需要接入外部大模型API，也不依赖联网服务完成核心风险研判。

## 项目结构

```text
data/raw               原始赛题文件，保持不动
data/processed         旧版兼容输出与决策表
data/external          PlantVillage、知识库、数据卡与来源元数据
data/validation        NASA POWER洛川真实气象时间序列
src                    统一Pipeline、E1—E13实现、视觉训练与系统工具
scripts                13个独立实验入口、总入口、报告/总结生成器
models                 A0/A1/B部署模型、传统视觉模型、MobileNet模型
results/tables         E1—E13真实结果CSV
results/figures        18张360 dpi实验学术图与1张4×4真实叶片样本矩阵
results/predictions    OOF、鲁棒性、跨品种、视觉与优先级明细
results/logs           真实运行日志与JSON摘要
outputs/operation_db   本地SQLite研判、批次和巡查任务台账
templates              A0/A1真实批量采集模板
settings               试点任务时限等运营配置
results/experiment_summary.md  自动结果总结与章节映射
app                    Streamlit可视化预警与决策系统
docs                   最终报告及配套文档
final_submission       可提交成品包
```

## 关键模型文件

- `models/competition_A0_deployment_model.pkl`
- `models/competition_A1_deployment_model.pkl`
- `models/competition_B_deployment_model.pkl`
- `models/apple_leaf_mobilenet_v3_small.pth`
- `models/apple_leaf_auxiliary_model.pkl`（传统轻量回退）

## 数据与证据边界

- 主表缺少日期、地区和经纬度，不能虚构跨地区模型准确率；NASA POWER只用于洛川区域—时段真实情景适配分析。
- 主数据未提供病虫编码0—3与具体名称的可靠映射；视觉病名不能自动转换为主表编码。
- PlantVillage多为受控背景叶片。自然果园中的遮挡、复杂背景、早期轻症、设备差异和多病共存会造成域偏移，部署前必须补充真实果园图像验证。
- 系统不直接输出具体农药、浓度、剂量或安全间隔期；高风险、低可靠度、阶段冲突与OOD输入均需要田间调查或植保专家复核。
- S0—S3中的“潜在避免干预数”是规则情景模拟，不是田间实测减药效果、经济收益或因果效应。

## 外部图像数据来源

- PlantVillage官方仓库：<https://github.com/spmohanty/plantvillage-dataset>
- Mendeley Data与许可信息：<https://doi.org/10.17632/tywbtsjrjv.1>
- 本地数据卡：`data/external/public_datasets/PlantVillage/DATASET_CARD.md`

## 最终交付物

- `docs/智慧果园病虫害预警与精准防控决策分析_高水平竞赛报告.docx`
- `results/experiment_summary.md`
- `results/tables/`、`results/figures/`、`results/predictions/`
- `scripts/make_report_figures_v2.py`、`make_apple_leaf_montage.py`与`make_competition_report.py`（最终图表及Word报告复现）
- `app/app.py`
- `final_submission/`

本项目用于竞赛分析和决策支持，不能替代田间调查、实验室鉴定和当地植保机构意见。
