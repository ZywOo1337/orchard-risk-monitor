from __future__ import annotations

import argparse
import io
import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Emu, Pt, RGBColor
from docx.table import Table
from docx.text.paragraph import Paragraph


ABSTRACT = (
    "果园病虫害防控的关键并非对静态样本完成一次低、中、高风险分类，而是在信息分阶段到达、数据来源异构且人工巡查能力有限的条件下，"
    "把风险识别转化为可复核、可追溯的现场决策。围绕这一问题，本文以300条果园地块记录为主线，引入3,171张PlantVillage苹果叶片图像、"
    "NASA POWER洛川2025年4—9月183天日尺度气象序列及公开防控知识，构建多源数据治理、A0环境初筛、A1监测更新、视觉辅助、B类型确认后诊断、"
    "连续风险量化、可靠度复核、有限资源优化与区域—时段响应相衔接的技术体系。结构化模型严格按照信息可得时点配置输入，所有插补、标准化、类别编码"
    "和特征构造均在训练折内完成，主评估采用5折×10次重复分层交叉验证，并以标签置换、噪声与缺失压力、分布外输入和留一品种实验补充可信性证据。"
    "结果显示，A0、A1和B阶段的Macro F1分别为0.9799±0.0182、0.9937±0.0116和0.9997±0.0021；B阶段依赖确认后的类型信息，故仅用于条件化诊断，"
    "不能解释为提前预警。连续风险指数与真实有序等级的Spearman相关系数为0.9231；优先复核可靠度最低的10%和20%样本，可分别捕获52.4%和90.5%的错误。"
    "20%随机缺失使高风险Recall降至0.7612，完整留出梨品种时该指标为0.6957，表明内部随机分层高分不能替代跨域验证。视觉模块在近重复组隔离的独立测试集上，"
    "MobileNetV3-Small取得0.9959的Macro F1和0.9921的最低类别Recall，但其结论仅适用于当前受控背景同源数据。资源情景中，S2联合复核以36.3%的候选规模覆盖"
    "全部67个高风险样本，相对无差别候选减少191个待核查对象；该结果属于内部规则情景，不等同于实测减药率或经济收益。研究据此形成一套以信息时点隔离为前提、"
    "以高风险召回和概率质量为核心、以人工复核和证据边界为安全约束的智慧果园决策框架，为重点地块筛查、巡查排班和防控资源配置提供可复现依据；跨地区、跨年度、"
    "自然果园视觉表现及真实减药增效仍需前瞻性田间验证。"
)

KEYWORDS = "关键词：智慧果园；数据要素；分阶段风险预警；选择性预测；视觉辅助；精准防控"


FIGURES = {
    "image1.png": "图1　智慧果园病虫害预警与精准防控总体技术路线",
    "image10.png": "图2　A0—A1—B三阶段重复交叉验证性能分布与概率质量联合分析",
    "image5.png": "图3　连续风险指数的分层分布与经验累积分布",
    "image6.png": "图4　风险指数分箱的样本支持度与真实风险构成",
    "image7.png": "图5　自动覆盖率—Macro F1与自动覆盖率—高风险召回率",
    "image8.png": "图6　人工复核预算下的错误捕获率与错误残留",
    "image11.png": "图7　A1阶段部署模型的全局线性贡献及50次重复验证稳定性",
    "image12.png": "图8　PlantVillage苹果叶片四类别代表样本矩阵",
    "image13.png": "图9　苹果叶片视觉模型总体性能、部署效率与逐类别召回率",
    "image14.png": "图10　S0—S3人工候选规模、高风险覆盖与漏报权衡",
    "image15.png": "图11　高风险概率阈值、召回率与人工负担的敏感性",
    "image16.png": "图12　洛川2025年生长季日尺度环境窗口及月度构成",
    "image17.png": "附录图A1　留一品种跨域性能与概率质量",
    "image18.png": "附录图A2　标签置换零假设分布与真实得分对照",
    "image19.png": "附录图A3　数值噪声下的判别性能、概率质量与复核负担",
    "image20.png": "附录图A4　随机缺失下的判别性能、概率质量与复核负担",
    "image21.png": "附录图A5　50个重复模型的Top频次、平均排名与系数强度",
}

