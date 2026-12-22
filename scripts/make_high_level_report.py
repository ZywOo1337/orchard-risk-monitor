from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from make_documents import (  # noqa: E402
    DARK,
    DOCS,
    FIGURES,
    GOLD,
    GRAY,
    GREEN,
    META,
    TABLES,
    add_figure,
    add_heading,
    add_para,
    add_static_toc,
    add_table,
    base_document,
    save,
    set_run_font,
)


def read_csv(name: str) -> pd.DataFrame:
    return pd.read_csv(TABLES / name, encoding="utf-8-sig")


def set_a4_paper_style(doc) -> None:
    """narrative_proposal preset + named A4 academic override."""
    for section in doc.sections:
        section.page_width = Cm(21.0)
        section.page_height = Cm(29.7)
        section.top_margin = Cm(2.3)
        section.bottom_margin = Cm(2.2)
        section.left_margin = Cm(2.25)
        section.right_margin = Cm(2.25)
        section.header_distance = Cm(1.15)
        section.footer_distance = Cm(1.15)

    normal = doc.styles["Normal"]
    normal.font.name = "SimSun"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    normal._element.rPr.rFonts.set(qn("w:ascii"), "Times New Roman")
    normal._element.rPr.rFonts.set(qn("w:hAnsi"), "Times New Roman")
    normal.font.size = Pt(10.5)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    normal.paragraph_format.first_line_indent = Cm(0.74)
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(7)
    normal.paragraph_format.line_spacing = 1.45

    for name, size, before, after, color in [
        ("Heading 1", 16, 18, 10, GREEN),
        ("Heading 2", 13, 12, 6, GREEN),
        ("Heading 3", 11.5, 8, 4, DARK),
    ]:
        style = doc.styles[name]
        style.font.name = "Microsoft YaHei"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = color
        style.paragraph_format.first_line_indent = Cm(0)
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True

    doc.styles["Heading 1"].paragraph_format.page_break_before = True


def add_body(doc, text: str, note: bool = False):
    p = add_para(doc, text, note=note)
    if not note:
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.first_line_indent = Cm(0.74)
        p.paragraph_format.line_spacing = 1.45
        p.paragraph_format.space_after = Pt(7)
    return p


def add_lead(doc, label: str, text: str):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.35)
    p.paragraph_format.right_indent = Cm(0.35)
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(9)
    p.paragraph_format.line_spacing = 1.35
    p_pr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), "EAF3EE")
    p_pr.append(shd)
    r = p.add_run(label + "：")
    set_run_font(r, east="微软雅黑", size=10.5, bold=True, color=GREEN)
    r = p.add_run(text)
    set_run_font(r, name="Times New Roman", east="宋体", size=10.5, color=DARK)
    return p


