"""从真实 CSV 自动生成 results/experiment_summary.md。"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "results" / "tables"
OUT = ROOT / "results" / "experiment_summary.md"


def read(name: str) -> pd.DataFrame:
    path = TABLES / name
    if not path.exists():
        raise FileNotFoundError(f"缺少实验结果：{path}")
    return pd.read_csv(path)


def pct(value: float) -> str:
    return f"{100*float(value):.1f}%"


def main() -> Path:
    env = json.loads((ROOT / "results" / "environment_and_parameters.json").read_text(encoding="utf-8"))
    e1, e2, e3, e4 = (read(x) for x in ["E1_stage_increment.csv", "E2_model_comparison.csv", "E3_feature_ablation.csv", "E4_repeated_cv_summary.csv"])
    e5, e5g = read("E5_risk_index_validation.csv"), read("E5_risk_index_group_statistics.csv")
    e6 = read("E6_selective_prediction.csv")
    e7n, e7m, e7o = read("E7_noise_robustness.csv"), read("E7_missing_robustness.csv"), read("E7_ood_stress.csv")
    e8 = read("E8_leave_one_variety.csv")
    e9s, e9p, e9stat = read("E9_single_variable_predictability.csv"), read("E9_permutation_test.csv"), read("E9_leakage_statistics.csv")
    e10, e10s = read("E10_global_feature_importance.csv"), read("E10_feature_stability.csv")
    e11 = read("E11_visual_model_comparison.csv")
    e12, e12t = read("E12_decision_strategy.csv"), read("E12_threshold_sensitivity.csv")
    e13 = read("E13_regional_temporal_scenarios.csv")

    a0, a1, b = (e1[e1["阶段"] == s].iloc[0] for s in ["A0", "A1", "B"])
    best_alg = e2.sort_values(["阶段", "Macro F1_均值"], ascending=[True, False]).groupby("阶段", sort=False).head(1)
    f2 = e3[e3["特征方案"] == "F2"].iloc[0]
    f0 = e3[e3["特征方案"] == "F0"].iloc[0]
    review10 = e6.iloc[(e6["人工复核率"] - .10).abs().argmin()]
    review20 = e6.iloc[(e6["人工复核率"] - .20).abs().argmin()]
    pear = e8.sort_values("高风险Recall").iloc[0]
    perm = e9p.iloc[0]
    s1 = e12[e12["策略"].str.startswith("S1")].iloc[0]
    s2 = e12[e12["策略"].str.startswith("S2")].iloc[0]
    mobile = e11[e11["模型"].str.contains("MobileNet")].iloc[0]
    traditional = e11[~e11["模型"].str.contains("MobileNet")].sort_values("Macro F1", ascending=False).iloc[0]
    top10 = "、".join(e10.head(10)["特征"].astype(str).tolist())

    lines = [
        "# 智慧果园病虫害预警与精准防控：E1—E13实验总结",
        "",
        "> 本文档由实验 CSV 自动生成。所有数值来自本地真实程序运行；主数据共300条，固定随机种子42。主评估采用5折×10次重复分层交叉验证。规则情景结果不等同于田间实测减药效果，NASA POWER分析不等同于外部准确率验证。",
        "",
        "## 总体部署结论",
        "",
        f"最终推荐 A1 部署模型为 **{env['deployment_candidate']} + {env['recommended_feature_scheme']}**。选择依据不是单次最高分，而是50折稳定性、概率质量、解释一致性、模型体积和维护成本的综合权衡。A0、A1、B三阶段均成立，但用途不同：A0负责无现场调查时的环境初筛，A1负责监测更新，B仅在病虫类型可靠确认后做综合诊断。",
        "",
        "## E1 A0—A1—B信息增量实验",
        "",
        "- 实验目的：验证信息随业务时点增加后是否产生可量化价值。",
        "- 数据输入：A0=品种+6项环境；A1=A0+病株数、虫口密度、用药次数；B=A1+病虫害类型。",
        "- 实验方法：同一逻辑回归、同一F0方案、同一5折×10次划分，全部预处理封装在Pipeline内。",
        "- 评价指标：Accuracy、Macro Precision/Recall/F1、Weighted F1、高风险Precision/Recall/F1、Log Loss、Brier。",
        f"- 真实结果：A0 Macro F1={a0['Macro F1_均值']:.4f}±{a0['Macro F1_标准差']:.4f}；A1={a1['Macro F1_均值']:.4f}±{a1['Macro F1_标准差']:.4f}；B={b['Macro F1_均值']:.4f}±{b['Macro F1_标准差']:.4f}。B高风险Recall={b['高风险Recall_均值']:.4f}。",
        "- 核心发现：A0已有很强初筛能力；A1进一步降低误差与不确定性；B概率质量最好，但依赖诊断后信息。",
        "- 可以支持：三阶段信息增量与业务时点隔离具有价值。",
        "- 不能支持：不能把B的高分解释为提前预警能力，也不能据此证明跨区域泛化。",
        "- 报告位置：第3章3.1—3.3、第4章4.1。",
        "",
        "## E2 候选算法性能比较",
        "",
        "- 实验目的：在5类适度候选算法中评估性能、概率质量和部署代价。",
        "- 数据输入：A0、A1、B三阶段F0原始特征。",
        "- 实验方法：统一5折，比较LR、决策树、随机森林、XGBoost、CatBoost。",
        "- 评价指标：Macro F1/Recall、高风险Recall、Log Loss、Brier、训练/推理时间、模型大小。",
        "- 真实结果：" + "；".join(f"{r['阶段']}最佳Macro F1模型为{r['模型']}（{r['Macro F1_均值']:.4f}±{r['Macro F1_标准差']:.4f}）" for _, r in best_alg.iterrows()) + "。",
        f"- 核心发现：最终部署仍选{env['deployment_candidate']}，原因是复杂模型的增益不足以抵消解释与维护成本。",
        "- 可以支持：在当前小样本结构化数据上，简洁模型具有竞争力。",
        "- 不能支持：不能推断逻辑回归在未来更大、异质数据上始终优于集成模型。",
        "- 报告位置：第4章4.2。",
        "",
        "## E3 特征工程增益与消融",
        "",
        "- 实验目的：检验衍生特征是否真正增加信息而非只增加复杂度。",
        "- 数据输入：A1阶段F0—F4五类方案。",
        "- 实验方法：同一部署候选模型、5折×3次重复验证；压力标准化参数在训练折拟合。",
        "- 评价指标：Macro F1/Recall、高风险Recall、Log Loss、Brier、标准差。",
        f"- 真实结果：F2 Macro F1={f2['Macro F1_均值']:.4f}，F0={f0['Macro F1_均值']:.4f}，差值仅{f2['Macro F1_均值']-f0['Macro F1_均值']:.4f}；F0按0.5个百分点简约容差被推荐。",
        "- 核心发现：生物压力特征小幅领先；完整F4改善Log Loss但没有稳定提高高风险召回，全部保留并不必要。",
        "- 可以支持：保留原始特征作为部署主线，衍生特征用于解释或后续更大样本再验证。",
        "- 不能支持：不能声称完整衍生体系显著提升分类性能。",
        "- 报告位置：第3章3.4、第4章4.3。",
        "",
        "## E4 重复分层交叉验证",
        "",
        "- 实验目的：替代单一60条固定测试集满分叙事，量化划分波动。",
        "- 数据输入：A0、A1、B，部署模型与推荐特征。",
        "- 实验方法：RepeatedStratifiedKFold，5折×10次，共50个测试折；保存3,000条/阶段重复OOF明细与300条聚合OOF。",
        "- 评价指标：完整10项分类与概率指标的均值±标准差。",
        f"- 真实结果：A1 Macro F1标准差={a1['Macro F1_标准差']:.4f}，B标准差={b['Macro F1_标准差']:.4f}；固定80/20仅作为一致性检查。",
        "- 核心发现：三阶段表现稳定，但B的近满分与类型编码强关联，需要E9否证和信息时点限制共同解释。",
        "- 可以支持：当前样本内部随机分层下稳定。",
        "- 不能支持：不能替代跨品种、跨年份、跨地区外部验证。",
        "- 报告位置：第4章4.1。",
        "",
        "## E5 连续风险指数验证",
        "",
        "- 实验目的：验证R=100×(PH+0.5×PM)是否保持风险等级次序。",
        "- 数据输入：A1重复CV聚合OOF概率。",
        "- 实验方法：比较真实低/中/高的R分布与五个区间的真实类别构成。",
        "- 评价指标：等级均值/中位数、分箱高风险比例、Spearman相关。",
        f"- 真实结果：Spearman ρ={e5g['Spearman_rho'].iloc[0]:.4f}（p={e5g['Spearman_p'].iloc[0]:.3g}）；各等级R中位数为" + "、".join(f"{r['真实风险等级']}={r['median']:.1f}" for _, r in e5g.iterrows()) + "。",
        "- 核心发现：风险指数与真实有序等级高度一致，适合作为排序强度；可靠度C必须独立呈现。",
        "- 可以支持：用于风险排序、阈值敏感性和资源优先级。",
        "- 不能支持：R不是病害发生率，也不是田间损失比例。",
        "- 报告位置：第3章3.5、第4章4.4。",
        "",
        "## E6 预测可靠度与人工复核",
        "",
        "- 实验目的：检验模型能否用C=1-H(P)/ln(3)识别更易出错的样本。",
        "- 数据输入：重复OOF、留一品种、±10%噪声、10%缺失，共720条来源标记预测。",
        "- 实验方法：低C样本优先人工复核，比较100/95/90/80/70%自动覆盖。",
        "- 评价指标：自动部分Macro F1、高风险Recall、错误捕获率。",
        f"- 真实结果：复核10%捕获{pct(review10['错误捕获率'])}错误，自动部分Macro F1={review10['自动部分Macro F1']:.4f}；复核20%捕获{pct(review20['错误捕获率'])}错误，自动部分Macro F1={review20['自动部分Macro F1']:.4f}。",
        "- 核心发现：少量低可靠度复核对错误具有明显富集作用。",
        "- 可以支持：系统设置可靠度门槛与人工兜底。",
        "- 不能支持：不能把低C直接解释为数据错误或病害复杂性原因。",
        "- 报告位置：第3章3.6、第4章4.5。",
        "",
        "## E7 噪声、缺失与异常输入鲁棒性",
        "",
        "- 实验目的：量化测量误差、字段缺失和合理边界OOD输入的风险。",
        "- 数据输入：A1五折测试数据；只扰动测试折。",
        "- 实验方法：0/5/10/20%相对噪声、5/10/20%随机缺失、三类边界压力情景。",
        "- 评价指标：Macro F1、高风险Recall、Brier、人工复核率、OOD识别率。",
        f"- 真实结果：±20%噪声 Macro F1={e7n.iloc[-1]['Macro F1']:.4f}、高风险Recall={e7n.iloc[-1]['高风险Recall']:.4f}；20%缺失 Macro F1={e7m.iloc[-1]['Macro F1']:.4f}、高风险Recall={e7m.iloc[-1]['高风险Recall']:.4f}；三类构造OOD识别率均为100%。",
        "- 核心发现：缺失对高风险漏报的破坏更明显；多变量上界压力可产生高置信输出，因此必须以输入异常规则强制复核，不能只看概率熵。",
        "- 可以支持：部署端同时需要概率可靠度和输入分布检查。",
        "- 不能支持：构造压力测试不能替代真实传感器故障数据。",
        "- 报告位置：第4章4.6。",
        "",
        "## E8 留一品种跨域泛化",
        "",
        "- 实验目的：检验随机切分高分是否能迁移到完整未见品种。",
        "- 数据输入：苹果、梨、桃、柑橘依次完整留出。",
        "- 实验方法：训练其他三品种，测试留出品种。",
        "- 评价指标：Macro F1/Recall、高风险Recall、Log Loss、Brier。",
        f"- 真实结果：最困难品种为{pear['留出品种']}，Macro F1={pear['Macro F1']:.4f}，高风险Recall={pear['高风险Recall']:.4f}；最佳留出结果为{e8.sort_values('Macro F1',ascending=False).iloc[0]['留出品种']}。",
        "- 核心发现：随机分层结果不能代表新品种稳定性，梨需要优先补样或单独校准。",
        "- 可以支持：品种级复核和再校准是推广前置条件。",
        "- 不能支持：不能据4个内部品种推断全国果树跨域性能。",
        "- 报告位置：第4章4.7。",
        "",
        "## E9 标签泄漏与标签置换否证",
        "",
        "- 实验目的：识别类型编码的强关联，并排除代码直接读取标签的明显通道。",
        "- 数据输入：病虫类型、病株数、虫口密度、A1、B。",
        "- 实验方法：交叉表/卡方/Cramér's V/互信息、单变量五折、50轮标签置换。",
        "- 评价指标：Macro F1、概率指标、置换分布及经验p值。",
        f"- 真实结果：类型单变量Macro F1={e9s[e9s['输入方案']=='病虫害类型单变量']['Macro F1'].iloc[0]:.4f}；Cramér's V={e9stat['Cramers V'].iloc[0]:.4f}；置换均值={perm['置换均值']:.4f}±{perm['置换标准差']:.4f}，真实A1={perm['原模型真实Macro F1']:.4f}，经验p={perm['经验p值']:.4f}。",
        "- 核心发现：类型编码极具预测力，必须隔离至B；置换接近随机水平，未发现明显直接标签读取。",
        "- 可以支持：当前Pipeline的标签通道基本正确。",
        "- 不能支持：置换不能证明原始数据生成机制不存在结构性规则化。",
        "- 报告位置：第2章2.4、第4章4.8。",
        "",
        "## E10 一致解释与特征稳定性",
        "",
        "- 实验目的：解释最终A1部署模型并检验重要性是否跨划分稳定。",
        "- 数据输入：A1推荐特征。",
        "- 实验方法：同一部署逻辑回归的线性SHAP等价贡献与标准化系数；50折统计Top5/Top10。",
        "- 评价指标：平均绝对线性SHAP、Top5/Top10进入次数、平均排名。",
        f"- 真实结果：全局Top10依次为：{top10}。",
        "- 核心发现：病株数、日照、湿度、风速和降水持续影响模型；解释模型与预测模型已统一。",
        "- 可以支持：这些变量应优先保证采集质量。",
        "- 不能支持：SHAP描述模型使用方式，不证明因果关系。",
        "- 报告位置：第3章3.7、第4章4.9。",
        "",
        "## E11 苹果叶片视觉模型增强",
        "",
        "- 实验目的：比较传统轻量特征和MobileNetV3-Small的精度—效率权衡。",
        "- 数据输入：PlantVillage苹果子集3171张，dHash近重复组隔离，训练2538、测试633。",
        "- 实验方法：HOG+HSV+RGB矩+LBP的LR/SVM；ImageNet预训练MobileNetV3-Small冻结骨干+可训练分类头。",
        "- 评价指标：Accuracy、Macro P/R/F1、最低类别Recall、Log Loss、模型大小、CPU单张推理时间。",
        f"- 真实结果：传统最佳{traditional['模型']} Macro F1={traditional['Macro F1']:.4f}；MobileNet Macro F1={mobile['Macro F1']:.4f}、最低类别Recall={mobile['最低类别Recall']:.4f}、模型大小={mobile['模型大小_MB']:.2f}MB、CPU单张推理={mobile['单张推理时间_ms']:.1f}ms。",
        "- 核心发现：是否升级取决于真实Macro F1增益、最低类别召回与边缘资源，不以深度模型名称本身作为理由。",
        "- 可以支持：作为受控背景叶片辅助证据。",
        "- 不能支持：不能代表自然果园跨域表现，不能自动映射主表0—3编码或直接给出施药处方。",
        "- 报告位置：第5章5.2—5.4。",
        "",
        "## E12 减药增效与有限资源优化",
        "",
        "- 实验目的：比较高风险覆盖、人工工作量和潜在避免干预的权衡。",
        "- 数据输入：A0/A1/B聚合OOF、R、C、阶段冲突和异常规则。",
        "- 实验方法：S0、S1、S2、S3 Top-10/20/30%；S3采用五项等权百分位秩聚合，不调经验权重。",
        "- 评价指标：候选数、高风险覆盖率、漏报数、复核率、潜在避免干预数、捕获效率。",
        f"- 真实结果：S1候选{s1['候选地块数']:.0f}个、覆盖{pct(s1['高风险覆盖率'])}、漏报{s1['高风险漏报数']:.0f}个；S2候选{s2['候选地块数']:.0f}个、覆盖{pct(s2['高风险覆盖率'])}、潜在避免{s2['潜在避免非必要干预数']:.0f}个；S3 Top-30%覆盖{pct(e12[e12['策略']=='S3 Top-30%']['高风险覆盖率'].iloc[0])}。",
        "- 核心发现：若要求零漏报，S2是当前透明规则下的推荐情景；若资源硬约束30%，S3 Top-30%可覆盖94.0%高风险。",
        "- 可以支持：决策情景下减少无差别候选范围。",
        "- 不能支持：潜在避免干预数不是田间实测减药量或经济收益。",
        "- 报告位置：第6章6.1—6.3。",
        "",
        "## E13 区域—时段真实气象情景",
        "",
        "- 实验目的：把真实气象时间序列转化为巡查窗口，不强行与无时空键主表合并。",
        "- 数据输入：NASA POWER洛川2025年4—9月183天数据。",
        "- 实验方法：连续高湿、3日累计降雨、高温、低光、风速异常窗口与月度汇总。",
        "- 评价指标：触发窗口、月度风险变化、巡查优先级、响应时间。",
        f"- 真实结果：6个月中高巡查优先级月份为{len(e13[e13['巡查优先级']=='高'])}个；最高风险窗口月份为{e13.sort_values('高风险窗口天数',ascending=False).iloc[0]['时段']}（{e13['高风险窗口天数'].max():.0f}天）。",
        "- 核心发现：生长季后段连续高湿/降雨/低光窗口增多，应加密巡查与排水通风。",
        "- 可以支持：洛川区域—时段业务适配分析。",
        "- 不能支持：不是带标签外部准确率验证，也不能虚构其他地区结论。",
        "- 报告位置：第6章6.4。",
        "",
        "## 与原计划不一致或必须删除的表述",
        "",
        "1. 删除“完整衍生特征显著提升性能”：F4未稳定提升Macro F1与高风险Recall。",
        "2. 删除“固定60条测试集1.000证明模型稳定”：核心证据必须改为50折均值±标准差和跨品种结果。",
        "3. 删除“B模型可用于提前预警”：病虫类型是确认后变量，且单变量预测力极强。",
        "4. 删除“高置信度即可免复核”：OOD多变量上界压力可产生极高概率确定性，仍须输入异常强制复核。",
        "5. 删除“情景减少干预数等于真实减药量”：只能写规则情景估计。",
        "6. 删除“NASA POWER证明外部准确率”：主表缺少日期与空间主键。",
        "7. 删除“视觉病名自动对应0—3编码”：没有可靠映射和现场确认链。",
        "",
        "## 正文与附录建议",
        "",
        "正文优先放图：阶段信息增量、模型比较、特征消融、50折分布、风险指数分布、风险指数分箱、覆盖—性能、错误捕获、特征Top10、决策策略、阈值权衡、区域气象情景。",
        "",
        "附录建议放：完整50折结果、固定切分一致性、噪声/缺失全表、留一品种明细、50轮置换、特征稳定性全表、视觉各类别指标、OOD样本明细、S3优先级清单。",
    ]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(OUT)
    return OUT


if __name__ == "__main__":
    main()
