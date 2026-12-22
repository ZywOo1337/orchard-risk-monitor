from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = Path(os.environ.get("REPORT_TEMPLATE_PATH", ROOT / "docs" / "课程报告模板(1).docx"))
OUT = ROOT / "docs" / "智慧果园病虫害预警与精准防控决策分析_课程报告模板版_最终交付版.docx"
WORK = ROOT / "tmp" / "course_template_report" / "working_template_report.docx"
FIG = ROOT / "outputs" / "academic_figures"
TABLES = ROOT / "outputs" / "tables"
DATA = ROOT / "data" / "processed" / "主数据_UTF8.csv"
SUMMARY = ROOT / "outputs" / "model_reports" / "完整分析摘要.json"
IMAGE_RESULTS = ROOT / "outputs" / "image_auxiliary"

BLACK = RGBColor(0, 0, 0)
BODY_CN = "宋体"
LATIN = "Times New Roman"
H1_CN = "黑体"


def set_east_asia(run, font_name: str) -> None:
    run.font.name = LATIN
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), font_name)
    run._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), LATIN)
    run._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), LATIN)
    run.font.color.rgb = BLACK


def set_run(run, size=12, bold=False, italic=False, cn_font=BODY_CN) -> None:
    set_east_asia(run, cn_font)
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = BLACK


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_borders(cell, color="000000", size="4") -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_borders = tc_pr.first_child_found_in("w:tcBorders")
    if tc_borders is None:
        tc_borders = OxmlElement("w:tcBorders")
        tc_pr.append(tc_borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = f"w:{edge}"
        element = tc_borders.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            tc_borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), size)
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), color)


def set_repeat_table_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def prevent_row_split(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    cant_split = OxmlElement("w:cantSplit")
    tr_pr.append(cant_split)


def remove_from_marker(doc: Document, marker: str) -> None:
    target = None
    for para in doc.paragraphs:
        if marker in para.text:
            target = para._p
            break
    if target is None:
        raise RuntimeError(f"Template marker not found: {marker}")
    body = doc._element.body
    deleting = False
    for child in list(body):
        if child is target:
            deleting = True
        if deleting and child.tag != qn("w:sectPr"):
            body.remove(child)


def replace_paragraph_text(paragraph, text: str, size: float, cn_font: str, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER) -> None:
    for run in list(paragraph.runs):
        paragraph._p.remove(run._r)
    paragraph.alignment = align
    run = paragraph.add_run(text)
    set_run(run, size=size, bold=bold, cn_font=cn_font)


def set_styles(doc: Document) -> None:
    normal = doc.styles["Normal"]
    normal.font.name = LATIN
    normal._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), BODY_CN)
    normal.font.size = Pt(12)
    normal.font.color.rgb = BLACK
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    normal.paragraph_format.first_line_indent = Pt(24)
    normal.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    normal.paragraph_format.line_spacing = Pt(24)
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(0)

    style_specs = {
        "Heading 1": (H1_CN, 14, True),
        "Heading 2": (BODY_CN, 14, True),
        "Heading 3": (BODY_CN, 14, True),
    }
    for name, (cn, size, bold) in style_specs.items():
        style = doc.styles[name]
        style.font.name = LATIN
        style._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), cn)
        style.font.size = Pt(size)
        style.font.bold = bold
        style.font.color.rgb = BLACK
        style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        style.paragraph_format.first_line_indent = Pt(0)
        style.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
        style.paragraph_format.space_before = Pt(6)
        style.paragraph_format.space_after = Pt(6)
        style.paragraph_format.keep_with_next = True
        style.paragraph_format.keep_together = True

    for style_name in ["toc 1", "toc 2", "TOC 1", "TOC 2", "TOC 3"]:
        if style_name in doc.styles:
            style = doc.styles[style_name]
            style.font.name = LATIN
            style._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), BODY_CN if "1" not in style_name else H1_CN)
            style.font.size = Pt(14)
            style.font.color.rgb = BLACK
            style.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
            style.paragraph_format.line_spacing = Pt(24)


def add_toc_field(paragraph) -> None:
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    paragraph.paragraph_format.first_line_indent = Pt(0)
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    begin.set(qn("w:dirty"), "true")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = ' TOC \\o "1-3" \\h \\z \\u '
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "目录将在 WPS/Word 打开时自动更新"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend([begin, instr, separate, text, end])
    set_run(run, 12, cn_font=BODY_CN)


def enable_update_fields(doc: Document) -> None:
    settings = doc.settings._element
    existing = settings.find(qn("w:updateFields"))
    if existing is None:
        existing = OxmlElement("w:updateFields")
        settings.append(existing)
    existing.set(qn("w:val"), "true")


def add_page_number(section) -> None:
    section.footer.is_linked_to_previous = False
    paragraph = section.footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.first_line_indent = Pt(0)
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    value = OxmlElement("w:t")
    value.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend([begin, instr, separate, value, end])
    set_run(run, 10.5, cn_font=BODY_CN)
    sect_pr = section._sectPr
    pg_num = sect_pr.find(qn("w:pgNumType"))
    if pg_num is None:
        pg_num = OxmlElement("w:pgNumType")
        sect_pr.append(pg_num)
    pg_num.set(qn("w:start"), "1")


def body_paragraph_format(paragraph, indent=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY) -> None:
    paragraph.alignment = align
    paragraph.paragraph_format.first_line_indent = Pt(24) if indent else Pt(0)
    paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    paragraph.paragraph_format.line_spacing = Pt(24)
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.widow_control = True


def add_body(doc: Document, text: str, indent=True, bold_prefix: str | None = None):
    p = doc.add_paragraph(style="Normal")
    body_paragraph_format(p, indent=indent)
    if bold_prefix and text.startswith(bold_prefix):
        r1 = p.add_run(bold_prefix)
        set_run(r1, 12, bold=True)
        r2 = p.add_run(text[len(bold_prefix):])
        set_run(r2, 12)
    else:
        r = p.add_run(text)
        set_run(r, 12)
    return p


