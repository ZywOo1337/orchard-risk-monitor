"""从高水平竞赛报告版式生成独立、扩充后的第六章。"""
from __future__ import annotations

import hashlib
import math
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

import make_template_report as base


ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "docs" / "智慧果园病虫害预警与精准防控决策分析_高水平竞赛报告.docx"
WORK = ROOT / "tmp" / "chapter6_standalone" / "working_chapter6.docx"
OUT = ROOT / "docs" / "第六章_分区域分时段防控与减药增效决策_独立优化版.docx"
TABLES = ROOT / "results" / "tables"
PREDICTIONS = ROOT / "results" / "predictions"
FIGURES = ROOT / "results" / "figures"
EXPECTED_HASH = "E8EE7756C63D32C2DAA8A816CCEE7C6E8A12725AF481854F0ADCE20641B4C13C"

base.FIG = FIGURES


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def clear_visible_body(doc: Document) -> None:
    """保留最终节属性与参考样式，清除原报告的全部可见正文。"""
    body = doc._element.body
    for child in list(body):
        if child.tag != qn("w:sectPr"):
            body.remove(child)


def page_break(doc: Document) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.add_run().add_break(WD_BREAK.PAGE)


def add_paragraphs(doc: Document, paragraphs: list[str]) -> None:
    for text in paragraphs:
        base.add_body(doc, text)


def add_equation(doc: Document, expression: str, number: str, note: str) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_together = True
    base.set_run(p.add_run(f"{expression}　　　（{number}）"), 11.5)
    note_paragraph = base.add_note(doc, note)
    note_paragraph.paragraph_format.keep_together = True


def fmt_pct(value: float, digits: int = 1) -> str:
    return f"{float(value) * 100:.{digits}f}%"


