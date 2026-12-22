from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
TABLES = ROOT / "outputs" / "tables"
FIGURES = ROOT / "outputs"
META = json.loads((ROOT / "models" / "model_metadata.json").read_text(encoding="utf-8"))

GREEN = RGBColor(31, 107, 79)
DARK = RGBColor(22, 62, 48)
GOLD = RGBColor(181, 126, 27)
GRAY = RGBColor(95, 111, 102)
LIGHT_GREEN = "E6F1EB"
LIGHT_GRAY = "F2F5F3"
RISK_RED = "F8D8D4"


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=80, start=120, bottom=80, end=120) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for m, v in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{m}"))
        if node is None:
            node = OxmlElement(f"w:{m}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(v)); node.set(qn("w:type"), "dxa")


def set_repeat_table_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def set_run_font(run, name="Microsoft YaHei", east="Microsoft YaHei", size=10.5, bold=None, color=None):
    run.font.name = name
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), east)
    run._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), name)
    run._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), name)
    run.font.size = Pt(size)
    if bold is not None: run.bold = bold
    if color is not None: run.font.color.rgb = color


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run("第 ")
    set_run_font(run, size=9, color=GRAY)
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    run._r.addnext(fld)
    run2 = paragraph.add_run(" 页")
    set_run_font(run2, size=9, color=GRAY)


def base_document(title: str, subtitle: str, doc_type: str) -> Document:
    doc = Document()
    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(0.85)
    section.bottom_margin = Inches(0.8)
    section.left_margin = Inches(0.9)
    section.right_margin = Inches(0.9)
    section.header_distance = Inches(0.42)
    section.footer_distance = Inches(0.42)

    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Microsoft YaHei"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(8)
    normal.paragraph_format.line_spacing = 1.35
    for name, size, color, before, after in [
        ("Title", 28, DARK, 0, 8),
        ("Subtitle", 13, GRAY, 0, 18),
        ("Heading 1", 16, GREEN, 18, 10),
        ("Heading 2", 13, GREEN, 14, 7),
        ("Heading 3", 11.5, DARK, 10, 5),
    ]:
        st = styles[name]
        st.font.name = "Microsoft YaHei"
        st._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
        st.font.size = Pt(size)
        st.font.color.rgb = color
        st.font.bold = name != "Subtitle"
        st.paragraph_format.space_before = Pt(before)
        st.paragraph_format.space_after = Pt(after)
        st.paragraph_format.keep_with_next = True

    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.LEFT
    r = header.add_run(f"{doc_type}  |  智慧果园病虫害预警与精准防控决策分析")
    set_run_font(r, size=8.5, color=GRAY)
    add_page_number(section.footer.paragraphs[0])

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(105)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("竞赛项目交付")
    set_run_font(r, size=11, bold=True, color=GOLD)
    p = doc.add_paragraph(style="Title")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run(title)
    p = doc.add_paragraph(style="Subtitle")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run(subtitle)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(44)
    r = p.add_run("数据基础：赛题主数据 300 条记录 · 13 个字段")
    set_run_font(r, size=10.5, color=GRAY)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("分析日期：2026年7月14日")
    set_run_font(r, size=10.5, color=GRAY)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(70)
    r = p.add_run("真实 · 严谨 · 可解释 · 可复现")
    set_run_font(r, size=12, bold=True, color=GREEN)
    doc.add_page_break()
    return doc


def add_heading(doc, text, level=1):
    return doc.add_paragraph(text, style=f"Heading {level}")


def add_para(doc, text, bold_lead: str | None = None, note=False):
    p = doc.add_paragraph()
    p.paragraph_format.keep_together = False
    if note:
        p.paragraph_format.left_indent = Inches(0.18)
        p.paragraph_format.right_indent = Inches(0.18)
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(8)
        p_pr = p._p.get_or_add_pPr()
        shd = OxmlElement("w:shd"); shd.set(qn("w:fill"), "FFF4D8"); p_pr.append(shd)
    if bold_lead and text.startswith(bold_lead):
        r = p.add_run(bold_lead); set_run_font(r, bold=True, color=DARK)
        r = p.add_run(text[len(bold_lead):]); set_run_font(r)
    else:
        r = p.add_run(text); set_run_font(r)
    return p