REMOVE_IMAGES = {"image2.png", "image3.png", "image4.png", "image9.png", "image22.png"}

TABLES = {
    ("数据要素", "数据规模与形态"): "表1　多源数据要素构成、业务定位与使用边界",
    ("审计维度", "主要结果"): "表2　主数据质量、标签结构与特征基础概览",
    ("数据要素", "来源与许可"): "表3　多源数据血缘、许可与使用边界",
    ("评价维度", "评价指标"): "表4　结构化风险模型评价指标体系",
    ("模型", "MacroF1"): "表5　A1候选算法性能—效率比较",
    ("方案", "特征数"): "表6　A1特征工程消融",
    ("留出品种", "样本数"): "表7　留一品种跨域泛化",
    ("类别", "图像数量/张"): "表8　苹果叶片视觉子集构成",
    ("模型", "Accuracy"): "表9　苹果叶片视觉模型比较",
    ("证据", "定义或来源"): "表10　有限资源决策的证据接口与使用边界",
    ("策略", "候选数"): "表11　有限资源决策策略的内部OOF情景比较",
    ("阈值", "候选数"): "表12　高风险概率阈值敏感性结果",
    ("层级", "系统含义"): "表13　风险—复核—行动分层及安全边界",
    ("月份", "主要环境状态"): "表14　洛川2025年4—9月区域—时段巡查情景",
    ("区域窗口", "低风险地块"): "表15　区域气象窗口与地块风险的二维巡查规则",
    ("监测维度", "核心指标"): "表16　决策策略上线后的监测面板与触发动作",
    ("噪声", "MacroF1"): "附录表B1　噪声鲁棒性",
    ("缺失率", "MacroF1"): "附录表B2　缺失鲁棒性",
    ("异常类型", "样本数"): "附录表B3　OOD边界压力",
    ("特征", "Top5次数"): "附录表B4　Top12特征稳定性",
    ("内容", "路径/入口"): "附录表C1　复现入口与输出",
}


def normalize(text: str) -> str:
    return re.sub(r"\s+", "", text or "")


def remove_element(element) -> None:
    parent = element.getparent()
    if parent is not None:
        parent.remove(element)


def find_paragraph(doc: Document, startswith: str) -> Paragraph:
    for p in doc.paragraphs:
        if p.text.strip().startswith(startswith):
            return p
    raise KeyError(f"paragraph not found: {startswith}")


def set_run_font(run, size: float, east_asia: str = "宋体", latin: str = "Times New Roman", bold=None) -> None:
    run.font.name = latin
    run.font.size = Pt(size)
    run.font.color.rgb = RGBColor(0, 0, 0)
    if bold is not None:
        run.bold = bold
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    rfonts.set(qn("w:ascii"), latin)
    rfonts.set(qn("w:hAnsi"), latin)
    rfonts.set(qn("w:eastAsia"), east_asia)
    color = rpr.find(qn("w:color"))
    if color is None:
        color = OxmlElement("w:color")
        rpr.append(color)
    color.set(qn("w:val"), "000000")


def replace_paragraph_text(p: Paragraph, text: str, size: float = 10.5, first_indent: bool = True) -> None:
    p.clear()
    run = p.add_run(text)
    set_run_font(run, size)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.first_line_indent = Cm(0.74) if first_indent else None
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)


def insert_paragraph_before(doc: Document, ref_element, text: str = "", style: str | None = None) -> Paragraph:
    p = doc.add_paragraph()
    ref_element.addprevious(p._p)
    if style:
        p.style = doc.styles[style]
    if text:
        p.add_run(text)
    return p


def insert_paragraph_after(doc: Document, ref_element, text: str = "", style: str | None = None) -> Paragraph:
    p = doc.add_paragraph()
    ref_element.addnext(p._p)
    if style:
        p.style = doc.styles[style]
    if text:
        p.add_run(text)
    return p


