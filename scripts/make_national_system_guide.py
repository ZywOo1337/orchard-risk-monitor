"""生成全国初选版系统使用与三分钟演示说明。"""
from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "果盾智防_全国初选系统使用说明_20260813.docx"
FONT = "Microsoft YaHei"
INK = RGBColor(16, 42, 67)
GREEN = RGBColor(23, 107, 82)
MUTED = RGBColor(98, 125, 152)
LIGHT = "EAF5EF"


def set_run(run, size=11, bold=False, color=INK, italic=False):
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    for name in ("ascii", "hAnsi", "eastAsia", "cs"):
        rfonts.set(qn(f"w:{name}"), FONT)


def shade_paragraph(paragraph, fill=LIGHT):
    ppr = paragraph._p.get_or_add_pPr()
    shd = ppr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        ppr.append(shd)
    shd.set(qn("w:fill"), fill)
    shd.set(qn("w:val"), "clear")


def add_body(doc, text, bold_prefix=None, after=6):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = 1.25
    if bold_prefix and text.startswith(bold_prefix):
        set_run(p.add_run(bold_prefix), bold=True)
        set_run(p.add_run(text[len(bold_prefix):]))
    else:
        set_run(p.add_run(text))
    return p


def add_callout(doc, label, text, fill=LIGHT):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.left_indent = Inches(.12)
    p.paragraph_format.right_indent = Inches(.12)
    p.paragraph_format.line_spacing = 1.25
    shade_paragraph(p, fill)
    set_run(p.add_run(label + "　"), size=10.5, bold=True, color=GREEN)
    set_run(p.add_run(text), size=10.5)


def set_cell_text(cell, text, header=False, center=False):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER if center or header else WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.15
    set_run(p.add_run(text), size=9.5 if not header else 10, bold=header, color=INK)
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    tcpr = cell._tc.get_or_add_tcPr()
    margins = tcpr.find(qn("w:tcMar"))
    if margins is None:
        margins = OxmlElement("w:tcMar")
        tcpr.append(margins)
    for side, value in (("top", 100), ("bottom", 100), ("start", 120), ("end", 120)):
        node = margins.find(qn(f"w:{side}"))
        if node is None:
            node = OxmlElement(f"w:{side}")
            margins.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")
    if header:
        shd = tcpr.find(qn("w:shd"))
        if shd is None:
            shd = OxmlElement("w:shd")
            tcpr.append(shd)
        shd.set(qn("w:fill"), "E8EEF5")


def set_table_geometry(table, widths):
    total = sum(widths)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    tblpr = table._tbl.tblPr
    tblw = tblpr.find(qn("w:tblW"))
    if tblw is None:
        tblw = OxmlElement("w:tblW")
        tblpr.append(tblw)
    tblw.set(qn("w:w"), str(total)); tblw.set(qn("w:type"), "dxa")
    tblind = tblpr.find(qn("w:tblInd"))
    if tblind is None:
        tblind = OxmlElement("w:tblInd")
        tblpr.append(tblind)
    tblind.set(qn("w:w"), "120"); tblind.set(qn("w:type"), "dxa")
    grid = table._tbl.tblGrid
    for node in list(grid):
        grid.remove(node)
    for width in widths:
        col = OxmlElement("w:gridCol"); col.set(qn("w:w"), str(width)); grid.append(col)
    for row in table.rows:
        for cell, width in zip(row.cells, widths):
            tcw = cell._tc.get_or_add_tcPr().find(qn("w:tcW"))
            if tcw is None:
                tcw = OxmlElement("w:tcW"); cell._tc.get_or_add_tcPr().append(tcw)
            tcw.set(qn("w:w"), str(width)); tcw.set(qn("w:type"), "dxa")


def add_table(doc, headers, rows, widths, centers=None):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    set_table_geometry(table, widths)
    for i, value in enumerate(headers):
        set_cell_text(table.rows[0].cells[i], value, header=True)
    for row_values in rows:
        cells = table.add_row().cells
        for i, value in enumerate(row_values):
            set_cell_text(cells[i], str(value), center=bool(centers and i in centers))
    table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return table


def add_heading(doc, text, level=1):
    p = doc.add_paragraph(style=f"Heading {level}")
    p.paragraph_format.keep_with_next = True
    p.add_run(text)
    return p


def configure(doc):
    section = doc.sections[0]
    section.page_width = Inches(8.5); section.page_height = Inches(11)
    section.top_margin = section.bottom_margin = Inches(1)
    section.left_margin = section.right_margin = Inches(1)
    section.header_distance = section.footer_distance = Inches(.492)
    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = FONT; normal.font.size = Pt(11); normal.font.color.rgb = INK
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    normal.paragraph_format.space_after = Pt(6); normal.paragraph_format.line_spacing = 1.25
    for name, size, before, after, color in (
        ("Heading 1", 16, 18, 10, GREEN), ("Heading 2", 13, 14, 7, GREEN), ("Heading 3", 12, 10, 5, INK)
    ):
        style = styles[name]
        style.font.name = FONT; style.font.size = Pt(size); style.font.bold = True; style.font.color.rgb = color
        style._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        style.paragraph_format.space_before = Pt(before); style.paragraph_format.space_after = Pt(after)
    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    set_run(header.add_run("果盾智防｜全国初选系统使用说明"), size=8.5, color=MUTED)
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run(footer.add_run("辅助决策系统 · 不替代田间调查与植保专业判断"), size=8, color=MUTED)