def add_table(doc, frame: pd.DataFrame, widths=None, max_rows=18, font_size=8.2):
    data = frame.head(max_rows).copy()
    table = doc.add_table(rows=1, cols=len(data.columns))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.style = "Table Grid"
    set_repeat_table_header(table.rows[0])
    usable = 6.7
    if widths is None:
        lengths = [max(4, min(24, len(str(c)))) for c in data.columns]
        total = sum(lengths)
        widths = [usable * v / total for v in lengths]
    for i, col in enumerate(data.columns):
        cell = table.rows[0].cells[i]
        cell.width = Inches(widths[i])
        set_cell_shading(cell, "1F6B4F")
        set_cell_margins(cell)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(str(col)); set_run_font(r, size=font_size, bold=True, color=RGBColor(255,255,255))
    for ridx, (_, row) in enumerate(data.iterrows()):
        cells = table.add_row().cells
        for i, value in enumerate(row):
            cells[i].width = Inches(widths[i])
            set_cell_margins(cells[i])
            cells[i].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            if ridx % 2: set_cell_shading(cells[i], LIGHT_GRAY)
            p = cells[i].paragraphs[0]
            if isinstance(value, float):
                text = f"{value:.4f}" if abs(value) < 100 else f"{value:.2f}"
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            else:
                text = str(value)
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(text); set_run_font(r, size=font_size)
    doc.add_paragraph().paragraph_format.space_after = Pt(1)
    return table


def add_figure(doc, relative: str, caption: str, width=6.45):
    path = ROOT / relative
    if not path.exists(): return
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(path), width=Inches(width))
    cap = doc.add_paragraph(); cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(2); cap.paragraph_format.space_after = Pt(10)
    r = cap.add_run(caption); set_run_font(r, size=9, color=GRAY)


def add_static_toc(doc, items):
    add_heading(doc, "目录", 1)
    for i, item in enumerate(items, 1):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.2)
        r = p.add_run(f"{i}. {item}"); set_run_font(r, size=10.5, color=DARK)
    doc.add_page_break()


def save(doc: Document, filename: str):
    DOCS.mkdir(parents=True, exist_ok=True)
    path = DOCS / filename
    doc.core_properties.title = filename.removesuffix(".docx")
    doc.core_properties.subject = "智慧果园病虫害预警与精准防控决策分析"
    doc.core_properties.author = "竞赛项目组"
    doc.save(path)
    return path