def move_range_before(doc: Document, start_p: Paragraph, end_p: Paragraph, target_p: Paragraph) -> None:
    children = list(doc.element.body.iterchildren())
    start = children.index(start_p._p)
    end = children.index(end_p._p)
    if start > end:
        raise ValueError("invalid move range")
    for el in children[start : end + 1]:
        target_p._p.addprevious(el)


def image_name(doc: Document, p: Paragraph) -> str | None:
    blips = p._p.xpath(".//a:blip")
    if not blips:
        return None
    rid = blips[0].get(qn("r:embed"))
    rel = doc.part.rels.get(rid)
    if rel is None:
        return None
    return str(rel.target_ref).replace("\\", "/").split("/")[-1]


def find_image_paragraph(doc: Document, filename: str) -> Paragraph:
    for p in doc.paragraphs:
        if image_name(doc, p) == filename:
            return p
    raise KeyError(f"image paragraph not found: {filename}")


def clean_image_paragraph(p: Paragraph) -> None:
    for child in list(p._p):
        if child.tag == qn("w:pPr"):
            continue
        if child.xpath(".//w:drawing") or child.xpath(".//w:pict"):
            continue
        p._p.remove(child)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = None
    p.paragraph_format.left_indent = Cm(0)
    p.paragraph_format.right_indent = Cm(0)
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    ind = p._p.get_or_add_pPr().find(qn("w:ind"))
    if ind is not None:
        for attr in ("firstLine", "firstLineChars", "hanging", "hangingChars"):
            ind.attrib.pop(qn(f"w:{attr}"), None)


def style_caption(p: Paragraph, text: str, table_caption: bool = False) -> None:
    p.clear()
    run = p.add_run(text)
    set_run_font(run, 10.0, east_asia="宋体", latin="Times New Roman", bold=False)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = None
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_before = Pt(3 if table_caption else 0)
    p.paragraph_format.space_after = Pt(3 if table_caption else 6)
    p.paragraph_format.keep_with_next = table_caption
    p.paragraph_format.keep_together = True
    p.style = p.part.document.styles["Caption"] if "Caption" in [s.name for s in p.part.document.styles] else p.part.document.styles["Normal"]


def remove_old_caption_paragraphs(doc: Document) -> None:
    known_titles = {normalize(v.split("　", 1)[-1]) for v in FIGURES.values()}
    known_titles |= {normalize(v.split("　", 1)[-1]) for v in TABLES.values()}
    known_titles |= {
        normalize("A0—A1—B分阶段判别性能与概率质量增量"),
        normalize("五类候选算法在A0、A1与B阶段的Macro F1及折间标准差"),
        normalize("F0—F4判别性能、折间波动与编码前方案字段数—概率质量权衡"),
        normalize("A1部署逻辑回归全局线性贡献与50个交叉验证拟合模型的系数排名稳定性对照"),
        normalize("三阶段50折主要性能"),
        normalize("风险阈值—高风险召回—人工负担关系"),
    }
    for p in list(doc.paragraphs):
        if image_name(doc, p):
            continue
        text = p.text.strip()
        if not text or len(text) > 130:
            continue
        compact = normalize(text)
        if any(compact.endswith(title) for title in known_titles):
            if re.match(r"^(图|表|附录图|附录表)\s*[0-9A-Ca-cXx一二三四五六七八九十]", text):
                remove_element(p._p)


def table_key(table: Table) -> tuple[str, str]:
    if not table.rows or len(table.rows[0].cells) < 2:
        return ("", "")
    return (normalize(table.rows[0].cells[0].text), normalize(table.rows[0].cells[1].text))


def set_cell_shading(cell, fill: str) -> None:
    tcpr = cell._tc.get_or_add_tcPr()
    shd = tcpr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tcpr.append(shd)
    shd.set(qn("w:fill"), fill)
    shd.set(qn("w:val"), "clear")


