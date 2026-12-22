"""将截图中的四张表重绘为报告同款、可编辑的Word表格。"""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "智慧果园项目表格重绘_报告同款格式.docx"

BLACK = RGBColor(0, 0, 0)
BODY_CN = "宋体"
HEADER_CN = "黑体"
LATIN = "Times New Roman"


TABLES = [
    {
        "caption": "表1　多源数据要素构成、业务定位与使用边界",
        "widths": [3.7, 3.5, 4.8, 7.0, 7.5],
        "font_size": 9.2,
        "rows": [
            ["数据要素", "数据规模与形态", "核心内容", "业务定位", "使用边界"],
            [
                "果园地块主数据",
                "300条记录，13个字段",
                "4类果树品种、6项环境变量、3项现场监测变量、病虫害类型编码及三级风险标签",
                "支撑A0环境风险初筛、A1环境—监测风险更新和B类型确认后综合诊断，是连续风险指数与资源优化策略的核心数据基础",
                "缺少日期、地区和经纬度，不能直接开展真实时空外推；地块ID仅用于追踪，不进入模型；病虫害类型仅在可靠确认后进入B阶段",
            ],
            [
                "PlantVillage苹果叶片子集",
                "3,171张图像，4个类别",
                "苹果黑星病、苹果黑腐病、雪松苹果锈病及健康叶片",
                "为疑似苹果病害提供独立视觉辅助证据，支持病害类型候选识别和人工复核",
                "属于受控背景图像，不能代表自然果园跨域性能；不能直接映射为主数据中的0—3类型编码，也不能替代现场确认",
            ],
            [
                "NASA POWER洛川气象数据",
                "183天日尺度时间序列",
                "温度、湿度、降水、太阳辐射、风速及土壤湿润度",
                "识别代表区域不同时间阶段的环境风险窗口，辅助调整巡查频率、响应时限和重点检查对象",
                "不与300条主数据逐行拼接，不作为带标签外部准确率验证，仅用于区域—时段真实气象情景分析",
            ],
            [
                "防控知识数据",
                "公开政府资料、综合防控原则及相关规范性信息",
                "监测预警、农业防治、物理防治、生物防治及必要化学防治原则",
                "约束风险结果向管理行动的转化，为分级巡查、人工复核和防控建议提供规则边界",
                "不依据未知类型编码虚构病虫名称，不直接输出具体药名、浓度、剂量及安全间隔期，实际应用需结合当地植保要求和登记信息",
            ],
        ],
    },
    {
        "caption": "表2　主数据质量、标签结构与特征基础概览",
        "widths": [4.2, 8.2, 14.1],
        "font_size": 9.8,
        "rows": [
            ["审计维度", "主要结果", "对后续建模的影响"],
            ["数据规模", "300条记录，13个字段", "属于小样本结构，应采用重复交叉验证与严格Pipeline"],
            ["数据完整性", "缺失值0，完全重复0", "原始数据表面完整，但仍需测试真实缺失和噪声情形"],
            ["品种结构", "4类果树品种，各75条", "总体均衡，但需通过留一品种检验跨品种泛化"],
            ["风险标签", "低风险144条、中风险89条、高风险67条", "存在类别不均衡，应重点报告Macro F1和高风险Recall"],
            ["类型—标签关系", "Cramér's V=0.9330；类型单变量Macro F1=0.9395", "病虫害类型只能在可靠确认后的B阶段使用"],
            ["单变量可预测性", "病株数单变量Macro F1=0.9690", "近期病株监测具有较强信息价值，但不能直接解释为因果机制"],
            [
                "环境与监测结构",
                "高风险总体表现为更高湿度、降水、病株数和虫口密度，更低日照",
                "支撑A0环境初筛与A1风险更新，同时提示数据规则化程度较高",
            ],
            ["基础特征分层", "环境先验、现场监测、类型确认、目标标签四层", "为A0—A1—B分阶段建模和泄漏控制提供数据基础"],
        ],
    },
    {
        "caption": "表3　多源数据血缘、许可与使用边界",
        "widths": [3.7, 4.6, 6.5, 5.5, 6.2],
        "font_size": 8.9,
        "rows": [
            ["数据要素", "来源与许可", "血缘保留方式", "实际用途", "使用边界"],
            [
                "果园地块主数据",
                "赛题提供，仅用于本竞赛项目分析与交付",
                "保留原始文件、UTF-8标准化副本、字段字典、清洗日志、模型输入清单及逐样本预测结果",
                "支撑A0、A1、B三阶段风险建模、风险指数计算和资源优化",
                "不对外重新分发；地块ID不进入模型；病虫类型仅在可靠确认后进入B阶段",
            ],
            [
                "PlantVillage苹果叶片子集",
                "Mendeley Data与项目官方仓库，CC0 1.0",
                "保留原始压缩包、解压数据、数据卡、类别清单、apple_subset_manifest.csv、dHash近重复组和划分结果",
                "支撑苹果黑星病、黑腐病、雪松苹果锈病和健康叶片四分类视觉辅助识别",
                "不与300条表格样本强行拼接；不直接映射为主数据0—3编码；同源受控背景性能不代表自然果园跨域性能",
            ],
            [
                "NASA POWER洛川气象数据",
                "NASA官方公开API",
                "保留请求URL、时间范围、参数、下载元数据及处理脚本",
                "构建区域—时段真实气象情景和巡查窗口",
                "不与300条主数据逐行拼接；不作为带标签外部准确率验证",
            ],
            [
                "防控知识数据",
                "公开政府网页、相关标准和综合防控原则",
                "保留来源链接、发布日期和摘要内容",
                "约束风险结果向巡查、防控和人工复核建议的转化",
                "不建立虚假的病虫编码—病名映射；不直接输出具体药名、浓度、剂量和安全间隔期",
            ],
        ],
    },
    {
        "caption": "表X　结构化风险模型评价指标体系",
        "widths": [4.3, 7.5, 14.7],
        "font_size": 10.0,
        "rows": [
            ["评价维度", "评价指标", "主要作用"],
            ["整体分类性能", "Accuracy", "衡量全部样本总体分类正确比例"],
            ["类别均衡性能", "Macro Precision、Macro Recall、Macro F1", "避免低风险多数类掩盖中、高风险识别效果"],
            ["加权整体性能", "Weighted F1", "综合考虑各类别样本规模后的整体表现"],
            [
                "高风险识别",
                "高风险Precision、高风险Recall、高风险F1",
                "重点衡量高风险地块能否被及时识别，其中高风险Recall重点反映漏报风险",
            ],
            ["概率质量", "Log Loss、Brier Score", "评价预测概率是否可靠，为风险指数和人工复核提供基础"],
            ["稳定性", "重复交叉验证均值与标准差", "判断模型是否依赖个别随机划分"],
            ["工程效率", "训练时间、推理时间、模型大小", "为最终部署模型选择提供工程依据"],
        ],
    },
]