def project_report():
    a = META["model_a"]; b = META["model_b"]; leak = META["leakage_analysis"]
    doc = base_document("项目研究报告", "智慧果园病虫害预警与精准防控决策分析", "研究报告")
    toc = ["摘要与核心结论", "赛题背景与业务目标", "数据来源与治理", "标签泄漏专项审计", "农业特征工程", "双阶段风险识别体系", "模型性能与稳健性", "概率校准与人工复核", "可解释人工智能", "精准防控决策引擎", "异常地块识别", "减药增效情景模拟", "真实气象情景", "可视化系统", "局限性与结论"]
    add_static_toc(doc, toc)
    add_heading(doc, "摘要与核心结论", 1)
    add_para(doc, "本研究围绕果园环境、气象、土壤、近7天病株数、近7天虫口密度及近30天用药次数，构建“环境先验预警—病虫识别后综合诊断”的双阶段三级风险系统。主数据共300条、13个字段，无缺失、无完全重复，但缺少日期、地区、经纬度、病虫害编码字典和真实干预结果。")
    add_para(doc, f"模型A固定测试集 Macro F1={a['test_metrics']['Macro F1']:.3f}，模型B Macro F1={b['test_metrics']['Macro F1']:.3f}。两者均达到满分并不构成生产泛化证据：病虫害类型单变量五折准确率为{leak['single_variable_cv_accuracy_mean']:.1%}，Cramér's V={leak['cramers_v']:.3f}；病株数单变量同样具有极高区分度。数据呈显著规则化、近确定性结构。", note=True)
    add_para(doc, "项目的真实业务价值在于建立可复现的风险概率输出、泄漏隔离、人工复核、绿色防控优先和情景模拟框架，而不是以满分指标声称田间实效。上线前必须补采带时间、地区、真实病虫名称、统一调查口径与干预结果的外部数据。")

    add_heading(doc, "赛题背景与业务目标", 1)
    add_para(doc, "赛题要求解决水果主产区病虫害监管难、盲目用药和防控不及时问题，评分由撰写规范性20分、算法效果与分析深度50分、文档可读性与指导性30分构成，另有结果展示与应用创新性20分附加分。项目据此建立数据治理、三级概率预警、模型解释、防控决策、情景评估和Streamlit展示的完整链路。")
    add_figure(doc, "outputs/figures/02_风险与品种分布.png", "图1  主数据风险等级与果树品种分布")

    add_heading(doc, "数据来源与治理", 1)
    add_para(doc, "原始CSV为GB18030编码。项目保留原文件，并生成UTF-8-SIG处理副本；地块ID仅用于追踪，不进入任何模型。原表没有时间、地区和空间键，故不能做时序外推、分区域实证或地图展示。病虫害类型为0—3编码，赛题未提供名称映射，项目不自行命名。")
    quality = pd.read_csv(TABLES / "数据质量_概览.csv", encoding="utf-8-sig")
    add_table(doc, quality, max_rows=12)
    add_figure(doc, "outputs/figures/03_环境特征箱线图矩阵.png", "图2  不同风险等级的环境特征分层")
    add_figure(doc, "outputs/figures/04_病虫监测与用药小提琴图.png", "图3  病株、虫口与用药分布")

    add_heading(doc, "标签泄漏专项审计", 1)
    add_para(doc, f"病虫害类型与风险等级的关联极强：Cramér's V={leak['cramers_v']:.3f}，卡方检验p={leak['p_value']:.2e}。编码0的87条记录全部为低风险，编码2的70条全部为中风险，编码3的67条全部为高风险；编码1则以低风险为主并含19条中风险。")
    add_figure(doc, "outputs/figures/01_病虫害类型_风险等级条件概率热力图.png", "图4  病虫害类型编码与风险等级条件概率")
    add_para(doc, "该字段在业务上可作为病虫识别后的诊断信息，但在“尚未明确病虫害类型”的提前预警阶段属于后验变量。项目因此将其从模型A中完全排除，只在模型B中使用，并把模型B定位为诊断确认工具。")

    add_heading(doc, "农业特征工程", 1)
    add_para(doc, "构造湿热胁迫指数HTI=T×RH/100、高湿低光指数HLSR=RH/(Sunshine+1)、降水—土壤湿度耦合RSM=Rainfall×SoilMoisture、温湿交互TH、风湿扩散WH、病株压力、虫害压力、病虫综合压力PPI以及防控响应效率CRE=PPI/(近30天用药次数+1)。病株、虫口和用药的均值与标准差只在每个训练折内部拟合，避免先看全体数据。")
    add_figure(doc, "outputs/figures/08_衍生压力特征分析.png", "图5  病虫综合压力与防控响应效率")
    feature = pd.read_csv(TABLES / "特征筛选结果.csv", encoding="utf-8-sig")
    add_table(doc, feature[["特征","互信息","ANOVA_F","随机森林重要性","综合平均排名"]], max_rows=12)

    add_heading(doc, "双阶段风险识别体系", 1)
    add_heading(doc, "模型A：环境先验预警", 2)
    add_para(doc, "输入果树品种、气象、土壤、病株、虫口和用药历史，不使用地块ID、病虫害类型或风险标签。输出低/中/高三级概率、最终等级、最大类别概率、置信度和人工复核标志。")
    add_heading(doc, "模型B：综合风险诊断", 2)
    add_para(doc, "在模型A输入基础上增加病虫害类型编码，用于已经完成初步病虫识别后的综合诊断。由于编码字典缺失，模型B不能输出病虫名称或具体药剂方案。")
    comparison = pd.read_csv(TABLES / "双模型性能对比.csv", encoding="utf-8-sig")
    add_table(doc, comparison, max_rows=5)

    add_heading(doc, "模型性能与稳健性", 1)
    add_para(doc, "候选模型包括Logistic Regression、Decision Tree、Random Forest、XGBoost和CatBoost。所有缺失处理、标准化、类别编码和衍生特征均封装在Pipeline内，采用五折分层交叉验证，并保留20%分层测试集。最佳基础模型再进行12次RandomizedSearchCV。")
    a_board = pd.read_csv(TABLES / "模型A排行榜.csv", encoding="utf-8-sig")
    add_table(doc, a_board[["模型","Accuracy","Macro Recall","Macro F1","ROC-AUC","Log Loss","CV Mean","CV Std"]], max_rows=8)
    ablation = pd.read_csv(TABLES / "稳定性_特征消融.csv", encoding="utf-8-sig")
    add_table(doc, ablation[["输入方案","CV Accuracy Mean","CV Macro F1 Mean","CV Macro F1 Std"]], max_rows=10)
    add_para(doc, "病株单变量五折 Macro F1 约0.969，虫口单变量约0.941，说明标签很可能由少数指标阈值或高度规则化机制决定。20次重复切分平均Macro F1约0.996；但留一品种外推时梨品种Macro F1约0.844，提示随机切分不能替代跨品种/跨地区验证。随机标签置换检验均值约0.313，符合三分类随机水平附近，未发现代码层面直接读取目标标签的证据。", note=True)
    add_figure(doc, "outputs/roc/模型A_ROC.png", "图6  模型A One-vs-Rest ROC")
    add_figure(doc, "outputs/confusion_matrix/模型A_混淆矩阵.png", "图7  模型A固定测试集混淆矩阵")

    add_heading(doc, "概率校准与人工复核", 1)
    add_para(doc, f"分别比较未校准、Platt Scaling（sigmoid）与Isotonic Regression，并仅使用训练集内部划分选择Brier Score更优的方法。模型A最终复核阈值为{a['review_threshold']['threshold']:.2f}，其目标函数为错误捕获率、复核精度与复核覆盖率的加权效用。由于验证集错误极少，阈值估计不稳定，实际部署应基于更大外部验证集按高风险漏报成本重定。")
    add_figure(doc, "outputs/calibration/模型A_可靠性图.png", "图8  模型A三级概率可靠性图")

    add_heading(doc, "可解释人工智能", 1)
    add_para(doc, "项目对与模型A相同输入、相同训练集的XGBoost解释模型使用原生pred_contribs计算TreeSHAP，生成全局重要性、三级风险分类重要性、高风险beeswarm、单样本贡献、湿度依赖、PDP与ICE。若最终预测模型不是XGBoost，解释结论用于说明同输入空间中的稳定风险结构，不冒充校准模型的逐点精确归因。")
    add_figure(doc, "outputs/shap/SHAP_summary_bar.png", "图9  TreeSHAP全局重要性")
    add_figure(doc, "outputs/shap/SHAP_高风险_beeswarm.png", "图10  高风险TreeSHAP beeswarm")
    add_figure(doc, "outputs/shap/SHAP_湿度_dependence.png", "图11  相对湿度对高风险输出的SHAP依赖")
    add_figure(doc, "outputs/shap/PDP_ICE_湿度.png", "图12  湿度与土壤湿度的PDP/ICE")

    add_heading(doc, "精准防控决策引擎", 1)
    add_para(doc, "决策引擎遵循“生态调控—农业防治—物理防治—生物防治—精准化学防治”顺序。低风险以监测和预防为主；中风险缩短巡查周期并在达到当地阈值后精准干预；高风险要求24—48小时内复查、确认病虫对象并组织综合防控。主数据缺少病虫名称和登记信息，因此系统不输出药名、浓度、剂量或安全间隔期。")

    add_heading(doc, "异常地块识别", 1)
    add_para(doc, "异常规则覆盖高用药高风险、高病株高虫口、高湿高土壤湿度、低日照高湿、高风险低置信度、双模型冲突和防控响应效率异常，并按触发规则数、模型A高风险概率及高用药高风险加权排序。异常清单用于现场核查，不等于已确诊防控失效或抗药性。")
    anomalies = pd.read_csv(TABLES / "异常地块清单.csv", encoding="utf-8-sig")
    add_table(doc, anomalies[["地块ID","果树品种","模型A风险","模型A高风险概率","异常规则数","触发规则"]], max_rows=12)

    add_heading(doc, "减药增效情景模拟", 1)
    scenario = pd.read_csv(TABLES / "减药增效情景指标.csv", encoding="utf-8-sig")
    add_table(doc, scenario, max_rows=10)
    add_para(doc, META["scenario_disclaimer"], note=True)
    add_para(doc, "情景基线假设每个地块本轮统一施药一次；分级情景仅将高风险地块列为现场核查和达到阈值后的施药候选。中低风险地块优先监测和绿色防控。由于无真实田间干预与成本记录，本项目不报告真实减药率、增产率或成本节约率。")

    add_heading(doc, "真实气象情景", 1)
    add_para(doc, "项目通过NASA POWER Daily API下载2025年生长季的真实公开气象格点序列，地点由公开地理编码服务解析为洛川县独立演示点。该数据仅用于真实气象输入、环境趋势展示和部署接口验证；因主数据没有日期与空间键，绝不与主表逐行拼接，也不包装为带标签外部准确率验证。")

    add_heading(doc, "可视化系统", 1)
    add_para(doc, "Streamlit系统包含综合驾驶舱、单地块风险预警、双模型与泄漏审计、异常地块、减药增效情景、防控知识库和真实气象情景七个模块。所有模型、阈值、数据表与图形均从项目输出加载；界面明确区分模型A的提前预警与模型B的诊断确认。")

    add_heading(doc, "局限性与结论", 1)
    add_para(doc, "第一，样本仅300条且高度可分，性能估计方差和过度乐观风险大。第二，无时间、地区与独立地块重复观测，不能验证提前量和时空迁移。第三，病虫害编码缺少字典，无法形成对象级处方。第四，用药次数可能受既往风险反向影响，不能解释为用药导致风险。第五，减药增效仅为情景模拟。")
    add_para(doc, "结论：本项目完成了从数据治理到风险概率、泄漏隔离、可解释分析、绿色防控决策、异常识别、情景评估与可视化展示的完整可运行链路。当前成果适合竞赛演示和方法验证；在真实生产部署前，应补充跨年度、跨地区、按统一调查口径采集并含真实干预结果的外部数据，进行时间外推和独立验证。")
    return save(doc, "项目研究报告.docx")