def set_table_borders(table: Table) -> None:
    tblpr = table._tbl.tblPr
    borders = tblpr.find(qn("w:tblBorders"))
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tblpr.append(borders)
    specs = {
        "top": ("single", "10", "000000"),
        "bottom": ("single", "10", "000000"),
        "left": ("nil", "0", "000000"),
        "right": ("nil", "0", "000000"),
        "insideH": ("single", "3", "B7B7B7"),
        "insideV": ("nil", "0", "000000"),
    }
    for edge, (val, sz, color) in specs.items():
        node = borders.find(qn(f"w:{edge}"))
        if node is None:
            node = OxmlElement(f"w:{edge}")
            borders.append(node)
        node.set(qn("w:val"), val)
        node.set(qn("w:sz"), sz)
        node.set(qn("w:color"), color)
        node.set(qn("w:space"), "0")


def set_repeat_header(row) -> None:
    trpr = row._tr.get_or_add_trPr()
    tbl_header = trpr.find(qn("w:tblHeader"))
    if tbl_header is None:
        tbl_header = OxmlElement("w:tblHeader")
        trpr.append(tbl_header)
    tbl_header.set(qn("w:val"), "true")


def prevent_row_split(row) -> None:
    trpr = row._tr.get_or_add_trPr()
    cant = trpr.find(qn("w:cantSplit"))
    if cant is None:
        cant = OxmlElement("w:cantSplit")
        trpr.append(cant)


def style_table(table: Table) -> None:
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    set_table_borders(table)
    if table.rows:
        set_repeat_header(table.rows[0])
    for r_idx, row in enumerate(table.rows):
        prevent_row_split(row)
        for cell in row.cells:
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            if r_idx == 0:
                set_cell_shading(cell, "F0F0F0")
            for p in cell.paragraphs:
                p.paragraph_format.first_line_indent = None
                p.paragraph_format.line_spacing = 1.0
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(0)
                if r_idx == 0:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                for run in p.runs:
                    set_run_font(
                        run,
                        8.5,
                        east_asia="黑体" if r_idx == 0 else "宋体",
                        latin="Times New Roman",
                        bold=True if r_idx == 0 else False,
                    )


def set_table_column_widths(table: Table, widths_cm: list[float]) -> None:
    if len(widths_cm) != len(table.columns):
        return
    grid_cols = list(table._tbl.tblGrid.gridCol_lst)
    for idx, width_cm in enumerate(widths_cm):
        width = Cm(width_cm)
        if idx < len(grid_cols):
            grid_cols[idx].set(qn("w:w"), str(int(width.twips)))
        table.columns[idx].width = width
        for cell in table.columns[idx].cells:
            tcpr = cell._tc.get_or_add_tcPr()
            tcw = tcpr.find(qn("w:tcW"))
            if tcw is None:
                tcw = OxmlElement("w:tcW")
                tcpr.append(tcw)
            tcw.set(qn("w:w"), str(int(width.twips)))
            tcw.set(qn("w:type"), "dxa")


def set_table_fixed_layout(table: Table) -> None:
    tblpr = table._tbl.tblPr
    layout = tblpr.find(qn("w:tblLayout"))
    if layout is None:
        layout = OxmlElement("w:tblLayout")
        tblpr.append(layout)
    layout.set(qn("w:type"), "fixed")


def set_table_cell_margins(table: Table, left: int = 36, right: int = 36) -> None:
    tblpr = table._tbl.tblPr
    margins = tblpr.find(qn("w:tblCellMar"))
    if margins is None:
        margins = OxmlElement("w:tblCellMar")
        tblpr.append(margins)
    for edge, value in (("top", 0), ("left", left), ("bottom", 0), ("right", right)):
        node = margins.find(qn(f"w:{edge}"))
        if node is None:
            node = OxmlElement(f"w:{edge}")
            margins.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def replace_visual_model_table(doc: Document) -> None:
    """Rebuild Table 9 as a compact five-column table that renders cleanly in WPS."""
    old_table = next(
        (
            table
            for table in doc.tables
            if table_key(table) == (normalize("模型"), normalize("Accuracy"))
        ),
        None,
    )
    if old_table is None:
        return

    data = [
        ["模型", "Accuracy", "Macro F1", "最低Recall", "综合部署信息"],
        [
            "MobileNetV3-Small（冻结）",
            "0.9953",
            "0.9959",
            "0.9921",
            "Log Loss 0.0990；4.23 MB；18.24 ms/张",
        ],
        [
            "RBF-SVM（HOG+HSV+LBP）",
            "0.9400",
            "0.9308",
            "0.8571",
            "Log Loss 0.1667；28.28 MB；4.31 ms/张",
        ],
        [
            "逻辑回归（HOG+HSV+LBP）",
            "0.9305",
            "0.9234",
            "0.8571",
            "Log Loss 0.2155；0.10 MB；0.03 ms/张",
        ],
    ]
    new_table = doc.add_table(rows=len(data), cols=len(data[0]))
    try:
        new_table.style = old_table.style
    except (KeyError, ValueError):
        pass
    for row_idx, values in enumerate(data):
        for col_idx, value in enumerate(values):
            new_table.cell(row_idx, col_idx).text = value

    old_xml = old_table._tbl
    old_xml.addprevious(new_table._tbl)
    old_xml.getparent().remove(old_xml)