def build():
    doc = Document()
    configure(doc)
    cover = doc.add_paragraph()
    cover.paragraph_format.space_before = Pt(105); cover.paragraph_format.space_after = Pt(14)
    cover.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run(cover.add_run("全国初选 · 系统操作手册"), size=11, bold=True, color=GREEN)
    title = doc.add_paragraph(); title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_after = Pt(8)
    set_run(title.add_run("果盾智防"), size=30, bold=True, color=INK)
    sub = doc.add_paragraph(); sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub.paragraph_format.space_after = Pt(24)
    set_run(sub.add_run("面向智慧果园的病虫害风险管控系统"), size=15, bold=True, color=GREEN)
    lead = doc.add_paragraph(); lead.alignment = WD_ALIGN_PARAGRAPH.CENTER
    lead.paragraph_format.space_after = Pt(90); lead.paragraph_format.line_spacing = 1.35
    set_run(lead.add_run("启动检查 · 三分钟演示 · 真实数据导入 · 决策留档 · 故障备用"), size=11, color=MUTED)
    add_callout(doc, "一句话定位", "系统依据数据可得时点运行A0—A1—B分阶段研判，并把风险强度R、可靠度C和人工复核分别呈现，将模型输出转化为可解释的巡查优先级。")
    add_body(doc, "版本：国赛优化版 2026.08　｜　核心研判完全本地运行，不依赖外部大模型API", after=0)
    doc.add_page_break()

    add_heading(doc, "1　演示前两分钟准备", 1)
    add_callout(doc, "建议", "答辩前先双击 run_self_check.bat。窗口最后出现“自检结论……均可用”，再启动系统。自检只验证交付包和推断链，不代表新增外部准确率。")
    add_table(doc, ["检查项", "操作", "通过标准"], [
        ("项目位置", "保持整个项目目录结构，不单独移动app或models", "app、models、data、results、src同时存在"),
        ("运行环境", "优先使用本机D:\\anaconda\\python.exe", "可加载Streamlit、pandas、joblib、torch"),
        ("端口", "确认8501未被其他程序占用", "浏览器可打开localhost:8501"),
        ("备用材料", "提前保存系统关键页截图或录屏", "断网或切换失败时仍能完成讲解"),
    ], [1600, 4300, 3460], centers={0})
    add_heading(doc, "2　启动与关闭", 1)
    add_heading(doc, "2.1 Windows推荐启动方式", 2)
    add_body(doc, "在项目根目录双击“启动演示系统.bat”。黑色窗口会保持打开，这是正常的系统服务窗口，不是报错；约3—10秒后浏览器自动打开 http://localhost:8501。")
    add_body(doc, "演示期间不要关闭黑色窗口。演示结束后，在窗口中按 Ctrl+C，确认终止后再关闭窗口。")
    add_heading(doc, "2.2 黑框仍然闪退时", 2)
    add_body(doc, "打开项目文件夹，在地址栏输入 powershell 后回车，再运行：D:\\anaconda\\python.exe -m streamlit run app\\app.py。这样错误会保留在窗口中。若提示缺少依赖，运行 D:\\anaconda\\python.exe -m pip install -r requirements.txt。")
    add_callout(doc, "不要这样做", "不要只复制app.py到桌面运行，也不要关闭models或data目录；系统按项目相对路径加载模型和数据。")
    doc.add_page_break()

    add_heading(doc, "3　三分钟现场演示主线", 1)
    add_body(doc, "现场只走一条主线：总览定位 → A1单地块 → 批量队列 → 人工复核。不要在所有页面之间来回切换。")
    add_table(doc, ["时间", "页面与操作", "现场说法"], [
        ("0:00—0:20", "国赛演示总览", "我们解决的不是再做一个分类模型，而是把分阶段证据转化为可复核、可追溯的巡查优先级。"),
        ("0:20—1:25", "单地块预警工作台 → 载入竞赛演示样例", "当前A1结果为高风险，但R与C分开呈现。R回答风险有多强、谁先巡查；C回答概率有多集中、结果能否直接采信。高风险仍触发人工复核。"),
        ("1:25—2:25", "批量巡查队列 → 载入内置流程演示批次", "系统先校验输入，再按P1高风险、P2低可靠度或分布外、P3常规巡查排序；同级内按R降序、C升序。"),
        ("2:25—2:50", "下载批次决策说明或单地块JSON", "每次结果都带决策单号、输入指纹、部署模型与证据边界，便于复核时回查。"),
        ("2:50—3:00", "人工复核闭环", "人工确认只进入本地台账，未经数据治理审核不会自动写回训练集。"),
    ], [1250, 3000, 5110], centers={0})
    add_callout(doc, "主动说明边界", "B阶段是类型确认后的条件化诊断，不是提前预警；S2减少191个待核查对象是内部规则情景，不等于真实减药量或经济收益。", fill="FFF4D8")
    doc.add_page_break()

    add_heading(doc, "4　单地块页面怎么讲", 1)
    add_heading(doc, "4.1 阶段选择", 2)
    add_table(doc, ["阶段", "输入时点", "用途", "不能怎么说"], [
        ("A0", "尚无现场调查", "品种＋6项环境变量完成环境初筛", "不能说成病虫类型诊断"),
        ("A1", "已有近期监测", "增加病株数、虫口密度和用药记录；主要部署阶段", "不能忽略输入质量与OOD"),
        ("B", "病虫类型已可靠确认", "确认后综合诊断", "不能说成提前预警"),
    ], [900, 2100, 3560, 2800], centers={0})
    add_heading(doc, "4.2 R、C与人工复核", 2)
    add_body(doc, "风险指数 R＝100×（P高＋0.5×P中），用于描述风险强度和地块排序；R越大，越应优先关注。")
    add_body(doc, "可靠度 C＝1−H(P)/ln(3)，用于描述三级概率是否集中；C越低，说明模型在多个等级之间更犹豫。")
    add_callout(doc, "演示样例的关键讲法", "样例会出现“高风险、R约78.9、C约38.0%”。这不是系统矛盾，而是可信机制：风险不低，但模型不够确定，因此不能自动放行，必须优先现场复核。数值会随模型文件或输入微调，以页面实时结果为准。")
    add_heading(doc, "4.3 导出与复核", 2)
    add_body(doc, "在“导出记录”中下载JSON决策记录或CSV摘要。JSON包含决策单号、输入指纹、输入快照、三级概率、R/C、复核原因、建议和证据边界。提交人工结果后，记录保存在 outputs/review_records；它不会自动改变模型。")
    doc.add_page_break()

    add_heading(doc, "5　如何上传自己的批量数据", 1)
    add_body(doc, "进入“批量巡查队列”，选择A1或A0，下载对应CSV模板。保持列名不变，将每个地块作为一行填入真实调查数据，再上传UTF-8编码的CSV。不要填写姓名、电话等个人信息。")
    add_table(doc, ["系统检查", "处理方式", "你需要做什么"], [
        ("缺少必填列或无法解析数值", "该行不进入模型，生成问题清单", "按问题清单修正并重新上传"),
        ("品种不在当前训练范围", "该行不进入模型", "核实品种；新品种需补充本地样本和校准"),
        ("格式有效但超出1.5×IQR训练分布", "保留结果并强制标记人工复核", "核实单位、采集过程和异常值"),
        ("预测为高风险", "进入P1优先现场核查", "确认病虫对象、发生程度和当地阈值"),
        ("低可靠度或OOD", "进入P2优先人工复核", "补充现场证据，不直接执行处方"),
    ], [2400, 3400, 3560])
    add_callout(doc, "能否上传别的数据？", "可以上传字段结构一致的真实地块数据，系统会给出辅助研判和建议；但新品种、新地区、不同设备或超出训练分布的输入不能视为已验证场景，应根据OOD和人工复核提示谨慎使用。")
    add_heading(doc, "6　系统不做什么", 1)
    add_body(doc, "系统不把叶片病名自动映射为主表0—3编码，不根据图片直接开药，不输出具体药名、剂量或安全间隔期，不把NASA POWER气象情景当作带标签外部准确率，不把候选对象减少量表述为真实减药或经济效益。")
    doc.add_page_break()

    add_heading(doc, "7　现场故障备用方案", 1)
    add_table(doc, ["现象", "立即处理", "答辩备用说法"], [
        ("浏览器未自动打开", "手动访问http://localhost:8501", "系统服务已运行，手动打开本地地址即可"),
        ("8501端口被占用", "关闭旧服务，或命令行增加--server.port 8502", "切换本地端口不影响模型和数据"),
        ("页面一直加载", "保留黑框，等待模型加载；必要时刷新一次", "视觉模型首次加载较慢，主风险研判仍是本地部署"),
        ("现场无法切换系统", "继续使用PPT截图或预录视频", "按单地块—批量—复核三步讲清真实流程，不虚构现场输出"),
        ("上传文件报错", "重新下载模板并按问题清单修正", "系统阻断格式错误，避免错误数据直接进入模型"),
    ], [2200, 3500, 3660])
    add_heading(doc, "8　答辩结束前的最后一句", 1)
    add_callout(doc, "收束表达", "项目的价值不在于再增加一个高分模型，而在于把有限但真实的数据转化为可解释、可复核、可追溯、可执行的防控优先级，同时把尚未验证的跨地区、自然果园和真实减药效果明确留在证据边界之外。")
    add_body(doc, "文件位置：项目根目录 → docs → 果盾智防_全国初选系统使用说明_20260813.docx", after=0)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    build()