def audit_report():
    doc = base_document("数据质量审查报告", "主数据完整性、异常性、结构与可验证边界", "数据审查")
    add_static_toc(doc, ["数据概况", "字段与单位", "缺失重复与异常", "类别平衡", "共线性与偏态", "时间空间能力", "数据真实性风险", "治理结论"])
    add_heading(doc, "数据概况", 1)
    add_para(doc, "数据共300行、13列，4个果树品种各75条，风险等级为低144条、中89条、高67条。原文件为GB18030编码。")
    add_table(doc, pd.read_csv(TABLES/"数据质量_概览.csv", encoding="utf-8-sig"), max_rows=15)
    add_heading(doc, "字段与单位", 1)
    add_table(doc, pd.read_csv(ROOT/"data/data_dictionary/主数据字段字典.csv", encoding="utf-8-sig"), max_rows=20, font_size=7.3)
    add_heading(doc, "缺失、重复与异常", 1)
    add_para(doc, "原始记录无缺失、无完全重复，地块ID全部唯一。IQR与Z-score检查只用于标记，不机械删除；因为赛题未给出传感器量程、调查上限或业务错误规则，极端样本可能是真实高风险地块。")
    add_table(doc, pd.read_csv(TABLES/"数据质量_数值统计.csv", encoding="utf-8-sig"), max_rows=15, font_size=7.5)
    add_heading(doc, "类别平衡", 1)
    add_para(doc, "低/中/高分别占48.0%、29.7%和22.3%，最大与最小类别之比约2.15。该不平衡程度不支持默认使用SMOTE，项目采用类别权重与宏平均指标，不做过采样。")
    add_figure(doc, "outputs/figures/02_风险与品种分布.png", "风险等级与品种分布")
    add_heading(doc, "共线性与偏态", 1)
    add_para(doc, "交互指标与原始变量存在结构性共线性，线性模型通过标准化与正则化控制；树模型用于捕捉非线性。VIF结果作为解释约束，不据此删除具有明确农业含义的交互特征。")
    add_figure(doc, "outputs/figures/06_相关性热力图.png", "数值变量Spearman相关性")
    add_heading(doc, "时间、地区与外部验证能力", 1)
    add_para(doc, "数据不含时间、地区、经纬度，也没有外部真实标签，因此无法验证提前预警时长、季节漂移、区域迁移或空间风险分布。NASA POWER只能作为独立真实气象情景，不是带标签外部验证。")
    add_heading(doc, "数据真实性与规则化风险", 1)
    add_para(doc, "环境组、近期监测组乃至病株单变量均取得异常高的交叉验证效果，说明数据可能由显式或隐式规则构造。此现象不等同于代码泄漏，但会使随机切分测试过度乐观。")
    add_heading(doc, "治理结论", 1)
    add_para(doc, "保留原始文件，另存UTF-8处理副本；ID不入模；病虫害类型隔离到模型B；异常值标记不删除；所有预处理在折内完成；不使用SMOTE；外部数据不强拼；所有模拟结果明确标注。")
    return save(doc, "数据质量审查报告.docx")