def set_cell_nowrap(cell, enabled: bool = True) -> None:
    tcpr = cell._tc.get_or_add_tcPr()
    node = tcpr.find(qn("w:noWrap"))
    if enabled and node is None:
        node = OxmlElement("w:noWrap")
        tcpr.append(node)
    if not enabled and node is not None:
        tcpr.remove(node)


def add_table_captions_and_style(doc: Document) -> None:
    for table in doc.tables:
        key = table_key(table)
        title = TABLES.get(key)
        if not title:
            continue
        caption = insert_paragraph_before(doc, table._tbl)
        style_caption(caption, title, table_caption=True)
        style_table(table)
        if key == (normalize("模型"), normalize("Accuracy")):
            for cell, label in zip(
                table.rows[0].cells,
                ["模型", "准确率", "宏平均F1", "最低召回率", "部署信息"],
            ):
                cell.text = label
            style_table(table)
            set_table_fixed_layout(table)
            set_table_cell_margins(table, 36, 36)
            set_table_column_widths(table, [4.3, 2.0, 2.0, 2.0, 4.7])
            for row in table.rows[1:]:
                for cell in row.cells[1:4]:
                    set_cell_nowrap(cell, True)
                for cell in row.cells[:4]:
                    for paragraph in cell.paragraphs:
                        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                for paragraph in row.cells[4].paragraphs:
                    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT


def add_figure_captions(doc: Document) -> None:
    for p in list(doc.paragraphs):
        name = image_name(doc, p)
        if not name or name not in FIGURES:
            continue
        clean_image_paragraph(p)
        caption = insert_paragraph_after(doc, p._p)
        style_caption(caption, FIGURES[name], table_caption=False)


def convert_anchored_figures_to_inline(doc: Document) -> None:
    """Make figure/caption order deterministic in Word and WPS."""
    for p in list(doc.paragraphs):
        anchors = p._p.xpath(".//wp:anchor")
        blips = p._p.xpath(".//a:blip")
        if not anchors or not blips:
            continue
        rid = blips[0].get(qn("r:embed"))
        image_part = doc.part.related_parts.get(rid)
        if image_part is None:
            continue
        extent = anchors[0].find(qn("wp:extent"))
        if extent is None:
            continue
        cx = int(extent.get("cx"))
        cy = int(extent.get("cy"))
        max_width = int(Cm(15.5))
        if cx > max_width:
            scale = max_width / cx
            cx = max_width
            cy = int(cy * scale)
        p.clear()
        run = p.add_run()
        run.add_picture(io.BytesIO(image_part.blob), width=Emu(cx), height=Emu(cy))
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = None
        p.paragraph_format.left_indent = Cm(0)
        p.paragraph_format.right_indent = Cm(0)
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.keep_with_next = True
        ind = p._p.get_or_add_pPr().find(qn("w:ind"))
        if ind is not None:
            for attr in ("firstLine", "firstLineChars", "hanging", "hangingChars"):
                ind.attrib.pop(qn(f"w:{attr}"), None)