def add_metric_source_note(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    p.paragraph_format.line_spacing = Pt(18)
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(5)
    base.set_run(p.add_run(text), 9.5)


def build() -> Path:
    if sha256(REFERENCE) != EXPECTED_HASH:
        raise RuntimeError("参考报告已变化，请重新蒸馏版式后再生成第六章。")

    WORK.parent.mkdir(parents=True, exist_ok=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(REFERENCE, WORK)
    doc = Document(WORK)
    clear_visible_body(doc)
    base.set_styles(doc)

    section = doc.sections[0]
    section.top_margin = Cm(3.0)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(3.0)
    section.right_margin = Cm(2.0)
    section.header_distance = Cm(1.5)
    section.footer_distance = Cm(1.5)

    # 清除可能继承的页眉文字和旧页码，再按参考样式写入独立页码。
    for paragraph in section.header.paragraphs:
        for run in list(paragraph.runs):
            paragraph._p.remove(run._r)
    for paragraph in section.footer.paragraphs:
        for run in list(paragraph.runs):
            paragraph._p.remove(run._r)
    base.add_page_number(section)

    e12 = pd.read_csv(TABLES / "E12_decision_strategy.csv")
    e12t = pd.read_csv(TABLES / "E12_threshold_sensitivity.csv")
    e13 = pd.read_csv(TABLES / "E13_regional_temporal_scenarios.csv")
    detail = pd.read_csv(PREDICTIONS / "E12_decision_priority_detail.csv")

    true_high = detail["真实风险等级"].eq("高")
    pred_high = detail["A1预测"].eq("高")
    c25 = float(detail["预测可靠度C"].quantile(0.25))
    mid_uncertain = detail["A1预测"].eq("中") & (
        detail["预测可靠度C"].le(c25) | detail["高风险概率"].ge(0.30)
    )
    conflict = detail["阶段冲突"].astype(str).str.lower().eq("true")
    anomaly = detail["异常规则数"].ge(2)
    s2_mask = pred_high | mid_uncertain | conflict | anomaly

    ordered = detail.sort_values("原始索引").reset_index(drop=True)
    priorities = ordered["等权秩综合优先级"].to_numpy(float)
    top90_idx = np.argsort(-priorities)[: math.ceil(len(ordered) * 0.30)]
    top90 = np.zeros(len(ordered), dtype=bool)
    top90[top90_idx] = True
    top90_missed = ordered[ordered["真实风险等级"].eq("高") & ~top90]

    s1 = e12[e12["策略"].str.startswith("S1")].iloc[0]
    s2 = e12[e12["策略"].str.startswith("S2")].iloc[0]
    s3_30 = e12[e12["策略"].eq("S3 Top-30%")].iloc[0]

    doc.core_properties.title = "第六章 分区域、分时段防控与减药增效决策"
    doc.core_properties.subject = "智慧果园病虫害预警与精准防控决策分析"
    doc.core_properties.author = ""
    doc.core_properties.last_modified_by = ""

    base.add_heading(doc, "6 分区域、分时段防控与减药增效决策", 1)
    add_paragraphs(doc, [
        "风险识别并不自动产生正确行动。果园管理真正面对的是一类受资源约束的序贯决策：同一时段内，待核查地块多于可用植保人力；高风险漏报的代价通常高于一次额外巡查，但把所有地块都推入防控候选又会造成无差别投入。模型因而不能只回答“风险属于哪一类”，还应说明在给定人工容量、证据可靠度和区域天气窗口下，哪些对象需要先被核查、哪些对象可以延后、哪些结论必须交还人工确认。",
        "本章把第3—5章形成的预测证据转化为可审计的资源配置方案。E12实验以300个地块的A0、A1、B阶段OOF概率为基础，联合连续风险指数R、预测可靠度C、阶段冲突和异常规则，比较S0—S3六种候选组织方式；E13实验使用NASA POWER提供的洛川县2025年4月1日至9月30日共183天日尺度气象序列，构造区域—时段巡查窗口。两组分析分别回答“有限人力先看哪里”和“什么时间加密巡查”，二者没有可靠共同主键，因此只在决策流程层衔接，不在样本层强行拼接。",
        "为避免把规则情景包装成生产效果，本章沿用三层证据边界：OOF结果用于比较内部样本中的覆盖与工作量；气象序列用于描述区域巡查时机；实际减药量、损失避免和经济收益则必须由包含干预与结局的前瞻性田间数据估计。后文所有“潜在避免数”均指相对S0无差别候选基线未进入本轮候选的地块数，不等同于免施药地块数，更不等同于实测减药率。",
    ])

    base.add_heading(doc, "6.1 决策问题、证据接口与约束目标", 2)
    base.add_heading(doc, "6.1.1 从分类性能转向受约束决策", 3)
    add_paragraphs(doc, [
        "设同一轮共有n个待管理地块，人工可复核容量为B，系统需要选出候选集合S。若只按高风险概率由高到低截取Top-K，容量利用清晰，却可能忽略低可靠度、阶段冲突和输入异常；若把所有不确定样本一律纳入，安全性提高，人工负担又可能失控。更合理的表述是：在容量上限内，同时压低高风险漏报、复核成本和未处理的不确定证据。",
    ])
    add_equation(
        doc,
        "min  L(S)=cFN·NFN^H(S)+cR·|S|+cU·NU(S)，s.t. |S|≤B",
        "6-1",
        "NFN^H表示未进入候选集合的真实高风险数，NU表示未复核的冲突或低可靠度对象；cFN、cR和cU分别对应漏报、复核与不确定性成本。现有数据缺少真实成本和干预结局，三类成本尚未估计，式（6-1）用于界定决策问题，不作为已经拟合的效用函数。",
    )
    add_paragraphs(doc, [
        "在缺少成本标定的条件下，E12没有通过调权搜索制造一个表面最优的复合分数，而是采用透明规则形成可比较情景。这样的处理牺牲了一部分统计最优性，却保留了决策可解释性：每个地块为何进入候选，可追溯到高风险概率、可靠度、阶段冲突或异常规则，而不是无法复核的经验权重。",
    ])

    base.add_heading(doc, "6.1.2 五类证据及其业务含义", 3)
    base.add_table(
        doc,
        "表6-1　有限资源决策的证据接口与使用边界",
        [
            ["证据", "定义或来源", "进入决策的方式", "解释边界"],
            ["高风险概率 pH", "A1 OOF三级概率中的高风险分量", "构成高风险硬筛查与阈值敏感性", "是模型概率，不是发病率或损失比例"],
            ["风险指数 R", "由A1三级概率映射的连续风险强度", "用于区分同类样本的风险次序", "适合排序，不替代概率校准与现场阈值"],
            ["可靠度 C", "基于预测熵归一化得到，取值0—1", "低C样本提高复核优先级", "高C不保证输入有效，域外样本仍需异常门控"],
            ["阶段冲突", "A0、A1、B任意相邻阶段预测不一致", "作为强制复核证据", "冲突提示信息增量或数据问题，不直接判定风险"],
            ["异常规则数", "环境与监测数值的1.5倍IQR越界项数", "多项异常时触发复核", "当前300条样本均为0，该分支在本次E12中未实际激活"],
        ],
        widths=[2.6, 4.2, 4.1, 4.5],
        font_size=8.4,
        note="所有指标均由OOF预测或训练数据内的透明规则生成。地块ID不进入模型，真实风险等级只用于离线评价，不参与候选排序。",
    )
    add_paragraphs(doc, [
        f"本次数据中，预测可靠度C的下四分位点为{c25:.4f}，阶段冲突样本为{int(conflict.sum())}个，异常规则数大于或等于2的样本为{int(anomaly.sum())}个。异常分支没有在内部样本上贡献新增候选，并不意味着生产环境可以删除该门控；它更像一项尚未被当前数据触发的安全规则，需要在新地区、新设备和极端天气输入中继续保留并单独验证。",
    ])

    base.add_heading(doc, "6.2 S0—S3资源策略及覆盖—负担权衡", 2)
    base.add_heading(doc, "6.2.1 策略定义与可比较基线", 3)
    add_paragraphs(doc, [
        "S0将全部300个地块纳入本轮规则情景候选，用来表示不区分风险的统一管理基线；它不是推荐方案，而是测量其他策略能够缩小多少候选范围。S1仅选择A1预测为高风险的对象，代表最直接的风险筛查。S2在S1基础上吸收三类补充证据：低可靠度或高风险概率接近阈值的中风险样本、A0/A1/B阶段冲突样本以及多项异常规则样本。S3则在人工容量预先锁定为10%、20%或30%时，按综合优先级取Top-K。",
        "S3综合优先级由风险指数秩、高风险概率秩、低可靠度秩、阶段冲突和异常规则归一化五部分等权平均。百分位秩消除了量纲差异，也避免某个连续变量因数值范围大而支配结果；其代价是“风险强度”和“证据不确定性”被赋予相同地位。该分数适合展示容量情景，不应被理解为经过真实成本标定的最优效用。",
    ])
    add_equation(
        doc,
        "Qi=[rank(Ri)+rank(pHi)+rank(1−Ci)+I(conflicti)+Ai/Amax]/5",
        "6-2",
        "Qi为地块i的等权秩综合优先级；Ai为异常规则数。当Amax为0时，程序以1作为分母保护，异常项对全部样本贡献0。",
    )
    base.add_figure(doc, "fig_decision_strategy.png", "图6-1　S0—S3人工候选规模、高风险覆盖与漏报权衡", 15.3)

    strategy_rows = [["策略", "候选数", "覆盖率", "漏报", "复核率", "潜在避免数"]]
    for _, row in e12.iterrows():
        strategy_rows.append([
            str(row["策略"]),
            f"{int(row['候选地块数'])}",
            fmt_pct(row["高风险覆盖率"]),
            f"{int(row['高风险漏报数'])}",
            fmt_pct(row["人工复核率"]),
            f"{int(row['潜在避免非必要干预数'])}",
        ])
    base.add_table(
        doc,
        "表6-2　有限资源决策策略的内部OOF情景比较",
        strategy_rows,
        widths=[4.1, 1.7, 2.0, 1.5, 1.8, 2.3],
        font_size=8.5,
        note="覆盖率以67个真实高风险样本为分母。潜在避免数为300减去候选数，仅表示相对S0未进入本轮规则候选的地块数。",
    )

    base.add_heading(doc, "6.2.2 零漏报的边际成本与容量选择", 3)
    add_paragraphs(doc, [
        f"S1以{int(s1['候选地块数'])}个候选覆盖{fmt_pct(s1['高风险覆盖率'])}的高风险，人工复核率为{fmt_pct(s1['人工复核率'])}，漏报1个。内部OOF结果中，66个S1候选均为真实高风险，说明高风险概率在当前规则化样本上具有很高筛选效率；但这仍是同一数据集上的OOF证据，不能据此假定未来场景也不存在假阳性。",
        f"S2将候选数扩大到{int(s2['候选地块数'])}个，覆盖全部67个高风险，并使{int(s2['潜在避免非必要干预数'])}个地块不进入本轮候选。相对S1新增的43个复核对象中，42个属于中低风险，1个是S1遗漏的真实高风险。换言之，在当前样本上，为把内部漏报从1降到0，需要额外复核43个地块。这个边际代价揭示了安全性与工作量之间的真实张力：S2适合“高风险零漏报优先”的竞赛情景，却不能脱离当地人力成本直接宣称经济最优。",
        f"S2的新增候选并非来自不可解释的模型叠加。A1高风险提供66个基础候选；低可靠度或近阈值中风险条件命中{int(mid_uncertain.sum())}个，阶段冲突命中{int(conflict.sum())}个，两类规则存在重叠，合并后形成109个对象。由此可以逐项复核候选来源，也能在生产中记录每条规则的命中率、真阳性率和人工耗时，逐步为式（6-1）的成本参数提供数据。",
    ])

    base.add_heading(doc, "6.2.3 S3排序缺陷与安全修正", 3)
    min_ph = float(top90_missed["高风险概率"].min())
    min_r = float(top90_missed["风险指数R"].min())
    min_c = float(top90_missed["预测可靠度C"].min())
    add_paragraphs(doc, [
        f"在容量硬约束下，S3 Top-30%选择90个地块，覆盖{fmt_pct(s3_30['高风险覆盖率'])}高风险并漏报4个。逐样本审计显示，这4个样本并非边界模糊对象：A0、A1和B均一致预测为高风险，高风险概率不低于{min_ph:.6f}，风险指数R不低于{min_r:.4f}，可靠度C不低于{min_c:.6f}，且没有阶段冲突和异常规则。它们之所以被挤出Top-30%，正是因为等权分数同时奖励低可靠度和冲突，部分不确定中低风险样本获得了更高综合优先级。",
        "这一现象说明，单一加权总分会把两个性质不同的问题混在一起：高风险对象需要被保护性纳入，不确定对象需要被诊断性复核。部署时宜采用词典序或双层队列，而非继续微调等权权重。系统可先建立高风险硬约束层H，再在剩余容量中按Q选择不确定、冲突和异常对象。该修正是基于E12误差审计提出的部署建议，尚未作为新策略重新计算田间效果。",
    ])
    add_equation(
        doc,
        "SB=H ∪ Top(B−|H|){Qi : i∉H}，B≥|H|",
        "6-3",
        "H可由A1高风险预测或经本地验证的安全阈值定义。当B小于|H|时，系统应明确报告容量不足，不能继续承诺零漏报；此时只能在高风险层内排序并请求临时增援。",
    )

    base.add_heading(doc, "6.3 阈值敏感性与行动分层", 2)
    base.add_heading(doc, "6.3.1 概率阈值的内部敏感性", 3)
    add_paragraphs(doc, [
        "概率阈值不是一个脱离业务代价的固定常数。阈值降低会扩大候选范围，通常减少高风险漏报；阈值升高能够节省人工，却可能把边界高风险留在候选集之外。E12在0.30—0.70之间给出五个离散情景，用同一组OOF概率观察覆盖与工作量的变化，目的在于暴露阈值选择的后果，而不是从五个点中挑选一个永久最优值。",
    ])
    base.add_figure(doc, "fig_threshold_tradeoff.png", "图6-2　高风险概率阈值、召回率与人工负担的敏感性", 15.1)
    threshold_rows = [["阈值", "候选数", "高风险Recall", "漏报", "人工负担", "潜在避免数"]]
    for _, row in e12t.iterrows():
        threshold_rows.append([
            f"{float(row['高风险概率阈值']):.2f}",
            f"{int(row['候选数'])}",
            fmt_pct(row["高风险Recall"]),
            f"{int(row['高风险漏报数'])}",
            fmt_pct(row["人工负担"]),
            f"{int(row['潜在避免非必要干预数'])}",
        ])
    base.add_table(
        doc,
        "表6-3　高风险概率阈值敏感性结果",
        threshold_rows,
        widths=[1.6, 1.8, 2.7, 1.5, 2.1, 2.5],
        font_size=8.7,
        note="所有Recall均为当前300条主数据的OOF内部结果。阈值只决定进入人工核查的概率候选，不构成施药阈值。",
    )
    add_paragraphs(doc, [
        "阈值0.30和0.40均覆盖全部67个高风险，候选数分别为73和69；在当前样本中，0.40相对0.30少复核4个地块而没有增加漏报。阈值提高至0.50后，候选数降为66并漏报1个；0.50与0.60结果完全相同，表明两点之间没有样本跨越候选边界。阈值0.70只比0.60少4个候选，却把漏报从1个扩大到5个。由此可见，人工负担的变化并不连续对应风险损失，阈值0.40附近在当前内部数据上呈现较明显的折点。",
        "这个折点不能直接外推到下一年度。概率校准、类别先验、监测频率和品种结构改变后，同一数值阈值可能对应完全不同的召回率。上线阈值应以滚动时间窗重新校准，并同时报告高风险Recall、每百地块复核数、漏报数及其置信区间；当样本量不足或分布漂移显著时，优先采用较保守的阈值并扩大人工复核。",
    ])

    base.add_heading(doc, "6.3.2 风险等级到现场行动的转译", 3)
    base.add_table(
        doc,
        "表6-4　风险—复核—行动分层及安全边界",
        [
            ["层级", "系统含义", "建议响应", "优先措施", "禁止越界"],
            ["低风险", "当前证据未显示紧迫风险", "维持常规巡查", "清园、健康栽培、记录环境变化", "不得据此认定绝对无风险或取消全部监测"],
            ["中风险", "证据接近边界或环境窗口上升", "缩短巡查周期，原则上3日内复核", "定点取样、改善通风透光、农业/物理/生物措施", "不得仅凭概率自动施药"],
            ["高风险", "模型或联合规则提示优先核查", "24—48小时内现场复核", "确认对象、发生程度和当地防治指标后组织处置", "不得绕过病虫确认、许可标签和安全间隔要求"],
            ["冲突/异常", "阶段预测不一致或输入超出已知范围", "强制人工复核，不自动降级", "复查传感器、抽样方法、单位和原始记录", "不得用高置信度覆盖输入异常"],
        ],
        widths=[2.0, 3.6, 3.0, 4.0, 3.5],
        font_size=8.0,
        note="本系统只给出风险与核查优先级，不输出具体药名、浓度、剂量和安全间隔期。化学防治必须服从当地防治指标、登记许可和专业人员判断。",
    )
    add_paragraphs(doc, [
        "这种转译把概率模型嵌入综合有害生物管理逻辑：低风险并非“永不处理”，而是维持监测；中风险强调缩短证据更新周期；高风险获得更快的现场确认；冲突和异常则进入拒绝自动化的安全通道。阈值的作用是组织信息获取顺序，而不是替代植保人员完成对象识别和防治决策。",
    ])

    base.add_heading(doc, "6.4 洛川区域—时段真实气象情景", 2)
    base.add_heading(doc, "6.4.1 数据定位与窗口构造", 3)
    add_paragraphs(doc, [
        "区域巡查窗口采用NASA POWER Daily API的日尺度格点数据，空间定位为陕西省延安市洛川县，时间范围为2025年4月1日至9月30日。变量包括日均/最高/最低温、相对湿度、校正降水、2米风速、地表太阳辐射和表层土壤湿润度。项目将连续3日高湿、3日累计降雨、高温、低光和风速异常转换为可解释的环境窗口，并按月汇总连续高湿、连续降雨和复合高风险窗口天数。",
        "这里的气象数据承担“何时加密巡查”的外部情景角色，而不是“模型在洛川准确率多少”的外部验证角色。主表没有日期、地区和经纬度，无法把183天序列与300条地块记录逐行对齐；任何强行拼接都会引入不可审计的伪时空关系。系统因此只允许区域窗口改变巡查频率，不允许它改写某个地块的真实风险标签。",
    ])
    base.add_figure(doc, "fig_regional_scenario.png", "图6-3　洛川2025年生长季日尺度环境窗口及月度构成", 15.3)

    regional_rows = [["月份", "主要环境状态", "优先级", "月均湿度", "月累计降水", "高风险窗口"]]
    for _, row in e13.iterrows():
        regional_rows.append([
            str(row["时段"])[5:] + "月",
            str(row["环境状态"]),
            str(row["巡查优先级"]),
            f"{float(row['月均相对湿度_%']):.1f}%",
            f"{float(row['月累计降水_mm']):.2f} mm",
            f"{int(row['高风险窗口天数'])}天",
        ])
    base.add_table(
        doc,
        "表6-5　洛川2025年4—9月区域—时段巡查情景",
        regional_rows,
        widths=[1.4, 5.2, 1.7, 2.3, 2.7, 2.2],
        font_size=8.1,
        note="POWER为格点气象产品，月度状态属于环境情景适配分析。窗口计数不是病害发生天数，也不是带标签的外部准确率。",
    )

    base.add_heading(doc, "6.4.2 季节演化及管理含义", 3)
    add_paragraphs(doc, [
        "4—5月以低光、风速异常和阶段性降雨为主，巡查优先级为中；6月后连续降雨窗口增多，巡查优先级转为高。7—9月月累计降水分别为163.41、166.75和170.50 mm，高风险窗口天数由6天增至9天和16天。9月月均温已降至16.70 ℃，却出现全季最多的高风险窗口，说明当前规则识别到的风险并非由高温单独驱动，而更接近持续高湿、降雨和低光的复合暴露。",
        "这一变化对资源排班的意义比对地块标签的意义更明确。6—9月应提前预留巡查容量，优先检查排水不畅、通风透光不足以及近期病株或虫口密度上升的地块；区域窗口回落时，可将部分资源转向例行监测和数据补采。对于没有地块级气象传感器的场景，POWER可作为区域背景信号，但现场微气候、坡向、冠层结构和灌溉差异仍需通过地块调查补足。",
    ])

    base.add_heading(doc, "6.4.3 区域窗口与地块风险的二维联动", 3)
    base.add_table(
        doc,
        "表6-6　区域气象窗口与地块风险的二维巡查规则",
        [
            ["区域窗口", "低风险地块", "中风险地块", "高风险/冲突地块"],
            ["低", "常规巡查，保持基础记录", "按既定周期复核", "仍执行高风险快速复核，不因区域平稳而降级"],
            ["中", "关注排水、低光和监测变化", "3日内复核并补充取样", "24—48小时内复核，检查环境与病虫证据一致性"],
            ["高", "适度加密抽查，识别早期转折", "列入当期重点巡查，优先绿色防控", "进入保护性优先队列，必要时申请临时扩容"],
        ],
        widths=[2.2, 4.3, 4.2, 5.0],
        font_size=8.3,
        note="二维规则只改变巡查优先级和响应时间。具体防治对象、是否达到防治指标及措施类型仍以现场确认和当地规范为准。",
    )
    add_paragraphs(doc, [
        "二维联动避免了两种常见误用：区域天气平稳时，高风险地块不会被天气均值“稀释”；区域窗口升高时，低风险地块也不会被自动改判为高风险。前者保护个体风险信号，后者防止区域背景被误写为地块诊断。",
    ])

    base.add_heading(doc, "6.5 人机协同部署、监测与反馈闭环", 2)
    base.add_heading(doc, "6.5.1 运行链路与责任分配", 3)
    add_paragraphs(doc, [
        "可落地的决策系统需要把“模型何时运行”和“谁对行动负责”写入流程。区域端每日更新气象窗口，形成巡查容量建议；地块端在缺少现场监测时由A0完成环境初筛，病株数和虫口密度到达后由A1更新风险；候选组织层先执行高风险硬约束，再在剩余容量中吸收低可靠度、阶段冲突和异常对象；植保人员完成现场复核后，才进入农业、物理、生物或必要化学措施的选择。",
        "模型负责排序和暴露不确定性，人工负责确认对象、核验防治指标并承担最终处置决策。系统必须保存每次入选规则、预测版本、概率、R、C、冲突状态、复核人、复核时间、实际措施和复查结果。没有这条审计链，后续无法判断策略节省的是无效巡查、无差别候选还是实际用药，也无法区分模型错误、数据错误和执行偏差。",
    ])

    base.add_heading(doc, "6.5.2 上线监测指标与失效条件", 3)
    base.add_table(
        doc,
        "表6-7　决策策略上线后的监测面板与触发动作",
        [
            ["监测维度", "核心指标", "失效信号", "触发动作"],
            ["安全覆盖", "高风险Recall、漏报数、冲突未复核数", "漏报持续上升或容量不足导致高风险出队", "降低阈值、启用高风险硬约束、申请临时扩容"],
            ["工作负担", "每百地块候选数、平均复核时长", "候选率长期超出排班能力", "分离必查层与排序层，调整巡查频率而非隐性丢弃"],
            ["概率质量", "Log Loss、Brier、校准曲线", "高置信度错误增加或阈值折点迁移", "滚动校准并冻结旧版本用于对照"],
            ["输入漂移", "缺失率、越界率、品种/地区分布", "新地区、新传感器或异常值集中出现", "进入保守模式，扩大人工复核并补采数据"],
            ["行动结局", "措施类型、复查风险、病虫损失、商品果率", "模型建议与结局长期脱节", "开展原因审计，重新估计成本函数与策略规则"],
        ],
        widths=[2.2, 4.1, 4.5, 4.7],
        font_size=8.1,
        note="监测应按时间、地区、品种和生育期分层。只有总体平均值而无分层结果，容易掩盖局部失效。",
    )
    add_paragraphs(doc, [
        "当出现三类情况时，系统应主动降级：输入缺失或单位无法确认；样本超出训练分布且异常门控触发；人工容量低于高风险硬约束层规模。降级不等于停止服务，而是从自动排序切换为保守提示，明确告知证据不足、扩大人工检查，并保留所有被拒绝自动化的原因。",
    ])

    base.add_heading(doc, "6.5.3 反馈数据的最小采集单元", 3)
    add_paragraphs(doc, [
        "后续数据采集应以“地块—日期—一次管理事件”为最小单元。除现有环境和监测字段外，还需记录地区与经纬度、果园与地块层级、物候期、调查面积与方法、病虫名称和发生程度、是否达到当地防治指标、实际措施、投入品有效成分与用量、作业面积、人工和材料成本、复查时间、病虫损失及商品果率。上述字段不是为了无节制扩充特征，而是为成本标定、因果评估和责任追踪提供必要条件。",
        "反馈更新应采用时间切分或前瞻性验证，避免把同一地块后续记录随机分散到训练与测试两端。对于多地块同属一个果园的情形，还应按果园分组切分，防止相似管理制度和微环境造成隐性信息泄漏。",
    ])

    base.add_heading(doc, "6.6 减药增效的证据边界与前瞻性验证", 2)
    base.add_heading(doc, "6.6.1 当前结论能够支持什么", 3)
    add_paragraphs(doc, [
        "现有实验能够支持三项有限但可复核的结论。其一，在当前300条主数据的OOF情景中，风险概率、可靠度和阶段冲突可以把全部地块压缩为不同规模的人工候选集合；其二，S2以36.3%的候选规模覆盖全部67个高风险，S3 Top-30%以30.0%的候选规模覆盖94.0%高风险，展示了覆盖—负担权衡；其三，洛川183天气象序列能够形成可解释的月度巡查窗口，为6—9月资源预排提供依据。",
        "这些证据不能证明实际用药减少191个地块次，也不能证明经济收益、病虫损失下降或环境效益。主表没有施药对象、有效成分、剂量、面积、作业时间、成本和干预后结局；E12也没有随机或准实验对照。将“未进入规则候选”直接改写为“免施药”会跨越从信息筛查到实际行动的多重环节，属于证据过度延伸。",
    ])

    base.add_heading(doc, "6.6.2 田间试验设计与评价指标", 3)
    add_paragraphs(doc, [
        "真实减药增效应采用前瞻性地块—时间序列。条件允许时，可在果园层面进行分层随机，将常规管理与策略辅助管理并行比较；若一次性随机化影响生产组织，可采用阶梯楔形设计，使不同果园按预定顺序切换到策略组。无法随机时，至少应利用基线风险、品种、物候期、历史管理和区域天气进行匹配，并明确剩余混杂。",
        "主要安全结局应是高风险控制效果的非劣性，例如高风险病虫损失、复查时风险升级率和商品果率；主要投入结局可包括每公顷用药次数、有效成分强度、人工巡查时长、材料成本和总防控成本。只有在安全结局不劣于常规管理的前提下，投入下降才可解释为“减药增效”，否则只是把成本转移为未控制风险。",
    ])
    add_equation(
        doc,
        "ΔAI=mean(AIcontrol)−mean(AIstrategy)，并检验 Lossstrategy−Losscontrol≤δ",
        "6-4",
        "AI表示单位面积有效成分投入强度，Loss表示预先定义的病虫损失指标，δ为事先注册的非劣界值。当前项目没有估计ΔAI、Loss或δ，式（6-4）给出未来田间验证的目标量。",
    )
    add_paragraphs(doc, [
        "报告应同时公布执行偏差：模型建议是否被人工采纳、未采纳原因、措施是否按计划完成以及复查是否按期发生。意向性分析用于评估策略分配的整体效果，符合方案分析用于解释实际执行后的潜在效应；两者并列能够避免只保留“成功执行”的地块而夸大收益。",
    ])

    base.add_heading(doc, "6.7 本章小结", 2)
    add_paragraphs(doc, [
        "本章完成了从风险预测到资源决策的关键转换。E12表明，候选集合的组织方式决定了高风险覆盖与人工负担：S1效率高但存在1个内部漏报，S2通过43个增量复核换取内部零漏报，S3适合固定容量情景却暴露出等权总分可能挤出“确定性高风险”的结构性缺陷。基于逐样本审计，部署方案应从单层Top-K升级为“高风险硬约束层+剩余容量不确定性排序层”，并在容量不足时显式报警。",
        "E13进一步把决策从地块维度扩展到时间维度。洛川气象情景显示，6—9月持续湿润和降雨窗口增多，巡查资源应前置配置；区域窗口只调节巡查频率，不改写地块标签。整个方案的价值在于缩小无差别候选、明确复核顺序并保留决策证据链。真实减药率和经济收益仍需以地块—时间管理事件为单位，通过前瞻性对照和安全结局非劣性检验获得。",
    ])

    base.add_heading(doc, "本章数据与结果说明", 2)
    add_metric_source_note(
        doc,
        "E12结果来源：E12_decision_strategy.csv、E12_threshold_sensitivity.csv、E12_decision_priority_detail.csv；E13结果来源：NASA POWER Daily API洛川县2025年4—9月183天数据及E13_regional_temporal_scenarios.csv。图6-1至图6-3均由上述本地结果文件生成。",
    )
    add_metric_source_note(
        doc,
        "数据定位：NASA POWER序列仅用于区域—时段真实气象情景适配，不作为主模型带标签外部准确率验证；所有策略覆盖与漏报指标均为当前主数据的OOF内部评价。",
    )

    base.enforce_black(doc)
    doc.save(OUT)

    if sha256(REFERENCE) != EXPECTED_HASH:
        raise RuntimeError("生成过程意外修改了参考报告。")
    return OUT


if __name__ == "__main__":
    print(build())