def leakage_report():
    leak = META["leakage_analysis"]
    doc = base_document("标签泄漏专项分析报告", "病虫害类型与风险等级的关联、业务定位与隔离策略", "专项审计")
    add_heading(doc, "审计结论", 1)
    add_para(doc, f"病虫害类型编码与风险等级存在近确定性关系，Cramér's V={leak['cramers_v']:.3f}，卡方检验p={leak['p_value']:.2e}，单变量五折准确率={leak['single_variable_cv_accuracy_mean']:.1%}。若直接用于提前预警，将造成指标虚高和业务时点错位。", note=True)
    add_heading(doc, "交叉表与条件概率", 1)
    add_table(doc, pd.read_csv(TABLES/"标签泄漏_交叉表.csv", encoding="utf-8-sig"), max_rows=10)
    add_table(doc, pd.read_csv(TABLES/"标签泄漏_条件概率.csv", encoding="utf-8-sig"), max_rows=10)
    add_figure(doc, "outputs/figures/01_病虫害类型_风险等级条件概率热力图.png", "病虫害类型编码与风险等级条件概率")
    add_heading(doc, "统计证据", 1)
    stats = pd.DataFrame([
        ["卡方统计量", leak["chi_square"]], ["自由度", leak["degrees_of_freedom"]], ["p值", leak["p_value"]],
        ["Cramér's V", leak["cramers_v"]], ["互信息", leak["mutual_information"]],
        ["单变量CV Accuracy", leak["single_variable_cv_accuracy_mean"]], ["单变量CV Macro F1", leak["single_variable_cv_macro_f1_mean"]],
    ], columns=["指标","结果"])
    add_table(doc, stats, max_rows=12)
    add_heading(doc, "逐项问题回答", 1)
    add_para(doc, "编码0是否几乎全部低风险：是，87条全部为低风险。编码2是否几乎全部中风险：是，70条全部为中风险。编码3是否几乎全部高风险：是，67条全部为高风险。编码1包含57条低风险和19条中风险。")
    add_para(doc, "病虫害类型单独能否高度预测风险：能，单变量五折准确率约93.7%。是否构成标签泄漏：若目标是病虫类型未知前的提前预警，则构成显著后验信息泄漏风险；若病虫识别已完成，则可作为合理诊断输入，但必须改称综合诊断而非纯环境预警。")
    add_heading(doc, "隔离与治理策略", 1)
    add_para(doc, "模型A严格排除地块ID、病虫害类型和风险标签；模型B加入病虫害类型并单独报告。两模型使用同一测试索引、同一评价框架，对比性能增益与概率质量。系统界面默认模型A，并明确模型B仅在病虫识别后使用。")
    add_heading(doc, "仍需关注的目标构造风险", 1)
    add_para(doc, "即使排除病虫害类型，模型A仍近乎完美；病株数和虫口密度单变量也高度预测风险。这说明风险等级可能直接由这些数值阈值生成。它不一定是传统意义的数据泄漏，但会使随机切分无法衡量真实跨时空泛化。")
    return save(doc, "标签泄漏专项分析报告.docx")