def set_formula_tabs(p: Paragraph) -> None:
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = None
    p.paragraph_format.left_indent = None
    p.paragraph_format.right_indent = None
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.keep_together = True
    tabs = p.paragraph_format.tab_stops
    tabs.clear_all()
    tabs.add_tab_stop(Cm(7.75), WD_TAB_ALIGNMENT.CENTER)
    tabs.add_tab_stop(Cm(15.50), WD_TAB_ALIGNMENT.RIGHT)


def tab_run(text: str | None = None):
    run = OxmlElement("w:r")
    if text is None:
        run.append(OxmlElement("w:tab"))
    else:
        rpr = OxmlElement("w:rPr")
        fonts = OxmlElement("w:rFonts")
        fonts.set(qn("w:ascii"), "Times New Roman")
        fonts.set(qn("w:hAnsi"), "Times New Roman")
        fonts.set(qn("w:eastAsia"), "宋体")
        rpr.append(fonts)
        size = OxmlElement("w:sz")
        size.set(qn("w:val"), "21")
        rpr.append(size)
        color = OxmlElement("w:color")
        color.set(qn("w:val"), "000000")
        rpr.append(color)
        run.append(rpr)
        run.append(OxmlElement("w:tab"))
        t = OxmlElement("w:t")
        t.text = text
        run.append(t)
    return run


def format_omml_formula(p: Paragraph, label: str) -> None:
    math_nodes = p._p.xpath("./m:oMathPara/m:oMath")
    if not math_nodes:
        raise ValueError(f"OMML formula missing: {label}")
    math = math_nodes[0]
    for t in math.iter(qn("m:t")):
        if t.text:
            t.text = re.sub(r"[（(]\s*\d+(?:-\d+)?\s*[）)]", "", t.text)
    math.getparent().remove(math)
    for child in list(p._p):
        if child.tag != qn("w:pPr"):
            p._p.remove(child)
    p._p.append(tab_run())
    p._p.append(math)
    p._p.append(tab_run(label))
    set_formula_tabs(p)


def format_text_formula(p: Paragraph, formula: str, label: str) -> None:
    p.clear()
    p.add_run("\t")
    formula_run = p.add_run(formula)
    set_run_font(formula_run, 10.5, east_asia="宋体", latin="Cambria Math")
    label_run = p.add_run(f"\t{label}")
    set_run_font(label_run, 10.5, east_asia="宋体", latin="Times New Roman")
    set_formula_tabs(p)


def format_formulas(doc: Document) -> None:
    p_risk = find_paragraph(doc, "三级预测概率分别记为")._p.getnext()
    p_conf = find_paragraph(doc, "概率集中度C")._p.getnext()
    format_omml_formula(Paragraph(p_risk, doc), "（3-1）")
    format_omml_formula(Paragraph(p_conf, doc), "（3-2）")

    specs = [
        ("min  L(S)", "min L(S) = cFN·NFNᴴ(S) + cR·|S| + cU·NU(S)，s.t. |S| ≤ B", "（6-1）"),
        ("Qi=[rank", "Qi = [rank(Ri) + rank(pHi) + rank(1−Ci) + I(conflicti) + Ai/Amax] / 5", "（6-2）"),
        ("SB=H", "SB = H ∪ Top(B−|H|){Qi : i∉H}，B ≥ |H|", "（6-3）"),
        ("ΔAI=mean", "ΔAI = mean(AIcontrol) − mean(AIstrategy)，且 Lossstrategy − Losscontrol ≤ δ", "（6-4）"),
    ]
    for prefix, formula, label in specs:
        format_text_formula(find_paragraph(doc, prefix), formula, label)


def enforce_black_text(doc: Document) -> None:
    for p in doc.paragraphs:
        for run in p.runs:
            run.font.color.rgb = RGBColor(0, 0, 0)
            rpr = run._element.get_or_add_rPr()
            color = rpr.find(qn("w:color"))
            if color is None:
                color = OxmlElement("w:color")
                rpr.append(color)
            color.set(qn("w:val"), "000000")
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    for run in p.runs:
                        run.font.color.rgb = RGBColor(0, 0, 0)