def add_note(doc: Document, text: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    p.paragraph_format.line_spacing = Pt(18)
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run("注：" + text)
    set_run(r, 10.5)
    return p


def add_title(doc: Document, text: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(12)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    set_run(r, 18, bold=True, cn_font=BODY_CN)
    return p


def add_center_heading(doc: Document, text: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    set_run(r, 14, bold=True, cn_font=H1_CN)
    return p


def add_heading(doc: Document, text: str, level: int):
    p = doc.add_paragraph(style=f"Heading {level}")
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.keep_together = True
    r = p.add_run(text)
    set_run(r, 14, bold=True, cn_font=H1_CN if level == 1 else BODY_CN)
    return p


def add_equation(doc: Document, expression: str, number: int, explanation: str | None = None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_together = True
    r = p.add_run(f"{expression}    （{number}）")
    set_run(r, 11.5, cn_font=BODY_CN)
    if explanation:
        add_note(doc, explanation)
    return p


def add_figure(doc: Document, filename: str, caption: str, width_cm=15.7):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    # 图片段落不能继承正文的“固定 24 磅”行距，否则 Word/WPS 会按
    # 24 磅行框裁切行内图片，表现为图片消失或只显示极窄的一条。
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.keep_together = True
    r = p.add_run()
    picture = r.add_picture(str(FIG / filename), width=Cm(width_cm))
    picture._inline.docPr.set("descr", caption)
    picture._inline.docPr.set("title", caption)
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.first_line_indent = Pt(0)
    cap.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    cap.paragraph_format.space_before = Pt(3)
    cap.paragraph_format.space_after = Pt(3)
    cap.paragraph_format.keep_together = True
    cr = cap.add_run(caption)
    set_run(cr, 10.5, cn_font=BODY_CN)
    return p, cap


def add_table(doc: Document, caption: str, rows: list[list], widths=None, font_size=9.5, note: str | None = None):
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.first_line_indent = Pt(0)
    cap.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    cap.paragraph_format.space_before = Pt(3)
    cap.paragraph_format.space_after = Pt(3)
    cap.paragraph_format.keep_with_next = True
    cr = cap.add_run(caption)
    set_run(cr, 10.5, cn_font=BODY_CN)

    table = doc.add_table(rows=len(rows), cols=len(rows[0]))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False if widths else True
    for i, row_data in enumerate(rows):
        row = table.rows[i]
        prevent_row_split(row)
        if i == 0:
            set_repeat_table_header(row)
        for j, value in enumerate(row_data):
            cell = row.cells[j]
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
            set_cell_borders(cell)
            if i == 0:
                set_cell_shading(cell, "E7E7E7")
            if widths and j < len(widths):
                cell.width = Cm(widths[j])
            cell.text = ""
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
            p.paragraph_format.line_spacing = Pt(16)
            p.paragraph_format.space_before = Pt(1.5)
            p.paragraph_format.space_after = Pt(1.5)
            # Keep compact academic tables together where they fit. Long appendix
            # tables can still break when a full page cannot contain them.
            p.paragraph_format.keep_with_next = i < len(rows) - 1
            r = p.add_run(str(value))
            set_run(r, font_size, bold=(i == 0), cn_font=BODY_CN)
    if note:
        add_note(doc, note)
    return table


def add_bullets(doc: Document, items: list[str]):
    for item in items:
        p = doc.add_paragraph()
        body_paragraph_format(p, indent=False)
        p.paragraph_format.left_indent = Pt(24)
        p.paragraph_format.first_line_indent = Pt(-24)
        r = p.add_run("（1）" if False else "• ")
        set_run(r, 12)
        r2 = p.add_run(item)
        set_run(r2, 12)


def enforce_black(doc: Document) -> None:
    for style in doc.styles:
        if hasattr(style, "font"):
            try:
                style.font.color.rgb = BLACK
            except Exception:
                pass
    containers = list(doc.paragraphs)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                containers.extend(cell.paragraphs)
    for section in doc.sections:
        containers.extend(section.header.paragraphs)
        containers.extend(section.footer.paragraphs)
    for paragraph in containers:
        for run in paragraph.runs:
            run.font.color.rgb = BLACK
            if not run.font.name:
                set_east_asia(run, BODY_CN)


def build_report() -> Path:
    WORK.parent.mkdir(parents=True, exist_ok=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(TEMPLATE, WORK)
    doc = Document(WORK)
    set_styles(doc)

    replace_paragraph_text(doc.paragraphs[3], "题　目　智慧果园病虫害预警与精准防控决策分析", 18, "楷体_GB2312", True)
    replace_paragraph_text(doc.paragraphs[10], "2026年7月", 18, "楷体_GB2312", True)
    remove_from_marker(doc, "目   录")

    # Front-matter contents page.
    page_break = doc.add_paragraph()
    page_break.add_run().add_break(WD_BREAK.PAGE)
    toc_title = doc.add_paragraph()
    toc_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    toc_title.paragraph_format.first_line_indent = Pt(0)
    toc_title.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    toc_title.paragraph_format.space_before = Pt(6)
    toc_title.paragraph_format.space_after = Pt(6)
    toc_run = toc_title.add_run("目　录")
    set_run(toc_run, 16, bold=True, cn_font=H1_CN)
    toc = doc.add_paragraph()
    add_toc_field(toc)
    enable_update_fields(doc)

    # Report body section: template-specified page geometry and independent page numbering.
    body_section = doc.add_section(WD_SECTION.NEW_PAGE)
    front_section = doc.sections[0]
    front_section.top_margin = Cm(3.0)
    front_section.bottom_margin = Cm(2.5)
    front_section.left_margin = Cm(3.0)
    front_section.right_margin = Cm(2.0)
    front_section.header_distance = Cm(1.5)
    front_section.footer_distance = Cm(1.5)
    body_section.top_margin = Cm(3.0)
    body_section.bottom_margin = Cm(2.5)
    body_section.left_margin = Cm(3.0)
    body_section.right_margin = Cm(2.0)
    body_section.header_distance = Cm(1.5)
    body_section.footer_distance = Cm(1.5)
    add_page_number(body_section)

    df = pd.read_csv(DATA)
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    leak = summary["leakage_analysis"]
    model_a = summary["model_a"]
    model_b = summary["model_b"]
    image_metrics = json.loads((IMAGE_RESULTS / "苹果叶片模型指标.json").read_text(encoding="utf-8"))
    image_detail = pd.read_csv(IMAGE_RESULTS / "分类性能明细.csv", index_col=0)
    shutil.copy2(
        IMAGE_RESULTS / "苹果叶片混淆矩阵.png",
        FIG / "附图D1_苹果叶片独立测试混淆矩阵.png",
    )
    repeated = pd.read_csv(TABLES / "稳定性_20次重复分层切分.csv")
    ablation = pd.read_csv(TABLES / "稳定性_特征消融.csv")
    loo = pd.read_csv(TABLES / "稳定性_留一品种外推.csv")
    perm = pd.read_csv(TABLES / "稳定性_标签置换检验.csv")
    shap = pd.read_csv(TABLES / "SHAP_Top特征.csv")

    add_title(doc, "智慧果园病虫害预警与精准防控决策分析")
    add_center_heading(doc, "摘　要")
    add_body(
        doc,
        "果园病虫害管理需要在有限巡查能力、气象波动和用药约束之间持续权衡。若风险预测只给出一个类别而不解释信息时点、置信度和证据边界，模型即使获得很高分数，也难以转化为可靠的现场行动。本文以300条果园地块观测记录为研究对象，构建一套贯通数据治理、双阶段风险建模、标签泄漏审计、稳健性验证、可解释分析和综合防控决策的原型体系。研究按业务信息可得时点区分环境先验预警模型A与类型识别后的综合诊断模型B，避免把病虫害类型这一后验变量误用为提前预警依据；采用五折交叉验证、固定测试集、20次重复分层切分、特征消融、留一品种外推和标签置换构成多层验证链，并使用TreeSHAP解释模型对风险边界的利用方式。",
    )
    add_body(
        doc,
        f"结果表明，样本包含低风险144条、中风险89条和高风险67条。模型A与模型B在固定测试集上的Macro F1均为1.000，但病虫害类型与风险等级的Cramér's V达到{leak['cramers_v']:.3f}，单变量五折Macro F1为{leak['single_variable_cv_macro_f1_mean']:.3f}；环境变量组和近期监测组也分别取得0.981与0.982，说明当前数据具有明显的规则化可分结构。留一品种外推中，梨品种Macro F1降至0.844；标签置换后的平均Macro F1为{perm['置换标签CV Macro F1'].mean():.3f}。外部扩展部分接入3,171张PlantVillage苹果叶片图像，采用近重复组隔离的独立测试集，四分类辅助模型Accuracy为{image_metrics['accuracy']:.3f}、Macro F1为{image_metrics['macro_f1']:.3f}。这些结果共同支持一个审慎结论：系统能够稳定复现赛题数据中的风险规则，并具备受控背景叶片识别能力，但尚不能据此证明跨年度、跨地区或自然果园复杂背景下具有同等性能。项目把预测概率转换为分级巡查、人工复核、绿色防控和阈值确认后的化学防治候选，并将“潜在避免233个非必要施药地块次”明确标注为规则情景而非田间实测效果。最终形成可复现的数据、模型、决策引擎和八模块交互系统，为后续跨域验证与前瞻性田间试验提供基础。",
    )
    add_body(doc, "关键词：智慧果园；病虫害预警；标签泄漏；稳健性验证；可解释机器学习；精准防控", indent=False, bold_prefix="关键词：")
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    # 1 Introduction
    add_heading(doc, "1 研究背景与问题定义", 1)
    add_heading(doc, "1.1 研究背景", 2)
    add_body(
        doc,
        "病虫害风险不是单一气象变量或一次现场调查能够完整描述的状态。温度、湿度、降水、光照和通风条件共同影响病原传播与害虫繁殖，近期病株和虫口密度反映已经出现的生物压力，用药记录又与管理响应和风险历史交织。传统统一施药将所有地块视为同质对象，容易造成低风险地块投入冗余，也可能使高风险地块错过快速复核窗口。数字化预警的价值不在于把分类算法简单替换人工判断，而在于把多源信息组织为可追溯的优先级，并为植保人员保留必要的复核与否决空间。",
    )
    add_body(
        doc,
        "近年来，农业智能系统逐步从单一识别任务转向风险预测与决策支持。Kopton等将时空虫害风险预测与决策理论结合，用信息价值分析连接监测和管理动作[10]；Zhou等把害虫识别、空间插值和移动端应用整合为地块级管理工具[11]。这些研究说明，模型性能只是系统有效性的组成部分，输入时点、预测不确定性、干预成本和反馈闭环同样决定实际价值。FAO发布的综合有害生物管理指南也强调监测、农业措施、生物与物理措施以及必要化学措施的组合，而不是依据单一信号自动施药[8]。",
    )
    add_heading(doc, "1.2 核心问题", 2)
    add_body(
        doc,
        "本项目面对的首要难题不是算法数量不足，而是“高分是否可信”和“高分如何安全使用”。原始数据仅有300条记录，缺少日期、地区、经纬度、病虫名称、调查面积和防控结果；病虫害类型编码与风险等级又呈近确定映射。如果忽略这些事实，模型B可以轻易取得满分，却会把诊断后信息包装成提前预警能力。另一方面，若完全舍弃现场监测字段，模型将失去对真实发生强度的表达。研究需要在业务可用性和统计可信度之间建立清晰边界。",
    )
    add_body(
        doc,
        "围绕上述矛盾，本文回答四个问题：其一，如何在不虚构单位、时空键和外部标签的前提下整理赛题数据；其二，如何按信息可得时点划分预警与诊断任务；其三，如何解释固定测试集满分与跨品种下降并存的现象；其四，如何将概率输出转化为符合综合防控原则的管理动作，而不越界生成药名、剂量或未经确认的处方。",
    )
    add_heading(doc, "1.3 研究思路与贡献", 2)
    add_body(
        doc,
        "研究路线如图1所示。系统以原始证据保留为起点，通过数据质量审计和字段字典形成可追溯输入；建模阶段区分模型A和模型B；评估阶段同时检查泄漏、概率质量、跨切分稳定性和跨品种外推；决策阶段把高风险概率、最大类别概率、模型冲突和异常规则组合为人工复核机制；现场复查结果被设计为下一轮标签来源。图中的“证据边界”和“安全边界”贯穿各环节，使方法复杂度服从于可解释和可执行目标。",
    )
    add_figure(doc, "图01_研究设计与证据链.png", "图1　研究设计、证据边界与应用闭环", 15.7)
    add_body(
        doc,
        "本文的贡献集中在体系设计。数据层建立原始文件、标准数据、外部知识和独立气象情景的物理隔离；方法层以信息时点区分环境先验预警与综合诊断；验证层将常规性能指标与标签泄漏、置换否证、消融和留一品种外推联合解释；应用层把模型输出嵌入IPM约束、拒答机制和现场反馈。与单纯追求分类精度相比，这一框架更重视结论在何种条件下成立。",
    )

    # 2 Data
    add_heading(doc, "2 数据基础与质量治理", 1)
    add_heading(doc, "2.1 数据来源", 2)
    add_heading(doc, "2.1.1 主数据与业务字段", 3)
    add_body(
        doc,
        "主数据包含300个唯一地块ID、4类果树品种、9个数值监测字段、病虫害类型编码和三级风险标签，共13列。数值字段覆盖平均气温、相对湿度、降水量、日照时数、土壤湿度、风速、近7天病株数、近7天虫口密度和近30天用药次数。地块ID仅用于追溯，风险等级为预测目标，病虫害类型因信息时点不同而在模型A中排除、在模型B中纳入。原文件采用GB18030编码，标准化副本统一保存为UTF-8，同时保留原始文件以支持审计。",
    )
    add_heading(doc, "2.1.2 外部数据与知识来源", 3)
    add_body(
        doc,
        "外部材料承担两类职责。NASA POWER Daily API提供洛川县2025年生长季183天的温度、湿度、降水、风速、太阳辐射和表层土壤湿润度，用于验证外部接口与时间序列处理[9]；农业农村主管部门和FAO公开资料被整理为防控知识库，用于提示农业、物理、生物和化学防治的适用边界[8]。主数据缺少日期、地区和经纬度，因此NASA序列不与300条记录逐行拼接，也不被包装为带标签的外部准确率验证。",
    )
    add_body(
        doc,
        "为补充赛题数据缺少病害图像的不足，项目下载PlantVillage无增强彩色叶片数据，并从中筛选苹果黑星病630张、苹果黑腐病621张、雪松苹果锈病275张和健康叶片1,645张，共3,171张[15]。该图像数据以CC0 1.0许可发布，原始压缩包、数据卡、类别清单和训练测试划分均保存在external目录。图像模块与300条地块表格数据物理隔离，只提供病害类型视觉辅助证据，不把图像伪造成表格样本，也不改变主模型的风险标签。",
    )
    add_heading(doc, "2.2 数据质量审计", 2)
    add_heading(doc, "2.2.1 完整性、一致性与异常值", 3)
    add_body(
        doc,
        "审计结果显示，主数据无缺失单元格、无完全重复行，300个地块ID均唯一；低、中、高风险样本分别为144、89和67条。数值字段未发现按1.5倍四分位距规则识别的极端异常，也未出现绝对Z值大于3的记录。然而，“没有统计异常”不等同于“量纲已确认”。赛题未给出降水量、土壤湿度和虫口密度的完整单位定义，本文保留字段原名和原始量纲，不擅自将其改写为毫米、百分比或每叶虫数。",
    )
    add_heading(doc, "2.2.2 时空主键与观测设计缺口", 3)
    add_body(
        doc,
        "数据中没有日期、地区、果园层级和经纬度，也没有病虫调查面积、观测人、采样方法和复查结果。这些缺口决定了当前研究不能进行时间外推、空间制图、按果园分组验证或真实防控效果估计。若把地块ID的数字顺序解释为时间，或给每个地块人为分配坐标，会制造无法审计的结论。项目因此把缺失主键写入数据质量报告和系统提示，并将时间、地区、经纬度、调查面积、措施和复查结局列为未来必采字段。",
    )
    add_body(doc, "表1概括各类字段在建模与决策中的角色。该划分不改变原始数据，只对字段能否进入特定业务阶段作出约束。")
    add_table(
        doc,
        "表1　主数据字段分组与使用边界",
        [
            ["字段组", "代表字段", "模型A", "模型B", "主要用途与限制"],
            ["标识字段", "地块ID", "排除", "排除", "仅用于追溯，防止模型记忆样本编号"],
            ["环境字段", "气温、湿度、降水、日照、土壤湿度、风速", "纳入", "纳入", "描述环境先验；原始量纲未被擅自补定"],
            ["近期监测", "病株数、虫口密度、用药次数", "纳入", "纳入", "反映已观测压力；用药与风险可能存在反向选择"],
            ["诊断后字段", "病虫害类型编码", "排除", "纳入", "仅在类型来源可信且已确认时使用"],
            ["目标字段", "风险等级", "预测目标", "预测目标", "低、中、高三级；不进入任何特征处理"],
        ],
        widths=[2.2, 4.3, 1.5, 1.5, 6.2],
        font_size=8.8,
    )
    add_heading(doc, "2.3 标签结构与生成机制", 2)
    add_body(
        doc,
        "病虫害类型编码0、2、3分别主要对应低、中、高风险，编码1在低风险和中风险之间分配。交叉表中，类型0的87条记录全部为低风险，类型2的70条记录全部为中风险，类型3的67条记录全部为高风险。卡方检验统计量为522.279，p值小于10的负100次方量级，Cramér's V为0.931；病虫害类型单变量五折Macro F1达到0.939。这种关系提示类型字段可能参与了风险标签生成，而不是独立于标签的自然观测。",
    )
    add_body(
        doc,
        "环境和监测字段同样呈强分层：高风险样本拥有更高的湿度、降水、病株数和虫口密度，更低的日照；多个变量之间的Spearman相关系数绝对值接近1。该现象更像规则化或半合成数据结构，而非复杂生产环境中常见的交叠分布。本文不把这一判断写成无法证实的数据来源结论，而是把它作为模型评估必须面对的结构性特征。",
    )

    # 3 Methods
    add_heading(doc, "3 双阶段风险建模方法", 1)
    add_heading(doc, "3.1 任务划分", 2)
    add_heading(doc, "3.1.1 模型A：环境先验预警", 3)
    add_body(
        doc,
        "模型A服务于病虫害类型尚未确认的阶段，输入果树品种、6项环境变量和3项近期监测变量，明确排除地块ID、病虫害类型和风险等级。它回答“当前地块需要何种巡查优先级”，而不是“具体病虫对象是什么”。把病株数和虫口密度保留在模型A中，意味着模型A属于环境—监测联合预警，而非纯气象预测；这一命名在报告、代码和界面中保持一致。",
    )
    add_heading(doc, "3.1.2 模型B：类型确认后的综合诊断", 3)
    add_body(
        doc,
        "模型B沿用模型A输入并加入病虫害类型编码，仅在现场识别、专家确认或可靠识别系统已经给出类型时调用。类型编码来源不明、识别置信度低或与环境先验严重冲突时，系统不让模型B覆盖模型A，而是触发人工复核。双模型设计并非追求两个相近分数，而是把“可提前获得的信息”和“诊断后信息”在业务流程中隔离。",
    )
    add_body(doc, "表2给出双模型的输入、输出和主要风险。")
    add_table(
        doc,
        "表2　双阶段模型的业务边界",
        [
            ["体系", "使用时点", "输入", "排除字段", "输出", "主要风险"],
            ["模型A", "类型未确认", "品种、环境、近期监测", "ID、类型、标签", "三级概率、风险等级、复核标志", "近期监测已带有发生信息，不能称为纯提前预测"],
            ["模型B", "类型已确认", "模型A输入+类型编码", "ID、标签", "综合诊断概率与等级", "类型与标签高度关联，可能放大规则化高分"],
        ],
        widths=[1.5, 2.2, 3.3, 2.5, 3.1, 4.1],
        font_size=8.3,
    )
    add_heading(doc, "3.2 特征表达与预处理", 2)
    add_heading(doc, "3.2.1 原始变量与农业含义", 3)
    add_body(
        doc,
        "数值变量保留原始尺度，类别变量采用独热编码。为表达湿热、低光、降水—土壤耦合以及病虫压力等可能存在的非线性组合，项目构造湿热胁迫指数、高湿低光风险指数、降水土壤湿度耦合、温湿交互项、风湿扩散指标、病株压力指数、虫害压力指数、病虫综合压力指数、防控响应效率和用药强度，并生成品种与关键变量的交互项。衍生特征用于描述假设关系，不被解释为已证实的生物机制。",
    )
    add_heading(doc, "3.2.2 Pipeline与信息隔离", 3)
    add_body(
        doc,
        "全部预处理、编码、标准化、特征构造和分类器被封装在同一Pipeline内。交叉验证每一折只在训练子集拟合预处理参数，从流程上避免用完整数据均值、类别集合或筛选结果污染验证折。地块ID和风险等级在进入Pipeline前删除，模型A还显式删除病虫害类型。训练元数据记录随机种子、特征清单、参数和版本，使模型文件可以被独立加载并复现概率输出。",
    )
    add_heading(doc, "3.3 候选算法与模型选择", 2)
    add_heading(doc, "3.3.1 候选模型", 3)
    add_body(
        doc,
        "候选算法包括Logistic Regression、Decision Tree、Random Forest、XGBoost和CatBoost。逻辑回归提供透明的线性基线，决策树反映简单阈值规则，随机森林、XGBoost和CatBoost用于捕捉非线性与交互。XGBoost通过正则化提升树目标控制复杂度[1]，随机森林利用自助样本和随机特征子集降低单树方差[2]。所有候选模型使用相同训练划分与Macro F1评分，避免因数据切分差异产生不可比结果。",
    )
    add_heading(doc, "3.3.2 选择准则与超参数", 3)
    add_body(
        doc,
        "模型选择以五折Macro F1均值为主，同时比较标准差、Log Loss、Brier Score、训练时间和解释成本。模型A中除决策树外的四类算法CV均值约为0.995，模型B五类算法均为1.000；最终均选择经过随机搜索的逻辑回归作为部署模型，最佳正则化参数C为37.927。选择逻辑回归不是因为复杂模型失效，而是因为当前数据近线性可分，增加结构复杂度没有带来可验证的泛化收益。XGBoost另作为解释模型，通过TreeSHAP生成全局与局部贡献[4]。",
    )
    add_heading(doc, "3.4 概率、不确定性与复核", 2)
    add_heading(doc, "3.4.1 概率校准与评分规则", 3)
    add_body(
        doc,
        "分类准确率不能反映概率是否可信。本文同时报告多分类Log Loss和Brier Score，并在训练数据内部比较未校准、sigmoid和isotonic三种输出。概率校准的目的在于使预测频率与经验发生率一致，而不是单纯提高类别命中率[5]。当前数据边界过于清晰、校准样本较少，模型A未校准概率的验证Brier Score为0.00037，优于isotonic的0.07148和sigmoid的0.21430，因此保留未校准输出。这一选择只对现有验证成立，部署后仍需用跨年度数据重新校准。",
    )
    add_equation(doc, "Brier = (1/N) Σᵢ Σₖ (pᵢₖ − yᵢₖ)²", 1, "pᵢₖ为样本i属于类别k的预测概率，yᵢₖ为独热标签；分数越低表示概率误差越小。")
    add_heading(doc, "3.4.2 人工复核与拒答机制", 3)
    add_body(
        doc,
        "系统把最大类别概率低、模型A与模型B冲突、高风险概率接近管理阈值、输入超出训练范围或异常规则集中触发视为不确定性信号。验证集选出的最大概率阈值为0.45，但验证集没有错误样本，无法估计阈值对错误捕获的真实收益，因此该阈值只作为原型默认值。生产部署应结合高风险漏报成本、每日复核容量和外部校准曲线重新设定。必要时系统返回“无法可靠判断”，而不是强制输出确定类别。",
    )
    add_heading(doc, "3.5 可解释性方法", 2)
    add_body(
        doc,
        "SHAP将模型预测写成基线输出与各特征贡献之和，属于一致的加性特征归因框架[4]。对样本x，解释模型可表示为式（2）。全局重要性取各样本、各类别绝对SHAP值的平均，局部解释则展示单个地块哪些变量把输出推向特定风险等级。SHAP解释的是模型如何利用变量，不证明变量干预会导致风险变化。用药次数尤其存在反向选择：高风险地块往往更早接受施药，不能据此推断施药增加风险。",
    )
    add_equation(doc, "f(x) = E[f(X)] + Σⱼ φⱼ", 2, "E[f(X)]为基线输出，φⱼ为特征j对当前预测的SHAP贡献。")
    add_heading(doc, "3.6 苹果叶片视觉辅助模型", 2)
    add_body(
        doc,
        "图像模块将叶片缩放为128×128像素，联合提取灰度方向梯度直方图、HSV颜色直方图、RGB分布矩和均匀局部二值模式，形成兼顾病斑边缘、色泽和纹理的固定维特征。候选模型比较带类别权重的多项逻辑回归与RBF核支持向量机，以独立测试集Macro F1优先、Log Loss辅助选择。该设计计算成本低、特征链可审计，适合作为竞赛原型中的辅助识别基线；它不声称替代经过大规模自然果园数据预训练和跨域验证的深度视觉模型。",
    )
    add_body(
        doc,
        "数据划分不直接按文件随机抽样。项目计算每张图像的64位差值感知哈希，在同一类别内将汉明距离不超过2的近重复图像绑定为同组，再用五折分层分组方法取得首折独立测试集。最终2,538张用于训练、633张用于测试，3,171张图像形成3,161个近重复组。该策略降低同一叶片或高度相似图像跨集合造成的评估虚高，并将相对路径、哈希、组号和划分写入可复核清单。",
    )

    # 4 Experimental design
    add_heading(doc, "4 实验设计与可信验证", 1)
    add_heading(doc, "4.1 数据划分与复现设置", 2)
    add_body(
        doc,
        "主实验采用80%训练集和20%固定测试集，按风险等级分层抽样并固定随机种子42。训练集内部以五折分层交叉验证完成算法比较和超参数搜索，测试集只用于最终评估。固定测试集含低风险29条、中风险18条和高风险13条。项目保存模型文件、元数据、全样本概率、评估表、清洗日志和图形；自检程序验证关键文件、数据形状、模型加载与概率和为1，从而降低解压、路径和版本问题对复现的影响。",
    )
    add_heading(doc, "4.2 评价指标", 2)
    add_heading(doc, "4.2.1 判别指标", 3)
    add_body(
        doc,
        "三级风险分布不均衡，高风险仅占22.3%，因此主指标采用Macro F1和Macro Recall。Macro F1先在每个类别上计算F1，再对三个类别等权平均，使低频高风险类别不会被总体样本量掩盖。Accuracy、Weighted F1、One-vs-Rest ROC-AUC和PR-AUC作为补充；在当前完全可分测试集上，曲线面积达到1.000，信息增量有限，报告将更多篇幅用于概率质量和外推检验。",
    )
    add_equation(doc, "Macro-F1 = (1/K) Σₖ [2·Precisionₖ·Recallₖ/(Precisionₖ+Recallₖ)]", 3, "K=3，分别对低、中、高风险计算后等权平均。")
    add_heading(doc, "4.2.2 概率与稳定性指标", 3)
    add_body(
        doc,
        "概率层使用Log Loss和Brier Score，稳定性层记录交叉验证均值与标准差、20次重复切分的分布、留一品种外推的Macro F1以及标签置换分数。该组合避免把一次随机切分的结果误认为总体性能。对于零误差测试集，准确率的置信区间仍然不可能收缩到单点；样本量60意味着“没有观察到错误”只是一项有限证据。",
    )
    add_equation(doc, "LogLoss = −(1/N) Σᵢ Σₖ yᵢₖ ln(pᵢₖ)", 4, "Log Loss对把错误类别赋予高概率的预测给予更强惩罚。")
    add_heading(doc, "4.3 标签泄漏审计", 2)
    add_heading(doc, "4.3.1 统计关联审计", 3)
    add_body(
        doc,
        "审计流程包括病虫害类型—风险等级交叉表、条件概率、卡方检验、Cramér's V、互信息和病虫害类型单变量交叉验证。若一个诊断后字段可以单独恢复大部分标签，任何包含该字段的高分都必须被重新解释。Cramér's V按式（5）计算，其中χ²为卡方统计量，n为样本量，r与c分别为列联表行列数。",
    )
    add_equation(doc, "V = √[χ² / (n·min(r−1,c−1))]", 5, "V越接近1，两个类别变量之间的关联越强。")
    add_heading(doc, "4.3.2 业务时点审计", 3)
    add_body(
        doc,
        "统计关联并不能自动判断泄漏，关键还在于字段何时可得。病虫害类型若来自风险判定之后或与风险标签共同制定，就不应进入提前预警；若由独立识别设备在风险预测前可靠获得，则可进入综合诊断。本文通过双模型隔离两种情景，并在界面中明确调用条件。这样的审计比简单删除高相关字段更符合业务实际，也便于将来接入真实类型识别模块。",
    )
    add_heading(doc, "4.4 稳健性分析", 2)
    add_body(
        doc,
        "20次重复分层切分检验同一总体下对随机种子的敏感性；特征消融比较环境变量组、近期监测组、病株单变量、虫口单变量和完整模型；留一品种外推每次把一个果树品种完整留作测试，以观察分布变化；标签置换保持特征不变、随机打乱风险标签，若Pipeline含有直接标签通道，置换后仍可能出现异常高分。四种实验分别回答随机稳定性、信息来源、分组外推和代码泄漏否证问题。",
    )

    # 5 Results
    add_heading(doc, "5 结果与证据综合", 1)
    add_heading(doc, "5.1 样本结构", 2)
    add_body(
        doc,
        "图2展示总体与分品种风险构成。四类果树各有75条记录，保证品种样本数均衡；风险等级则呈144∶89∶67的不均衡结构。梨品种高风险23条，高于苹果和桃；柑橘以低风险44条为主。这样的分布使普通Accuracy容易被低风险主导，因此后续以Macro F1为主，并单独检查各品种外推。",
    )
    add_figure(doc, "图02_样本结构与风险构成.png", "图2　总体样本结构与分品种风险构成", 15.7)
    add_body(doc, "表3给出风险分布及其管理含义。风险等级在本项目中表示管理优先级，不等同于病虫种类、法定防治阈值或检疫结论。")
    counts = df["风险等级"].value_counts()
    add_table(
        doc,
        "表3　风险等级分布与解释",
        [
            ["风险等级", "样本数", "占比", "模型输出的管理含义"],
            ["低", counts["低"], f"{counts['低']/len(df):.1%}", "常规监测、农业预防，不因低风险而停止巡查"],
            ["中", counts["中"], f"{counts['中']/len(df):.1%}", "缩短巡查周期，核实发生程度，优先绿色防控"],
            ["高", counts["高"], f"{counts['高']/len(df):.1%}", "24~48小时现场复核，确认对象和阈值后综合干预"],
        ],
        widths=[2.3, 2.0, 2.0, 9.0],
        font_size=9.3,
    )
    add_heading(doc, "5.2 变量分层与相关结构", 2)
    add_body(
        doc,
        "图3将六个关键变量按风险等级分层。平均气温、相对湿度、降水量、病株数和虫口密度随风险升高整体上移，日照时数则明显下降；多个组间箱体几乎不重叠。该图解释了不同算法为何都能获得高分，也提示现有数据更适合验证流程完整性，而不足以代表真实果园中复杂、重叠和受管理干预影响的风险边界。",
    )
    add_figure(doc, "图03_关键变量分层分布.png", "图3　关键环境与监测变量的风险分层分布", 15.7)
    add_body(
        doc,
        "图4给出9个核心原始数值变量的Spearman相关结构。气温、湿度、降水、土壤湿度、病株数、虫口密度和用药次数之间普遍存在0.95以上的正相关，日照与这些变量呈接近−1的负相关。如此强的共线性使线性系数难以被解释为独立边际效应，也使VIF出现极高或无穷值。模型采用标准化和L2正则化控制数值稳定性，解释阶段则以SHAP和消融互证，不把单个回归系数写成因果结论。",
    )
    add_figure(doc, "图05_核心原始变量Spearman相关结构.png", "图4　核心原始变量Spearman相关结构", 15.2)
    add_heading(doc, "5.3 标签泄漏与规则化结构", 2)
    add_body(
        doc,
        "图5(a)显示病虫害类型编码0、2、3分别以概率1.00对应低、中、高风险，类型1以0.75对应低风险、0.25对应中风险；图5(b)把类型编码单变量、病株单变量、虫口单变量和完整模型放在同一尺度上。类型编码单变量Macro F1为0.939，病株单变量为0.969，虫口单变量为0.941，完整模型为0.996。多源融合确有增益，但多个单变量本身已经异常强，说明标签边界嵌入了数据生成结构。",
    )
    add_figure(doc, "图04_标签泄漏与规则可分性审计.png", "图5　后验变量关联与单字段可预测性审计", 15.7)
    add_body(
        doc,
        "这一结果不支持“模型发现了普适病虫规律”的强结论。更合理的解释是，当前数据通过湿热、低光、病虫压力和类型编码形成高度一致的风险分层，模型能够准确重现该分层。模型B的价值在于类型确认后的诊断一致性，而不是提前预警；模型A虽然排除类型字段，但其环境和监测变量仍然承载规则边界，因此也需要外部时空验证。",
    )
    add_heading(doc, "5.4 模型性能与概率质量", 2)
    add_heading(doc, "5.4.1 候选算法比较", 3)
    add_body(
        doc,
        "图6(a)显示模型A候选算法的五折Macro F1均值与标准差。Logistic Regression、Random Forest、XGBoost和CatBoost均约为0.995，Decision Tree为0.962；图6(b)的固定测试集混淆矩阵完全对角。模型A测试Log Loss为0.00670、Brier Score为0.000671，模型B分别为0.00375和0.000153。类型编码使模型B的概率更尖锐，却没有提升固定测试集Macro F1。",
    )
    add_figure(doc, "图06_模型判别性能与概率质量.png", "图6　模型A判别性能与双模型概率质量", 15.7)
    add_body(doc, "表4汇总双模型测试结果。表内数值均来自固定60条测试集，不代表跨年度、跨地区表现。")
    add_table(
        doc,
        "表4　双模型固定测试集性能",
        [
            ["体系", "Accuracy", "Macro F1", "Macro Recall", "ROC-AUC", "Log Loss", "Brier Score"],
            ["模型A：环境—监测先验", "1.000", "1.000", "1.000", "1.000", f"{model_a['test_metrics']['Log Loss']:.6f}", f"{model_a['test_metrics']['Brier Score']:.6f}"],
            ["模型B：类型确认后诊断", "1.000", "1.000", "1.000", "1.000", f"{model_b['test_metrics']['Log Loss']:.6f}", f"{model_b['test_metrics']['Brier Score']:.6f}"],
        ],
        widths=[4.2, 1.7, 1.7, 1.9, 1.7, 2.0, 2.0],
        font_size=8.4,
        note="测试集样本量为60；满分仅说明该固定划分上未观察到错误。",
    )
    add_heading(doc, "5.4.2 校准结果的解释", 3)
    add_body(
        doc,
        "模型A未校准概率在内部验证上优于sigmoid和isotonic，这与“校准通常有益”的经验并不矛盾。校准方法需要足够的非完美预测来学习概率—频率映射；当样本少且边界过度清晰时，isotonic容易形成阶梯化拟合，sigmoid也可能把原本接近正确类别的概率过度拉平。本文保留反常结果，并把重新校准列为外部验证步骤，而不是为了方法复杂度强行选择校准器。",
    )
    add_heading(doc, "5.5 稳健性与外推检验", 2)
    add_heading(doc, "5.5.1 重复切分与特征消融", 3)
    add_body(
        doc,
        f"图7(a)显示20次重复分层切分Macro F1均值为{repeated['Macro F1'].mean():.3f}，最低为{repeated['Macro F1'].min():.3f}，说明同一总体随机划分下结果稳定。图7(b)显示环境变量组和近期监测组分别达到0.981和0.982，完整模型为0.996。环境组在不使用病株数和虫口密度时仍接近满分，进一步说明气象变量也按风险等级被明显分层。",
    )
    add_heading(doc, "5.5.2 留一品种与标签置换", 3)
    add_body(
        doc,
        f"图7(c)显示留一品种外推时，桃、柑橘、苹果和梨的Macro F1分别为1.000、0.980、0.959和0.844。梨品种的明显下降说明随机分层切分掩盖了品种分布差异。图7(d)中，20轮标签置换Macro F1均值为{perm['置换标签CV Macro F1'].mean():.3f}，接近三分类随机水平，否证了Pipeline直接读取原标签的代码通道；它不能排除特征由同一规则生成的结构性可分性。",
    )
    add_figure(doc, "图07_稳健性与外推能力检验.png", "图7　重复切分、消融、留一品种与标签置换结果", 15.7)
    add_body(doc, "表5把四类验证的结论边界集中呈现。")
    add_table(
        doc,
        "表5　稳健性验证结果与可支持结论",
        [
            ["验证", "核心结果", "可支持结论", "不能支持的结论"],
            ["20次重复切分", f"均值{repeated['Macro F1'].mean():.3f}，最小{repeated['Macro F1'].min():.3f}", "同总体随机切分稳定", "跨时间、跨地区稳定"],
            ["特征消融", "环境组0.981；近期监测组0.982", "多个信息组都承载标签边界", "任一变量具有独立因果作用"],
            ["留一品种", "梨品种0.844", "品种分布变化会降低性能", "对未知品种同样有效"],
            ["标签置换", f"均值{perm['置换标签CV Macro F1'].mean():.3f}", "无直接标签读取通道", "数据生成机制不存在结构泄漏"],
        ],
        widths=[2.7, 3.6, 4.8, 4.8],
        font_size=8.4,
    )
    add_heading(doc, "5.6 SHAP解释与证据互证", 2)
    add_body(
        doc,
        f"图8(a)显示近7天病株数的平均绝对SHAP为{shap.iloc[0]['平均绝对SHAP']:.3f}，显著高于降水量{shap.iloc[1]['平均绝对SHAP']:.3f}、日照时数{shap.iloc[2]['平均绝对SHAP']:.3f}和相对湿度{shap.iloc[3]['平均绝对SHAP']:.3f}。图8(b)的消融结果提供独立复核：病株单变量Macro F1为0.969，说明SHAP排序与可预测性实验方向一致；环境组也达到0.981，表明模型并非只依赖病株数，而是在高度相关的环境—监测结构中分配贡献。",
    )
    add_figure(doc, "图08_SHAP解释与消融证据互证.png", "图8　TreeSHAP全局贡献与特征消融互证", 15.7)
    add_body(
        doc,
        "强相关特征会使SHAP贡献在变量之间重新分配，重要性排序不应被解读为生物学效应大小。近7天病株数位居首位，只能说明当前解释模型主要利用该变量恢复风险边界；降水、湿度与低日照的贡献也可能来自共同生成结构。报告因此采用“贡献、关联、推动模型输出”等表述，不使用“导致、治愈、提高产量”等因果语言。",
    )
    add_heading(doc, "5.7 苹果叶片辅助识别结果", 2)
    add_body(
        doc,
        f"在633张独立测试图像上，多项逻辑回归以Macro F1 {image_metrics['macro_f1']:.3f}入选，Accuracy为{image_metrics['accuracy']:.3f}、Log Loss为{image_metrics['log_loss']:.3f}；RBF-SVM的Accuracy略高，但Macro F1较低，故未作为默认模型。分类别召回率为健康叶片{image_detail.loc['健康叶片', 'recall']:.3f}、苹果黑星病{image_detail.loc['苹果黑星病', 'recall']:.3f}、苹果黑腐病{image_detail.loc['苹果黑腐病', 'recall']:.3f}和雪松苹果锈病{image_detail.loc['雪松苹果锈病', 'recall']:.3f}。主要混淆发生在健康叶片与黑星病之间，提示弱病斑、叶面颜色及受控背景差异仍需结合局部病斑近景和现场复核。完整混淆矩阵见附图D1。",
    )
    add_table(
        doc,
        "表5-1　PlantVillage苹果叶片独立测试性能",
        [
            ["类别", "测试图像数", "Precision", "Recall", "F1"],
            ["健康叶片", 329, f"{image_detail.loc['健康叶片', 'precision']:.3f}", f"{image_detail.loc['健康叶片', 'recall']:.3f}", f"{image_detail.loc['健康叶片', 'f1-score']:.3f}"],
            ["苹果黑星病", 126, f"{image_detail.loc['苹果黑星病', 'precision']:.3f}", f"{image_detail.loc['苹果黑星病', 'recall']:.3f}", f"{image_detail.loc['苹果黑星病', 'f1-score']:.3f}"],
            ["苹果黑腐病", 124, f"{image_detail.loc['苹果黑腐病', 'precision']:.3f}", f"{image_detail.loc['苹果黑腐病', 'recall']:.3f}", f"{image_detail.loc['苹果黑腐病', 'f1-score']:.3f}"],
            ["雪松苹果锈病", 54, f"{image_detail.loc['雪松苹果锈病', 'precision']:.3f}", f"{image_detail.loc['雪松苹果锈病', 'recall']:.3f}", f"{image_detail.loc['雪松苹果锈病', 'f1-score']:.3f}"],
        ],
        widths=[4.2, 2.5, 2.5, 2.5, 2.5],
        font_size=8.8,
        note="测试图像来自同源受控背景数据；结果不代表自然果园跨域性能。",
    )

    # 6 Decision
    add_heading(doc, "6 精准防控决策设计", 1)
    add_heading(doc, "6.1 风险到行动的映射", 2)
    add_heading(doc, "6.1.1 低风险与中风险", 3)
    add_body(
        doc,
        "低风险地块进入每5~7天常规巡查和农业预防，不建议仅凭模型立即施药；天气突变或监测指标快速上升时应提前复查。中风险地块把巡查缩短到每2~3天，重点核实病株范围、虫口密度和变化趋势，优先采用清园、合理修剪、改善通风透光、诱捕阻隔和适用生物措施。是否进入化学防治取决于已确认对象、当地防治指标和合法登记信息。",
    )
    add_heading(doc, "6.1.2 高风险与人工复核", 3)
    add_body(
        doc,
        "高风险地块要求24~48小时内现场复核，确认病虫对象、发生期、空间范围和天气条件。达到当地阈值且非化学措施不足时，才进入精准化学防治候选；模型不输出药名、浓度、剂量或安全间隔期。若最大类别概率低于阈值、模型冲突、输入超界或异常规则集中，系统优先派发复核任务。",
    )
    add_heading(doc, "6.1.3 决策优先级与资源约束", 3)
    add_body(
        doc,
        "风险等级还需要与人员容量结合。若每日高风险和复核任务超过现场队伍可执行上限，系统应按高风险概率、异常规则数、对象检疫重要性和地块暴露程度排序，而不是把全部任务同时标记为最高优先级。模型阈值与服务水平必须共同设计，否则高召回率可能被任务积压抵消。",
    )
    add_body(doc, "表6给出三级风险的默认管理规则。")
    add_table(
        doc,
        "表6　三级风险分级管理规则",
        [
            ["风险", "巡查频率", "复查时间", "优先措施", "化学防治边界"],
            ["低", "每5~7天", "一周内或天气突变后", "监测、清园、健康栽培", "不因模型输出立即施药"],
            ["中", "每2~3天", "3天内", "农业、物理、生物措施优先", "确认对象并达到当地阈值后评估"],
            ["高", "每日", "24~48小时", "快速核查、隔离重点、综合干预", "对象、阈值、登记和安全要求均满足后实施"],
        ],
        widths=[1.3, 2.2, 2.9, 4.5, 5.7],
        font_size=8.7,
    )
    add_heading(doc, "6.2 异常地块筛查", 2)
    add_body(
        doc,
        "异常引擎设置高用药且高风险、高病株且高虫口、高湿且高土壤湿度、低日照且高湿、高风险但低置信度、双模型冲突和防控响应效率异常七类规则。异常标签表示需要核查，不等同于防控失败、抗药性或操作违规。近30天用药次数与当前风险可能存在反向因果：高风险地块更可能已经施药，不能把“高用药、高风险”解释为施药导致风险升高。",
    )
    add_body(
        doc,
        "异常优先级由触发规则数、高风险概率和关键组合规则加权形成。现场人员应记录调查面积、病株率、虫口密度、对象名称、识别依据、措施、有效成分、剂量、天气和复查结果。只有这些记录进入结构化反馈，系统才可能区分模型错误、执行偏差、措施无效和自然波动。",
    )
    add_heading(doc, "6.3 减药增效情景", 2)
    add_heading(doc, "6.3.1 情景假设", 3)
    add_body(
        doc,
        "统一施药基线假设300个地块本轮均进入施药候选；风险分级情景只把67个高风险地块列为现场核查和达到阈值后的施药候选，144个低风险与89个中风险地块优先监测和绿色防控。该情景用于展示风险分级如何改变管理对象规模，不含真实药量、成本、产量或病虫控制结局。",
    )
    add_heading(doc, "6.3.2 结果与边界", 3)
    add_body(
        doc,
        "图9显示风险分级方案的施药候选从300个降至67个，对应潜在减少233个非必要施药地块次。22.3%的候选占比完全由“仅高风险进入候选”的规则设定，不能称为真实减药率；若中风险现场复核后达到阈值，实际候选数会上升。真实减药增效需要设置现行管理对照，记录有效成分投入、人工工时、病虫发生强度、产量、商品果率、直接成本和安全事件，并预先规定非劣效或优效标准。",
    )
    add_figure(doc, "图09_减药增效规则情景.png", "图9　统一施药与风险分级管理的规则情景比较", 15.7)
    add_table(
        doc,
        "表7　减药增效情景指标",
        [
            ["指标", "数值", "解释"],
            ["统一施药基线候选", "300个地块", "情景基线，非真实生产记录"],
            ["风险分级候选", "67个高风险地块", "须现场核查并确认阈值"],
            ["潜在避免候选", "233个地块次", "规则差值，不是实测减药量"],
            ["候选占比", "22.3%", "由当前风险构成与规则共同决定"],
        ],
        widths=[4.0, 3.0, 8.7],
        font_size=9.0,
        note="以上均为基于模型和规则的情景模拟，不代表真实田间试验测得的减药效果。",
    )
    add_heading(doc, "6.4 综合防控知识约束", 2)
    add_body(
        doc,
        "防控知识库按照监测与阈值、农业防治、物理防治、生物防治、化学防治和合规提示组织。模型只给出风险优先级和一般措施类别，具体药剂必须根据已确认病虫对象、作物登记、标签说明、抗性管理和当地主管部门要求确定。对疑似检疫性或暴发性对象，专项法规和专家处置优先于普通风险分级。",
    )
    add_heading(doc, "6.5 现场反馈闭环", 2)
    add_body(
        doc,
        "图10展示从输入、模型A、现场复核、模型B、IPM处置到结构化复查记录的闭环。类型未确认时只使用模型A；类型可靠后模型B提供综合诊断；低置信度、模型冲突或输入超界时系统转入人工复核或拒答。处置结果回流到下一轮数据，避免系统长期重复原有标签规则。",
    )
    add_figure(doc, "图10_风险预警与精准防控闭环.png", "图10　风险预警、人工复核与精准防控闭环", 15.7)

    # 7 External
    add_heading(doc, "7 外部气象情景与证据边界", 1)
    add_heading(doc, "7.1 NASA POWER独立气象情景", 2)
    add_body(
        doc,
        "项目通过NASA POWER Daily API获取洛川县2025年4月至9月的真实格点气象序列[9]。图11显示生长季温度、湿度和降水随时间变化，可用于检查日期解析、单位映射、季节趋势和输入范围，也可作为未来按日运行预警系统的接口样例。数据下载元信息保存参数、坐标、日期范围和获取时间，便于追溯。",
    )
    add_figure(doc, "图11_NASA_POWER外部气象情景.png", "图11　NASA POWER洛川2025年生长季独立气象情景", 15.7)
    add_heading(doc, "7.2 外部验证的限制", 2)
    add_body(
        doc,
        "NASA序列没有与主数据同定义的风险标签，主数据也没有日期和坐标，因此二者不能逐行对齐。本文不计算外部Accuracy或F1，不把季节趋势图写成模型性能证据。真正的外部验证至少需要地块—日期主键、统一单位、相同调查协议和独立风险标签，并按时间、地区、果园和品种分层报告Macro Recall、Brier Score与校准曲线。",
    )
    add_heading(doc, "7.3 生产数据采集建议", 2)
    add_body(
        doc,
        "后续数据表应增加观测日期、地理位置、果园层级、调查面积、病虫对象、发生期、病株率或虫口标准化单位、措施与执行时间、药剂有效成分、剂量、天气窗口、复查结局、产量品质和成本。对同一地块形成纵向序列后，可使用时间外推、生存分析或状态空间模型预测达到防治阈值的时间，而不再把静态风险分类等同于提前量。",
    )

    # 8 System
    add_heading(doc, "8 系统实现与复现保障", 1)
    add_heading(doc, "8.1 分层架构", 2)
    add_body(
        doc,
        "系统采用数据层、模型层、决策层和展示层四级架构，如图12所示。数据层隔离raw、processed、external和validation；模型层封装表格特征Pipeline、模型A、模型B、苹果叶片辅助模型、TreeSHAP和稳健性实验；决策层组合概率阈值、拒答、异常规则、IPM知识库和反馈；展示层读取磁盘成果构建交互界面。统一成果读取避免在页面代码中写死竞赛结论，模型版本和输入时间能够随预测记录保存。",
    )
    add_figure(doc, "图12_系统分层架构.png", "图12　智慧果园病虫害预警系统分层架构", 15.7)
    add_heading(doc, "8.2 交互功能", 2)
    add_heading(doc, "8.2.1 分析与预警模块", 3)
    add_body(
        doc,
        "综合驾驶舱展示三级风险数量、占比、平均高风险概率和关键变量；单地块预警接收品种、环境和近期监测信息，输出三级概率、风险等级、主要致险因素和分级建议；苹果叶片辅助识别页接收JPG或PNG图像，输出四类概率、最大类别概率和低置信度复核提示；双模型审计页解释类型字段为什么不能直接用于提前预警；异常地块页按规则数和高风险概率排序现场任务。",
    )
    add_heading(doc, "8.2.2 证据与决策模块", 3)
    add_body(
        doc,
        "减药增效页比较统一施药和风险分级管理，并固定显示模拟声明；防控知识库页按果树品种展示官方绿色防控原则和来源链接；真实气象情景页读取NASA POWER序列并提示不可与主数据强行拼接。数据质量、标签泄漏和模型解释证据分别嵌入驾驶舱与双模型审计页。各页面共享统一数据和模型文件，避免同一指标在不同模块出现版本冲突。",
    )
    add_table(
        doc,
        "表8　系统功能模块与输出",
        [
            ["模块", "核心输入", "主要输出", "风险控制"],
            ["综合驾驶舱", "标准数据与全样本概率", "风险构成、关键指标", "显示数据范围与更新时间"],
            ["单地块预警", "品种、环境、近期监测", "三级概率、风险、建议", "输入校验、低置信度复核"],
            ["叶片辅助识别", "苹果叶片图像", "四类概率、复核提示", "复杂背景域偏移声明；禁止自动处方"],
            ["双模型审计", "模型结果与泄漏统计", "模型A/B边界", "禁止把类型后验当作提前信息"],
            ["异常地块", "概率与七类规则", "核查优先级", "异常不等同于防控失败"],
            ["减药情景", "风险构成与规则", "候选规模变化", "固定标注情景模拟"],
            ["防控知识库", "官方技术资料与来源链接", "分品种IPM原则", "不虚构药名、剂量与安全间隔期"],
            ["真实气象情景", "NASA POWER独立序列", "生长季指标趋势", "不与无时空键主数据强行拼接"],
        ],
        widths=[2.4, 4.1, 4.2, 5.0],
        font_size=8.4,
    )
    add_heading(doc, "8.3 复现、监控与安全", 2)
    add_body(
        doc,
        "项目固定随机种子，保存requirements、训练元数据、模型文件、清洗日志、评估表和Notebook；run_pipeline、robustness_analysis与train_image_auxiliary可以分别重新生成主分析、稳健性实验和叶片辅助模型，自检脚本验证三类模型的概率输出。生产运行还需监控字段缺失率、输入超界率、图像质量、输入分布漂移、三级风险占比、人工复核比例、延迟真实标签上的Macro Recall和Brier Score。若高风险Recall下降、某品种错误集中或图像域偏移显著，应暂停自动建议，仅保留数据展示和人工规则。",
    )
    add_body(
        doc,
        "系统不保存个人身份信息，不调用远程处方服务，不输出未经登记核对的药剂方案。每次预测应记录模型版本、输入时间、原始输入、概率、复核标志、人工决定和最终处置，形成审计链。模型更新需要记录数据时间窗、样本量、字段变化、代码版本、随机种子、评估结果和批准人，并在上线前验证回滚路径。",
    )

    # 9 Discussion
    add_heading(doc, "9 讨论", 1)
    add_heading(doc, "9.1 如何理解满分结果", 2)
    add_body(
        doc,
        "固定测试集满分是本项目最需要解释而不是最需要宣传的结果。候选算法同时接近满分、关键变量箱体几乎不重叠、环境组与单变量高度可预测、类型编码近确定映射，说明数据本身具有规则化可分结构。20次重复切分证明模型能稳定复现这一结构，标签置换否证直接代码泄漏；梨品种外推下降则揭示随机切分未覆盖的分布变化。将这些证据合并后，结论应限定为“当前赛题数据规则复现能力强”，而非“真实果园预测精度达到100%”。",
    )
    add_heading(doc, "9.2 外部有效性与样本设计", 2)
    add_body(
        doc,
        "300条静态记录不足以刻画病虫害发生的时序、空间和管理干预过程。真实部署需要跨年度、跨地区、跨果园的前瞻性数据，并按果园或时间分组划分训练测试，避免同一管理规则或同一果园条件同时进入两侧。PlantVillage扩展了图像数量与病害类型信息，却主要来自受控背景，不能填补地块—日期主键、自然场景、多病共存和干预结局缺口。对于高风险类别和图像病害识别，评价重点应从总体Accuracy转向漏报成本、提前量、概率校准、分品种召回和跨果园图像测试。",
    )
    add_heading(doc, "9.3 因果与干预边界", 2)
    add_body(
        doc,
        "SHAP、相关系数和分类模型解释预测关联，不回答“减少一次施药会造成什么结果”。用药次数受既往风险驱动，病株数可能受调查频率影响，环境变量也会共同变化。若要评价减药增效，应进行果园或地块层面的随机对照、匹配或差分设计，预先定义病虫控制非劣效和投入减少目标，并同时记录产量、品质、有效成分、人工、成本和环境风险。没有干预结局时，233个潜在避免地块次只能作为情景规划指标。",
    )
    add_heading(doc, "9.4 项目创新与竞赛价值", 2)
    add_body(
        doc,
        "项目创新不依赖某个新算法，而体现在五项组合：以信息时点区分预警与诊断；把标签泄漏扩展为数据生成机制审计；同时报告判别、概率、置换、消融和跨品种证据；把不确定性与人工复核嵌入管理流程；对外部数据和情景模拟坚持严格证据边界。该组合把一次性分类任务提升为可审计的风险管理原型，也使评委能够沿数据、模型、解释和决策链检查每一项结论来源。",
    )

    # 10 Conclusion
    add_heading(doc, "10 结论与展望", 1)
    add_heading(doc, "10.1 主要结论", 2)
    add_body(
        doc,
        "本文完成智慧果园病虫害预警与精准防控决策分析的全流程实现。数据层形成原始证据保留、编码转换、质量审计和字段字典，并接入3,171张苹果叶片外部公开图像；方法层建立环境—监测先验模型A、类型确认后模型B与独立视觉辅助模型，完成候选算法比较、概率质量评估、人工复核和TreeSHAP解释；验证层通过泄漏审计、重复切分、消融、留一品种、标签置换和近重复组隔离解释高分来源；应用层构建风险分级、叶片识别、异常地块、IPM知识库、规则情景、外部气象接口和八模块系统。",
    )
    add_body(
        doc,
        "现有系统在赛题数据固定测试集上能够完全区分三级风险，但类型编码、环境和监测变量均表现出异常强的规则化可分性，梨品种外推又出现明显下降。严谨结论是：系统具备完整、可复现、可解释的风险管理流程，能够稳定复现当前数据边界；它尚未证明对真实跨年度、跨地区果园具有同等泛化能力。防控建议因此被限定为管理优先级，施药决策必须经过对象确认、当地阈值、登记信息和现场人员审核。",
    )
    add_heading(doc, "10.2 后续工作", 2)
    add_body(
        doc,
        "后续工作应沿三阶段推进。静默验证阶段连续一个生长季记录预测与人工调查，不改变现有管理，评价时间外推和概率校准；辅助决策阶段在少量果园中保留植保人员最终决定权，评估任务及时率、接受率和误报成本；对照评估阶段再以果园或地块为随机化单元，比较现行管理与风险分级管理。在形成纵向闭环数据后，可进一步研究达到防治阈值时间的生存模型、多任务对象—风险预测和严格安全约束下的策略评估。",
    )

    # References
    add_heading(doc, "参考文献", 1)
    refs = [
        "[1] CHEN T, GUESTRIN C. XGBoost: A scalable tree boosting system[C]//Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining. New York: ACM, 2016: 785-794. DOI:10.1145/2939672.2939785.",
        "[2] BREIMAN L. Random forests[J]. Machine Learning, 2001, 45(1): 5-32. DOI:10.1023/A:1010933404324.",
        "[3] FRIEDMAN J H. Greedy function approximation: A gradient boosting machine[J]. The Annals of Statistics, 2001, 29(5): 1189-1232.",
        "[4] LUNDBERG S M, LEE S I. A unified approach to interpreting model predictions[C]//Advances in Neural Information Processing Systems 30. 2017: 4765-4774.",
        "[5] NICULESCU-MIZIL A, CARUANA R. Predicting good probabilities with supervised learning[C]//Proceedings of the 22nd International Conference on Machine Learning. New York: ACM, 2005: 625-632.",
        "[6] PLATT J C. Probabilistic outputs for support vector machines and comparisons to regularized likelihood methods[M]//Advances in Large Margin Classifiers. Cambridge: MIT Press, 1999: 61-74.",
        "[7] PEDREGOSA F, VAROQUAUX G, GRAMFORT A, et al. Scikit-learn: Machine learning in Python[J]. Journal of Machine Learning Research, 2011, 12: 2825-2830.",
        "[8] FOOD AND AGRICULTURE ORGANIZATION OF THE UNITED NATIONS. Guidance on integrated pest management for the world's major crop pests and diseases[R/OL]. Rome: FAO, 2025[2026-07-14]. https://openknowledge.fao.org/items/7a20fe82-13ce-462c-8476-8267e8a5b71b.",
        "[9] NASA. POWER Project: Prediction of Worldwide Energy Resources[DB/OL]. [2026-07-14]. https://power.larc.nasa.gov/.",
        "[10] KOPTON J, DE BRUIN S, SCHULZ D, et al. Combining spatio-temporal pest risk prediction and decision theory to improve pest management in smallholder agriculture[J]. Computers and Electronics in Agriculture, 2025, 236: 110426. DOI:10.1016/j.compag.2025.110426.",
        "[11] ZHOU C, LEE W S, ZHANG S, et al. A smartphone application for site-specific pest management based on deep learning and spatial interpolation[J]. Computers and Electronics in Agriculture, 2024, 218: 108726. DOI:10.1016/j.compag.2024.108726.",
        "[12] AMRANI A, DIEPEVEEN D, MURRAY D, et al. Multi-task learning model for agricultural pest detection from crop-plant imagery: A Bayesian approach[J]. Computers and Electronics in Agriculture, 2024, 218: 108719. DOI:10.1016/j.compag.2024.108719.",
        "[13] CHENG X, ZHANG Y, CHEN Y, et al. Pest identification via deep residual learning in complex background[J]. Computers and Electronics in Agriculture, 2017, 141: 351-356. DOI:10.1016/j.compag.2017.08.005.",
        "[14] 国家质量监督检验检疫总局, 中国国家标准化管理委员会. 信息与文献 参考文献著录规则: GB/T 7714—2015[S]. 北京: 中国标准出版社, 2015.",
        "[15] MOHANTY S P, HUGHES D P, SALATHÉ M. PlantVillage Dataset[DB/OL]. Mendeley Data, 2018[2026-07-14]. DOI:10.17632/tywbtsjrjv.1. https://github.com/spmohanty/plantvillage-dataset.",
        "[16] 项目组. 智慧果园病虫害预警与精准防控决策分析：数据、模型、稳健性实验与系统输出[Z]. 2026.",
    ]
    for ref in refs:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Pt(24)
        p.paragraph_format.first_line_indent = Pt(-24)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        p.paragraph_format.line_spacing = Pt(20)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(ref)
        set_run(r, 10.5)

    # Appendices
    add_heading(doc, "附录A 数据字段字典摘要", 1)
    add_body(doc, "附录表A1列出进入模型与决策的核心字段。完整字段字典位于data/data_dictionary目录。")
    add_table(
        doc,
        "附录表A1　核心字段定义与质量边界",
        [
            ["字段", "类型", "业务含义", "质量边界"],
            ["果树品种", "类别", "苹果、梨、柑橘、桃", "未知品种需触发外推提示"],
            ["平均气温", "数值", "观测期平均温度", "单位按原始说明；需检查训练范围"],
            ["相对湿度", "数值", "空气湿度", "高湿为风险信号之一，不单独决定风险"],
            ["降水量", "数值", "观测期降水", "原始量纲未擅自补定"],
            ["日照时数", "数值", "观测期光照", "与多变量高度相关"],
            ["土壤湿度", "数值", "根区水分状态", "原始量纲未擅自补定"],
            ["近7天病株数", "数值", "近期病害监测", "需补调查面积才能跨地块比较"],
            ["近7天虫口密度", "数值", "近期虫害监测", "需补统一采样单位"],
            ["近30天用药次数", "数值", "近期管理响应", "存在反向选择，禁止因果解释"],
            ["病虫害类型", "类别", "诊断后类型编码", "模型A排除；模型B仅在可靠确认后使用"],
            ["风险等级", "类别", "低、中、高管理优先级", "预测目标，不进入特征"],
        ],
        widths=[3.0, 1.7, 5.5, 6.0],
        font_size=8.5,
    )
    add_heading(doc, "附录B 项目成果与复现路径", 1)
    add_body(
        doc,
        "项目成果包括标准化数据集、数据来源说明、数据质量检查表、异常地块清单、特征筛选结果、模型性能对比表、模型文件、全样本概率、精准防控建议、可视化成果集、系统说明、Notebook和源代码。运行顺序为数据审计与清洗、特征工程、双模型训练、概率评估、稳健性实验、SHAP分析、决策与情景生成、系统启动和自检。所有情景结果与真实实验结果在文件名、表格说明和页面提示中明确区分。",
    )
    add_heading(doc, "附录C 关键结论核查清单", 1)
    checks = [
        ["核查问题", "报告中的回答"],
        ["固定测试集为何满分", "数据规则化可分；不等同于真实泛化"],
        ["是否存在直接代码泄漏", f"标签置换均值{perm['置换标签CV Macro F1'].mean():.3f}，未发现直接标签通道"],
        ["病虫害类型为何分模型处理", "类型与标签高度关联且属于诊断后信息"],
        ["外部数据如何使用", "NASA仅作气象情景；PlantVillage单独验证四类叶片识别，不与表格样本拼接"],
        ["233个地块次是否为实测减药", "否；属于透明规则情景"],
        ["系统是否直接推荐药剂", "否；对象、阈值、登记和现场审核均为前置条件"],
        ["下一步最重要数据", "跨年度地块—日期序列、统一调查协议和干预结局"],
    ]
    add_table(doc, "附录表C1　关键结论核查清单", checks, widths=[5.0, 11.2], font_size=9.0)
    add_heading(doc, "附录D 苹果叶片辅助识别混淆矩阵", 1)
    add_body(
        doc,
        "附图D1给出633张独立测试图像的四分类混淆矩阵。训练测试集在近重复组层面隔离；图示仅支持对同源受控背景数据内部性能的判断。",
    )
    add_figure(doc, "附图D1_苹果叶片独立测试混淆矩阵.png", "附图D1　PlantVillage苹果叶片独立测试混淆矩阵", 15.2)

    # Properties and final normalization.
    doc.core_properties.title = "智慧果园病虫害预警与精准防控决策分析"
    doc.core_properties.subject = "课程报告模板版：数据治理、双阶段建模、可信验证与精准防控决策"
    doc.core_properties.author = "项目组"
    doc.core_properties.keywords = "智慧果园, 病虫害预警, 标签泄漏, 稳健性验证, SHAP, 精准防控"
    enforce_black(doc)
    doc.save(OUT)
    return OUT


if __name__ == "__main__":
    print(build_report())