def compact_doc(filename, title, subtitle, sections):
    doc = base_document(title, subtitle, title)
    for heading, paragraphs, table_path in sections:
        add_heading(doc, heading, 1)
        for p in paragraphs: add_para(doc, p)
        if table_path:
            add_table(doc, pd.read_csv(table_path, encoding="utf-8-sig"), max_rows=25, font_size=7.7)
    return save(doc, filename)


def other_documents():
    compact_doc("数据说明文档.docx", "数据说明文档", "原始、处理、外部与情景数据的边界和字段口径", [
        ("数据分层", ["原始主数据保存在data/raw；处理副本与模型概率保存在data/processed；NASA POWER气象数据保存在data/validation；官方防控资料摘要保存在data/external；情景模拟结果位于outputs/tables。不同类型数据不得混用。"], None),
        ("主数据字段字典", ["原赛题未明确的单位保持“原始量纲未说明”，不擅自补定。病虫害类型编码不映射具体名称。"], ROOT/"data/data_dictionary/主数据字段字典.csv"),
        ("处理日志", ["缺失与重复均为0；异常标记但不机械删除；统一生成UTF-8副本。"], TABLES/"数据清洗日志.csv"),
        ("外部数据", ["NASA POWER为格点数据，仅用于独立情景。主数据无时空键，不能合并。"], ROOT/"data/external/candidate_external_sources.csv"),
    ])
    compact_doc("模型说明文档.docx", "模型说明文档", "双阶段模型、训练流程、概率校准与解释边界", [
        ("模型A", ["环境先验预警：排除地块ID和病虫害类型。所有预处理和衍生特征在Pipeline内折内拟合。"], TABLES/"模型A排行榜.csv"),
        ("模型B", ["综合诊断：在模型A基础上增加病虫害类型，仅用于病虫识别后。"], TABLES/"模型B排行榜.csv"),
        ("校准与复核", [f"模型A阈值{META['model_a']['review_threshold']['threshold']:.2f}，模型B阈值{META['model_b']['review_threshold']['threshold']:.2f}；阈值来自训练集内部验证，外部部署需重估。"], TABLES/"模型A概率校准比较.csv"),
        ("稳健性与解释", ["高分由高度规则化数据驱动。报告同时提供20次重复切分、特征消融、留一品种外推和标签置换检验。TreeSHAP解释模型与模型A使用相同输入与训练集。"], TABLES/"稳定性_特征消融.csv"),
    ])
    compact_doc("系统运行说明.docx", "系统运行说明", "安装、训练、启动与常见问题", [
        ("运行环境", ["建议Windows 10/11、Python 3.10以上。安装依赖：python -m pip install -r requirements.txt。"], None),
        ("一键启动", ["双击run_app.bat，或在项目根目录执行python -m streamlit run app/app.py。浏览器将打开本地看板。"], None),
        ("重新训练", ["执行python src/run_pipeline.py。程序会重新读取GB18030原始CSV、运行审查、五折交叉验证、随机参数搜索、概率校准、解释、异常识别和情景分析。"], None),
        ("外部气象更新", ["执行python src/external_data_loader.py。下载失败时检查网络；现有下载元数据保存在data/external/NASA_POWER_下载元数据.json。"], None),
        ("使用边界", ["模型A用于提前预警；模型B必须在病虫类型识别后使用。高风险或低置信度输出必须现场复核。系统不直接开具农药处方。"], None),
    ])
    compact_doc("防控知识库说明.docx", "防控知识库说明", "官方来源、规则结构与用药安全边界", [
        ("构建原则", ["优先引用农业农村部门、政府网站和全国标准信息公共服务平台。只提炼农业防治、生态调控、物理防治、生物防治和科学用药原则。"], None),
        ("知识条目", ["主数据病虫害编码无名称映射，因此知识库按果树品种提供对象未确认前的原则性建议，不把0—3虚构为具体病虫害。"], ROOT/"data/external/pest_control_knowledge_base.csv"),
        ("安全边界", ["任何化学防治必须先确认病虫对象、达到当地防治指标、核对当地植保意见和有效登记标签。系统不提供药名、浓度、剂量与安全间隔期。"], None),
    ])


if __name__ == "__main__":
    paths = [project_report(), audit_report(), leakage_report()]
    other_documents()
    print("\n".join(str(p) for p in DOCS.glob("*.docx")))