def set_run_font(run, size: float, *, bold: bool = False, chinese_font: str = BODY_CN) -> None:
    run.font.name = LATIN
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = BLACK
    rfonts = run._element.get_or_add_rPr().get_or_add_rFonts()
    rfonts.set(qn("w:ascii"), LATIN)
    rfonts.set(qn("w:hAnsi"), LATIN)
    rfonts.set(qn("w:eastAsia"), chinese_font)


def set_repeat_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    element = OxmlElement("w:tblHeader")
    element.set(qn("w:val"), "true")
    tr_pr.append(element)


def prevent_row_split(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    if tr_pr.find(qn("w:cantSplit")) is None:
        tr_pr.append(OxmlElement("w:cantSplit"))


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_borders(cell, color: str = "000000", size: str = "4") -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = tc_pr.first_child_found_in("w:tcBorders")
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tc_pr.append(borders)
    for edge in ("top", "left", "bottom", "right"):
        tag = f"w:{edge}"
        element = borders.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), size)
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), color)


def set_cell_margins(cell, top: int = 90, start: int = 110, bottom: int = 90, end: int = 110) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for tag, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{tag}"))
        if node is None:
            node = OxmlElement(f"w:{tag}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_table_geometry(table, widths_cm: list[float]) -> None:
    widths_dxa = [int(round(Cm(width).emu / 635)) for width in widths_cm]
    total = sum(widths_dxa)
    tbl_pr = table._tbl.tblPr
    tbl_w = tbl_pr.find(qn("w:tblW"))
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.append(tbl_w)
    tbl_w.set(qn("w:w"), str(total))
    tbl_w.set(qn("w:type"), "dxa")
    layout = tbl_pr.find(qn("w:tblLayout"))
    if layout is None:
        layout = OxmlElement("w:tblLayout")
        tbl_pr.append(layout)
    layout.set(qn("w:type"), "fixed")
    indent = tbl_pr.find(qn("w:tblInd"))
    if indent is None:
        indent = OxmlElement("w:tblInd")
        tbl_pr.append(indent)
    indent.set(qn("w:w"), "0")
    indent.set(qn("w:type"), "dxa")

    grid = table._tbl.tblGrid
    for child in list(grid):
        grid.remove(child)
    for width in widths_dxa:
        col = OxmlElement("w:gridCol")
        col.set(qn("w:w"), str(width))
        grid.append(col)

    for row in table.rows:
        for index, cell in enumerate(row.cells):
            tc_pr = cell._tc.get_or_add_tcPr()
            tc_w = tc_pr.find(qn("w:tcW"))
            if tc_w is None:
                tc_w = OxmlElement("w:tcW")
                tc_pr.append(tc_w)
            tc_w.set(qn("w:w"), str(widths_dxa[index]))
            tc_w.set(qn("w:type"), "dxa")


def add_caption(doc: Document, text: str) -> None:
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.first_line_indent = Pt(0)
    paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(6)
    paragraph.paragraph_format.keep_with_next = True
    run = paragraph.add_run(text)
    set_run_font(run, 10.5, chinese_font=BODY_CN)


def add_table(doc: Document, spec: dict) -> None:
    rows = spec["rows"]
    add_caption(doc, spec["caption"])
    table = doc.add_table(rows=len(rows), cols=len(rows[0]))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_geometry(table, spec["widths"])
    for row_index, values in enumerate(rows):
        row = table.rows[row_index]
        prevent_row_split(row)
        if row_index == 0:
            set_repeat_header(row)
        for column_index, value in enumerate(values):
            cell = row.cells[column_index]
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
            set_cell_borders(cell)
            set_cell_margins(cell)
            if row_index == 0:
                set_cell_shading(cell, "E7E7E7")
            cell.text = ""
            paragraph = cell.paragraphs[0]
            paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
            paragraph.paragraph_format.first_line_indent = Pt(0)
            paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
            paragraph.paragraph_format.line_spacing = Pt(15.5)
            paragraph.paragraph_format.space_before = Pt(1.5)
            paragraph.paragraph_format.space_after = Pt(1.5)
            run = paragraph.add_run(str(value))
            set_run_font(
                run,
                spec["font_size"],
                bold=(row_index == 0),
                chinese_font=HEADER_CN if row_index == 0 else BODY_CN,
            )


def add_page_number(section) -> None:
    footer = section.footer
    paragraph = footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = " PAGE "
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend([begin, instruction, end])
    set_run_font(run, 9.0)


def build() -> Path:
    doc = Document()
    section = doc.sections[0]
    section.orientation = WD_ORIENT.LANDSCAPE
    section.page_width = Cm(29.7)
    section.page_height = Cm(21.0)
    section.left_margin = Cm(1.6)
    section.right_margin = Cm(1.6)
    section.top_margin = Cm(1.5)
    section.bottom_margin = Cm(1.5)
    section.header_distance = Cm(0.7)
    section.footer_distance = Cm(0.7)
    add_page_number(section)

    normal = doc.styles["Normal"]
    normal.font.name = LATIN
    normal.font.size = Pt(10)
    normal.font.color.rgb = BLACK
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), BODY_CN)

    for index, spec in enumerate(TABLES):
        if index:
            paragraph = doc.add_paragraph()
            paragraph.add_run().add_break(WD_BREAK.PAGE)
        add_table(doc, spec)

    doc.core_properties.title = "智慧果园项目表格重绘"
    doc.core_properties.subject = "报告同款可编辑表格"
    doc.core_properties.author = ""
    doc.core_properties.last_modified_by = ""
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUTPUT))
    return OUTPUT


if __name__ == "__main__":
    print(build())
