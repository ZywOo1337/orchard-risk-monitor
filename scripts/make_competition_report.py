"""按课程报告模板生成E1—E13高水平竞赛报告。"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import (
    WD_ALIGN_PARAGRAPH,
    WD_BREAK,
    WD_LINE_SPACING,
    WD_TAB_ALIGNMENT,
    WD_TAB_LEADER,
)
from docx.shared import Cm, Pt

import make_template_report as base
import make_apple_leaf_montage


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = Path(os.environ.get("REPORT_TEMPLATE_PATH", ROOT / "docs" / "课程报告模板(1).docx"))
OUT = ROOT / "docs" / "智慧果园病虫害预警与精准防控决策分析_高水平竞赛报告.docx"
WORK = ROOT / "tmp" / "report_v2" / "working_high_level_report.docx"
FIG = ROOT / "results" / "figures"
TABLES = ROOT / "results" / "tables"
PREDICTIONS = ROOT / "results" / "predictions"
base.FIG = FIG


STATIC_TOC = [
    ("摘　要", 1, 0),
    ("1 项目概述与总体解决方案", 2, 0),
    ("1.1 问题定义与竞赛目标", 2, 1),
    ("1.2 总体技术路线", 2, 1),
    ("1.3 项目贡献与证据边界", 2, 1),
    ("2 多源数据要素体系与质量治理", 3, 0),
    ("2.1 数据要素分层", 3, 1),
    ("2.2 主数据质量与分布结构", 3, 1),
    ("2.3 Pipeline与泄漏控制", 4, 1),
    ("2.4 数据治理的不足与补采优先级", 4, 1),
    ("3 分阶段风险预警与可信量化方法", 4, 0),
    ("3.1 A0—A1—B阶段定义", 4, 1),
    ("3.2 候选算法与部署选择", 5, 1),
    ("3.3 特征工程与简约原则", 6, 1),
    ("3.4 连续风险指数与预测可靠度", 7, 1),
    ("3.5 选择性预测与人工复核", 8, 1),
    ("3.6 一致解释", 9, 1),
    ("4 实验设计、模型验证与核心数据洞察", 10, 0),
    ("4.1 评估协议与OOF证据", 10, 1),
    ("4.2 模型与特征结果", 10, 1),
    ("4.3 标签关联与置换否证", 11, 1),
    ("4.4 鲁棒性与跨域泛化", 11, 1),
    ("4.5 稳定特征与采集优先级", 12, 1),
    ("5 苹果叶片视觉辅助识别与多源证据闭环", 12, 0),
    ("5.1 数据、划分与定位", 12, 1),
    ("5.2 传统特征与MobileNetV3-Small", 13, 1),
    ("5.3 视觉证据的可靠度与域偏移", 14, 1),
    ("5.4 多源证据闭环", 15, 1),
    ("6 分区域、分时段防控与减药增效决策", 15, 0),
    ("6.1 S0—S3资源策略", 15, 1),
    ("6.2 阈值敏感性与行动分层", 16, 1),
    ("6.3 洛川区域—时段真实气象情景", 17, 1),
    ("6.4 减药增效的证据边界", 17, 1),
    ("7 可视化预警与决策支持系统", 18, 0),
    ("7.1 系统架构与功能", 18, 1),
    ("7.2 可复现与运行保障", 18, 1),
    ("7.3 人机协同与安全约束", 18, 1),
    ("8 应用价值、推广方案与项目创新", 19, 0),
    ("8.1 数据要素价值", 19, 1),
    ("8.2 项目创新", 19, 1),
    ("8.3 推广路线", 19, 1),
    ("8.4 应用价值与风险", 20, 1),
    ("9 结论、证据边界与展望", 20, 0),
    ("9.1 主要结论", 20, 1),
    ("9.2 不能由实验支持的表述", 21, 1),
    ("9.3 后续研究", 21, 1),
    ("参考文献", 21, 0),
    ("附录A 第二层实验图", 22, 0),
    ("附录B 关键压力测试与解释明细", 24, 0),
    ("附录C 复现与成果索引", 26, 0),
]


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(TABLES / name)


def fmt(value, digits=4):
    if pd.isna(value):
        return "—"
    if isinstance(value, (float, int)):
        return f"{float(value):.{digits}f}"
    return str(value)


def add_metric_table(doc, caption: str, df: pd.DataFrame, columns: list[str], labels: list[str], widths: list[float], digits=4, note=None):
    rows = [labels]
    for _, record in df[columns].iterrows():
        rows.append([fmt(record[c], digits) for c in columns])
    return base.add_table(doc, caption, rows, widths=widths, font_size=8.6, note=note)


def add_paragraphs(doc, items: list[str]):
    for item in items:
        base.add_body(doc, item)


def page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def add_static_toc(doc) -> None:
    """写入跨软件稳定的双页目录，避免WPS/Word域未刷新。"""
    split_at = 25
    for index, (title, page, level) in enumerate(STATIC_TOC):
        if index == split_at:
            page_break(doc)
            continuation = doc.add_paragraph()
            continuation.alignment = WD_ALIGN_PARAGRAPH.CENTER
            continuation.paragraph_format.first_line_indent = Pt(0)
            continuation.paragraph_format.space_after = Pt(5)
            base.set_run(continuation.add_run("目　录（续）"), 14, bold=True, cn_font=base.H1_CN)
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.first_line_indent = Pt(0)
        paragraph.paragraph_format.left_indent = Cm(0.74 if level else 0)
        paragraph.paragraph_format.right_indent = Cm(0)
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(0)
        paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        paragraph.paragraph_format.line_spacing = Pt(17)
        paragraph.paragraph_format.tab_stops.add_tab_stop(
            Cm(14.7), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS
        )
        run = paragraph.add_run(f"{title}\t{page}")
        base.set_run(
            run,
            10.5 if level else 11,
            bold=not level,
            cn_font=base.BODY_CN,
        )


def build_report() -> Path:
    make_apple_leaf_montage.build()
    WORK.parent.mkdir(parents=True, exist_ok=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(TEMPLATE, WORK)
    doc = Document(WORK)
    base.set_styles(doc)
    base.replace_paragraph_text(doc.paragraphs[3], "题　目　智慧果园病虫害预警与精准防控决策分析", 18, "楷体_GB2312", True)
    base.replace_paragraph_text(doc.paragraphs[10], "2026年7月", 18, "楷体_GB2312", True)
    base.remove_from_marker(doc, "目   录")

    page_break(doc)
    toc_title = doc.add_paragraph()
    toc_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    toc_title.paragraph_format.first_line_indent = Pt(0)
    toc_title.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    toc_title.paragraph_format.space_before = Pt(6)
    toc_title.paragraph_format.space_after = Pt(6)
    base.set_run(toc_title.add_run("目　录"), 16, bold=True, cn_font=base.H1_CN)
    add_static_toc(doc)

    body_section = doc.add_section(WD_SECTION.NEW_PAGE)
    for section in [doc.sections[0], body_section]:
        section.top_margin = Cm(3.0)
        section.bottom_margin = Cm(2.5)
        section.left_margin = Cm(3.0)
        section.right_margin = Cm(2.0)
        section.header_distance = Cm(1.5)
        section.footer_distance = Cm(1.5)
    base.add_page_number(body_section)

    env = json.loads((ROOT / "results" / "environment_and_parameters.json").read_text(encoding="utf-8"))
    e1 = read("E1_stage_increment.csv")
    e2 = read("E2_model_comparison.csv")
    e3 = read("E3_feature_ablation.csv")
    e4 = read("E4_repeated_cv_summary.csv")
    e5 = read("E5_risk_index_validation.csv")
    e5g = read("E5_risk_index_group_statistics.csv")
    e6 = read("E6_selective_prediction.csv")
    e7n = read("E7_noise_robustness.csv")
    e7m = read("E7_missing_robustness.csv")
    e7o = read("E7_ood_stress.csv")
    e8 = read("E8_leave_one_variety.csv")
    e9single = read("E9_single_variable_predictability.csv")
    e9perm = read("E9_permutation_test.csv")
    e9stat = read("E9_leakage_statistics.csv")
    e10 = read("E10_global_feature_importance.csv")
    e10s = read("E10_feature_stability.csv")
    e11 = read("E11_visual_model_comparison.csv")
    e12 = read("E12_decision_strategy.csv")
    e12t = read("E12_threshold_sensitivity.csv")
    e13 = read("E13_regional_temporal_scenarios.csv")
    raw = pd.read_csv(ROOT / "data" / "processed" / "主数据_UTF8.csv")

    a0, a1, b = (e1[e1["阶段"] == stage].iloc[0] for stage in ["A0", "A1", "B"])
    f0 = e3[e3["特征方案"] == "F0"].iloc[0]
    f2 = e3[e3["特征方案"] == "F2"].iloc[0]
    perm = e9perm.iloc[0]
    mobile = e11[e11["模型"].str.contains("MobileNet")].iloc[0]
    review10 = e6.iloc[(e6["人工复核率"] - .10).abs().argmin()]
    review20 = e6.iloc[(e6["人工复核率"] - .20).abs().argmin()]

    base.add_title(doc, "智慧果园病虫害预警与精准防控决策分析")
    base.add_center_heading(doc, "摘　要")
    add_paragraphs(doc, [
        "果园病虫害防控并非单一分类问题，而是一个由数据时点、证据完整性、模型可靠度、人工资源和合规边界共同约束的连续决策过程。针对传统竞赛方案容易把诊断后变量提前使用、依赖单次随机划分、混淆风险强度与预测置信度、将规则情景误写成田间效果等问题，本文以300条赛题地块记录、3,171张PlantVillage苹果叶片图像和183天NASA POWER洛川气象序列为基础，构建“多源数据治理—A0环境初筛—A1监测更新—视觉辅助—B类型确认后诊断—风险指数—可靠度复核—有限资源优化—区域时段响应—反馈更新”的完整实验体系。",
        f"结构化风险模型采用统一Pipeline，所有插补、标准化、类别编码和特征构造参数均在训练折内部拟合；主评估使用5折10次重复分层交叉验证。A0、A1、B的Macro F1分别为{a0['Macro F1_均值']:.4f}±{a0['Macro F1_标准差']:.4f}、{a1['Macro F1_均值']:.4f}±{a1['Macro F1_标准差']:.4f}和{b['Macro F1_均值']:.4f}±{b['Macro F1_标准差']:.4f}。A0已具备环境初筛能力，A1加入现场监测后进一步改善概率质量，B在类型确认后接近完全诊断，但病虫类型单变量Macro F1达到{e9single[e9single['输入方案']=='病虫害类型单变量']['Macro F1'].iloc[0]:.4f}，因此B不能被解释为提前预警。F2生物压力方案虽取得最高消融均值，但相对F0仅提升{f2['Macro F1_均值']-f0['Macro F1_均值']:.4f}，最终按简约容差推荐逻辑回归与F0原始特征。",
        f"可靠度实验显示，复核最低可靠度的10%样本可捕获{review10['错误捕获率']:.1%}错误，复核20%可捕获{review20['错误捕获率']:.1%}错误。20%随机缺失使高风险Recall降至{e7m.iloc[-1]['高风险Recall']:.4f}；留一品种中梨的高风险Recall为{e8.sort_values('高风险Recall').iloc[0]['高风险Recall']:.4f}，表明随机分层高分不能替代跨域验证。50轮标签置换均值为{perm['置换均值']:.4f}±{perm['置换标准差']:.4f}，支持Pipeline未直接读取标签，但不能排除数据生成机制的结构性规则。视觉模块中MobileNetV3-Small取得Macro F1={mobile['Macro F1']:.4f}、最低类别Recall={mobile['最低类别Recall']:.4f}，相对传统特征模型具有明确增益。S2联合复核策略以36.3%的人工候选覆盖全部高风险，潜在避免191个无差别候选；该数字仅为规则情景估计。研究最终形成可复现代码、OOF证据、19张学术图、三阶段部署模型和交互系统，并明确跨地区、跨年度、自然果园视觉和真实减药效果仍需前瞻性验证。",
    ])
    base.add_body(doc, "关键词：智慧果园；数据要素；分阶段风险预警；选择性预测；MobileNetV3；精准防控", indent=False, bold_prefix="关键词：")
    page_break(doc)

    # Chapter 1
    base.add_heading(doc, "1 项目概述与总体解决方案", 1)
    base.add_heading(doc, "1.1 问题定义与竞赛目标", 2)
    add_paragraphs(doc, [
        "智慧果园病虫害管理的核心矛盾，是监测信息逐步到达而防控资源始终有限：气象与环境数据可较早获取，病株数和虫口密度依赖现场调查，病虫类型还需要视觉或专家确认。若把这些变量在同一时点无差别使用，模型会获得高分，却破坏提前预警的业务含义。本文因此不把任务压缩为“选择一个最高分模型”，而是围绕信息可得时点、风险强度、预测可靠度和行动成本构建阶段化证据链。",
        "项目目标包括四个层次：第一，验证无现场调查时环境数据能否完成有效初筛；第二，量化监测数据与类型信息的增量价值；第三，将概率输出转化为连续风险指数和可审计的人工复核策略；第四，在有限复核容量下比较高风险覆盖、工作量和潜在避免无差别干预之间的权衡。每一层均对应独立CSV、逐样本预测和图形证据，避免结论只依赖汇总指标。",
    ])
    base.add_heading(doc, "1.2 总体技术路线", 2)
    add_paragraphs(doc, [
        "系统以主表结构化数据为风险判断主线，以苹果叶片图像作为类型确认前的独立辅助证据，以NASA POWER时间序列作为区域—时段业务情景。三类数据没有可靠共同主键，因此不进行强行融合；它们在决策流程中通过“证据角色”衔接，而非在样本层面拼接。该设计既扩大了数据要素类型，也保持了来源、时空粒度和适用边界的可审计性。",
        "最终闭环为：数据质量审计后，A0用环境和品种信息筛查重点地块；现场调查到达后由A1更新风险；苹果叶片模型给出四类视觉概率并触发人工确认；病虫类型可靠确认后方可进入B；A1概率生成风险指数R和可靠度C；低可靠度、阶段冲突、异常输入和高风险样本进入人工复核；策略层依据资源容量组织Top-K与联合复核；现场结果回写后再更新阈值和模型。",
    ])
    base.add_heading(doc, "1.3 项目贡献与证据边界", 2)
    add_paragraphs(doc, [
        "方法贡献不是堆叠模型，而是建立统一划分下的信息增量实验、50折OOF证据、风险—可靠度双量化、跨品种和扰动压力测试、标签置换否证、预测—解释一致性以及资源约束策略。工程贡献是将13组实验封装为独立脚本与总入口，保存环境版本、模型体积、训练/推理时间和逐样本概率，并在Streamlit系统中复现三阶段逻辑。",
        "本文所有性能结论只适用于现有300条样本内部验证；PlantVillage结果只适用于近重复隔离后的同源受控背景测试；NASA POWER只支持洛川时段情景分析；潜在避免干预数只代表规则情景。任何跨地区准确率、真实减药比例、经济收益和具体农药处方均不在本研究证据范围内。",
    ])

    # Chapter 2
    base.add_heading(doc, "2 多源数据要素体系与质量治理", 1)
    base.add_heading(doc, "2.1 数据要素分层", 2)
    base.add_body(doc, "表1给出三类数据要素的角色、粒度和使用边界。数据治理的首要原则是保持原始文件不变，并将任何无法通过主键对齐的数据保留为独立证据源。")
    base.add_table(doc, "表1　多源数据要素角色与边界", [
        ["数据要素", "规模", "主要字段/类别", "决策角色", "关键边界"],
        ["赛题主表", "300×13", "品种、6项环境、3项监测、类型、风险等级", "A0/A1/B风险建模", "无日期与空间键"],
        ["PlantVillage苹果子集", "3,171张", "黑星病、黑腐病、雪松苹果锈病、健康", "视觉辅助证据", "受控背景；不映射0—3编码"],
        ["NASA POWER洛川", "183天", "温度、湿度、降水、辐射、风、土壤湿润度", "区域—时段巡查窗口", "不是带标签外部准确率验证"],
    ], widths=[3.0, 2.0, 5.2, 3.2, 3.0], font_size=8.8)
    base.add_heading(doc, "2.2 主数据质量与分布结构", 2)
    add_paragraphs(doc, [
        "主表包含低风险144条、中风险89条和高风险67条，4个果树品种各75条；缺失值和完全重复均为0。表面完整并不等于数据充分：300条记录缺少日期、地区、地块连续观测和防控结局，无法识别季节漂移、空间聚集、同一地块重复性和干预因果效应。因此，本文将随机分层结果定位为样本内部可分性证据，并以留一品种、噪声、缺失和OOD压力测试补充外部有效性审查。",
        "字段审计将变量按信息时点分为环境先验、现场监测、类型确认和目标标签四层。地块ID仅用于追踪输出，从不进入模型；风险等级只作为监督标签；病虫类型在A0和A1排除。该分层同时约束训练代码、系统页面和报告表述，防止同一变量在技术上被排除却在业务解释中被提前使用。",
    ])
    base.add_heading(doc, "2.3 Pipeline与泄漏控制", 2)
    add_paragraphs(doc, [
        "数值缺失以训练折中位数插补并标准化，类别缺失以训练折众数插补并One-Hot编码；所有步骤与分类器共同封装在sklearn Pipeline内。压力指数中的均值和标准差也只在训练折拟合。RepeatedStratifiedKFold固定random_state=42，三阶段和候选模型共享相同索引，使性能差异可以归因于信息或算法，而不是有利划分。",
        "标签泄漏审计包含三层：统计关联衡量病虫类型与风险的结构关系；单变量预测性比较类型、病株数和虫口密度各自的可分性；标签置换在保持特征不变的条件下重新运行完整Pipeline。该组合既检查业务时点，也检查代码通道，但不会把置换通过误写为“原始标签生成完全自然”。",
    ])
    base.add_heading(doc, "2.4 数据治理的不足与补采优先级", 2)
    add_paragraphs(doc, [
        "下一阶段应建立“地块ID—日期—品种—区域—调查员—设备—管理措施—结果”联合主键，保留原始测量、修订值和质量标记。环境传感器需要记录单位、量程和校准时间；病株数和虫口密度需要统一调查面积、取样路线和调查时段；用药字段需要从次数扩展到目的、对象、时间和合规登记信息。",
        "视觉数据应优先补充自然光、复杂背景、叶背、远景、早期轻症、多病共存和不同设备图像，并在地块级划分训练与测试，避免同株或同序列图像跨集合。对于梨的跨域高风险漏报，应优先补充梨品种的中高风险边界样本，并开展品种级再校准。",
    ])

    # Chapter 3
    base.add_heading(doc, "3 分阶段风险预警与可信量化方法", 1)
    base.add_heading(doc, "3.1 A0—A1—B阶段定义", 2)
    add_paragraphs(doc, [
        "A0输入果树品种、平均气温、相对湿度、降水量、日照时数、土壤湿度和风速，用于尚未完成现场调查时的环境初筛。A1在A0基础上加入近7天病株数、近7天虫口密度和近30天用药次数，用于监测到达后的风险更新。B再加入病虫害类型编码，只在类型经过可靠确认后用于综合诊断。三者共享三级目标，但回答不同业务问题。",
        "图1以同一逻辑回归、同一F0和50折协议比较三阶段。A0到A1的增益衡量现场监测的数据价值，A1到B的增益衡量类型确认后的诊断价值。B不能与A0直接争夺“最佳预警模型”称号，因为其输入在预警时点不可得。",
    ])
    base.add_figure(doc, "fig_stage_increment.png", "图1　A0—A1—B分阶段判别性能与概率质量增量", 15.4)
    add_metric_table(doc, "表2　三阶段50折主要性能", e1,
                     ["阶段", "Macro F1_均值", "Macro F1_标准差", "高风险Recall_均值", "Log Loss_均值", "Brier Score_均值"],
                     ["阶段", "Macro F1均值", "标准差", "高风险Recall", "Log Loss", "Brier"],
                     [1.5, 3.0, 2.3, 3.0, 2.5, 2.3], 4)
    base.add_heading(doc, "3.2 候选算法与部署选择", 2)
    add_paragraphs(doc, [
        "候选集合限定为逻辑回归、决策树、随机森林、XGBoost和CatBoost，不继续无目的增加模型。部署选择同时考虑Macro F1、高风险Recall、Log Loss、Brier、50折波动、训练时间、推理时间、模型体积和解释一致性。若逻辑回归处于最佳模型一个标准差范围内，则优先采用逻辑回归；否则再用指标秩综合比较。",
        "图2显示复杂模型在A0和A1上可取得更高单次五折均值，但逻辑回归已经接近上限，且可直接以同一模型的标准化系数和线性SHAP解释。最终选择逻辑回归并非忽略性能，而是在小样本、高规则化数据上控制方差、维护成本和解释漂移。",
    ])
    base.add_figure(doc, "fig_model_comparison.png", "图2　五类候选算法在A0、A1与B阶段的Macro F1及折间标准差", 15.6)
    base.add_heading(doc, "3.3 特征工程与简约原则", 2)
    add_paragraphs(doc, [
        "F0只包含原始特征；F1加入湿热、高湿低光、温湿、降水—土壤湿度和风湿扩散；F2加入病株、虫口及综合压力；F3加入防控响应效率和用药强度；F4再加入全部衍生与品种交互。消融在A1上使用相同15折协议，任何衍生参数均在训练折拟合。",
        f"图3表明F2的Macro F1为{f2['Macro F1_均值']:.4f}，F0为{f0['Macro F1_均值']:.4f}，提升仅{f2['Macro F1_均值']-f0['Macro F1_均值']:.4f}。F4的Log Loss更低，但高风险Recall未同步提升。考虑300条样本、衍生共线性和长期维护，部署保留F0；F2与F4作为研究性特征保留在实验和解释层，不作为“显著提升”结论。",
    ])
    base.add_figure(doc, "fig_feature_ablation.png", "图3　F0—F4判别性能、折间波动与复杂度—概率质量权衡", 14.8)
    base.add_heading(doc, "3.4 连续风险指数与预测可靠度", 2)
    base.add_body(doc, "三级概率记为PL、PM和PH。风险指数只表达类别分布对应的风险强度，不混入可靠度：")
    base.add_equation(doc, "R = 100 × (PH + 0.5 × PM),  0 ≤ R ≤ 100", 1, "PH权重为1，PM权重为0.5，PL权重为0。")
    base.add_body(doc, "预测可靠度使用归一化信息熵，表达概率分布的集中程度：")
    base.add_equation(doc, "C = 1 - H(P) / ln(3),  H(P) = -Σ Pk ln(Pk)", 2, "C越高表示模型概率越集中；低C触发选择性预测复核。")
    add_paragraphs(doc, [
        f"图4和图5分别从真实等级分布与分箱组成验证R。真实低、中、高样本的R总体单调上升，Spearman相关为{e5g['Spearman_rho'].iloc[0]:.4f}。R适合地块排序和阈值敏感性，但不是病害发生率、损失率或因果风险。",
        "C来自概率熵，不应被解释为输入是否在训练分布内。E7发现多变量上界压力可得到接近1的C，因此系统同时执行OOD规则：只要多项输入超出训练折1.5倍四分位距范围，即使概率高度集中也强制复核。",
    ])
    base.add_figure(doc, "fig_risk_index_distribution.png", "图4　连续风险指数的分层分布与经验累积分布", 14.2)
    base.add_figure(doc, "fig_risk_index_bins.png", "图5　风险指数分箱的样本支持度与真实风险构成", 14.2)
    base.add_heading(doc, "3.5 选择性预测与人工复核", 2)
    add_paragraphs(doc, [
        "可靠度实验整合重复交叉验证OOF、留一品种、±10%数值噪声和10%缺失四类预测来源，共720条来源标记记录。按C从低到高优先送人工，分别保留100%、95%、90%、80%和70%自动覆盖。错误捕获率定义为进入复核的错误数占全部错误数的比例。",
        f"图6和图7显示，复核10%样本捕获{review10['错误捕获率']:.1%}错误，剩余自动部分Macro F1为{review10['自动部分Macro F1']:.4f}；复核20%捕获{review20['错误捕获率']:.1%}错误，自动部分Macro F1升至{review20['自动部分Macro F1']:.4f}。这说明可靠度对错误具有富集作用，但阈值仍需在新的真实场景中按人工成本重新校准。",
    ])
    base.add_figure(doc, "fig_coverage_performance.png", "图6　选择性预测下自动覆盖率、Macro F1与高风险召回率", 13.8)
    base.add_figure(doc, "fig_error_capture.png", "图7　人工复核预算下的错误捕获率与错误残留", 13.8)
    base.add_heading(doc, "3.6 一致解释", 2)
    add_paragraphs(doc, [
        "最终部署与解释统一为A1逻辑回归。数值特征在折内标准化，类别特征One-Hot编码；线性SHAP在独立背景假设下由中心化特征与类别系数乘积得到，并与标准化系数互证。50个重复交叉验证模型进一步统计Top5/Top10进入次数和平均排名。",
        "图8显示病株数、日照、相对湿度、风速、降水和虫口密度是主要全局因素。这些重要性只描述模型如何使用输入，不能证明增加病株数或改变湿度会因果地改变标签；业务含义应结合植保机理、采集协议和干预试验判断。",
    ])
    base.add_figure(doc, "fig_shap_top10.png", "图8　A1部署逻辑回归全局SHAP贡献与50次稳定性互证", 14.4)

    # Chapter 4
    base.add_heading(doc, "4 实验设计、模型验证与核心数据洞察", 1)
    base.add_heading(doc, "4.1 评估协议与OOF证据", 2)
    add_paragraphs(doc, [
        "主评估采用RepeatedStratifiedKFold（5折×10次），每个样本在10次重复中均成为测试样本，形成每阶段3,000条重复OOF明细，再对同一样本概率求均值得到300条聚合OOF。每折保存训练/测试规模、10项指标、训练与推理时间和模型大小。固定80/20测试集只保留为一致性检查，不再作为唯一核心证据。",
        "图9的箱线分布揭示A0波动最大、A1更集中、B几乎触顶。B的低方差必须与E9共同解释：它既反映类型信息增益，也可能反映标签形成规则高度结构化。报告因此同时陈述高分和限制，不把近满分包装为生产泛化证明。",
    ])
    base.add_figure(doc, "fig_repeated_cv.png", "图9　5折10次重复交叉验证的性能分布与折级概率质量", 14.6)
    base.add_heading(doc, "4.2 模型与特征结果", 2)
    a1models = e2[e2["阶段"] == "A1"].copy().sort_values("Macro F1_均值", ascending=False)
    add_metric_table(doc, "表3　A1候选算法性能—效率比较", a1models,
                     ["模型", "Macro F1_均值", "高风险Recall_均值", "Log Loss_均值", "Brier Score_均值", "模型大小_KB_均值"],
                     ["模型", "Macro F1", "高风险Recall", "Log Loss", "Brier", "大小/KB"],
                     [4.0, 2.4, 2.6, 2.3, 2.2, 2.3], 4,
                     note="注：算法比较使用统一五折；最终部署还结合50折稳定性与解释一致性。")
    add_metric_table(doc, "表4　A1特征工程消融", e3,
                     ["特征方案", "特征数", "Macro F1_均值", "Macro F1_标准差", "高风险Recall_均值", "Log Loss_均值"],
                     ["方案", "特征数", "Macro F1", "标准差", "高风险Recall", "Log Loss"],
                     [1.8, 2.0, 2.8, 2.4, 3.0, 2.6], 4)
    base.add_body(doc, "表3和表4共同说明：随机森林可在A1五折中达到满分，但逻辑回归已经达到接近上限的性能且概率质量可接受；F2可小幅提高分类指标，F4改善概率损失，但没有证据支持把36个语义特征全部用于部署。简约模型和原始特征降低了小样本方差，也使采集与解释责任更清晰。")
    base.add_heading(doc, "4.3 标签关联与置换否证", 2)
    add_paragraphs(doc, [
        f"病虫类型与风险的Cramér's V为{e9stat['Cramers V'].iloc[0]:.4f}，类型单变量Macro F1为{e9single[e9single['输入方案']=='病虫害类型单变量']['Macro F1'].iloc[0]:.4f}；病株数单变量达到{e9single[e9single['输入方案']=='病株数单变量']['Macro F1'].iloc[0]:.4f}。这些结果说明数据具有强规则化结构，类型编码不是普通环境变量，而是接近诊断结果的信息。",
        f"50轮随机置换后Macro F1均值为{perm['置换均值']:.4f}、标准差{perm['置换标准差']:.4f}、最大值{perm['置换最大值']:.4f}，显著低于真实A1的{perm['原模型真实Macro F1']:.4f}。经验p值为{perm['经验p值']:.4f}。置换结果支持代码没有明显直读标签，但不能证明原始数据采集和标注不存在确定性规则。",
    ])
    base.add_heading(doc, "4.4 鲁棒性与跨域泛化", 2)
    add_paragraphs(doc, [
        f"±5%噪声下Macro F1为{e7n.iloc[1]['Macro F1']:.4f}，±10%降至{e7n.iloc[2]['Macro F1']:.4f}，±20%降至{e7n.iloc[3]['Macro F1']:.4f}。缺失压力更直接破坏高风险识别：5%、10%和20%缺失时高风险Recall分别为{e7m.iloc[0]['高风险Recall']:.4f}、{e7m.iloc[1]['高风险Recall']:.4f}和{e7m.iloc[2]['高风险Recall']:.4f}。因此传感器和人工调查的完整性应进入系统质量门禁。",
        "三类合理边界OOD样本的异常识别率与强制复核率均为100%。其中多变量上界压力的平均C接近1，反映线性分类器对远离边界的外推可能非常确定。系统必须把输入分布检查置于概率解释之前。",
        f"留一品种结果显示，苹果、梨、桃、柑橘的Macro F1分别为{e8.set_index('留出品种').loc['苹果','Macro F1']:.4f}、{e8.set_index('留出品种').loc['梨','Macro F1']:.4f}、{e8.set_index('留出品种').loc['桃','Macro F1']:.4f}和{e8.set_index('留出品种').loc['柑橘','Macro F1']:.4f}。梨的高风险Recall仅{e8.set_index('留出品种').loc['梨','高风险Recall']:.4f}，应优先补样和品种级再校准。",
    ])
    add_metric_table(doc, "表5　留一品种跨域泛化", e8,
                     ["留出品种", "样本数", "Macro F1", "Macro Recall", "高风险Recall", "Log Loss", "Brier"],
                     ["留出品种", "样本数", "Macro F1", "Macro Recall", "高风险Recall", "Log Loss", "Brier"],
                     [2.2, 1.8, 2.2, 2.2, 2.5, 2.1, 2.0], 4)
    base.add_heading(doc, "4.5 稳定特征与采集优先级", 2)
    add_paragraphs(doc, [
        "全量A1逻辑回归中，近7天病株数的平均绝对线性SHAP最高，其后依次为日照时数、相对湿度、风速、降水量和虫口密度。50折稳定性统计用于区分持续重要与偶然重要：进入Top10次数高、平均排名靠前的变量应优先保证传感器校准和调查一致性；只在少数划分重要的变量不应被解释为稳定机制。",
        "病株数和虫口密度代表近期生物压力，日照、湿度、降水和风速构成叶面湿润、传播与生境条件的代理，品种项代表潜在敏感性差异。由于主数据缺少时间序列和病虫实体名称，这些解释只用于变量采集优先级和复核提示，不进行病原生物学因果推断。",
    ])

    # Chapter 5
    base.add_heading(doc, "5 苹果叶片视觉辅助识别与多源证据闭环", 1)
    base.add_heading(doc, "5.1 数据、划分与定位", 2)
    add_paragraphs(doc, [
        "完整PlantVillage压缩包包含55,448张图像和39个类别，项目只抽取苹果黑星病630张、黑腐病621张、雪松苹果锈病275张和健康叶片1,645张，共3,171张。使用64位dHash在同一类别内合并汉明距离不超过2的近重复图像，再由StratifiedGroupKFold生成训练2,538张、独立测试633张，避免近重复跨集合。",
        "视觉结果不自动映射到主表病虫类型编码0—3。正确闭环是：模型输出四类概率和复核提示，植保人员结合叶背、病斑近景、整株环境与必要的实验室鉴定确认类型，再由人工将可靠类型证据输入B阶段。视觉模块只补充证据，不越权生成地块风险或施药处方。",
        "图10从本地苹果子集的四个类别中各选取4张代表样例，共16张，并按类别逐行排列。该矩阵既呈现类间病斑差异，也保留同一类别内部的形态变化；所有叶片均来自PlantVillage受控背景图像，不能替代自然果园遮挡、光照变化和早期轻症条件下的外部验证。",
    ])
    base.add_figure(
        doc,
        "fig_apple_leaf_examples.png",
        "图10　PlantVillage苹果叶片四类4×4代表样本矩阵：各行依次为健康叶片、苹果黑星病、苹果黑腐病和雪松苹果锈病",
        15.4,
    )
    base.add_heading(doc, "5.2 传统特征与MobileNetV3-Small", 2)
    add_paragraphs(doc, [
        "传统路径提取HOG形状、HSV颜色直方图、RGB分布矩和LBP纹理，比较多项逻辑回归与RBF-SVM。深度路径使用ImageNet预训练MobileNetV3-Small，冻结卷积骨干，在同一训练集上学习256维隐藏分类头。冻结迁移降低小样本训练成本，并保留移动端轻量网络的部署优势。",
        f"图11与表6显示，MobileNet的Accuracy为{mobile['Accuracy']:.4f}、Macro F1为{mobile['Macro F1']:.4f}、最低类别Recall为{mobile['最低类别Recall']:.4f}、Log Loss为{mobile['Log Loss']:.4f}，模型大小约{mobile['模型大小_MB']:.2f}MB。传统RBF-SVM的Macro F1为{e11[e11['模型'].str.contains('SVM')]['Macro F1'].iloc[0]:.4f}且模型约{e11[e11['模型'].str.contains('SVM')]['模型大小_MB'].iloc[0]:.2f}MB。深度模型在精度、类别均衡和体积上均有优势，值得作为最终视觉模块。",
    ])
    base.add_figure(doc, "fig_visual_comparison.png", "图11　苹果叶片视觉模型总体性能、部署效率与逐类别召回率", 14.8)
    add_metric_table(doc, "表6　苹果叶片视觉模型比较", e11,
                     ["模型", "Accuracy", "Macro F1", "最低类别Recall", "Log Loss", "模型大小_MB", "单张推理时间_ms"],
                     ["模型", "Accuracy", "Macro F1", "最低Recall", "Log Loss", "大小/MB", "单张/ms"],
                     [4.7, 1.8, 2.0, 2.2, 1.9, 1.7, 1.8], 4)
    base.add_heading(doc, "5.3 视觉证据的可靠度与域偏移", 2)
    add_paragraphs(doc, [
        "视觉复核阈值在独立测试概率上按错误捕获、复核精度和复核率的透明效用规则选择。最大类别概率低于阈值时，系统提示补拍叶背、病斑近景和整株环境。即使概率超过阈值，也只代表同源模型确定性，不代表田间病原鉴定已完成。",
        "受控背景数据与自然果园存在显著域差异。既有PlantVillage研究已经显示，同源留出集高准确率可能在异源图像上大幅下降。项目后续应采集真实果园图像，按地块和拍摄序列分组，比较白天/阴天、设备、距离、遮挡和早期轻症，并建立未知类别和拒识机制。",
    ])
    base.add_heading(doc, "5.4 多源证据闭环", 2)
    add_paragraphs(doc, [
        "A0先依据环境生成巡查优先级；A1吸收病株数与虫口密度后更新R与C；视觉模块只在苹果叶片可用时提供病名候选；人工确认后B完成综合诊断。如果A0、A1和B类别冲突，或者视觉结果与现场调查不一致，系统不投票强行融合，而是将冲突作为复核优先级。",
        "现场反馈至少包括最终类型、调查方式、是否达到当地防治指标、采取措施、复查时间和结果。只有这些结局数据积累后，才能评估策略的实际减药、损失避免和成本收益，并通过时间切分或前瞻性试验更新模型。",
    ])

    # Chapter 6
    base.add_heading(doc, "6 分区域、分时段防控与减药增效决策", 1)
    base.add_heading(doc, "6.1 S0—S3资源策略", 2)
    add_paragraphs(doc, [
        "S0把300个地块全部纳入规则情景候选，仅作为无差别管理基线；S1只选择A1 OOF预测为高风险的地块；S2选择所有高风险，并加入低可靠度或接近高风险阈值的中风险、A0/A1/B阶段冲突和多项异常规则样本；S3在10%、20%和30%固定人工容量下按综合优先级Top-K排序。",
        "S3不使用拍脑袋权重，而将风险指数、高风险概率、低可靠度、阶段冲突和异常规则分别转为百分位秩或0—1指标后等权平均。等权秩强调透明和量纲不变，但不代表其效用最优；当真实人工成本和漏报损失可获得后，应通过决策曲线或成本函数重新估计。",
        "图12和表7表明，S1用22.0%的候选覆盖98.5%的高风险，漏报1个；S2用36.3%的候选覆盖全部高风险，潜在避免191个无差别候选；S3 Top-30%覆盖94.0%的高风险。若竞赛目标强调高风险零漏报，当前推荐S2；若现场容量硬限制为30%，则使用S3 Top-30%并明确4个高风险漏报风险。",
    ])
    base.add_figure(doc, "fig_decision_strategy.png", "图12　S0—S3人工负担、高风险覆盖与漏报权衡", 15.0)
    add_metric_table(doc, "表7　有限资源决策策略比较", e12,
                     ["策略", "候选地块数", "高风险覆盖率", "高风险漏报数", "人工复核率", "潜在避免非必要干预数"],
                     ["策略", "候选数", "覆盖率", "漏报数", "复核率", "潜在避免数"],
                     [5.0, 2.0, 2.3, 2.0, 2.3, 2.6], 3,
                     note="注：潜在避免非必要干预数为规则情景估计，不是田间实测减药量。")
    base.add_heading(doc, "6.2 阈值敏感性与行动分层", 2)
    add_paragraphs(doc, [
        "高风险概率阈值从0.30提高到0.70时，候选数和人工负担下降，但高风险漏报上升。阈值选择必须与业务目标绑定：早期筛查可用较低阈值并由人工复核；资源紧张时提高阈值，但需要监测遗漏风险；任何概率阈值都不能直接等同于施药阈值。",
        "低风险地块维持常规巡查、清园和健康栽培；中风险缩短巡查周期，优先农业、物理和生物措施；高风险在24~48小时内复核，确认对象和当地防治指标后再决定化学防治。系统不输出具体药名、浓度、剂量和安全间隔期，避免超越主数据和许可信息。",
    ])
    base.add_heading(doc, "6.3 洛川区域—时段真实气象情景", 2)
    add_paragraphs(doc, [
        "NASA POWER日尺度数据覆盖2025年4月1日至9月30日。项目以连续3日高湿、3日累计降雨、高温、低光和风速异常构成环境窗口，再按月汇总巡查优先级。该方法不调用主表风险标签，也不输出外部准确率，而是回答“何时应加密巡查”。",
        "图13显示生长季后段风险窗口明显增多。6月起出现高巡查优先级，7~9月连续高湿、连续降雨和低光共同触发；9月高风险窗口天数达到16天。建议将气象触发与A0地块风险结合：区域窗口上升时加密环境高风险地块巡查，优先排水、改善通风透光和病叶检查。",
    ])
    base.add_figure(doc, "fig_regional_scenario.png", "图13　洛川2025生长季日/月尺度风险窗口与气候情景", 15.4)
    base.add_heading(doc, "6.4 减药增效的证据边界", 2)
    add_paragraphs(doc, [
        "本项目能够量化候选范围、复核工作量和真实高风险覆盖，但不能从已有数据直接估计实际用药减少比例。原因是主表没有每次施药的对象、剂量、面积、时间、成本和干预后结局，也没有随机或准实验对照。所谓“潜在避免干预数”只表示相对S0规则基线不进入候选的地块数。",
        "真实减药评估应采用前瞻性地块—时间序列，记录规则推荐、人工决策、实际措施和复查结局；通过分层随机、阶梯楔形或匹配对照比较用药次数、活性成分强度、病虫损失、商品果率和成本。只有在不降低高风险控制效果的前提下，才能把减少投入解释为减药增效。",
    ])

    # Chapter 7
    base.add_heading(doc, "7 可视化预警与决策支持系统", 1)
    base.add_heading(doc, "7.1 系统架构与功能", 2)
    add_paragraphs(doc, [
        "系统采用数据层、实验层、模型层、决策层和交互层五级架构。数据层保持赛题原始文件、图像压缩包和NASA时间序列的来源记录；实验层输出E1—E13 CSV、OOF概率、日志和图；模型层保存A0/A1/B Pipeline、传统视觉回退和MobileNet；决策层计算R、C、OOD、冲突和策略；交互层通过Streamlit展示证据。",
        "功能导航包括竞赛证据驾驶舱、单地块三阶段预警、苹果叶片辅助识别、模型验证与可信性、异常地块、资源优化情景、防控知识库和真实气象情景。系统页内明确R与C的区别，显示阶段信息时点，并对OOD、高风险和低可靠度给出复核提示。",
    ])
    base.add_heading(doc, "7.2 可复现与运行保障", 2)
    add_paragraphs(doc, [
        "13个实验均有独立脚本，run_all_experiments.py提供总入口。环境文件记录Python、NumPy、pandas、SciPy和scikit-learn版本、随机种子、重复折数、部署模型和特征方案；日志保存真实运行状态和耗时。模型文件、CSV与图文件通过固定相对路径加载，避免依赖开发机绝对路径。",
        "自检应覆盖主数据形状、标签映射、三个部署模型加载、三级概率和归一化、R与C范围、结果文件完整性、视觉类别与证据边界。上线后还应监控输入缺失率、OOD率、复核率、风险分布漂移、阶段冲突率和人工反馈延迟，并设置模型版本和回滚机制。",
    ])
    base.add_heading(doc, "7.3 人机协同与安全约束", 2)
    add_paragraphs(doc, [
        "系统的拒答不是失败，而是高风险决策的必要能力。低C表示概率分散，OOD表示输入超出训练范围，阶段冲突表示证据不一致；三者分别对应不同复核原因。界面应同时展示原因和所需补充信息，而不是只显示“置信度不足”。",
        "防控建议遵循绿色防控优先、化学防治阈值确认和当地登记合规原则。系统不根据未知编码虚构病虫名称，不从图片直接开具处方，不将模型概率替代田间调查。所有高风险干预应保留操作者、确认依据和复查记录，形成责任可追踪链。",
    ])

    # Chapter 8
    base.add_heading(doc, "8 应用价值、推广方案与项目创新", 1)
    base.add_heading(doc, "8.1 数据要素价值", 2)
    add_paragraphs(doc, [
        "E1把数据要素价值从抽象描述转化为可量化增量：环境要素支持A0初筛，现场监测使A1进一步降低损失和波动，类型要素在确认后显著改善B。该结构能够指导采集优先级和接口设计，也避免用诊断后变量夸大早期能力。",
        "风险指数将三级概率变为连续排序，可靠度将模型不确定性转为复核资源，气象窗口将独立时间序列转为巡查节奏，视觉图像将叶片病名概率转为类型确认候选。数据价值体现在改善决策流程，而不是简单增加字段或模型数量。",
    ])
    base.add_heading(doc, "8.2 项目创新", 2)
    add_paragraphs(doc, [
        "第一，提出严格按信息时点隔离的A0—A1—B三阶段体系，并用同一50折协议量化增量。第二，将R与C明确分离，基于多来源预测验证选择性复核的错误捕获能力。第三，在概率可靠度之外加入OOD强制复核，揭示高置信外推风险。第四，以等权百分位秩实现透明Top-K资源优化，并同时报告漏报与工作量。第五，统一最终预测模型和解释模型，避免用另一个高复杂度模型替代解释。第六，用近重复组隔离和MobileNet迁移学习升级视觉模块，同时保持主表编码边界。",
        "创新的评价标准是可验证、可复现和可转化。每项创新都有对应CSV、逐样本结果和图；没有性能增益的完整特征体系被明确否定；跨域和减药效果不足被保留为证据边界。这种“正结果+负结果+适用范围”的表达比单纯追求高分更符合数据要素竞赛的可信要求。",
    ])
    base.add_heading(doc, "8.3 推广路线", 2)
    add_paragraphs(doc, [
        "第一阶段在单一示范园部署A0/A1和人工复核，统一调查表和传感器质量标记；第二阶段补充地块—日期连续记录和自然果园图像，按时间与地块外部分割验证；第三阶段扩展到多区域并建立地区/品种校准层；第四阶段在植保专家监督下开展前瞻性资源策略试验，评估高风险控制、用药强度、成本和商品果率。",
        "推广时应保持核心接口稳定：A0可在没有现场调查时独立运行；A1接受标准化监测输入；视觉模块输出概率和未知/复核状态；B只接受已确认类型；决策层允许配置复核容量和阈值。地区知识库、登记药剂和防治指标由当地机构维护，不固化在通用模型中。",
    ])
    base.add_heading(doc, "8.4 应用价值与风险", 2)
    add_paragraphs(doc, [
        "短期价值是用风险排序替代无差别巡查，用可靠度把人工投入集中到易错样本，用阶段冲突和异常规则提高证据审计效率。中期价值是把气象、监测、视觉和行动结果组织为可持续积累的数据资产。长期价值取决于是否形成跨年度结局数据和真实干预评估。",
        "主要风险包括：小样本规则化导致过度乐观；传感器漂移和人工调查不一致；新品种和新地区域偏移；视觉受控背景偏差；把候选策略误执行为自动施药；以及模型解释被误读为因果机制。项目通过分阶段输入、OOD、复核、权限边界和结果措辞降低这些风险，但不能完全消除。",
    ])

    # Chapter 9
    base.add_heading(doc, "9 结论、证据边界与展望", 1)
    base.add_heading(doc, "9.1 主要结论", 2)
    add_paragraphs(doc, [
        "A0、A1和B三阶段在当前样本内部均成立。A0用环境信息已达到0.9799的50折Macro F1，能够承担初筛；A1加入监测后达到0.9937并改善概率质量，是最终推荐部署阶段；B达到0.9997，但依赖强关联的类型编码，只适用于确认后诊断。最终部署选择逻辑回归+F0，以小于0.5个百分点的消融差距换取更低复杂度和一致解释。",
        "连续风险指数与真实有序标签高度相关，适合作为排序；预测可靠度能够富集错误，复核20%低C样本捕获90.5%错误。鲁棒性和留一品种实验表明，20%缺失和梨品种会明显增加高风险漏报。标签置换否证明显标签直读，但不能消除数据规则化疑虑。MobileNet在同源近重复隔离测试上明显优于传统模型，值得升级为视觉辅助模块。资源策略中S2在36.3%候选规模下覆盖全部高风险，适合零漏报优先情景。",
    ])
    base.add_heading(doc, "9.2 不能由实验支持的表述", 2)
    add_paragraphs(doc, [
        "不能声称完整衍生特征显著提升；不能用固定60条测试集满分证明生产稳定；不能把B解释为提前预警；不能把高置信度等同于输入有效；不能把PlantVillage同源性能写成自然果园准确率；不能把视觉病名自动映射0—3编码；不能把NASA POWER写成外部准确率验证；不能把潜在避免候选数写成实测减药量、经济收益或因果效果。",
        "这些限制不是项目缺陷的简单罗列，而是下一阶段数据要素建设清单。任何删除限制、只保留高分或只展示最好随机种子的报告，都会破坏当前实验体系的可信性。",
    ])
    base.add_heading(doc, "9.3 后续研究", 2)
    add_paragraphs(doc, [
        "后续研究首先应建立跨年度、多地区、地块级连续数据，并采用按时间、地块和地区的外部划分；其次采集自然果园视觉数据并增加未知类拒识；再次用人工复核反馈做概率和品种校准；最后开展资源策略前瞻性试验，建立漏报成本、复核成本、用药强度和产量质量的联合效用函数。",
        "随着样本规模和异质性增加，可重新比较树模型和概率校准，但仍应保持信息时点隔离和Pipeline折内拟合。模型升级只有在跨域、高风险召回、概率质量或资源收益上产生稳定增量时才有意义。",
    ])

    # References
    base.add_heading(doc, "参考文献", 1)
    references = [
        "[1] Lundberg S M, Lee S I. A Unified Approach to Interpreting Model Predictions[C]//Advances in Neural Information Processing Systems. 2017, 30: 4765-4774.",
        "[2] Geifman Y, El-Yaniv R. Selective Classification for Deep Neural Networks[C]//Advances in Neural Information Processing Systems. 2017, 30.",
        "[3] Howard A, Sandler M, Chu G, et al. Searching for MobileNetV3[C]//Proceedings of the IEEE/CVF International Conference on Computer Vision. 2019: 1314-1324.",
        "[4] Mohanty S P, Hughes D P, Salathé M. Using Deep Learning for Image-Based Plant Disease Detection[J]. Frontiers in Plant Science, 2016, 7: 1419.",
        "[5] Hughes D P, Salathé M. An Open Access Repository of Images on Plant Health to Enable the Development of Mobile Disease Diagnostics[EB/OL]. arXiv:1511.08060, 2015.",
        "[6] NASA Langley Research Center. POWER Daily API Documentation[EB/OL]. https://power.larc.nasa.gov/docs/services/api/temporal/daily/.",
        "[7] Scikit-learn Developers. RepeatedStratifiedKFold Documentation[EB/OL]. https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.RepeatedStratifiedKFold.html.",
        "[8] Niculescu-Mizil A, Caruana R. Predicting Good Probabilities with Supervised Learning[C]//Proceedings of the 22nd International Conference on Machine Learning. 2005: 625-632.",
        "[9] Brier G W. Verification of Forecasts Expressed in Terms of Probability[J]. Monthly Weather Review, 1950, 78(1): 1-3.",
        "[10] Shannon C E. A Mathematical Theory of Communication[J]. Bell System Technical Journal, 1948, 27(3): 379-423.",
    ]
    for ref in references:
        base.add_body(doc, ref, indent=False)

    # Appendices: remaining six figures and key audit tables.
    base.add_heading(doc, "附录A 第二层实验图", 1)
    base.add_body(doc, "附录图A1~A6用于完整呈现跨域、否证、鲁棒性、稳定性与阈值敏感性，不重复占用正文叙事空间。")
    for filename, caption in [
        ("fig_leave_one_variety.png", "附录图A1　留一品种跨域性能与概率质量"),
        ("fig_permutation.png", "附录图A2　标签置换零假设分布与真实得分对照"),
        ("fig_noise_robustness.png", "附录图A3　数值噪声下的判别性能、概率质量与复核负担"),
        ("fig_missing_robustness.png", "附录图A4　随机缺失下的判别性能、概率质量与复核负担"),
        ("fig_feature_stability.png", "附录图A5　50个重复模型的Top频次、平均排名与系数强度"),
        ("fig_threshold_tradeoff.png", "附录图A6　风险阈值—高风险召回—人工负担关系"),
    ]:
        base.add_body(doc, f"{caption}汇总对应实验的完整趋势。")
        base.add_figure(doc, filename, caption, 14.5)

    base.add_heading(doc, "附录B 关键压力测试与解释明细", 1)
    add_metric_table(doc, "附录表B1　噪声鲁棒性", e7n,
                     ["噪声水平", "Macro F1", "Macro Recall", "高风险Recall", "Brier", "人工复核率"],
                     ["噪声", "Macro F1", "Macro Recall", "高风险Recall", "Brier", "复核率"],
                     [2.0, 2.5, 2.6, 2.8, 2.4, 2.5], 4)
    add_metric_table(doc, "附录表B2　缺失鲁棒性", e7m,
                     ["缺失率", "Macro F1", "Macro Recall", "高风险Recall", "Brier", "人工复核率"],
                     ["缺失率", "Macro F1", "Macro Recall", "高风险Recall", "Brier", "复核率"],
                     [2.0, 2.5, 2.6, 2.8, 2.4, 2.5], 4)
    add_metric_table(doc, "附录表B3　OOD边界压力", e7o,
                     ["异常类型", "样本数", "异常识别率", "人工复核率", "平均可靠度"],
                     ["异常类型", "样本数", "识别率", "复核率", "平均C"],
                     [5.2, 2.0, 2.6, 2.5, 2.5], 4)
    top_stability = e10s.head(12)
    add_metric_table(doc, "附录表B4　Top12特征稳定性", top_stability,
                     ["特征", "进入Top5次数", "进入Top10次数", "平均排名", "平均绝对标准化系数"],
                     ["特征", "Top5次数", "Top10次数", "平均排名", "平均绝对系数"],
                     [5.2, 2.2, 2.4, 2.4, 3.4], 3)

    base.add_heading(doc, "附录C 复现与成果索引", 1)
    base.add_table(doc, "附录表C1　复现入口与输出", [
        ["内容", "路径/入口", "说明"],
        ["一键实验", "scripts/run_all_experiments.py", "顺序执行第一优先级、扩展实验和E11"],
        ["单实验入口", "scripts/run_E1...run_E13", "每个实验可独立运行"],
        ["表格结果", "results/tables", "E1~E13主表与辅助表"],
        ["逐样本预测", "results/predictions", "OOF、跨品种、鲁棒性、视觉和策略明细"],
        ["学术图", "results/figures", "19张高分辨率中文图"],
        ["部署模型", "models/competition_A0/A1/B...", "三阶段Pipeline"],
        ["视觉模型", "models/apple_leaf_mobilenet_v3_small.pth", "冻结骨干迁移学习"],
        ["系统", "app/app.py", "Streamlit可信预警与决策支持"],
    ], widths=[3.0, 6.3, 7.0], font_size=8.6)

    doc.core_properties.title = "智慧果园病虫害预警与精准防控决策分析"
    doc.core_properties.subject = "数据要素竞赛：E1—E13可信实验、三阶段预警与资源优化"
    doc.core_properties.author = "项目组"
    doc.core_properties.keywords = "智慧果园, 数据要素, 分阶段预警, 选择性预测, MobileNetV3, 精准防控"
    base.enforce_black(doc)
    doc.save(OUT)
    return OUT


if __name__ == "__main__":
    print(build_report())