def add_equation(doc, expression: str, number: int, explanation: str | None = None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(f"{expression}                                  ({number})")
    set_run_font(r, name="Cambria Math", east="Cambria Math", size=10.5, color=DARK)
    if explanation:
        q = doc.add_paragraph()
        q.paragraph_format.left_indent = Cm(0.8)
        q.paragraph_format.right_indent = Cm(0.8)
        q.paragraph_format.space_after = Pt(7)
        r = q.add_run(explanation)
        set_run_font(r, name="Times New Roman", east="宋体", size=9.5, color=GRAY)


def add_bullets(doc, items: list[str]):
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.left_indent = Cm(0.74)
        p.paragraph_format.first_line_indent = Cm(-0.36)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.3
        r = p.add_run(item)
        set_run_font(r, name="Times New Roman", east="宋体", size=10.5, color=DARK)


def academic_table(doc, frame: pd.DataFrame, max_rows=18, font_size=8.0, widths=None):
    frame = frame.copy()
    frame.columns = [str(c).replace(" Mean", "均值").replace(" Std", "标准差") for c in frame.columns]
    if widths is None:
        scores = []
        for c in frame.columns:
            body = frame[c].head(max_rows).astype(str).map(len).quantile(0.8) if len(frame) else 5
            minimum = 12.0 if not pd.api.types.is_numeric_dtype(frame[c]) else 7.0
            scores.append(max(minimum, min(24.0, max(len(str(c)), float(body)))))
        widths = [6.5 * x / sum(scores) for x in scores]
    table = add_table(doc, frame, widths=widths, max_rows=max_rows, font_size=font_size)
    dxa = [int(round(w * 1440)) for w in widths]
    dxa[-1] += 9360 - sum(dxa)
    tbl_pr = table._tbl.tblPr
    tbl_w = tbl_pr.find(qn("w:tblW"))
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.append(tbl_w)
    tbl_w.set(qn("w:w"), "9360")
    tbl_w.set(qn("w:type"), "dxa")
    tbl_ind = tbl_pr.find(qn("w:tblInd"))
    if tbl_ind is None:
        tbl_ind = OxmlElement("w:tblInd")
        tbl_pr.append(tbl_ind)
    tbl_ind.set(qn("w:w"), "120")
    tbl_ind.set(qn("w:type"), "dxa")
    grid = table._tbl.tblGrid
    for node in list(grid):
        grid.remove(node)
    for width in dxa:
        col = OxmlElement("w:gridCol")
        col.set(qn("w:w"), str(width))
        grid.append(col)
    for row in table.rows:
        for idx, cell in enumerate(row.cells):
            tc_w = cell._tc.get_or_add_tcPr().find(qn("w:tcW"))
            if tc_w is None:
                tc_w = OxmlElement("w:tcW")
                cell._tc.get_or_add_tcPr().append(tc_w)
            tc_w.set(qn("w:w"), str(dxa[idx]))
            tc_w.set(qn("w:type"), "dxa")
    return table


def add_true_toc_field(doc):
    add_heading(doc, "目录", 1)
    items = [
        ("摘  要", 0), ("Abstract", 0),
        ("1 绪论", 0), ("1.1 研究背景", 1), ("1.2 研究问题与目标", 1),
        ("1.3 研究贡献", 1), ("1.4 相关研究范式与本文定位", 1),
        ("2 数据来源、字段体系与质量审计", 0), ("2.1 数据来源与样本结构", 1),
        ("2.2 数据质量与异常处理原则", 1), ("2.3 类别不平衡与抽样策略", 1),
        ("2.4 标签泄漏与数据生成机制审计", 1),
        ("3 方法体系", 0), ("3.1 任务定义与双阶段信息边界", 1),
        ("3.2 农业机理启发的特征工程", 1), ("3.3 候选模型与选择原则", 1),
        ("3.4 训练、验证与超参数搜索", 1), ("3.5 评价指标", 1),
        ("3.6 概率校准与人工复核", 1), ("3.7 可解释性与解释模型边界", 1),
        ("3.8 不确定性来源与模型风险控制", 1),
        ("4 实验设计", 0), ("4.1 基准比较与消融实验", 1),
        ("4.2 稳定性与外推实验", 1), ("4.3 标签置换与否证性检验", 1),
        ("4.4 情景模拟实验", 1), ("4.5 实验可信度与复现控制", 1),
        ("5 实验结果与分析", 0), ("5.1 探索性数据分析", 1),
        ("5.2 模型A基准结果", 1), ("5.3 模型B与双模型比较", 1),
        ("5.4 概率校准结果", 1), ("5.5 特征消融与规则化证据", 1),
        ("5.6 重复切分、跨品种外推与标签置换", 1), ("5.7 可解释性结果", 1),
        ("5.8 多证据一致性与矛盾分析", 1),
        ("6 精准防控决策与异常地块管理", 0), ("6.1 从分类概率到管理动作", 1),
        ("6.2 人工复核与双模型冲突", 1), ("6.3 异常地块识别", 1),
        ("6.4 绿色防控知识库", 1), ("6.5 决策闭环与现场反馈", 1),
        ("7 减药增效情景与外部气象验证", 0), ("7.1 情景假设", 1),
        ("7.2 因果解释边界", 1), ("7.3 NASA POWER真实气象情景", 1),
        ("8 系统设计与工程实现", 0), ("8.1 系统架构", 1),
        ("8.2 七个功能模块", 1), ("8.3 可复现性与运行机制", 1),
        ("8.4 安全与责任边界", 1), ("8.5 运行监控与模型治理", 1),
        ("9 讨论", 0), ("9.1 为什么满分不能等同于高水平模型", 1),
        ("9.2 预测、解释与因果的区别", 1), ("9.3 泛化能力与数据补采方案", 1),
        ("9.4 方法与应用创新性", 1), ("9.5 前瞻性田间验证路线图", 1),
        ("10 结论与展望", 0), ("参考文献", 0),
        ("附录A 原始字段与建模角色", 0), ("附录B 稳健性实验完整记录", 0),
        ("附录C 项目复现清单", 0), ("附录D 模型卡与上线检查", 0),
    ]
    for text, level in items:
        p = doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.left_indent = Cm(0.7 if level else 0)
        p.paragraph_format.space_before = Pt(1 if level else 4)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.05
        r = p.add_run(text)
        set_run_font(
            r,
            name="Times New Roman",
            east="宋体" if level else "微软雅黑",
            size=9.2 if level else 10.0,
            bold=not bool(level),
            color=DARK if level else GREEN,
        )
    doc.add_page_break()


def build_report() -> Path:
    a = META["model_a"]
    b = META["model_b"]
    leak = META["leakage_analysis"]
    doc = base_document(
        "项目研究报告（高水平论文版）",
        "智慧果园病虫害预警与精准防控决策分析",
        "学术研究报告",
    )
    set_a4_paper_style(doc)
    add_true_toc_field(doc)

    # 摘要
    add_heading(doc, "摘  要", 1)
    add_body(doc, "针对果园病虫害监测存在信息来源分散、风险识别滞后、统一施药导致投入冗余以及模型高分难以解释等问题，本文以300条果园地块观测记录为基础，构建一套贯穿数据治理、风险建模、概率校准、标签泄漏审计、可解释分析、异常地块筛查和精准防控决策的完整方法体系。研究首先对13个原始字段开展编码、缺失、重复、量纲、分布和异常性审计，在不擅自补定单位、不机械删除极端样本的前提下保留原始证据链；随后按照业务信息可得时点，将任务拆分为不使用病虫害类型的模型A（环境先验预警）与病虫害类型已识别后的模型B（综合风险诊断），以避免后验信息被误用于提前预警。")
    add_body(doc, f"研究发现，病虫害类型与风险等级之间存在近确定性关系，Cramér's V为{leak['cramers_v']:.3f}，单变量五折准确率为{leak['single_variable_cv_accuracy_mean']:.1%}；即使排除该字段，近7天病株数单变量五折Macro F1仍约为0.969，说明数据可能由少数阈值或规则化机制生成。模型A和模型B在固定分层测试集上的Accuracy、Macro Recall、Macro F1和ROC-AUC均为1.000，但本文不将满分解释为生产泛化能力，而是进一步通过20次重复分层切分、特征消融、留一品种外推和标签置换检验揭示其适用边界。模型A在20次切分中的Macro F1均值约为0.996，而留出梨品种时下降至0.844，表明跨品种迁移难度显著高于随机切分。")
    add_body(doc, "在应用层，本文将三级风险概率、最大类别概率和人工复核阈值连接到绿色防控优先的规则引擎，形成‘监测—复核—分级处置—再评价’闭环；同时构建高用药高风险、低日照高湿、双模型冲突和低置信度等异常规则，并以NASA POWER真实气象序列进行独立输入情景测试。减药增效部分仅建立反事实情景模拟，不把模型规则估计包装为真实田间试验效果。最终形成可复现代码、双模型、专题审计报告、17页可视化成果集及七模块Streamlit系统。本文的主要贡献不是追求单一高分，而是提供一套能够识别高分陷阱、区分预警与诊断、显式表达不确定性并可迁移到真实果园数据治理流程的方法框架。")
    add_lead(doc, "关键词", "智慧果园；病虫害预警；标签泄漏；概率校准；可解释机器学习；精准防控；情景模拟")

    add_heading(doc, "Abstract", 1)
    add_body(doc, "This study develops an end-to-end decision-support framework for orchard pest and disease risk management using 300 plot-level records with 13 fields. Instead of treating predictive performance as the sole objective, the framework integrates data governance, leakage auditing, time-of-information separation, calibrated multiclass prediction, explainability, anomaly screening, intervention rules, and external weather scenarios. Two complementary models are established: Model A excludes pest-type codes and serves as an environment-prior early-warning model; Model B adds the pest-type code only after preliminary diagnosis and therefore serves as a comprehensive diagnostic model. This separation prevents post-diagnostic information from being misrepresented as an early-warning signal.")
    add_body(doc, "Both models achieved perfect scores on a fixed stratified test set. However, the dataset showed unusually strong deterministic structure: pest type alone achieved approximately 93.7% cross-validated accuracy, while disease-plant count alone achieved a macro-F1 of approximately 0.969. Repeated splits, feature ablation, leave-one-variety-out evaluation, and label permutation were therefore conducted to investigate robustness. The mean macro-F1 over 20 repeated splits was about 0.996, but performance dropped to 0.844 when the pear variety was held out. These results demonstrate why random-split perfection should not be interpreted as evidence of real-world generalization. The resulting system links calibrated probabilities and review thresholds to a green-control-first decision engine and explicitly labels pesticide-reduction estimates as scenario simulations rather than field-trial outcomes.")
    add_lead(doc, "Keywords", "smart orchard; pest and disease warning; label leakage; calibration; explainable machine learning; precision control")

    # 1 绪论
    add_heading(doc, "1 绪论", 1)
    add_heading(doc, "1.1 研究背景", 2)
    add_body(doc, "果园病虫害管理本质上是一个具有明显时间约束、信息不完备和非对称损失的风险决策问题。若预警过晚，病虫源扩散可能导致产量、品质和树势损失；若预警过度，则可能带来不必要的人工巡查和化学投入。传统统一周期施药虽然便于组织，却难以利用不同地块在气象、土壤、树种、病株和虫口方面的异质性，也容易将‘是否施药’与‘是否已经发生风险’混为一谈。因此，智慧果园系统必须同时回答三个层次的问题：风险是否上升、模型为何做出判断、现场应采取何种强度的复核与处置。")
    add_body(doc, "近年来，随机森林、梯度提升和类别提升等集成学习方法被广泛用于农业风险识别，SHAP等解释技术则为特征贡献分析提供了统一视角[1-4]。然而，农业小样本项目常见两个被忽视的问题：一是随机切分可能把同一生成机制下的近似样本同时放入训练和测试，从而夸大外推能力；二是业务流程中后验可得的字段可能被当成预警输入，形成时点泄漏。若不解决这两个问题，再高的测试分数也无法转化为可信的生产决策。")
    add_heading(doc, "1.2 研究问题与目标", 2)
    add_body(doc, "本文将赛题目标形式化为三级风险分类与分级防控决策的耦合问题。给定地块的果树品种、环境气象、土壤状态、近期病株、虫口和用药记录，模型输出低、中、高风险概率向量；在病虫害类型已经确认的场景下，再引入类型编码进行诊断后风险修正。研究目标并非仅获得分类标签，而是建立一条从原始数据到可执行建议、从高分结果到可信度审计的完整证据链。")
    add_bullets(doc, [
        "构建无目标泄漏、所有预处理均在训练折内部完成的可复现Pipeline。",
        "区分预警信息和诊断后信息，建立模型A/模型B双阶段体系。",
        "同时评价判别能力、概率质量、稳定性和跨品种迁移能力。",
        "通过SHAP、PDP/ICE、异常规则和人工复核阈值连接模型输出与农事决策。",
        "在缺少真实干预数据时采用透明的情景模拟，避免把规则估算表述为田间实效。",
    ])
    add_heading(doc, "1.3 研究贡献", 2)
    add_body(doc, "第一，本文提出面向信息可得时点的双模型建模策略。病虫害类型并非简单删除或保留，而是根据‘预测发生在识别之前还是之后’确定其角色，从方法上化解高预测力字段与业务合理性之间的冲突。第二，本文把标签泄漏审计扩展为数据生成机制审计：不仅检查代码是否读取标签，还通过单变量预测、条件概率、消融实验和跨品种外推判断标签是否由少数变量规则化生成。第三，本文将概率校准、不确定性复核、异常地块优先级和绿色防控知识库整合为同一决策链，使模型结果能够被现场人员理解、复核和约束。")
    add_body(doc, "第四，本文对外部数据采取‘可匹配才合并、不可匹配则独立验证’原则。NASA POWER气象数据只用于真实输入情景和接口验证，绝不与缺少日期和空间键的主数据强行拼接。第五，项目输出包括代码、Notebook、模型、标准化数据、审计报告、图表、知识库和交互系统，确保分析结果可追踪、可重跑、可展示。")
    add_heading(doc, "1.4 相关研究范式与本文定位", 2)
    add_body(doc, "现有农业病虫害智能分析大体可以分为三类。第一类以叶片或果实图像为输入，利用卷积神经网络或视觉Transformer识别具体病斑和虫体；第二类以气象、土壤和虫情监测序列为输入，预测未来发生概率或虫口密度；第三类将遥感、物联网和农事记录融合，面向区域风险制图与投入优化。赛题主数据属于结构化地块风险表，不含图像、连续时间索引和空间坐标，因此不宜为了追求技术复杂度强行使用图像模型、时序网络或空间插值。本文选择结构化机器学习，是由数据证据形态决定的，而不是对其他方法的否定。")
    add_body(doc, "从风险预测研究的评价范式看，仅报告Accuracy或ROC-AUC已不足以支撑高风险决策。农业预警至少还应回答概率是否校准、不同品种是否稳定、错误是否集中在关键类别、模型在新季节是否漂移、现场复核资源是否能够承受。本文据此建立四层评价：判别层报告Macro F1、Recall和AUC；概率层报告Log Loss、Brier Score和可靠性图；稳健层报告重复切分、消融、置换与留一品种外推；决策层报告人工复核、异常筛查与情景边界。四层结论相互约束，任何单一指标都不能独立决定上线。")
    add_body(doc, "在可解释机器学习研究中，全局重要性用于理解总体风险结构，局部解释用于说明单个地块为何被标记，PDP/ICE用于观察模型响应趋势。三者的证据层级不同：重要性高不表示变量具有可干预性，局部贡献也不表示该变量在全部地块都起相同作用。本文将解释结果与消融实验交叉验证，并对解释模型与最终预测模型的差异进行显式说明，避免把可视化图形当作因果结论。")
    add_body(doc, "从精准防控角度看，真正可落地的系统不应直接从概率跳到药剂，而应经过对象确认、阈值判断、措施优先级、实施记录和复查反馈。本文把模型定位在‘管理对象排序’而非‘自动处方’，知识库只提供绿色防控原则和来源，不虚构病虫名称，不替代登记标签和当地植保意见。这一定位使算法能力与农业责任边界保持一致。")

    # 2 数据与审计
    add_heading(doc, "2 数据来源、字段体系与质量审计", 1)
    add_heading(doc, "2.1 数据来源与样本结构", 2)
    add_body(doc, "主数据来自赛题提供的CSV文件，原编码为GB18030，共300行、13列。每条记录对应一个唯一地块，包含果树品种、平均气温、相对湿度、降水量、日照时数、土壤湿度、风速、近7天病株数、近7天虫口密度、近30天用药次数、病虫害类型编码和风险等级。四个果树品种各75条，风险等级低、中、高分别为144、89和67条。项目保留原始文件并生成UTF-8-SIG处理副本，所有清洗动作记录在日志中。")
    academic_table(doc, read_csv("数据质量_概览.csv"), max_rows=15, font_size=8.2)
    add_figure(doc, "outputs/figures/02_风险与品种分布.png", "图2-1 风险等级与果树品种分布", width=6.25)
    add_heading(doc, "2.2 数据质量与异常处理原则", 2)
    add_body(doc, "审计结果显示，原始数据无缺失、无完全重复，地块ID全部唯一。由于赛题没有提供传感器量程、调查上限或字段单位，本文不根据经验阈值擅自修正数据，也不以IQR或Z-score机械删除极端观测。极端值既可能来自采集误差，也可能正是高风险地块的真实表征；在缺少外部证据时，删除会改变风险分布并造成选择偏差。因此，异常检测仅用于标记和优先复核，原值保留进入可解释流程。")
    stats = read_csv("数据质量_数值统计.csv")
    academic_table(doc, stats, max_rows=15, font_size=7.5)
    add_figure(doc, "outputs/figures/03_环境特征箱线图矩阵.png", "图2-2 不同风险等级的环境特征箱线图", width=6.25)
    add_figure(doc, "outputs/figures/04_病虫监测与用药小提琴图.png", "图2-3 病株、虫口和用药变量的分布形态", width=6.25)
    add_heading(doc, "2.3 类别不平衡与抽样策略", 2)
    add_body(doc, "低、中、高风险占比分别为48.0%、29.7%和22.3%，最大类别与最小类别之比约2.15。该程度并不足以支持默认使用SMOTE。对小样本而言，合成样本可能放大原有规则化边界并进一步美化测试结果。本文采用分层切分、宏平均指标和必要时的类别权重，使各风险等级在训练、验证和测试中保持代表性，同时避免在全体数据上先行采样造成泄漏。")
    add_heading(doc, "2.4 标签泄漏与数据生成机制审计", 2)
    add_body(doc, f"病虫害类型编码与风险等级的卡方统计量为{leak['chi_square']:.3f}，自由度为{leak['degrees_of_freedom']}，p值为{leak['p_value']:.2e}，Cramér's V达到{leak['cramers_v']:.3f}，互信息为{leak['mutual_information']:.3f}。编码0的87条记录全部为低风险，编码2的70条全部为中风险，编码3的67条全部为高风险；编码1包含57条低风险和19条中风险。单独使用该字段即可获得约93.7%的五折准确率。")
    add_figure(doc, "outputs/figures/01_病虫害类型_风险等级条件概率热力图.png", "图2-4 病虫害类型编码与风险等级条件概率", width=6.1)
    add_lead(doc, "审计判断", "若任务发生在病虫类型识别之前，该字段属于明显的后验信息，直接使用会产生业务时点泄漏；若类型已由人工或识别系统确认，则它可以作为综合诊断输入，但模型必须被称为诊断模型，而非纯环境预警模型。")
    add_body(doc, "更值得注意的是，移除病虫害类型后，病株数、虫口密度以及环境变量组仍能取得异常高的交叉验证分数。这意味着问题不只在某一个字段，风险等级本身可能由若干阈值或规则生成。本文将这种现象称为‘目标构造风险’：它不等同于程序把标签直接复制到特征，却会使随机切分的测试集与训练集共享相同规则，从而高估真实跨时空泛化能力。")

    # 3 方法
    add_heading(doc, "3 方法体系", 1)
    add_heading(doc, "3.1 任务定义与双阶段信息边界", 2)
    add_body(doc, "设第i个地块的预警时点特征为xᵢᴬ，包括品种、气象、土壤、病株、虫口和用药历史；诊断后新增病虫害类型cᵢ，得到xᵢᴮ=[xᵢᴬ,cᵢ]。风险标签yᵢ属于集合{低,中,高}。模型A学习P(y|xᴬ)，模型B学习P(y|xᴮ)。两者共享相同测试索引，但承担不同业务任务：模型A回答‘在类型未知时是否需要提前关注’，模型B回答‘对象确认后风险等级是否需要调整’。")
    add_equation(doc, "pᵢᴬ = f_A(xᵢᴬ),   pᵢᴮ = f_B(xᵢᴮ),   Σₖ pᵢₖ = 1", 1, "其中p为低、中、高三级概率向量；最终类别取最大后验概率对应的风险等级。")
    add_heading(doc, "3.2 农业机理启发的特征工程", 2)
    add_body(doc, "特征工程遵循‘可解释、可复现、折内拟合’原则。原始气象和监测变量保持不变，在Pipeline内部构造湿热、光照、降水—土壤耦合、病虫压力和防控响应指标。所有需要均值和标准差的变换仅在训练折拟合，再应用到验证折和测试集，防止利用全体样本分布。")
    add_equation(doc, "HTI = T × RH / 100", 2, "HTI为湿热胁迫指数，T为平均气温，RH为相对湿度。")
    add_equation(doc, "HLSR = RH / (Sunshine + 1)", 3, "HLSR表示高湿低光风险；分母加1避免日照为0时数值发散。")
    add_equation(doc, "RSM = Rainfall × SoilMoisture", 4, "RSM刻画降水与土壤湿度的耦合程度。")
    add_equation(doc, "PPI = z(DiseaseCount) + z(InsectDensity)", 5, "PPI为病虫综合压力；z变换参数只由训练折估计。")
    add_equation(doc, "CRE = PPI / (SprayCount + 1)", 6, "CRE是防控响应效率代理指标，只用于异常筛查，不作因果效果解释。")
    add_body(doc, "此外，模型构造温湿交互、风湿扩散、病株压力、虫害压力、用药强度和品种×关键变量交互。品种交互允许相同温湿条件在苹果、梨、柑橘和桃上具有不同权重；但鉴于样本量仅300条，这些交互主要用于表达先验结构，必须结合正则化、特征筛选和跨品种验证控制过拟合。")
    feats = read_csv("特征筛选结果.csv")[["特征", "互信息", "ANOVA_F", "随机森林重要性", "综合平均排名"]]
    academic_table(doc, feats, max_rows=15, font_size=7.8)
    add_figure(doc, "outputs/figures/08_衍生压力特征分析.png", "图3-1 衍生病虫压力与防控响应指标", width=6.25)
    add_heading(doc, "3.3 候选模型与选择原则", 2)
    add_body(doc, "候选算法覆盖线性、单树、袋装和提升四类结构：Logistic Regression用于建立正则化线性基线；Decision Tree提供显式阈值边界；Random Forest通过多树投票降低方差[3]；XGBoost通过二阶梯度优化处理非线性与交互[2]；CatBoost针对类别特征与有序提升设计，可减少类别编码偏差[4]。模型选择不以测试集为依据，而是按照训练集五折Macro F1均值排序，在并列时综合考虑方差、训练成本、概率质量和可解释性。")
    add_body(doc, "最终模型A和模型B的最佳基础模型均为Logistic Regression。该结果说明在当前规则化数据中，经过标准化和特征工程后的类别边界接近线性可分；复杂模型并未带来测试指标增益。选择更简单的模型可减少不必要的复杂性，也便于后续校准和部署。")
    add_heading(doc, "3.4 训练、验证与超参数搜索", 2)
    add_body(doc, "数据按风险等级进行分层，固定20%作为最终测试集，其余80%用于五折分层交叉验证和超参数搜索。类别编码、数值插补、标准化、衍生特征和模型训练封装为单一Pipeline，确保每折验证样本不会参与预处理参数估计。最佳基础模型再执行12次RandomizedSearchCV；随机种子固定为42，以保证结果可重跑。")
    add_lead(doc, "防泄漏约束", "地块ID、风险等级不进入任何模型；病虫害类型不进入模型A；模型选择和校准方法只使用训练集内部信息；最终测试集只用于一次性报告。")
    add_heading(doc, "3.5 评价指标", 2)
    add_body(doc, "考虑类别不均衡和业务上对中高风险的关注，本文以Macro F1作为核心选择指标，同时报告Accuracy、Macro Precision、Macro Recall、Weighted F1、One-vs-Rest ROC-AUC、PR-AUC、Log Loss和多分类Brier Score。Macro F1对三个风险等级等权，避免低风险多数类掩盖高风险识别不足。")
    add_equation(doc, "F1ₖ = 2·Precisionₖ·Recallₖ / (Precisionₖ + Recallₖ)", 7)
    add_equation(doc, "Macro-F1 = (1/K) Σₖ F1ₖ", 8, "K=3，分别对应低、中、高风险。")
    add_equation(doc, "LogLoss = -(1/N) Σᵢ Σₖ yᵢₖ log(pᵢₖ)", 9)
    add_equation(doc, "Brier = (1/N) Σᵢ Σₖ (pᵢₖ - yᵢₖ)²", 10, "Log Loss和Brier Score越低，概率预测越接近真实结果。")
    add_heading(doc, "3.6 概率校准与人工复核", 2)
    add_body(doc, "分类正确并不等于概率可信。本文比较未校准输出、Platt Scaling（sigmoid）和Isotonic Regression，并在训练集内部验证上按Brier Score选择。人工复核规则以最大类别概率低于阈值为核心，同时叠加高风险、模型冲突和异常规则。阈值选择效用函数综合错误捕获率、复核精度和复核覆盖率。由于当前验证集中错误极少，复核阈值存在明显统计不稳定性，部署时必须根据真实漏报成本和现场人力重新估计。")
    add_equation(doc, "U(t) = 0.55·Capture(t) + 0.25·Precision(t) - 0.20·Coverage(t)", 11)
    add_heading(doc, "3.7 可解释性与解释模型边界", 2)
    add_body(doc, "TreeSHAP基于合作博弈的Shapley value，将单个预测分解为各特征相对于基线的边际贡献[1]。本项目使用与模型A相同输入、相同训练集的XGBoost解释模型，通过原生pred_contribs生成全局重要性、类别重要性、beeswarm、依赖图和单样本waterfall。若最终校准预测器不是XGBoost，SHAP结果被解释为同一输入空间中的稳定风险结构，而不是冒充校准Logistic Regression的逐点精确归因。")
    add_equation(doc, "f(x) = φ₀ + Σⱼ φⱼ", 12, "φ₀为基线输出，φⱼ为第j个特征对当前样本预测的SHAP贡献。")
    add_heading(doc, "3.8 不确定性来源与模型风险控制", 2)
    add_body(doc, "本项目的不确定性至少来自五个层面。第一，采样不确定性：300条样本不足以覆盖不同年份、地区和生育期。第二，测量不确定性：部分字段单位和调查口径未说明，传感器误差无法定量估计。第三，标签不确定性：风险等级可能由规则生成，且病虫类型编码缺少名称字典。第四，模型不确定性：不同训练切分、算法结构和超参数会改变概率边界。第五，决策不确定性：同一概率在不同地区、品种和防控资源条件下对应的行动阈值可能不同。")
    add_body(doc, "针对这些来源，本文分别采用原始证据保留、异常标记不删除、双模型信息隔离、重复切分、算法比较、概率校准、留一品种外推和人工复核进行控制。需要强调的是，这些措施只能量化或暴露不确定性，不能凭空弥补缺失的外部样本。特别是在测试错误为零时，置信区间和校准曲线仍可能非常不稳定；零观测错误不等于真实错误率为零。")
    add_body(doc, "上线阶段应进一步建立拒绝机制。当输入超出训练分布、关键字段缺失、多个模型严重冲突或最大概率低于阈值时，系统应返回‘无法可靠判断’，而不是强制输出确定类别。对农业高风险任务而言，允许模型拒答通常比维持表面完整的自动化覆盖更安全。本文的人工复核标志正是这一思想的初步实现。")

    # 4 实验设计
    add_heading(doc, "4 实验设计", 1)
    add_heading(doc, "4.1 基准比较与消融实验", 2)
    add_body(doc, "基准实验比较五类模型在同一训练/测试划分下的性能和耗时。消融实验进一步构造环境变量组、近期监测组、病株单变量、虫口单变量和模型A完整输入五种方案，使用相同的五折分层策略评估信息来源贡献。若单变量即可接近完整模型，说明标签边界可能由显式阈值主导；若完整输入显著优于各子集，则说明多源融合提供了增量信息。")
    add_heading(doc, "4.2 稳定性与外推实验", 2)
    add_body(doc, "为了避免一次随机切分带来的偶然性，本文以20个随机种子重复80/20分层切分，记录Accuracy和Macro F1分布。跨品种外推采用Leave-One-Variety-Out设计：每次用三种果树训练，将剩余一种作为完整外部测试域。该设计比随机切分更接近新果园或新品种部署，因为测试样本在品种维度上完全未被训练过程观察。")
    add_heading(doc, "4.3 标签置换与否证性检验", 2)
    add_body(doc, "标签置换检验在保持特征不变的情况下随机打乱风险等级，重复20轮五折评估。若原始高分来自代码错误或目标标签残留，置换后仍可能保持异常高分；若Pipeline没有直接读取标签，置换分数应下降到三分类随机水平附近。该检验不能证明数据具备真实外推性，但可以否证一部分代码层面的直接泄漏。")
    add_heading(doc, "4.4 情景模拟实验", 2)
    add_body(doc, "减药增效缺少真实干预组、对照组、投入成本和产量结果，因此本文不进行因果效果估计，而是构建透明的规则情景：传统情景假设所有地块本轮统一施药一次；分级情景只将高风险地块列为现场核查和达到阈值后的施药候选，中低风险优先监测、农业和绿色防控。输出仅表示潜在可避免的非必要施药地块次，不等于实际减药率。")
    add_heading(doc, "4.5 实验可信度与复现控制", 2)
    add_body(doc, "实验可信度控制贯穿数据、代码和报告三层。数据层保留原始GB18030文件及其哈希可核查副本，任何处理结果另存而不覆盖源文件；代码层固定随机种子、保存完整Pipeline和模型元数据，保证类别编码、标准化和特征工程与训练模型一起序列化；报告层所有关键结论均能回溯到CSV或JSON结果表，不以手工录入图形替代真实输出。")
    add_body(doc, "为了防止选择性报告，五类候选模型使用统一测试索引和指标集合，消融实验使用统一交叉验证器，外推实验固定按品种留出。测试集只在最终评估时使用，不根据其结果反向选择模型。模型A与模型B的性能放在同一表中，同时报告Macro F1没有提升这一事实，而不是只展示模型B更低的Log Loss。情景模拟的假设、计算对象和限制与结果共同展示。")
    add_body(doc, "复现并不等同于外部有效。相同代码在相同数据上得到相同结果，只能证明计算过程稳定；独立团队在新地区、新年份得到相近性能，才构成外部可重复性。因此，本文将‘工程复现’和‘科学复现’分开表述，当前项目已经实现前者，后者仍需新的真实数据完成。")

    # 5 结果
    add_heading(doc, "5 实验结果与分析", 1)
    add_heading(doc, "5.1 探索性数据分析", 2)
    add_body(doc, "风险等级在环境和监测特征空间中呈现明显分层。高风险样本总体表现为较高的病株压力、虫口压力以及部分湿热和低光组合，而低风险样本集中在较低病株和虫口区域。相关性热力图显示若干衍生交互与原始变量存在结构性共线性，这是由公式构造决定的预期现象。线性模型通过标准化与L2正则化控制，共线性结果只用于解释约束，不机械删除具有农业含义的变量。")
    add_figure(doc, "outputs/figures/05_风险压力散点图.png", "图5-1 病株、虫口与风险等级的联合分布", width=6.25)
    add_figure(doc, "outputs/figures/06_相关性热力图.png", "图5-2 数值变量Spearman相关性", width=6.25)
    add_figure(doc, "outputs/figures/07_环境特征密度图矩阵.png", "图5-3 不同风险等级的环境变量密度", width=6.25)
    add_figure(doc, "outputs/figures/09_风险画像雷达图.png", "图5-4 三级风险标准化画像", width=6.15)
    add_heading(doc, "5.2 模型A基准结果", 2)
    board_a = read_csv("模型A排行榜.csv")[["模型", "Accuracy", "Macro Recall", "Macro F1", "ROC-AUC", "Log Loss", "Brier Score", "CV Mean", "CV Std"]]
    academic_table(doc, board_a, max_rows=8, font_size=7.1)
    add_body(doc, f"五类候选模型在固定测试集上均达到1.000的Macro F1。Logistic Regression、Random Forest、XGBoost和CatBoost的五折Macro F1均值约为0.995，Decision Tree约为0.962。最终Logistic Regression经随机搜索得到C={a['best_params']['model__C']:.4f}，固定测试集由29个低风险、18个中风险和13个高风险样本组成，混淆矩阵完全对角。校准后Log Loss为{a['test_metrics']['Log Loss']:.6f}，Brier Score为{a['test_metrics']['Brier Score']:.6f}。")
    add_figure(doc, "outputs/roc/模型A_ROC.png", "图5-5 模型A One-vs-Rest ROC曲线", width=6.1)
    add_figure(doc, "outputs/pr/模型A_PR.png", "图5-6 模型A Precision-Recall曲线", width=6.1)
    add_figure(doc, "outputs/confusion_matrix/模型A_混淆矩阵.png", "图5-7 模型A固定测试集混淆矩阵", width=5.5)
    add_heading(doc, "5.3 模型B与双模型比较", 2)
    board_b = read_csv("模型B排行榜.csv")[["模型", "Accuracy", "Macro Recall", "Macro F1", "ROC-AUC", "Log Loss", "Brier Score", "CV Mean", "CV Std"]]
    academic_table(doc, board_b, max_rows=8, font_size=7.1)
    compare = read_csv("双模型性能对比.csv")
    academic_table(doc, compare, max_rows=5, font_size=7.2)
    add_body(doc, f"模型B加入病虫害类型后，五类模型的五折Macro F1均为1.000。最终Logistic Regression的测试Log Loss降至{b['test_metrics']['Log Loss']:.6f}，Brier Score降至{b['test_metrics']['Brier Score']:.6f}，但Macro F1相对模型A没有提升。这意味着后验类型编码主要提高概率尖锐度，而未增加当前测试集上的类别判别。鉴于类型编码与风险标签近确定性关联，模型B的更低概率损失不能被解释为更强的提前预警能力。")
    add_figure(doc, "outputs/confusion_matrix/模型B_混淆矩阵.png", "图5-8 模型B固定测试集混淆矩阵", width=5.5)
    add_heading(doc, "5.4 概率校准结果", 2)
    cal_a = read_csv("模型A概率校准比较.csv")
    academic_table(doc, cal_a, max_rows=6, font_size=8.2)
    add_body(doc, "在训练集内部验证中，模型A未校准输出的Brier Score为0.00037，优于isotonic的0.07148和sigmoid的0.21430，因此最终保留未校准概率。这里的‘未校准更优’不应泛化为一般规律：小样本、强可分数据会使校准集内类别区间过于离散，非参数isotonic容易产生阶梯化过拟合，sigmoid也可能在极少错误下被过度平滑。真实部署应使用跨年度外部数据重新绘制可靠性图并计算ECE。")
    add_figure(doc, "outputs/calibration/模型A_可靠性图.png", "图5-9 模型A三级概率可靠性图", width=6.1)
    add_heading(doc, "5.5 特征消融与规则化证据", 2)
    ablation = read_csv("稳定性_特征消融.csv")[["输入方案", "CV Accuracy Mean", "CV Accuracy Std", "CV Macro F1 Mean", "CV Macro F1 Std"]]
    academic_table(doc, ablation, max_rows=10, font_size=7.6)
    add_body(doc, "环境变量组的CV Macro F1为0.981，近期监测组为0.982，病株单变量为0.969，虫口单变量为0.941，完整模型A为0.996。病株单变量与完整模型仅相差约0.027，表明病株数携带了风险标签中的主要边界信息；环境组独立取得0.981则说明气象变量也可能被按风险规则分层生成。多源融合虽有增益，但增益远小于各子集本身的异常高分。")
    add_lead(doc, "解释", "模型高分更可能来自样本在少数变量上的强规则可分性，而不是算法在真实复杂生态系统中已经达到近乎完美的识别能力。")
    add_heading(doc, "5.6 重复切分、跨品种外推与标签置换", 2)
    repeated = read_csv("稳定性_20次重复分层切分.csv")
    repeated_summary = pd.DataFrame({
        "指标": ["Accuracy", "Macro F1"],
        "均值": [repeated["Accuracy"].mean(), repeated["Macro F1"].mean()],
        "标准差": [repeated["Accuracy"].std(ddof=1), repeated["Macro F1"].std(ddof=1)],
        "最小值": [repeated["Accuracy"].min(), repeated["Macro F1"].min()],
        "最大值": [repeated["Accuracy"].max(), repeated["Macro F1"].max()],
    })
    academic_table(doc, repeated_summary, max_rows=5, font_size=8.2, widths=[1.3, 1.3, 1.3, 1.3, 1.3])
    leave = read_csv("稳定性_留一品种外推.csv")
    academic_table(doc, leave, max_rows=8, font_size=8.0)
    perm = read_csv("稳定性_标签置换检验.csv")
    add_body(doc, f"20次重复切分的Macro F1均值为{repeated['Macro F1'].mean():.4f}，最小值为{repeated['Macro F1'].min():.4f}，说明在同一总体随机切分下结果稳定。但留一品种外推时，柑橘、桃、梨和苹果的Macro F1分别为0.980、1.000、0.844和0.959，其中梨品种明显下降。该差异提示品种相关的特征分布与风险边界并非完全一致。标签置换后的Macro F1均值为{perm['置换标签CV Macro F1'].mean():.4f}，接近三分类随机水平，说明Pipeline没有保留可直接恢复原标签的代码通道。")
    add_body(doc, "重复切分与跨品种外推的结论并不矛盾：前者衡量相同分布下的抽样方差，后者衡量分布迁移。生产系统真正关心的是后者，因此未来验证应优先采用按年份、地区、果园或品种分组的外推设计，而不是继续增加随机切分次数。")
    add_heading(doc, "5.7 可解释性结果", 2)
    shap = read_csv("SHAP_Top特征.csv").head(12)
    academic_table(doc, shap, max_rows=12, font_size=8.0)
    add_body(doc, "TreeSHAP全局结果显示，近7天病株数的平均绝对贡献为1.326，显著高于降水量0.767、日照时数0.301、相对湿度0.266和病株压力指数0.238。该排序与消融实验相互印证：近期病株信号是当前数据的核心判别变量，环境变量提供次级修正。高风险beeswarm进一步显示，较高病株数和特定降水条件将模型输出推向高风险方向；但这些是预测关联，不证明增加降水或用药必然导致风险变化。")
    add_figure(doc, "outputs/shap/SHAP_summary_bar.png", "图5-10 TreeSHAP全局重要性", width=6.1)
    add_figure(doc, "outputs/shap/SHAP_高风险_beeswarm.png", "图5-11 高风险类别TreeSHAP分布", width=6.1)
    add_figure(doc, "outputs/shap/SHAP_单样本_waterfall.png", "图5-12 单地块风险贡献分解", width=6.1)
    add_figure(doc, "outputs/shap/SHAP_湿度_dependence.png", "图5-13 相对湿度的SHAP依赖", width=6.1)
    add_figure(doc, "outputs/shap/PDP_ICE_湿度.png", "图5-14 湿度相关特征的PDP与ICE", width=6.1)
    add_body(doc, "PDP展示平均边际响应，ICE展示个体响应异质性。由于环境变量之间存在相关性，PDP在改变单一变量时可能构造现实中少见的组合，因此只用于识别趋势，不作为干预因果曲线。对强相关变量，更可靠的方法是结合条件PDP、分层实证和农学试验。")
    add_heading(doc, "5.8 多证据一致性与矛盾分析", 2)
    add_body(doc, "高水平结果分析不应只寻找相互支持的证据，也应解释看似矛盾的发现。模型A在随机测试集上满分、20次切分均值接近1.000，与梨品种外推仅0.844并不冲突：前两者的训练与测试来自同一混合品种分布，后者要求模型面对完整未见品种域。模型B的Brier Score优于模型A而Macro F1不变也不冲突：前者评价概率接近标签的程度，后者只评价最终类别。")
    add_body(doc, "SHAP将近7天病株数列为首要变量，病株单变量消融也取得0.969，两项证据高度一致；但环境变量组同样达到0.981，说明风险规则并非完全由病株数决定，或者环境变量与病株数共享生成机制。相关性和条件概率图支持后者。因而，最稳妥的结论不是‘病株数决定风险’，而是‘当前数据中的病株数及其关联环境结构共同承载了标签边界’。")
    add_body(doc, "校准比较中未校准概率优于sigmoid和isotonic，与通常建议校准分类概率的经验不同。原因可能是当前边界过于清晰、验证样本太少，额外校准反而引入偏差。本文保留这一反常结果而不强行选择更复杂方法，体现数据驱动选择原则。同时，报告明确要求在外部数据上重新校准，避免把当前结论推广到生产环境。")

    # 6 决策
    add_heading(doc, "6 精准防控决策与异常地块管理", 1)
    add_heading(doc, "6.1 从分类概率到管理动作", 2)
    add_body(doc, "决策引擎采用‘风险等级+高风险概率+最大类别概率+异常规则+业务阶段’五元输入。低风险地块保持常规监测和农业预防；中风险地块缩短巡查周期，优先采用农业、物理和生物措施，并在达到当地阈值后精准干预；高风险地块要求24—48小时内现场复查、确认对象和发生期，再组织综合防控。模型只决定管理优先级，不直接开具药剂处方。")
    risk_rules = pd.DataFrame([
        ["低", "常规", "7—14天", "清园、树势和水肥管理、持续监测", "默认不立即施药"],
        ["中", "加密", "3—7天", "绿色防控优先，核查病斑与虫口", "达到当地指标后精准干预"],
        ["高", "紧急", "24—48小时", "现场诊断、综合防控、重点复查", "确认对象并核对登记标签"],
    ], columns=["风险", "巡查级别", "建议复查", "优先措施", "化学防治边界"])
    academic_table(doc, risk_rules, max_rows=5, font_size=8.0)
    add_heading(doc, "6.2 人工复核与双模型冲突", 2)
    add_body(doc, "当最大类别概率低于0.45、模型A与模型B判断不一致、高风险概率接近阈值或触发多个异常规则时，系统标记为人工复核。模型冲突不是简单取模型B覆盖模型A：若类型识别可信，模型B可作为诊断后参考；若类型来源不明或可能误判，应保留模型A的环境先验并要求现场确认。该机制避免后验字段在错误识别时放大风险判断。")
    add_heading(doc, "6.3 异常地块识别", 2)
    add_body(doc, "异常规则覆盖七类情况：高用药且高风险、高病株且高虫口、高湿且高土壤湿度、低日照且高湿、高风险但低置信度、双模型冲突、防控响应效率异常。优先级由触发规则数、模型A高风险概率和高用药高风险加权得到。异常标签表示需要核查，不等于已证实防控失效、抗药性或操作违规。")
    anomalies = read_csv("异常地块清单.csv")[["地块ID", "果树品种", "模型A风险", "模型A高风险概率", "异常规则数", "触发规则"]]
    academic_table(doc, anomalies, max_rows=15, font_size=7.0)
    add_heading(doc, "6.4 绿色防控知识库", 2)
    add_body(doc, "知识库以农业农村部门、政府网站和全国标准信息公共服务平台为主要来源，按照果树品种记录适宜环境、诱因、分级建议、农业防治、物理防治、生物防治和科学用药原则[9-12]。由于主数据只有0—3编码且没有病虫名称映射，知识库不把编码虚构为具体对象，也不输出药名、浓度、剂量或安全间隔期。化学防治必须满足对象确认、达到当地防治指标、核对有效登记标签和遵守当地植保意见四项条件。")
    add_heading(doc, "6.5 决策闭环与现场反馈", 2)
    add_body(doc, "完整防控闭环包括六个环节：自动采集环境与监测信息、模型A给出先验风险、现场人员复核异常和高风险地块、明确病虫对象后调用模型B、执行分级措施、在规定时间复查并记录结果。复查结果既用于判断处置是否有效，也用于形成下一轮训练标签。若没有最后一步，系统只能不断重复原有标签规则，无法学习真实干预效果。")
    add_body(doc, "现场反馈应至少记录复核日期、调查面积、病株率、虫口密度、对象名称、识别依据、采取措施、药剂有效成分与剂量、天气条件、复查结果和责任人。系统需要区分模型建议与最终人工决定，以便分析模型漏报、误报、被人工否决以及执行偏差。只有形成结构化闭环，才可能进一步评价预警提前量、风险下降幅度和投入产出。")
    add_body(doc, "管理上可采用分层服务水平：高风险地块在24小时内派单，中风险在3天内复核，低风险进入周期巡查；对检疫性或疑似暴发性对象，普通风险等级应被专项规则覆盖。模型阈值必须与现场人员容量共同设计，若系统每日产生的复核任务超过可执行上限，实际效果可能因积压而下降。")

    # 7 场景与外部
    add_heading(doc, "7 减药增效情景与外部气象验证", 1)
    add_heading(doc, "7.1 情景假设", 2)
    add_body(doc, "统一施药情景将300个地块均视为本轮施药对象；风险分级情景仅把67个高风险地块列为现场核查和潜在施药候选，144个低风险和89个中风险地块优先监测及绿色防控。由此得到潜在避免非必要施药地块次233，潜在施药候选占比22.3%。这些数字完全由规则假设决定，不包含真实农药投入、人工成本、产量或病虫控制效果。")
    scenario = read_csv("减药增效情景指标.csv")
    academic_table(doc, scenario, max_rows=10, font_size=7.8)
    add_lead(doc, "强制声明", META["scenario_disclaimer"])
    add_heading(doc, "7.2 因果解释边界", 2)
    add_body(doc, "近30天用药次数与当前风险之间可能存在反向因果：风险较高的地块往往更早接受施药，因此‘高用药、高风险’不能被解释为施药导致风险升高，也不能据此断言防控无效。真正评估减药增效需要至少记录基线病虫水平、药剂与剂量、施药时间、天气、对照地块、复查结果、产量品质和成本，并采用随机试验、匹配、差分中的差分或因果森林等设计。当前情景只用于说明风险分级如何改变管理对象规模。")
    add_heading(doc, "7.3 NASA POWER真实气象情景", 2)
    add_body(doc, "项目通过NASA POWER Daily API获取洛川县2025年生长季183天的格点气象序列，字段包括温度、湿度、降水、风速、太阳辐射和表层土壤湿润度[8]。该数据具有真实来源和时间索引，可用于验证外部接口、输入转换和季节趋势展示，但没有与主数据相同的风险标签。由于主数据缺少日期、地区和经纬度，二者不能逐行匹配，故不报告外部Accuracy或F1。")
    add_body(doc, "这种处理体现外部数据的证据分级：带同口径标签、可按主键匹配的数据可用于外部性能验证；只有气象输入的数据可用于情景和接口验证；只有技术文本的数据用于知识库。不同证据类型不得混合表述。")

    # 8 系统
    add_heading(doc, "8 系统设计与工程实现", 1)
    add_heading(doc, "8.1 系统架构", 2)
    add_body(doc, "项目采用数据层、特征与模型层、决策层、展示层四级架构。数据层保留原始、处理、外部和验证数据的物理隔离；模型层以可序列化Pipeline封装预处理、特征工程和分类器；决策层负责概率、阈值、异常规则和知识库组合；展示层使用Streamlit构建交互系统。所有图表、表格和模型元数据从磁盘成果读取，避免在界面代码中写死竞赛结果。")
    add_heading(doc, "8.2 七个功能模块", 2)
    add_bullets(doc, [
        "综合驾驶舱：展示300个地块的三级风险数量、占比、平均高风险概率和关键特征。",
        "单地块风险预警：录入品种、环境和近期监测信息，输出三级概率、风险等级和防控建议。",
        "双模型与泄漏审计：说明模型A与模型B的业务边界、性能差异和类型编码风险。",
        "异常地块：按异常规则数和高风险概率排序，支持现场核查。",
        "减药增效情景：比较统一施药与风险分级管理对象规模，并显示模拟声明。",
        "防控知识库：按品种检索官方绿色防控原则及来源网址。",
        "真实气象情景：展示NASA POWER独立气象序列及不可合并说明。",
    ])
    add_figure(doc, "outputs/screenshots/综合驾驶舱.png", "图8-1 智慧果园综合驾驶舱", width=6.25)
    add_figure(doc, "outputs/screenshots/单地块风险预警.png", "图8-2 单地块风险预警与决策界面", width=6.25)
    add_heading(doc, "8.3 可复现性与运行机制", 2)
    add_body(doc, "项目固定随机种子、保存训练元数据、模型文件、全样本概率、清洗日志、特征筛选表和评估图。完整分析可由run_pipeline.py和robustness_analysis.py重新执行，系统由run_app.bat一键启动。新增self_check.py用于解压后核验关键文件、数据形状、模型加载和预测概率。Notebook按数据审计、特征工程、训练、校准、解释、决策、情景和外部数据组织，便于答辩时追溯每一步。")
    add_heading(doc, "8.4 安全与责任边界", 2)
    add_body(doc, "系统不保存个人身份信息，不调用远程处方服务，不输出未经登记核对的药剂建议。高风险输出必须经现场调查或实验室鉴定确认；涉及检疫性病害时必须服从当地主管部门处置要求。模型预测是决策支持而非行政或农艺结论，任何自动化部署都应记录模型版本、输入时间、人工复核人和最终处理结果，以建立审计链。")
    add_heading(doc, "8.5 运行监控与模型治理", 2)
    add_body(doc, "生产运行需要同时监控数据质量、输入漂移、输出漂移、性能和业务闭环。数据质量监控检查缺失率、异常范围、字段单位和采样频率；输入漂移监控各变量分布与训练期差异；输出漂移监控三级风险占比、平均概率和人工复核比例；性能监控在延迟获得真实标签后计算Macro Recall、Brier Score和分品种混淆矩阵；业务监控关注派单及时率、复查完成率和措施执行记录。")
    add_body(doc, "建议为模型建立版本卡和变更审批。任何重新训练都应记录数据时间窗、样本量、字段变化、代码提交、随机种子、评估结果和批准人。若高风险Recall下降、概率失准、输入超界率显著上升或某一品种误差集中，应触发降级：暂停自动处置建议，仅保留数据展示和人工规则。回滚机制必须在上线前验证，而不是发生问题后临时设计。")
    add_body(doc, "当前Streamlit系统是竞赛原型，适合本地演示和流程验证。进一步部署应增加身份认证、操作日志、模型服务隔离、输入校验、并发控制、数据库持久化和备份恢复；对外部API应设置超时、缓存和失败降级。系统界面还应展示数据更新时间、模型版本和适用范围，使使用者不会把历史模型误当作实时权威结论。")

    # 9 讨论
    add_heading(doc, "9 讨论", 1)
    add_heading(doc, "9.1 为什么满分不能等同于高水平模型", 2)
    add_body(doc, "高水平建模的核心不在于将测试集分数推至1.000，而在于解释为什么会得到这一结果、它能否在新时间和新空间复现、错误成本如何被管理。当前数据中，病虫类型编码、病株数、虫口密度和环境变量组都具有异常高的单独区分度；五类结构差异很大的算法同时满分，说明瓶颈不在模型容量，而在数据边界过于规则。若继续堆叠复杂网络或扩大参数搜索，只会增加计算与叙事复杂度，无法增加外部证据。")
    add_body(doc, "因此，本文把‘完美测试分数’降级为描述性结果，把跨品种外推下降、病虫类型近确定性关系和单变量高分提升为主要发现。这样的结论更符合科学研究的可证伪性：模型在当前样本上能够重现标签规则，但是否能够提前识别真实田间病虫害仍需要新的时空数据验证。")
    add_heading(doc, "9.2 预测、解释与因果的区别", 2)
    add_body(doc, "SHAP和PDP回答的是模型如何利用变量，而不是变量干预会造成什么结果。用药次数、病株数和风险等级存在时间顺序和反向选择；高风险地块得到更多施药并不意味着施药有害。环境变量也可能共同变化，单变量PDP会构造不现实组合。因而，本文所有解释均使用‘关联、贡献、推动模型输出’等表述，不使用‘导致、减少、提高产量’等因果语言。")
    add_heading(doc, "9.3 泛化能力与数据补采方案", 2)
    add_body(doc, "下一阶段数据应以‘地块—日期—调查批次’为最小主键，至少覆盖两个完整生长季和多个地区。字段应补充经纬度、物候期、具体病虫名称及鉴定置信度、统一面积口径、调查人员、传感器型号、药剂有效成分、剂量、施药时间、复查结果、产量和品质。训练/测试应按年份或果园分组，而非逐行随机。只有当模型在时间外推、区域外推和独立机构数据上保持稳定，才能讨论生产部署。")
    add_heading(doc, "9.4 方法与应用创新性", 2)
    add_body(doc, "本项目的创新性体现在体系组合而非单一算法：一是以信息时点划分预警和诊断模型；二是将标签泄漏审计扩展为数据生成机制分析；三是同时报告判别指标、概率指标、置换否证和跨品种外推；四是将不确定性、异常规则和绿色防控知识连接到可操作流程；五是对外部数据和情景模拟采用严格证据边界。这些设计使项目从‘一次模型训练’提升为‘可审计的风险管理原型’。")
    add_heading(doc, "9.5 前瞻性田间验证路线图", 2)
    add_body(doc, "建议将真实验证分为三个阶段。第一阶段为静默验证：系统只输出风险但不改变现有管理，连续一个生长季记录预测、人工调查和最终发生情况，评估时间外推和概率校准。第二阶段为辅助决策试点：在少量果园中由植保人员查看模型建议并保留最终决定权，评价任务及时率、人工接受率和误报成本。第三阶段才进入对照评估：以果园或地块为随机化单元，比较现行统一管理与风险分级管理。")
    add_body(doc, "田间试验的主要终点不应只有施药次数，还应包括病虫发生强度、产量、商品果率、农药有效成分投入、人工工时、直接成本、环境风险和安全事件。必须预先定义非劣效或优效标准，例如在病虫控制效果不劣于对照的前提下减少不必要投入。若只减少施药而病虫损失上升，不能称为增效。")
    add_body(doc, "样本量估计应基于预期效应、地块内相关和季节变异，分析模型应考虑地块重复测量和果园聚类。建议至少覆盖两个年度，以区分偶然天气与稳定效果；并在不同品种和管理水平下分层报告，避免总体平均掩盖局部失效。所有方案调整、缺失和偏离应在试验记录中披露。")
    add_body(doc, "当形成足够闭环数据后，可进一步构建时序生存模型预测首次达到防治阈值的时间，或采用多任务学习同时预测病虫对象、风险等级和未来病株增长。对于处置策略，可在严格安全约束下研究离线策略评估或因果异质性，但必须以专家规则和前瞻性试验为前提，不能直接在生产果园中进行无约束探索。")

    # 10 结论
    add_heading(doc, "10 结论与展望", 1)
    add_body(doc, "本文完成智慧果园病虫害预警与精准防控决策分析的全流程研究。数据层实现原始证据保留、编码转换、质量审计和字段字典；方法层建立环境先验预警模型A和综合诊断模型B，完成五类算法比较、随机搜索、概率校准、复核阈值与TreeSHAP解释；验证层通过重复切分、特征消融、留一品种和标签置换揭示模型高分的真实来源；应用层构建分级防控、异常地块、减药情景、官方知识库、NASA气象情景和七模块交互系统。")
    add_body(doc, "研究表明，当前数据在固定测试集上高度可分，但跨品种性能下降且多个单变量具有异常高的预测力。最严谨的结论是：现有系统能够准确重现赛题数据中的风险规则，并提供完整的概率与决策工作流；它尚不能证明对真实跨年度、跨地区果园具有同等表现。未来工作应优先补充具有时空主键和干预结果的外部数据，开展按时间和果园分组验证，建立对象级病虫识别与风险预测的多任务框架，并通过前瞻性田间试验评价真正的减药、增效和成本收益。")
    add_lead(doc, "最终定位", "当前成果适合竞赛答辩、方法验证和系统原型展示；真实生产应用必须在本地植保规则、独立外部数据和人工复核机制下逐步试点。")

    # 参考文献
    add_heading(doc, "参考文献", 1)
    references = [
        "[1] Lundberg S M, Lee S I. A Unified Approach to Interpreting Model Predictions. Advances in Neural Information Processing Systems, 2017, 30.",
        "[2] Chen T, Guestrin C. XGBoost: A Scalable Tree Boosting System. Proceedings of the 22nd ACM SIGKDD, 2016: 785-794.",
        "[3] Breiman L. Random Forests. Machine Learning, 2001, 45: 5-32.",
        "[4] Prokhorenkova L, Gusev G, Vorobev A, et al. CatBoost: Unbiased Boosting with Categorical Features. NeurIPS, 2018.",
        "[5] Niculescu-Mizil A, Caruana R. Predicting Good Probabilities with Supervised Learning. ICML, 2005: 625-632.",
        "[6] Brier G W. Verification of Forecasts Expressed in Terms of Probability. Monthly Weather Review, 1950, 78(1): 1-3.",
        "[7] Pedregosa F, Varoquaux G, Gramfort A, et al. Scikit-learn: Machine Learning in Python. Journal of Machine Learning Research, 2011, 12: 2825-2830.",
        "[8] NASA Langley Research Center. POWER Daily API Documentation. https://power.larc.nasa.gov/docs/services/api/temporal/daily/.",
        "[9] 吉林省农业农村厅. 2025年吉林省苹果病虫害绿色防控技术方案, 2025-03-28.",
        "[10] 苏州市人民政府. 太仓市梨树病虫害绿色防控技术模式入选全国典型, 2025-01-09.",
        "[11] 湖南省农业农村厅. 湖南省经济作物病虫害防控工作规划（2024-2026年）, 2024.",
        "[12] 辽宁省市场监督管理局. DB21/T 1318.4-2021 果树主要病虫害绿色防控技术规程 第4部分：桃, 2021.",
        "[13] 中国农业行业标准. NY/T 1276 农药安全使用规范总则.",
        "[14] 国家标准. GB/T 8321 农药合理使用准则.",
        "[15] 项目组. 智慧果园病虫害预警与精准防控决策分析：数据质量、模型元数据与稳健性实验输出, 2026.",
    ]
    for ref in references:
        p = doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(-0.74)
        p.paragraph_format.left_indent = Cm(0.74)
        p.paragraph_format.space_after = Pt(5)
        r = p.add_run(ref)
        set_run_font(r, name="Times New Roman", east="宋体", size=9.5, color=DARK)

    # 附录
    add_heading(doc, "附录A 原始字段与建模角色", 1)
    dictionary = pd.read_csv(ROOT / "data" / "data_dictionary" / "主数据字段字典.csv", encoding="utf-8-sig")
    academic_table(doc, dictionary, max_rows=25, font_size=6.9)
    add_heading(doc, "附录B 稳健性实验完整记录", 1)
    academic_table(doc, repeated, max_rows=25, font_size=7.5)
    academic_table(doc, perm, max_rows=25, font_size=7.5)
    add_heading(doc, "附录C 项目复现清单", 1)
    add_bullets(doc, [
        "安装依赖：python -m pip install -r requirements.txt。",
        "运行项目自检：python src/self_check.py，检查数据、模型、概率和关键成果。",
        "重新执行主流程：python src/run_pipeline.py。",
        "运行稳健性实验：python src/robustness_analysis.py。",
        "更新NASA气象情景：python src/external_data_loader.py。",
        "启动系统：python -m streamlit run app/app.py，或双击run_app.bat。",
        "随机种子为42，固定测试集占20%，五折交叉验证使用分层、打乱和固定种子。",
    ])
    add_heading(doc, "附录D 模型卡与上线检查", 1)
    card = pd.DataFrame([
        ["模型A", "类型未知前预警", "品种+环境+近期监测", "地块ID、病虫类型、标签", "低/中/高概率", "跨时空外部验证不足"],
        ["模型B", "类型识别后诊断", "模型A输入+类型编码", "地块ID、标签", "诊断后三级概率", "类型编码近确定性关联"],
    ], columns=["模型", "用途", "输入", "排除字段", "输出", "主要风险"])
    academic_table(doc, card, max_rows=5, font_size=7.5)
    add_bullets(doc, [
        "上线前确认训练数据与部署数据字段名称、单位、量纲和采样频率一致。",
        "按年份、地区、果园和品种分别评估Macro F1、Recall、Brier Score和校准曲线。",
        "重新确定高风险漏报成本、人工复核阈值和每日复核容量。",
        "为病虫类型建立经专家确认的编码字典，不允许沿用未知0—3编码直接开具处方。",
        "记录模型版本、输入时间、预测、人工结论、采取措施和复查结果，形成闭环再训练数据。",
        "一旦发生传感器漂移、类别占比变化或性能下降，暂停自动建议并回退到人工监测流程。",
    ])

    # 文档元数据与更新域设置
    settings = doc.settings._element
    update = settings.find(qn("w:updateFields"))
    if update is None:
        update = OxmlElement("w:updateFields")
        settings.append(update)
    update.set(qn("w:val"), "true")
    doc.core_properties.title = "智慧果园病虫害预警与精准防控决策分析——高水平论文版"
    doc.core_properties.subject = "数据治理、双阶段风险模型、泄漏审计、稳健性验证与精准防控决策"
    doc.core_properties.author = "智慧果园竞赛项目组"
    return save(doc, "项目研究报告_高水平论文版.docx")


if __name__ == "__main__":
    path = build_report()
    print(path)
