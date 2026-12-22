"""生成果盾智防试点部署与运营手册。"""
from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

from make_national_system_guide import (
    GREEN,
    INK,
    MUTED,
    add_body,
    add_callout,
    add_heading,
    add_table,
    configure,
    set_run,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "果盾智防_试点部署与运营手册_20260813.docx"


def build() -> Path:
    doc = Document()
    configure(doc)
    section = doc.sections[0]
    header = section.header.paragraphs[0]
    header.clear()
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    set_run(header.add_run("果盾智防｜试点部署与运营手册"), size=8.5, color=MUTED)

    cover = doc.add_paragraph()
    cover.paragraph_format.space_before = Pt(92)
    cover.paragraph_format.space_after = Pt(14)
    cover.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run(cover.add_run("试点部署 · 运营闭环 · 证据边界"), size=11, bold=True, color=GREEN)
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_after = Pt(8)
    set_run(title.add_run("果盾智防"), size=30, bold=True, color=INK)
    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.paragraph_format.space_after = Pt(22)
    set_run(subtitle.add_run("智慧果园病虫害风险管控系统\n试点部署与运营手册"), size=15, bold=True, color=GREEN)
    lead = doc.add_paragraph()
    lead.alignment = WD_ALIGN_PARAGRAPH.CENTER
    lead.paragraph_format.space_after = Pt(72)
    lead.paragraph_format.line_spacing = 1.35
    set_run(lead.add_run("真实地块录入 · 决策留痕 · 批量任务 · 状态流转 · 人工复核"), size=11, color=MUTED)
    add_callout(doc, "系统定位", "当前版本是可在单台Windows电脑上运行的本地试点系统。它把一次风险预测转化为带地块、时间、决策单号、任务状态和复核记录的运营链条；尚不等同于已完成多果园、多用户和长期田间验证的生产平台。")
    add_body(doc, "版本：试点运行版 2026.08　｜　核心研判和运营台账均可离线运行，不依赖外部大模型API", after=0)
    doc.add_page_break()

    add_heading(doc, "1　当前系统已经具备什么", 1)
    add_table(doc, ["能力", "实际输入/动作", "形成的业务结果"], [
        ("单地块研判", "地块编号、区域编码、采集时间、来源及A0/A1/B输入", "唯一决策单号、三级概率、R/C、复核原因和行动建议"),
        ("研判记录台账", "保存已确认的单地块结果", "可按风险、阶段和区域查询并导出"),
        ("批量任务生成", "上传带运营元数据的UTF-8 CSV", "格式校验、OOD提示及P1/P2/P3巡查队列"),
        ("巡查任务台账", "批次确认后写入任务", "责任角色、截止时间和六级状态流转"),
        ("人工复核闭环", "现场确认、证据编号、处置状态与备注", "复核记录关联地块和决策单号；不自动污染训练集"),
        ("本地持久化", "SQLite数据库", "系统重启后保留研判、批次和任务记录"),
    ], [1700, 3700, 3960])
    add_callout(doc, "关键边界", "B阶段是类型确认后的条件化诊断；视觉模型是受控背景叶片的辅助证据；系统不自动开具药名、剂量或安全间隔期；S2资源优化仍是内部规则情景。", fill="FFF4D8")

    add_heading(doc, "2　试点前的数据准备", 1)
    add_body(doc, "每一次真实采集至少登记“地块编号、果园/区域编码、采集时间、数据来源”。这些字段只用于追踪和任务管理，不进入模型。地块编号应在同一果园内稳定、唯一，避免同一地块随人员变化而更名。")
    add_table(doc, ["字段", "建议口径", "检查规则"], [
        ("地块编号", "例如 PLOT-023；使用固定编码，不用人员姓名", "必填；同一批次的地块编号+采集时间不得重复"),
        ("果园/区域编码", "例如 ORCHARD-A 或北区-1", "批量导入必填；单地块可暂填“未提供”"),
        ("采集时间", "YYYY-MM-DD HH:MM:SS", "必填；无法解析的记录不进入模型"),
        ("数据来源", "人工巡查、传感器汇总或历史补录", "用于审计，不进入模型"),
        ("模型输入", "单位与模板一致，优先使用同一仪器和调查口径", "格式异常阻断；OOD保留但强制复核"),
    ], [1900, 3900, 3560])
    add_heading(doc, "3　启动、备份与关闭", 1)
    add_heading(doc, "3.1 启动", 2)
    add_body(doc, "在项目根目录双击“启动果园运营系统.bat”（旧的“启动演示系统.bat”仍可兼容）。黑色窗口是本地服务进程，应在系统使用期间保持开启。浏览器默认访问 http://localhost:8501。若黑框闪退，在项目文件夹地址栏输入 powershell 后运行：D:\\anaconda\\python.exe -m streamlit run app\\app.py。")
    add_heading(doc, "3.2 首次使用前自检", 2)
    add_body(doc, "双击 run_self_check.bat。自检会检查28个关键文件、三阶段概率输出、含运营元数据的批量校验、SQLite研判写入、12条任务入库与状态更新以及视觉模型。出现失败时不要继续导入正式数据，应先按错误信息修复。")
    add_heading(doc, "3.3 数据备份", 2)
    add_body(doc, "运营数据库位于 outputs/operation_db/orchard_operations.sqlite3，人工复核JSONL位于 outputs/review_records。停止系统后复制这两个目录即可完成离线备份。建议每个试点工作日结束后备份一次，并按日期保存。")
    add_callout(doc, "注意", "不要在系统运行时同时用数据库编辑工具修改SQLite文件；不要把包含真实地块经营信息的数据库放入公开提交包。正式对外提供服务前还需增加账号权限、HTTPS、集中备份和访问审计。", fill="FFF4D8")

    add_heading(doc, "4　单地块研判：从采集到入库", 1)
    add_table(doc, ["步骤", "页面操作", "完成标准"], [
        ("1 对象登记", "填写地块编号、区域编码、采集日期时间与来源", "页面不再提示“尚未填写地块编号”"),
        ("2 选择阶段", "无现场数据用A0；日常监测用A1；类型确认后才用B", "阶段与实际可得信息一致"),
        ("3 填写输入", "按统一采集口径填写环境和监测变量", "单位正确；OOD提示已核实"),
        ("4 阅读结果", "分别查看三级概率、R、C和复核触发原因", "不把R与C合成总分"),
        ("5 保存记录", "在“导出记录”点击“保存到运营台账”", "出现研判记录已入库及决策单号"),
        ("6 现场复核", "需要时填写确认风险、结论、证据编号和状态", "复核记录与地块、决策单号关联"),
    ], [1300, 4600, 3560], centers={0})
    add_heading(doc, "5　批量任务：从CSV到现场派发", 1)
    add_body(doc, "进入“批量巡查任务”，下载A1或A0模板。模板的中位数/众数仅说明字段格式，必须替换为真实采集值。保存为UTF-8 CSV后上传。")
    add_table(doc, ["系统结果", "含义", "下一步"], [
        ("格式问题清单", "缺列、非法数值、未知品种、时间错误或批次重复键", "修正后重新上传；问题行不进入模型"),
        ("P1｜优先现场核查", "模型判定高风险", "默认24小时内处理，并确认对象和发生程度"),
        ("P2｜优先人工复核", "低可靠度或OOD输入", "默认48小时内补充或核实证据"),
        ("P3｜常规巡查", "未触发P1/P2规则", "默认7天内按常规流程巡查"),
    ], [2500, 3300, 3560])
    add_body(doc, "确认队列后点击“写入巡查任务台账”。任务截止时间属于当前运营配置，不是模型推断或植保规范；试点单位应根据作物、季节、人员和当地制度调整。")

    add_heading(doc, "6　巡查任务状态怎么流转", 1)
    add_table(doc, ["状态", "何时进入", "应记录的最小信息"], [
        ("待派发", "任务刚入库", "确认优先级和截止时间"),
        ("待巡查", "已指定责任角色", "责任角色，不记录个人敏感信息"),
        ("已巡查待复核", "现场采集完成", "证据编号、补测情况或异常说明"),
        ("已复核待处置", "植保审核完成", "确认风险、建议是否采纳"),
        ("已处置待回访", "管理措施已执行", "处置日期与回访安排"),
        ("已关闭", "回访完成或记录作废", "关闭原因或结果摘要"),
    ], [2200, 3300, 3860])
    add_callout(doc, "操作原则", "模型负责生成风险和复核优先级，人员负责现场确认和状态流转。未经确认的模型结果不应直接转化为药剂处方。")
    add_heading(doc, "7　试点验收清单", 1)
    add_table(doc, ["验收项", "通过标准"], [
        ("可启动", "同一台Windows电脑可启动系统并打开首页"),
        ("可录入", "真实地块元数据和A1监测数据可正常填写"),
        ("可研判", "三级概率、R、C、复核原因和建议正常显示"),
        ("可追溯", "保存后可在研判记录台账查到决策单号与地块"),
        ("可批量", "真实CSV可校验并生成P1/P2/P3队列"),
        ("可流转", "任务可指定责任角色并更新六级状态"),
        ("可复核", "人工确认与现场证据可关联决策单号"),
        ("可恢复", "备份数据库后可在同版本项目中恢复台账"),
        ("边界合规", "不输出具体药剂处方，不把内部情景写成真实收益"),
    ], [2600, 6760])

    add_heading(doc, "8　从本地试点到真实推广还缺什么", 1)
    add_body(doc, "当前改造解决了“结果无法落到地块、任务无法流转、系统重启后记录丢失”的工程问题，但数据证据仍决定推广上限。进入多果园正式部署前，应按顺序完成：")
    add_table(doc, ["优先级", "必须补齐的工作", "验收证据"], [
        ("P0", "建立跨季节、跨地区、跨品种的前瞻性采集；固定地块—时间主键", "带真实结局的独立测试集和数据字典"),
        ("P0", "在自然果园验证视觉模型，覆盖遮挡、轻症、不同设备和多病共存", "跨域混淆矩阵、最低类别Recall和失败样例库"),
        ("P1", "开展概率校准、阈值复核和梨等薄弱品种的本地再校准", "校准曲线、选择性风险和品种分层结果"),
        ("P1", "增加登录、权限、HTTPS、集中数据库、自动备份和审计日志", "安全测试、恢复演练和角色权限矩阵"),
        ("P2", "设计对照或分阶段田间评估，测量巡查工时、误报漏报和真实管理结果", "预注册方案、实际效益与置信区间"),
    ], [1000, 5000, 3360], centers={0})
    add_callout(doc, "结论", "现版本已经从“只展示模型结果”升级为“可进行单点试点的运营系统”；是否能扩大部署，必须由后续真实果园数据、外部验证和安全工程共同决定。")

    doc.core_properties.author = ""
    doc.core_properties.last_modified_by = ""
    doc.core_properties.comments = ""
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUTPUT)
    print(OUTPUT)
    return OUTPUT


if __name__ == "__main__":
    build()