def update_settings(doc: Document) -> None:
    settings = doc.settings._element
    update = settings.find(qn("w:updateFields"))
    if update is None:
        update = OxmlElement("w:updateFields")
        settings.append(update)
    update.set(qn("w:val"), "true")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    parser.add_argument("output")
    args = parser.parse_args()
    src = Path(args.input)
    dst = Path(args.output)
    doc = Document(src)

    # Rewrite the abstract as one evidence-bounded academic paragraph.
    abstract_p = find_paragraph(doc, "果园病虫害防控并非单一分类问题")
    replace_paragraph_text(abstract_p, ABSTRACT, size=10.5, first_indent=False)
    for prefix in ("结构化风险模型采用统一Pipeline", "可靠度实验显示"):
        remove_element(find_paragraph(doc, prefix)._p)
    keyword_p = find_paragraph(doc, "关键词：")
    replace_paragraph_text(keyword_p, KEYWORDS, size=10.5, first_indent=False)
    keyword_p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    if keyword_p.runs:
        keyword_p.runs[0].bold = True

    # Restore Chapter 3 to a methods chapter: remove early result figures/tables.
    p_stage = find_paragraph(doc, "图1采用同一逻辑回归")
    replace_paragraph_text(
        p_stage,
        "三阶段采用同一逻辑回归框架、同一F0特征方案和同一组重复交叉验证划分，以保证信息增量只来自业务时点上新增的证据，而非算法或样本划分变化。A0与A1承担预警任务，B仅在类型可靠确认后进行条件化诊断；三者分别报告Macro F1、高风险Recall、Log Loss和Brier分数，后续实验章再集中比较其性能与概率质量。",
    )
    p_model = find_paragraph(doc, "本节将候选模型选择与特征消融统一纳入")
    replace_paragraph_text(
        p_model,
        "候选模型选择与特征消融统一纳入信息隔离框架：插补、标准化、类别编码、衍生参数和模型均只在训练折拟合，测试折仅用于评估。候选集合限定为逻辑回归、决策树、随机森林、XGBoost和CatBoost；选择规则先判断候选模型是否落入预设简约容差，再综合模型规模、维护成本和预测—解释一致性，避免把单次最高分直接等同于最佳部署方案。",
    )
    p_feat = find_paragraph(doc, "F0只包含原始特征")
    replace_paragraph_text(
        p_feat,
        "特征方案按信息含义划分为F0—F4：F0保留原始字段，F1加入环境交互，F2加入病株、虫口及综合压力，F3加入防控响应和用药强度，F4整合全部衍生与品种交互。代码审计同时检查代数重复和标准化后共线表示，消融参数仅在训练折估计；部署阶段坚持以增量、稳定性、概率质量和维护成本共同判断衍生特征是否值得保留。",
    )

    # Move unique risk/review evidence from Chapter 3 into a new results subsection in Chapter 4.
    move_start = find_paragraph(doc, "图4和图5分别从真实等级分布")
    move_end = find_image_paragraph(doc, "image8.png")
    shap_heading = find_paragraph(doc, "4.3 SHAP解释与核心业务洞察")
    move_range_before(doc, move_start, move_end, shap_heading)
    risk_heading = insert_paragraph_before(doc, move_start._p, "4.3 连续风险指数、选择性预测与稳健性分析", "Heading 2")
    intro = insert_paragraph_after(doc, risk_heading._p)
    replace_paragraph_text(
        intro,
        "在模型与特征方案确定后，进一步检验连续风险指数能否保持有序风险结构，以及概率集中度能否在有限人工预算下富集错误样本。该部分全部使用训练流程之外的OOF或压力测试预测结果，不以训练集拟合值评价风险排序，也不把自动子集性能误写为“模型与人工协同后的端到端准确率”。",
    )
    replace_paragraph_text(
        move_start,
        move_start.text.replace("图4和图5", "图3和图4"),
    )
    moved_selective = find_paragraph(doc, "在R用于连续风险排序的基础上")
    replace_paragraph_text(
        moved_selective,
        moved_selective.text.replace("图6和图7", "图5和图6"),
    )
    moved_error = find_paragraph(doc, "合并实验池共21个错误")
    replace_paragraph_text(moved_error, moved_error.text.replace("图6报告", "图5报告"))
    shap_heading.text = "4.4 SHAP解释与核心业务洞察"
    shap_heading.style = doc.styles["Heading 2"]

    # Add a methods bridge after the formula notes, then remove duplicate/early result blocks.
    entropy_note = find_paragraph(doc, "注：约定")
    bridge = insert_paragraph_after(doc, entropy_note._p)
    replace_paragraph_text(
        bridge,
        "R与C均从A1阶段样本级OOF概率计算：R用于风险排序，C仅描述概率分布的集中程度。部署端还需并行检查阶段冲突、管理阈值邻域和输入分布范围；低C、证据冲突或超出训练分布的样本进入人工复核队列，任何单一高概率都不能覆盖输入质量门控。",
    )

    for prefix in (
        "图2中，A1阶段随机森林",
        "图3(b)图内",
        "为使自动判别、人工复核与结果解释使用同一信息基础",
        "图8显示近7天病株数",
        "附录图A6　风险阈值",
    ):
        try:
            remove_element(find_paragraph(doc, prefix)._p)
        except KeyError:
            pass

    # Remove obsolete image paragraphs and the superseded stage table.
    for p in list(doc.paragraphs):
        if image_name(doc, p) in REMOVE_IMAGES:
            remove_element(p._p)
    for table in list(doc.tables):
        if table_key(table) == (normalize("阶段"), normalize("MacroF1均值")):
            remove_element(table._tbl)

    # Correct explicit cross-references and visible textual defects.
    replacements = {
        "表3显示，随机森林": "表5显示，随机森林",
        "从表3可以看出": "从表5可以看出",
        "图X展示了四类苹果叶片": "图8展示了四类苹果叶片",
        "结合图X可以进一步看出": "结合图9可以进一步看出",
        "附录图A1~A6用于": "附录图A1—A5用于",
        "附录图A1　留一品种跨域性能与概率质量汇总对应实验的完整趋势。": "跨品种外推结果用于检验模型对品种变化的敏感性，完整趋势见下图。",
        "附录图A2　标签置换零假设分布与真实得分对照汇总对应实验的完整趋势。": "标签置换检验用于判断主结果是否可能由偶然相关造成，零假设分布与真实得分见下图。",
        "附录图A3　数值噪声下的判别性能、概率质量与复核负担汇总对应实验的完整趋势。": "数值噪声压力测试同时观察分类性能、概率质量与复核负担的变化，结果见下图。",
        "附录图A4　随机缺失下的判别性能、概率质量与复核负担汇总对应实验的完整趋势。": "随机缺失实验考察信息不完整时的性能退化及复核需求，结果见下图。",
        "附录图A5　50个重复模型的Top频次、平均排名与系数强度汇总对应实验的完整趋势。": "重复建模统计比较Top频次、平均排名与系数强度，以识别稳定贡献变量，结果见下图。",
        "经验 ppp 值": "经验p值",
    }
    for p in doc.paragraphs:
        text = p.text
        new = text
        for old, value in replacements.items():
            new = new.replace(old, value)
        if new != text:
            if image_name(doc, p):
                clean_image_paragraph(p)
                narrative = insert_paragraph_before(doc, p._p)
                replace_paragraph_text(narrative, new, size=10.5, first_indent=True)
            else:
                replace_paragraph_text(p, new, size=10.5, first_indent=True)

    # Rebuild the visually dense model-comparison table before captions are regenerated.
    replace_visual_model_table(doc)

    # Remove old captions, then rebuild all figure and table captions deterministically.
    remove_old_caption_paragraphs(doc)
    add_table_captions_and_style(doc)
    add_figure_captions(doc)
    convert_anchored_figures_to_inline(doc)

    # Standardize equation layout and labels.
    format_formulas(doc)

    # Keep headings and captions black; request a field refresh on opening.
    enforce_black_text(doc)
    update_settings(doc)

    dst.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dst)
    print(dst)


if __name__ == "__main__":
    main()
