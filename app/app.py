from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from config import RISK_ORDER
from competition_experiments import STAGES, reliability, risk_index
from decision_engine import make_decision
from image_auxiliary import (
    load_auxiliary_bundle,
    load_mobilenet_bundle,
    predict_leaf_image,
    predict_leaf_image_mobilenet,
)
from review_store import append_review_record, load_review_records
from batch_workflow import build_patrol_queue, make_import_template, validate_batch_input
from decision_audit import SYSTEM_VERSION, make_batch_ticket, make_decision_ticket
from operation_store import (
    RESPONSIBLE_ROLES,
    TASK_STATUSES,
    initialize_operation_db,
    load_decision_records,
    load_operation_summary,
    load_patrol_tasks,
    save_decision_record,
    save_patrol_batch,
    update_decision_status,
    update_patrol_task,
)


st.set_page_config(page_title="果盾智防｜智慧果园风险管控", page_icon="🌿", layout="wide", initial_sidebar_state="expanded")
st.markdown("""
<style>
:root { --ink:#102A43; --muted:#627D98; --green:#176B52; --green-soft:#E7F4ED; --line:#D9E2EC; --paper:#F7FAF8; }
html, body, [class*="css"] { font-family:"Microsoft YaHei","Noto Sans CJK SC",sans-serif; }
.stApp { background:var(--paper); color:var(--ink); }
[data-testid="stHeader"] { background:rgba(247,250,248,.86); }
[data-testid="stSidebar"] { background:linear-gradient(180deg,#0D3B36 0%,#145C49 54%,#0F3F43 100%); border-right:0; }
[data-testid="stSidebar"] * { color:#F4FBF7 !important; }
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] { color:#C5DBD0 !important; }
[data-testid="stSidebar"] [data-testid="stRadio"] label { padding:8px 10px; margin:2px 0; border-radius:9px; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover { background:rgba(255,255,255,.10); }
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) { background:rgba(255,255,255,.15); font-weight:700; }
[data-testid="stMainBlockContainer"] { max-width:1450px; padding-top:2.15rem; padding-bottom:3rem; }
h1,h2,h3,h4,p { color:var(--ink); } h1 { letter-spacing:-.7px; } h2 { font-size:1.45rem !important; margin-top:.1rem !important; }
[data-testid="stMetric"] { background:#fff; border:1px solid var(--line); border-radius:14px; padding:15px 16px 13px; box-shadow:0 5px 16px rgba(24,55,79,.045); }
[data-testid="stMetric"] label { color:var(--muted) !important; font-size:.85rem !important; }
[data-testid="stMetricValue"] { color:var(--ink) !important; font-weight:700; }
.hero { position:relative; overflow:hidden; padding:31px 34px; margin:0 0 22px; border-radius:20px; background:linear-gradient(118deg,#0E3A37 0%,#176B52 55%,#237C67 100%); box-shadow:0 18px 35px rgba(17,74,59,.18); }
.hero:after { content:""; position:absolute; width:350px; height:350px; border:1px solid rgba(255,255,255,.16); border-radius:50%; top:-220px; right:55px; box-shadow:0 0 0 45px rgba(255,255,255,.04),0 0 0 90px rgba(255,255,255,.025); }
.hero-kicker { position:relative; z-index:1; color:#A9E2C8; font-weight:700; font-size:.86rem; letter-spacing:.13em; }
.hero h1 { position:relative; z-index:1; margin:7px 0 9px; font-size:2.2rem; color:#fff !important; }
.hero p { position:relative; z-index:1; margin:0; color:#E2F2EA !important; font-size:1.03rem; }
.surface { background:#fff; border:1px solid var(--line); border-radius:16px; padding:18px 20px; box-shadow:0 5px 18px rgba(24,55,79,.035); }
.eyebrow { color:var(--green); font-size:.83rem; font-weight:700; letter-spacing:.10em; }.section-note { color:var(--muted); font-size:.93rem; margin-top:-6px; margin-bottom:15px; }
.feature-card { background:#fff; border:1px solid var(--line); border-radius:15px; padding:18px; height:100%; }.feature-card h3 { margin:.1rem 0 .45rem; }.feature-card p,.small-muted { color:var(--muted); font-size:.9rem; line-height:1.65; margin:0; }
.step { display:flex; align-items:flex-start; gap:10px; padding:13px 0; border-bottom:1px solid #EDF2F0; }.step:last-child { border-bottom:none; }.step-no { flex:0 0 28px; height:28px; line-height:28px; text-align:center; border-radius:50%; background:var(--green-soft); color:var(--green); font-weight:700; font-size:.84rem; }.step strong { color:var(--ink); display:block; margin-bottom:2px; }.step span { color:var(--muted); font-size:.88rem; line-height:1.55; }
.status-pill { display:inline-block; border-radius:999px; padding:5px 10px; margin-right:6px; font-size:.79rem; font-weight:700; }.pill-green { background:#E3F5EB; color:#176B52; }.pill-gold { background:#FFF4D8; color:#8D5B00; }.pill-red { background:#FBE8E7; color:#A63B3B; }.pill-blue { background:#E6F2F5; color:#0B6674; }
.result-banner { border-radius:15px; padding:18px 20px; margin:9px 0 14px; background:linear-gradient(100deg,#F0F8F3,#FFF); border:1px solid #CFE5D8; }.result-banner h3 { margin:0 0 5px; }.result-banner p { color:var(--muted); margin:0; }
.action-card { border-left:4px solid var(--green); background:#FAFDFC; border-radius:0 12px 12px 0; padding:14px 16px; margin-bottom:10px; }.action-card.warning { border-left-color:#C98719; background:#FFFCF4; }.action-card.danger { border-left-color:#BF4B4B; background:#FFF9F8; }.action-card strong { color:var(--ink); display:block; margin-bottom:3px; }.action-card span { color:var(--muted); font-size:.9rem; line-height:1.55; }
.formula { font-family:Georgia,"Times New Roman",serif; font-size:1.15rem; color:#124E43; background:#EFF7F2; border-radius:10px; padding:11px 13px; text-align:center; margin-top:8px; }
.note { background:#FFF8E7; border-left:4px solid #D99B20; border-radius:8px; padding:12px 16px; }.source { color:var(--muted); font-size:13px; }.footer { color:#7B8B9B; font-size:.78rem; border-top:1px solid var(--line); margin-top:30px; padding-top:15px; }
.lead-callout { background:linear-gradient(102deg,#EAF7F0,#FFFFFF); border:1px solid #C8E3D4; border-radius:16px; padding:18px 20px; }.lead-callout h3 { margin:0 0 7px; }.lead-callout p { color:var(--muted); margin:0; line-height:1.65; }.ticket { background:#F3F8F5; border:1px dashed #96C8AD; border-radius:10px; padding:10px 12px; color:#176B52; font-weight:700; font-size:.9rem; }
[data-testid="stTabs"] [data-baseweb="tab-list"] { gap:8px; } [data-testid="stTabs"] button { border-radius:8px 8px 0 0; padding:8px 13px; } [data-testid="stDownloadButton"] button,[data-testid="stButton"] button { border-radius:9px; font-weight:600; }
</style>
""", unsafe_allow_html=True)


def hero(title: str, subtitle: str, kicker: str = "果盾智防 · 风险管控工作台") -> None:
    st.markdown(
        f'<div class="hero"><div class="hero-kicker">{kicker}</div><h1>{title}</h1><p>{subtitle}</p></div>',
        unsafe_allow_html=True,
    )


def page_intro(title: str, note: str, eyebrow: str = "DECISION SUPPORT") -> None:
    st.markdown(
        f'<div class="eyebrow">{eyebrow}</div><h2>{title}</h2><div class="section-note">{note}</div>',
        unsafe_allow_html=True,
    )


def pill(text: str, tone: str = "green") -> str:
    return f'<span class="status-pill pill-{tone}">{text}</span>'


def risk_tone(risk: str) -> str:
    return {"低": "green", "中": "gold", "高": "red"}.get(risk, "blue")


def risk_color(risk: str) -> str:
    return {"低": "#2F9E72", "中": "#D59C27", "高": "#C74E4E"}.get(risk, "#0B7285")


def footer() -> None:
    st.markdown(
        '<div class="footer">果盾智防仅提供辅助决策：不替代田间调查、实验室鉴定和当地植保机构意见；系统不输出具体药名、剂量或安全间隔期。</div>',
        unsafe_allow_html=True,
    )


@st.cache_data
def load_data():
    raw = pd.read_csv(ROOT / "data" / "processed" / "主数据_UTF8.csv", encoding="utf-8-sig", dtype={"病虫害类型": str})
    pa = pd.read_csv(ROOT / "data" / "processed" / "模型A_全样本风险概率.csv", encoding="utf-8-sig")
    pb = pd.read_csv(ROOT / "data" / "processed" / "模型B_全样本风险概率.csv", encoding="utf-8-sig")
    anomalies = pd.read_csv(ROOT / "outputs" / "tables" / "异常地块清单.csv", encoding="utf-8-sig")
    decisions = pd.read_csv(ROOT / "data" / "processed" / "精准防控建议.csv", encoding="utf-8-sig")
    scenario = pd.read_csv(ROOT / "outputs" / "tables" / "减药增效情景指标.csv", encoding="utf-8-sig")
    knowledge = pd.read_csv(ROOT / "data" / "external" / "pest_control_knowledge_base.csv", encoding="utf-8-sig")
    comparison = pd.read_csv(ROOT / "outputs" / "tables" / "双模型性能对比.csv", encoding="utf-8-sig")
    metadata = json.loads((ROOT / "models" / "model_metadata.json").read_text(encoding="utf-8"))
    return raw, pa, pb, anomalies, decisions, scenario, knowledge, comparison, metadata


@st.cache_data(show_spinner=False)
def load_data_governance():
    dictionary = pd.read_csv(ROOT / "data" / "data_dictionary" / "主数据字段字典.csv", encoding="utf-8-sig")
    quality = pd.read_csv(ROOT / "outputs" / "tables" / "数据质量_概览.csv", encoding="utf-8-sig")
    field_audit = pd.read_csv(ROOT / "outputs" / "tables" / "数据质量_字段审查.csv", encoding="utf-8-sig")
    catalog = json.loads((ROOT / "data" / "metadata" / "数据资产目录.json").read_text(encoding="utf-8"))
    return dictionary, quality, field_audit, catalog


@st.cache_resource
def load_models():
    return (
        joblib.load(ROOT / "models" / "competition_A0_deployment_model.pkl"),
        joblib.load(ROOT / "models" / "competition_A1_deployment_model.pkl"),
        joblib.load(ROOT / "models" / "competition_B_deployment_model.pkl"),
    )


@st.cache_resource
def load_leaf_model():
    mobile = ROOT / "models" / "apple_leaf_mobilenet_v3_small.pth"
    return load_mobilenet_bundle(mobile) if mobile.exists() else load_auxiliary_bundle()


@st.cache_data
def load_experiment_results():
    tables = ROOT / "results" / "tables"
    predictions = ROOT / "results" / "predictions"
    return {
        "oof_A0": pd.read_csv(predictions / "oof_predictions_A0.csv"),
        "oof_A1": pd.read_csv(predictions / "oof_predictions_A1.csv"),
        "oof_B": pd.read_csv(predictions / "oof_predictions_B.csv"),
        "stage": pd.read_csv(tables / "E1_stage_increment.csv"),
        "models": pd.read_csv(tables / "E2_model_comparison.csv"),
        "features": pd.read_csv(tables / "E3_feature_ablation.csv"),
        "selective": pd.read_csv(tables / "E6_selective_prediction.csv"),
        "leave_variety": pd.read_csv(tables / "E8_leave_one_variety.csv"),
        "permutation": pd.read_csv(tables / "E9_permutation_test.csv"),
        "importance": pd.read_csv(tables / "E10_global_feature_importance.csv"),
        "strategy": pd.read_csv(tables / "E12_decision_strategy.csv"),
        "threshold": pd.read_csv(tables / "E12_threshold_sensitivity.csv"),
        "weather": pd.read_csv(tables / "E13_regional_temporal_scenarios.csv"),
        "visual": pd.read_csv(tables / "E11_visual_model_comparison.csv"),
    }


raw, pred_a, pred_b, anomalies, decisions, scenario, knowledge, comparison, metadata = load_data()
model_a0, model_a1, model_b = load_models()
experiments = load_experiment_results()
operation_db_path = initialize_operation_db()

NAV_GROUPS = {
    "日常运营": ["运营驾驶舱", "单地块研判", "研判记录台账", "批量巡查任务", "巡查任务台账", "人工复核闭环"],
    "模型与数据治理": ["模型分析驾驶舱", "数据治理与资产卡", "可信性验证", "异常地块清单"],
    "辅助证据与策略": ["叶片辅助识别", "资源优化情景", "绿色防控知识", "区域气象情景"],
}

SINGLE_INPUT_KEYS = {
    "果树品种": "op2_single_variety", "平均气温": "op2_single_temp", "相对湿度": "op2_single_humidity",
    "降水量": "op2_single_rain", "日照时数": "op2_single_sun", "土壤湿度": "op2_single_soil",
    "风速": "op2_single_wind", "近7天病株数": "op2_single_disease", "近7天虫口密度": "op2_single_insects",
    "近30天用药次数": "op2_single_sprays", "病虫害类型": "op2_single_pest",
}


def initialise_single_input_defaults(reference: pd.DataFrame) -> None:
    """初始化单地块研判的模型输入与运营元数据。"""
    input_schema_version = "2026.08.13-operational-v2"
    if st.session_state.get("single_input_schema") != input_schema_version:
        for key in [*SINGLE_INPUT_KEYS.values(), "op2_single_mode"]:
            st.session_state.pop(key, None)
        st.session_state["single_input_schema"] = input_schema_version
    st.session_state.setdefault("single_plot_id", "")
    st.session_state.setdefault("single_orchard_code", "")
    st.session_state.setdefault("single_input_source", "人工巡查")


initialise_single_input_defaults(raw)

with st.sidebar:
    st.markdown("## 果盾智防")
    st.caption("智慧果园病虫害风险管控系统")
    st.markdown("---")
    nav_group = st.selectbox("功能分区", list(NAV_GROUPS), key="nav_group")
    available_pages = NAV_GROUPS[nav_group]
    if st.session_state.get("nav_page") not in available_pages:
        st.session_state["nav_page"] = available_pages[0]
    page = st.radio("功能导航", available_pages, key="nav_page", label_visibility="collapsed")
    st.markdown("---")
    st.markdown("**可信部署原则**")
    st.caption("A0 初筛 → A1 更新 → B 确认后诊断")
    st.caption("风险强度 R、可靠度 C 与人工复核分别呈现")
    st.caption(f"当前版本：{SYSTEM_VERSION}")


if page == "运营驾驶舱":
    hero("果园运营驾驶舱", "围绕真实地块形成“采集—研判—派发—巡查—复核—回访”的日常工作闭环。", "PILOT OPERATIONS · 本地可追溯")
    summary = load_operation_summary()
    page_intro("今日运营概况", "数据来自本地 SQLite 运营台账；系统重启后仍可追溯，不与训练数据自动混合。", "LIVE OPERATIONS")
    metrics = st.columns(5)
    metrics[0].metric("累计研判记录", summary["研判记录"])
    metrics[1].metric("未关闭巡查任务", summary["未关闭任务"])
    metrics[2].metric("P1 优先任务", summary["P1待办"])
    metrics[3].metric("待人工复核", summary["待人工复核"])
    metrics[4].metric("已逾期任务", summary["逾期任务"])
    st.markdown("<br>", unsafe_allow_html=True)
    left, right = st.columns([1.25, .75], gap="large")
    with left:
        page_intro("运营任务闭环", "模型输出只有进入任务台账并由现场人员回填状态，才构成可执行的管理流程。", "WORKFLOW")
        st.markdown('<div class="surface"><div class="step"><div class="step-no">1</div><div><strong>采集并校验</strong><span>记录地块编号、果园区域、采集时间和环境/监测数据。</span></div></div><div class="step"><div class="step-no">2</div><div><strong>研判并入库</strong><span>输出三级概率、风险指数R、可靠度C和复核原因，形成唯一决策单号。</span></div></div><div class="step"><div class="step-no">3</div><div><strong>派发与流转</strong><span>P1/P2/P3任务进入台账，按责任角色和截止时间推进。</span></div></div><div class="step"><div class="step-no">4</div><div><strong>复核与回访</strong><span>现场结论单独留痕；经治理审核后才能成为未来标注候选。</span></div></div></div>', unsafe_allow_html=True)
    with right:
        page_intro("开始使用", "系统不提供虚构样例入口，请使用真实采集记录。", "QUICK START")
        st.markdown('<div class="lead-callout"><h3>单地块现场研判</h3><p>适合巡查人员在完成一次采集后立即录入，并保存带地块编号和时间戳的研判记录。</p></div>', unsafe_allow_html=True)
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown('<div class="lead-callout"><h3>批量任务入库</h3><p>下载模板，填入真实地块批次；校验通过后生成巡查队列并写入任务台账。</p></div>', unsafe_allow_html=True)
        st.caption(f"台账位置：{operation_db_path}")
    recent_tasks = load_patrol_tasks(limit=8)
    if recent_tasks.empty:
        st.info("当前还没有运营任务。请从“单地块研判”保存首条记录，或在“批量巡查任务”上传真实批次并写入台账。")
    else:
        page_intro("优先待办", "按P1、P2、P3及截止时间排序，完整状态维护请进入“巡查任务台账”。", "PRIORITY TASKS")
        st.dataframe(recent_tasks[["任务编号", "地块编号", "果园区域", "巡查优先级", "模型风险", "任务截止时间", "任务状态", "责任角色"]], use_container_width=True, hide_index=True)

elif page == "模型分析驾驶舱":
    hero("让数据成为可复核的巡查优先级", "将主数据、视觉佐证、气象情景与防控知识按职责组织，而不是强行拼接。")
    page_intro("从输入到行动的可信闭环", "系统不仅输出风险标签，更把风险强度、预测可靠度与人工复核拆分呈现。", "CORE WORKFLOW")
    a1_oof = experiments["oof_A1"]
    counts = a1_oof["预测风险等级"].value_counts()
    metric_row_1 = st.columns(4)
    metric_row_1[0].metric("主数据地块", len(a1_oof), "13个字段")
    metric_row_1[1].metric("A1 OOF预测高风险", int(counts.get("高", 0)), "重点覆盖对象")
    metric_row_1[2].metric("A1 Macro F1", "0.9937", "5折×10次")
    metric_row_1[3].metric("低可靠度20%复核", "90.5%", "错误捕获率")

    left, right = st.columns([1, 1.25])
    with left:
        fig = px.bar(x=RISK_ORDER, y=[counts.get(x, 0) for x in RISK_ORDER], text=[counts.get(x, 0) for x in RISK_ORDER],
                     color=RISK_ORDER, color_discrete_map={"低":"#2E8B57","中":"#D99B20","高":"#C4473A"},
                     title="A1重复交叉验证聚合OOF风险构成")
        fig.update_traces(textposition="outside")
        fig.update_layout(height=390, paper_bgcolor="white", plot_bgcolor="white", showlegend=False, margin=dict(l=20,r=20,t=55,b=20))
        fig.update_yaxes(title=None, gridcolor="#EAF0EC")
        st.plotly_chart(fig, use_container_width=True)
    with right:
        merged = raw[["果树品种"]].join(a1_oof[["预测风险等级"]])
        grouped = merged.groupby(["果树品种", "预测风险等级"]).size().reset_index(name="数量")
        fig = px.bar(grouped, x="果树品种", y="数量", color="预测风险等级", barmode="stack",
                     category_orders={"预测风险等级":RISK_ORDER},
                     color_discrete_map={"低":"#2E8B57","中":"#D99B20","高":"#C4473A"}, title="分品种风险分布")
        fig.update_layout(height=390, paper_bgcolor="white", plot_bgcolor="white", margin=dict(l=20,r=20,t=55,b=20))
        fig.update_yaxes(title=None, gridcolor="#EAF0EC")
        st.plotly_chart(fig, use_container_width=True)
    top = experiments["importance"].head(10)
    st.subheader("A1部署模型的全局参考关注因素")
    st.caption("以下是全局特征重要性参考，不是单个地块的因果解释。")
    shap_plot = top.sort_values("平均绝对线性SHAP", ascending=True)
    fig = px.bar(
        shap_plot,
        x="平均绝对线性SHAP",
        y="特征",
        orientation="h",
        color_discrete_sequence=["#2d7b58"],
    )
    fig.update_layout(height=430, margin=dict(l=20, r=20, t=12, b=25), showlegend=False)
    st.plotly_chart(fig, use_container_width=True)
    st.subheader("三阶段50折核心表现")
    stage_show = experiments["stage"][["阶段", "Macro F1_均值", "Macro F1_标准差", "高风险Recall_均值", "Brier Score_均值"]]
    st.dataframe(stage_show.style.format({c:"{:.4f}" for c in stage_show.columns if c != "阶段"}), use_container_width=True, hide_index=True)
    st.markdown('<div class="note">主数据没有日期、地区或经纬度，因此系统不绘制虚构地图，也不声称实时在线监测；NASA POWER仅用于区域—时段气象情景。</div>', unsafe_allow_html=True)

elif page == "单地块研判":
    hero("单地块现场研判", "将一次真实采集转化为带地块、时间、输入指纹和复核原因的可追溯业务记录。", "A0 / A1 / B · OPERATIONAL ASSESSMENT")
    page_intro("登记采集对象", "运营字段只用于追踪和任务管理，不进入模型；请勿录入姓名、手机号等个人信息。", "STEP 1 · IDENTIFY")
    meta1, meta2, meta3, meta4 = st.columns([1, 1, 1, 1.1])
    with meta1:
        plot_id = st.text_input("地块编号 *", placeholder="例如 PLOT-023", key="single_plot_id")
    with meta2:
        orchard_code = st.text_input("果园/区域编码", placeholder="例如 ORCHARD-A", key="single_orchard_code")
    with meta3:
        observed_date = st.date_input("采集日期", value=datetime.now().date(), key="single_observed_date")
    with meta4:
        observed_time = st.time_input("采集时间", value=datetime.now().replace(second=0, microsecond=0).time(), key="single_observed_time")
        input_source = st.selectbox("数据来源", ["人工巡查", "传感器汇总", "历史补录"], key="single_input_source")
    observed_at = datetime.combine(observed_date, observed_time).strftime("%Y-%m-%d %H:%M:%S")
    operational_metadata = {
        "地块编号": plot_id.strip(),
        "果园/区域编码": orchard_code.strip() or "未提供",
        "采集时间": observed_at,
        "数据来源": input_source,
    }
    page_intro("选择当前可获得的信息", "日常巡查优先使用A1；B阶段只在病虫类型经可靠确认后使用。", "STEP 2 · INPUT")
    mode = st.radio(
        "使用阶段",
        ["A0：仅环境初筛", "A1：环境 + 现场监测更新（推荐）", "B：病虫类型确认后综合诊断"],
        horizontal=True,
        index=1,
        key="op2_single_mode",
    )
    if mode.startswith("B"):
        st.warning("B 阶段属于类型确认后的条件化诊断，不能用于宣称提前预警。请仅在病虫类型已可靠确认后使用。")
    st.caption("填写现场数据后生成研判。数值将被检查是否超出主数据训练分布；超出范围时系统会主动要求人工复核。")
    c1, c2, c3 = st.columns(3)
    with c1:
        variety = st.selectbox("果树品种", sorted(raw["果树品种"].unique()), key="op2_single_variety")
        temp = st.number_input("平均气温", value=float(raw["平均气温"].median()), step=.1, key="op2_single_temp")
        humidity = st.number_input("相对湿度", value=float(raw["相对湿度"].median()), step=1.0, key="op2_single_humidity")
        rain = st.number_input("降水量", value=float(raw["降水量"].median()), step=.1, key="op2_single_rain")
    with c2:
        sun = st.number_input("日照时数", value=float(raw["日照时数"].median()), step=.1, key="op2_single_sun")
        soil = st.number_input("土壤湿度（原始量纲）", value=float(raw["土壤湿度"].median()), step=1.0, key="op2_single_soil")
        wind = st.number_input("风速（原始量纲）", value=float(raw["风速"].median()), step=.1, key="op2_single_wind")
    with c3:
        disease = st.number_input("近7天病株数", min_value=0, value=int(raw["近7天病株数"].median()), step=1, key="op2_single_disease")
        insects = st.number_input("近7天虫口密度", min_value=0.0, value=float(raw["近7天虫口密度"].median()), step=.1, key="op2_single_insects")
        sprays = st.number_input("近30天用药次数", min_value=0, value=int(raw["近30天用药次数"].median()), step=1, key="op2_single_sprays")
        pest = st.selectbox("病虫害类型编码（仅B阶段）", sorted(raw["病虫害类型"].unique()), disabled=not mode.startswith("B"), key="op2_single_pest")

    row = pd.DataFrame([{"果树品种":variety,"平均气温":temp,"相对湿度":humidity,"降水量":rain,
                         "日照时数":sun,"土壤湿度":soil,"风速":wind,"近7天病株数":disease,
                         "近7天虫口密度":insects,"近30天用药次数":sprays,"病虫害类型":str(pest)}])
    stage = "A0" if mode.startswith("A0") else "A1" if mode.startswith("A1") else "B"
    selected_model = {"A0": model_a0, "A1": model_a1, "B": model_b}[stage]
    features = STAGES[stage]["features"]
    raw_p = selected_model.predict_proba(row[features])[0]
    p = np.zeros(3, dtype=float)
    p[np.asarray(selected_model.classes_, dtype=int)] = raw_p
    p = np.clip(p, 1e-12, 1.0); p = p / p.sum()
    pred = int(np.argmax(p)); risk = RISK_ORDER[pred]
    r_value = float(risk_index(np.asarray([p]))[0])
    c_value = float(reliability(np.asarray([p]))[0])
    stage_oof = experiments[f"oof_{stage}"]
    reliability_threshold = float(stage_oof["预测可靠度C"].quantile(.20))
    q1 = raw[features].select_dtypes(include="number").quantile(.25)
    q3 = raw[features].select_dtypes(include="number").quantile(.75)
    numeric_input = row[q1.index].iloc[0]
    ood_mask = (numeric_input < q1 - 1.5*(q3-q1)) | (numeric_input > q3 + 1.5*(q3-q1))
    ood_fields = numeric_input[ood_mask].index.tolist()
    is_ood = bool(ood_mask.any())
    review_reasons = []
    if c_value < reliability_threshold:
        review_reasons.append(f"预测可靠度 C={c_value:.1%}，低于本阶段OOF样本的20%分位阈值 {reliability_threshold:.1%}")
    if is_ood:
        review_reasons.append("输入超出主数据训练分布的1.5×IQR范围：" + "、".join(ood_fields))
    if risk == "高":
        review_reasons.append("当前判定为高风险，需结合田间调查确认发生程度和对象")
    needs_review = bool(review_reasons)
    shap_factors = experiments["importance"].head(6)["特征"].astype(str).tolist()
    d = make_decision(
        row.iloc[0],
        risk,
        p[2],
        c_value,
        needs_review,
        risk_probabilities={"低": p[0], "中": p[1], "高": p[2]},
        shap_key_factors=shap_factors,
    )
    ticket_input = {**operational_metadata, **row.iloc[0].to_dict()}
    ticket_result = {
        "最终风险": risk,
        "风险概率": {name: round(float(value), 6) for name, value in zip(RISK_ORDER, p)},
        "风险指数R": round(r_value, 4),
        "预测可靠度C": round(c_value, 6),
        "复核状态": "建议人工复核" if needs_review else "常规处置",
    }
    ticket_signature = json.dumps({"阶段": stage, "输入": ticket_input, "结果": ticket_result}, ensure_ascii=False, sort_keys=True, default=str)
    cached_ticket = st.session_state.get("single_decision_ticket")
    if not cached_ticket or cached_ticket.get("签名") != ticket_signature:
        cached_ticket = {
            "签名": ticket_signature,
            "凭证": make_decision_ticket(stage=stage, input_snapshot=ticket_input, result_summary=ticket_result),
        }
        st.session_state["single_decision_ticket"] = cached_ticket
    decision_ticket = cached_ticket["凭证"]
    st.markdown("<hr style='border:none;border-top:1px solid #D9E2EC;margin:26px 0 20px;'>", unsafe_allow_html=True)
    page_intro("本次研判结果", "R 用于风险排序，C 用于判断概率是否集中；二者不合成为一个分数。", "STEP 3 · ASSESSMENT")
    if not plot_id.strip():
        st.warning("尚未填写地块编号：可以查看即时研判，但无法写入运营台账或提交关联复核记录。")
    tags = pill(f"{stage} 阶段", "blue") + pill(f"{risk}风险", risk_tone(risk))
    tags += pill("需要人工复核" if needs_review else "可按常规流程处置", "gold" if needs_review else "green")
    st.markdown(f'<div class="result-banner"><h3>{tags}</h3><p>当前预测以 {risk} 风险为主。请先查看概率结构与复核触发原因，再执行巡查与绿色防控建议。</p></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="ticket">本次决策单号：{decision_ticket["决策单号"]}　·　输入指纹：{decision_ticket["输入指纹"]}</div>', unsafe_allow_html=True)
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("最终风险", risk)
    m2.metric("风险指数R", f"{r_value:.1f}")
    m3.metric("预测可靠度C", f"{c_value:.1%}")
    m4.metric("高风险概率", f"{p[2]:.1%}")
    m5.metric("人工复核", "建议" if needs_review else "常规")
    tab1, tab2, tab3, tab4 = st.tabs(["风险判断", "复核与边界", "行动建议", "导出记录"])
    with tab1:
        left, right = st.columns([1.15, .85], gap="large")
        with left:
            fig = go.Figure(go.Bar(x=RISK_ORDER, y=p, marker_color=["#2F9E72", "#D59C27", "#C74E4E"], text=[f"{x:.1%}" for x in p], textposition="outside"))
            fig.update_layout(title="三级风险概率", yaxis_tickformat=".0%", yaxis_range=[0, max(.65, p.max()+.15)], height=330, paper_bgcolor="white", plot_bgcolor="white", margin=dict(l=10,r=10,t=45,b=10))
            fig.update_yaxes(title=None, gridcolor="#EAF0EC")
            st.plotly_chart(fig, use_container_width=True)
        with right:
            st.markdown("#### 两个指标，两个职责")
            st.markdown('<div class="formula">R = 100 × (P高 + 0.5 × P中)</div>', unsafe_allow_html=True)
            st.caption("R 表示风险强度，用于地块排序与阈值分析。")
            st.markdown('<div class="formula">C = 1 − H(P) / ln(3)</div>', unsafe_allow_html=True)
            st.caption("C 表示预测确定性；概率越集中，C 越高。高 R 不必然意味着高 C。")
            st.info("系统不会把风险强度和预测可靠度混成一个“总分”，避免高风险但不确定的样本被自动放行。")
    with tab2:
        col_a, col_b = st.columns([1, 1.25], gap="large")
        with col_a:
            st.markdown("#### 本次复核状态")
            if review_reasons:
                for reason in review_reasons:
                    st.markdown(f'<div class="action-card warning"><strong>触发复核</strong><span>{reason}</span></div>', unsafe_allow_html=True)
            else:
                st.markdown('<div class="action-card"><strong>未触发低可靠度或分布外规则</strong><span>仍应按当前风险等级执行对应巡查计划；系统结果不替代现场调查。</span></div>', unsafe_allow_html=True)
        with col_b:
            st.markdown("#### 复核机制说明")
            st.markdown('<div class="surface"><div class="step"><div class="step-no">1</div><div><strong>低可靠度</strong><span>以本阶段聚合OOF可靠度的20%分位数作为复核线。</span></div></div><div class="step"><div class="step-no">2</div><div><strong>分布外输入</strong><span>任一数值变量超出训练数据1.5×IQR范围时，模型不应被直接信任。</span></div></div><div class="step"><div class="step-no">3</div><div><strong>高风险结果</strong><span>高风险地块需要核实病虫对象、发生程度和当地防治阈值。</span></div></div></div>', unsafe_allow_html=True)
            if stage == "B":
                st.warning("B 阶段前提是病虫类型已被可靠确认。类型编码缺少名称映射时，不能直接把编码转换为具体病名或处方。")
    with tab3:
        col_a, col_b = st.columns(2, gap="large")
        with col_a:
            st.markdown("#### 巡查与处置优先级")
            st.markdown(f'<div class="action-card"><strong>{d["推荐防控优先级"]}</strong><span>建议巡查：{d["建议巡查频率"]}<br>建议复查：{d["建议复查时间"]}</span></div>', unsafe_allow_html=True)
            st.markdown(f'<div class="action-card"><strong>主要致险线索</strong><span>{d["主要致险因素"]}</span></div>', unsafe_allow_html=True)
            if d["是否存在防控失效迹象"].startswith("是"):
                st.markdown(f'<div class="action-card danger"><strong>防控失效提示</strong><span>{d["是否存在防控失效迹象"]}</span></div>', unsafe_allow_html=True)
        with col_b:
            st.markdown("#### 绿色防控方向")
            st.markdown(f'<div class="action-card"><strong>农业与物理措施</strong><span>{d["是否建议农业防治"]}<br>{d["是否建议物理防治"]}</span></div>', unsafe_allow_html=True)
            st.markdown(f'<div class="action-card"><strong>水肥与园相管理</strong><span>通风透光：{d["是否建议改善通风透光"]}<br>排水：{d["是否建议加强排水"]}</span></div>', unsafe_allow_html=True)
            st.markdown(f'<div class="action-card warning"><strong>合规边界</strong><span>{d["是否建议立即施药"]}<br>{d["用药合规提示"]}</span></div>', unsafe_allow_html=True)
        with st.expander("查看系统层面的全局参考关注因素", expanded=False):
            st.caption("以下是A1部署模型的全局特征重要性参考，并非本次输入的因果解释。")
            st.write("、".join(experiments["importance"].head(8)["特征"].astype(str)))
    with tab4:
        record = {"决策追溯凭证": decision_ticket, "运营元数据": operational_metadata, "阶段": stage, "最终风险": risk, "输入": row.iloc[0].to_dict(), "风险概率": {name: round(float(value), 6) for name, value in zip(RISK_ORDER, p)}, "风险指数R": round(r_value, 4), "预测可靠度C": round(c_value, 6), "复核状态": "建议人工复核" if needs_review else "常规处置", "复核原因": review_reasons or ["未触发低可靠度、分布外或高风险规则"], "行动建议": d, "证据边界": decision_ticket["证据边界"]}
        st.markdown("#### 保存与导出本次研判")
        st.caption("保存后写入本地运营数据库；导出文件可用于离线沟通。保存动作不会改写模型或训练数据。")
        save_col, dl1, dl2 = st.columns(3)
        if save_col.button("保存到运营台账", type="primary", use_container_width=True, disabled=not bool(plot_id.strip())):
            inserted = save_decision_record(decision_ticket, operational_metadata, record)
            if inserted:
                st.success(f'研判记录已入库：{decision_ticket["决策单号"]}')
            else:
                st.info("该决策单已存在，系统未重复写入。")
        dl1.download_button("下载 JSON 决策记录", json.dumps(record, ensure_ascii=False, indent=2), file_name=f"果盾智防_{stage}_决策记录.json", mime="application/json", use_container_width=True)
        export_frame = pd.DataFrame([{**operational_metadata, **row.iloc[0].to_dict(), "决策单号": decision_ticket["决策单号"], "输入指纹": decision_ticket["输入指纹"], "阶段": stage, "最终风险": risk, "风险指数R": r_value, "预测可靠度C": c_value, "是否建议人工复核": "是" if needs_review else "否", "复核原因": "；".join(review_reasons)}])
        dl2.download_button("下载 CSV 研判摘要", export_frame.to_csv(index=False).encode("utf-8-sig"), file_name=f"果盾智防_{stage}_研判摘要.csv", mime="text/csv", use_container_width=True)
        st.json(record, expanded=False)
        st.markdown("#### 提交人工复核结果")
        st.caption("复核结果只进入本地复核记录，不自动写回训练集或触发模型再训练；是否进入后续标注池需经数据治理审核。")
        with st.form(f"review_form_{stage}", border=True):
            rv1, rv2, rv3 = st.columns(3)
            with rv1:
                confirmed_risk = st.selectbox("人工确认风险", ["未确认", "低", "中", "高"], index=0)
                review_result = st.selectbox("复核结论", ["待现场核验", "与模型一致", "风险等级调整", "输入信息需补充", "不适用/作废"])
            with rv2:
                adopt_advice = st.selectbox("是否采纳建议", ["待决定", "全部采纳", "部分采纳", "未采纳"])
                label_pool = st.checkbox("建议进入后续标注池（需审核）", value=False)
            with rv3:
                process_status = st.selectbox("处置状态", ["待核验", "已核验待处置", "已处置待回访", "已关闭"])
                evidence_id = st.text_input("现场证据编号（可选）", placeholder="例如巡查单、图像或样品编号；不填个人信息")
                review_note = st.text_area("复核备注（可选）", placeholder="例如：补测虫口密度后确认中风险；记录不含个人信息。", height=118)
            save_review = st.form_submit_button("保存本地复核记录", type="primary", use_container_width=True, disabled=not bool(plot_id.strip()))
        if save_review:
            save_decision_record(decision_ticket, operational_metadata, record)
            saved = append_review_record({
                "决策单号": decision_ticket["决策单号"],
                "地块编号": operational_metadata["地块编号"],
                "果园/区域编码": operational_metadata["果园/区域编码"],
                "采集时间": operational_metadata["采集时间"],
                "阶段": stage,
                "模型风险": risk,
                "人工确认风险": confirmed_risk,
                "复核结论": review_result,
                "处置状态": process_status,
                "是否采纳建议": adopt_advice,
                "现场证据编号": evidence_id.strip(),
                "复核备注": review_note.strip(),
                "是否建议进入后续标注池": "是" if label_pool else "否",
                "模型输出": {"风险指数R": round(r_value, 4), "预测可靠度C": round(c_value, 6), "概率": record["风险概率"]},
                "复核触发原因": review_reasons or ["未触发低可靠度、分布外或高风险规则"],
                "输入快照": row.iloc[0].to_dict(),
            })
            update_decision_status(decision_ticket["决策单号"], process_status)
            st.success(f'已保存本地复核记录：{saved["记录ID"]}。它不会自动改变任何模型或实验结果。')

elif page == "研判记录台账":
    hero("研判记录台账", "按地块和采集时间回看每一次风险研判，保留模型版本、输入指纹与业务状态。", "DECISION LEDGER · 可查询、可导出")
    decision_records = load_decision_records()
    if decision_records.empty:
        st.info("当前没有已保存的研判记录。请先在“单地块研判”中填写地块编号并保存到运营台账。")
    else:
        d1, d2, d3 = st.columns(3)
        risk_filter = d1.multiselect("模型风险", RISK_ORDER)
        stage_filter = d2.multiselect("研判阶段", sorted(decision_records["阶段"].unique()))
        orchard_filter = d3.multiselect("果园/区域", sorted(decision_records["果园区域"].unique()))
        shown_decisions = decision_records.copy()
        if risk_filter:
            shown_decisions = shown_decisions[shown_decisions["模型风险"].isin(risk_filter)]
        if stage_filter:
            shown_decisions = shown_decisions[shown_decisions["阶段"].isin(stage_filter)]
        if orchard_filter:
            shown_decisions = shown_decisions[shown_decisions["果园区域"].isin(orchard_filter)]
        st.dataframe(shown_decisions.style.format({"风险指数R": "{:.1f}", "预测可靠度C": "{:.1%}"}), use_container_width=True, hide_index=True, height=480)
        st.download_button("下载当前研判台账 CSV", shown_decisions.to_csv(index=False).encode("utf-8-sig"), file_name="果盾智防_研判记录台账.csv", mime="text/csv")
        st.caption("运营台账用于追溯，不自动成为训练数据；跨品种、跨地区部署仍需本地验证与校准。")

elif page == "批量巡查任务":
    hero("批量巡查任务", "导入真实采集批次，经字段校验和风险研判后形成可派发、可跟踪的巡查任务。", "BATCH OPERATIONS · 真实批次入库")
    page_intro("批量研判主流程", "每条记录必须包含地块编号、果园/区域编码和采集时间；这些运营字段不进入模型。", "STEP 1 · BATCH INPUT")
    batch_mode = st.radio("批量研判阶段", ["A1：环境 + 现场监测更新（推荐）", "A0：仅环境初筛"], horizontal=True, index=0)
    batch_stage = "A1" if batch_mode.startswith("A1") else "A0"
    template = make_import_template(raw, batch_stage)
    template_left, template_right = st.columns([1, 2], gap="large")
    with template_left:
        st.download_button(
            "下载 CSV 导入模板",
            template.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"果盾智防_{batch_stage}_批量导入模板.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with template_right:
        st.caption("模板中的数值仅说明字段格式，上传时必须替换为真实采集数据。地块编号与同一采集时间的组合在批次内应唯一；请勿包含个人信息。")
    uploaded_batch = st.file_uploader("上传待研判地块 CSV", type=["csv"], key=f"batch_upload_{batch_stage}")
    if uploaded_batch is None:
        st.markdown('<div class="surface"><div class="step"><div class="step-no">1</div><div><strong>下载模板并填写</strong><span>保留字段名，为每条记录填写真实地块编号、区域编码、采集时间及当前阶段输入。</span></div></div><div class="step"><div class="step-no">2</div><div><strong>上传并校验</strong><span>格式错误不会进入模型；训练分布外但格式有效的记录会进入队列并强制复核。</span></div></div><div class="step"><div class="step-no">3</div><div><strong>生成并写入任务</strong><span>P1/P2/P3队列确认后写入运营台账，再到任务页派发与更新状态。</span></div></div></div>', unsafe_allow_html=True)
    else:
        source_label = uploaded_batch.name
        try:
            uploaded_frame = pd.read_csv(uploaded_batch, encoding="utf-8-sig")
        except Exception as exc:
            st.error(f"无法读取CSV文件：{type(exc).__name__}。请使用系统下载的UTF-8 CSV模板。")
            uploaded_frame = pd.DataFrame()
        if not uploaded_frame.empty:
            st.caption(f"当前来源：{source_label}")
            valid_batch, issues = validate_batch_input(uploaded_frame, raw, batch_stage)
            v1, v2, v3 = st.columns(3)
            v1.metric("上传记录数", len(uploaded_frame))
            v2.metric("可进入研判", len(valid_batch))
            v3.metric("需修正问题", len(issues))
            if not issues.empty:
                st.warning("部分记录未通过基础格式校验，未进入模型。请修正后重新上传；这与“分布外输入”不同，后者仍会进入队列但强制复核。")
                st.dataframe(issues, use_container_width=True, hide_index=True, height=220)
                st.download_button("下载输入问题清单", issues.to_csv(index=False).encode("utf-8-sig"), file_name="果盾智防_批量导入问题清单.csv", mime="text/csv")
            if valid_batch.empty:
                st.error("没有可进入研判的记录。请按问题清单修正字段后重新上传。")
            else:
                threshold = float(experiments[f"oof_{batch_stage}"]["预测可靠度C"].quantile(.20))
                batch_model = {"A0": model_a0, "A1": model_a1}[batch_stage]
                global_factors = experiments["importance"].head(6)["特征"].astype(str).tolist()
                queue = build_patrol_queue(valid_batch, raw, batch_stage, batch_model, threshold, global_factors)
                st.session_state["latest_patrol_queue"] = queue
                p1 = int(queue["巡查优先级"].str.startswith("P1").sum())
                p2 = int(queue["巡查优先级"].str.startswith("P2").sum())
                p3 = int(queue["巡查优先级"].str.startswith("P3").sum())
                page_intro("生成的巡查队列", "排序规则固定且可解释：P1高风险 → P2复核触发 → P3常规巡查；同级内按R降序、C升序。", "STEP 2 · PATROL QUEUE")
                q1, q2, q3, q4 = st.columns(4)
                q1.metric("P1 优先现场核查", p1)
                q2.metric("P2 优先人工复核", p2)
                q3.metric("P3 常规巡查", p3)
                q4.metric("建议人工复核", int((queue["是否建议人工复核"] == "是").sum()))
                queue_summary = {
                    "P1优先现场核查": p1,
                    "P2优先人工复核": p2,
                    "P3常规巡查": p3,
                    "建议人工复核": int((queue["是否建议人工复核"] == "是").sum()),
                    "数据来源": source_label,
                }
                batch_signature = json.dumps({"阶段": batch_stage, "来源": source_label, "队列": queue.to_dict(orient="records")}, ensure_ascii=False, sort_keys=True, default=str)
                cached_batch_ticket = st.session_state.get("latest_batch_ticket")
                if not cached_batch_ticket or cached_batch_ticket.get("签名") != batch_signature:
                    cached_batch_ticket = {"签名": batch_signature, "凭证": make_batch_ticket(stage=batch_stage, batch_size=len(queue), queue_summary=queue_summary)}
                    st.session_state["latest_batch_ticket"] = cached_batch_ticket
                batch_ticket = cached_batch_ticket["凭证"]
                st.markdown(f'<div class="ticket">本批次单号：{batch_ticket["批次单号"]}　·　输入指纹：{batch_ticket["输入指纹"]}</div>', unsafe_allow_html=True)
                display_columns = ["巡查序号", "地块编号", "果园/区域编码", "采集时间", "阶段", "巡查优先级", "模型风险", "风险指数R", "预测可靠度C", "是否建议人工复核", "复核原因", "建议巡查频率", "建议复查时间"]
                st.dataframe(queue[display_columns].style.format({"风险指数R": "{:.1f}", "预测可靠度C": "{:.1%}"}), use_container_width=True, hide_index=True, height=460)
                save_task, dl1, dl2, dl3 = st.columns(4)
                if save_task.button("写入巡查任务台账", type="primary", use_container_width=True):
                    batch_id, inserted = save_patrol_batch(batch_ticket, queue, source_label)
                    if inserted:
                        st.success(f"批次 {batch_id} 已入库，新建 {inserted} 个巡查任务。")
                    else:
                        st.info("该批次已存在，系统未重复创建任务。")
                dl1.download_button("下载完整巡查队列 CSV", queue.to_csv(index=False).encode("utf-8-sig"), file_name=f"果盾智防_{batch_stage}_巡查队列.csv", mime="text/csv", use_container_width=True)
                summary = queue.groupby("巡查优先级", as_index=False).agg(地块数=("巡查序号", "count"), 平均风险指数R=("风险指数R", "mean"), 建议人工复核数=("是否建议人工复核", lambda x: int((x == "是").sum())))
                dl2.download_button("下载巡查队列摘要 CSV", summary.to_csv(index=False).encode("utf-8-sig"), file_name=f"果盾智防_{batch_stage}_巡查队列摘要.csv", mime="text/csv", use_container_width=True)
                dl3.download_button("下载批次决策说明 JSON", json.dumps({"批次追溯凭证": batch_ticket, "队列摘要": queue_summary}, ensure_ascii=False, indent=2), file_name=f"果盾智防_{batch_stage}_批次决策说明.json", mime="application/json", use_container_width=True)
                st.warning("该队列是基于当前批次输入、部署模型与透明规则生成的巡查优先级，不代表实际减药量、经济收益或田间干预效果。高风险和复核触发记录仍需现场确认。")

elif page == "巡查任务台账":
    hero("巡查任务台账", "将批量风险队列转化为可派发、可更新、可回看的现场任务。", "TASK OPERATIONS · 状态与责任分离")
    tasks = load_patrol_tasks()
    page_intro("任务筛选与派发", "默认时限为P1 24小时、P2 48小时、P3 7天，属于运营配置而非模型结论。", "TASK BOARD")
    if tasks.empty:
        st.info("任务台账为空。请先在“批量巡查任务”上传真实批次并点击“写入巡查任务台账”。")
    else:
        f1, f2, f3 = st.columns(3)
        status_filter = f1.multiselect("任务状态", list(TASK_STATUSES), default=[s for s in TASK_STATUSES if s != "已关闭"])
        priority_filter = f2.multiselect("巡查优先级", sorted(tasks["巡查优先级"].unique()))
        orchard_filter = f3.multiselect("果园/区域", sorted(tasks["果园区域"].unique()))
        shown_tasks = tasks.copy()
        if status_filter:
            shown_tasks = shown_tasks[shown_tasks["任务状态"].isin(status_filter)]
        if priority_filter:
            shown_tasks = shown_tasks[shown_tasks["巡查优先级"].isin(priority_filter)]
        if orchard_filter:
            shown_tasks = shown_tasks[shown_tasks["果园区域"].isin(orchard_filter)]
        st.dataframe(shown_tasks.style.format({"风险指数R": "{:.1f}", "预测可靠度C": "{:.1%}"}), use_container_width=True, hide_index=True, height=430)
        st.download_button("下载当前任务清单 CSV", shown_tasks.to_csv(index=False).encode("utf-8-sig"), file_name="果盾智防_巡查任务台账.csv", mime="text/csv")
        page_intro("更新任务状态", "选择一条任务，登记责任角色和现场流转状态；备注中不要填写个人敏感信息。", "TASK UPDATE")
        with st.form("task_update_form", border=True):
            u1, u2, u3 = st.columns(3)
            task_id = u1.selectbox("任务编号", tasks["任务编号"].tolist())
            current = tasks[tasks["任务编号"] == task_id].iloc[0]
            status = u2.selectbox("任务状态", list(TASK_STATUSES), index=list(TASK_STATUSES).index(current["任务状态"]))
            role = u3.selectbox("责任角色", list(RESPONSIBLE_ROLES), index=list(RESPONSIBLE_ROLES).index(current["责任角色"]))
            notes = st.text_area("任务备注", value=str(current["任务备注"] or ""), placeholder="例如：已补拍病斑近景，等待植保审核。")
            update_task_submit = st.form_submit_button("保存任务更新", type="primary", use_container_width=True)
        if update_task_submit:
            if update_patrol_task(task_id, status, role, notes):
                st.success(f"任务 {task_id} 已更新。")
                st.rerun()
            else:
                st.error("任务不存在或更新失败，请刷新后重试。")

elif page == "人工复核闭环":
    hero("人工复核闭环", "把模型建议、现场确认与后续标注候选分开记录，使每一次人工介入都可回看、可治理。", "HUMAN-IN-THE-LOOP · 不自动改写模型")
    page_intro("复核不是“提示框”，而是部署流程的一部分", "复核记录仅保存在本项目的本地输出目录；未经审核的人工结果不会进入训练集。", "REVIEW WORKFLOW")
    records = load_review_records()
    total_records = len(records)
    pending = int((records.get("处置状态", pd.Series(dtype=str)) == "待核验").sum()) if total_records else 0
    label_candidates = int((records.get("是否建议进入后续标注池", pd.Series(dtype=str)) == "是").sum()) if total_records else 0
    r1, r2, r3, r4 = st.columns(4)
    r1.metric("已保存复核记录", total_records)
    r2.metric("待现场核验", pending)
    r3.metric("标注池候选", label_candidates)
    r4.metric("模型自动再训练", "关闭", "需治理审核")
    left, right = st.columns([1.05, .95], gap="large")
    with left:
        st.markdown("#### 复核闭环路径")
        st.markdown('<div class="surface"><div class="step"><div class="step-no">1</div><div><strong>模型给出风险、R 与 C</strong><span>低可靠度、分布外输入和高风险结果进入优先复核。</span></div></div><div class="step"><div class="step-no">2</div><div><strong>人工确认与补充证据</strong><span>记录确认风险、现场备注与是否采纳建议，不要求也不鼓励录入个人信息。</span></div></div><div class="step"><div class="step-no">3</div><div><strong>治理审核后再利用</strong><span>只有经过对象确认、质量核验和版本登记的记录，才可作为未来标注或再训练候选。</span></div></div></div>', unsafe_allow_html=True)
    with right:
        st.markdown("#### 当前复核规则")
        st.markdown('<div class="action-card warning"><strong>低可靠度</strong><span>当前阶段 C 低于聚合OOF可靠度20%分位数时，建议复核。</span></div>', unsafe_allow_html=True)
        st.markdown('<div class="action-card warning"><strong>分布外输入</strong><span>任一数值变量超出训练数据1.5×IQR范围时，模型不能被直接信任。</span></div>', unsafe_allow_html=True)
        st.markdown('<div class="action-card warning"><strong>高风险结果</strong><span>高风险地块仍需核实病虫对象、发生程度与当地防治阈值。</span></div>', unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)
    page_intro("本地复核记录", "每条记录关联决策单号与地块采集信息；可在“单地块研判 → 导出记录”页提交。", "LOCAL AUDIT TRAIL")
    if records.empty:
        st.info("尚无本地复核记录。完成一次单地块研判后，在“导出记录”标签下保存人工复核结果即可形成第一条闭环记录。")
    else:
        columns = ["记录ID", "记录时间", "决策单号", "地块编号", "果园/区域编码", "采集时间", "阶段", "模型风险", "人工确认风险", "复核结论", "处置状态", "是否采纳建议", "现场证据编号", "是否建议进入后续标注池", "复核备注"]
        st.dataframe(records[[c for c in columns if c in records.columns]], use_container_width=True, hide_index=True, height=420)
        st.download_button("下载复核记录 CSV", records.to_csv(index=False).encode("utf-8-sig"), file_name="果盾智防_人工复核记录.csv", mime="text/csv")

elif page == "数据治理与资产卡":
    hero("数据治理与资产卡", "让每一类数据在系统中有来源、有角色、有边界，并明确哪些结论不能由当前数据支持。", "DATA GOVERNANCE · SOURCE / ROLE / BOUNDARY")
    dictionary, quality, field_audit, catalog = load_data_governance()
    page_intro("四类数据要素，四种职责", "项目不对缺少共同主键的数据做强行拼接，而是在不同业务时点按责使用。", "DATA ASSETS")
    cards = st.columns(4)
    for col, asset in zip(cards, catalog["资产"]):
        with col:
            st.markdown(f'<div class="feature-card"><div class="eyebrow">{asset["业务角色"]}</div><h3>{asset["资产名称"]}</h3><p><strong>{asset["规模"]}</strong><br>{asset["使用边界"]}</p></div>', unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)
    left, right = st.columns([1, 1], gap="large")
    with left:
        page_intro("主数据质量快照", "数据完整并不等于具备时空外推能力；字段含义与采集口径同样决定可用边界。", "QUALITY CHECK")
        st.dataframe(quality, use_container_width=True, hide_index=True, height=330)
    with right:
        page_intro("不可越过的边界", "把不能做什么写进系统，避免数据要素被错误使用。", "USAGE BOUNDARY")
        st.markdown('<div class="action-card warning"><strong>无日期、地区、经纬度</strong><span>不生成虚构风险地图，不宣称跨地区、跨年度或实时在线准确率。</span></div>', unsafe_allow_html=True)
        st.markdown('<div class="action-card warning"><strong>病虫类型编码无可靠名称映射</strong><span>仅在B阶段作为确认后变量使用，不自动翻译为病名或用药处方。</span></div>', unsafe_allow_html=True)
        st.markdown('<div class="action-card warning"><strong>外部数据缺少共同主键</strong><span>叶片、气象与知识数据不逐行拼接到300条主表，只在各自证据职责内使用。</span></div>', unsafe_allow_html=True)
    page_intro("字段角色与入模约束", "地块ID用于追踪而不进入模型；风险等级仅作训练目标；病虫类型严格隔离到B阶段。", "FIELD GOVERNANCE")
    st.dataframe(dictionary, use_container_width=True, hide_index=True, height=420)
    with st.expander("查看主数据字段审查结果", expanded=False):
        st.dataframe(field_audit, use_container_width=True, hide_index=True)
    with st.expander("查看机器可读的数据资产目录", expanded=False):
        st.json(catalog, expanded=False)

elif page == "叶片辅助识别":
    hero("苹果叶片辅助识别", "为类型判断补充视觉证据；受控背景图像结果不代表自然果园跨域性能。", "VISUAL EVIDENCE · 辅助而非处方")
    page_intro("上传一张苹果叶片图像", "支持苹果黑星病、黑腐病、雪松苹果锈病和健康叶片；E11使用3,171张图像及近重复组隔离测试。", "STEP 1 · IMAGE")
    model_path = ROOT / "models" / "apple_leaf_mobilenet_v3_small.pth"
    traditional_path = ROOT / "models" / "apple_leaf_auxiliary_model.pkl"
    if not model_path.exists() and not traditional_path.exists():
        st.warning("苹果叶片模型尚未生成，请运行 python scripts\\run_E11_visual_comparison.py。")
    else:
        if not model_path.exists():
            st.warning("MobileNet视觉模型尚未生成，当前回退传统模型。")
        uploaded = st.file_uploader("上传一张苹果叶片照片", type=["jpg", "jpeg", "png"])
        if uploaded is None:
            st.info("上传图像后，系统将显示四类概率和人工复核提示。")
        else:
            image = Image.open(uploaded).convert("RGB")
            left, right = st.columns([1, 1.15])
            with left:
                st.image(image, caption="待识别叶片", use_container_width=True)
            with right:
                mobile_ready = (ROOT / "models" / "apple_leaf_mobilenet_v3_small.pth").exists()
                result = predict_leaf_image_mobilenet(image, load_leaf_model()) if mobile_ready else predict_leaf_image(image, load_leaf_model())
                st.metric("辅助识别结果", result["预测类别"])
                st.metric("最大类别概率", f'{result["最大类别概率"]:.1%}')
                probability = pd.DataFrame({
                    "类别": list(result["类别概率"].keys()),
                    "概率": list(result["类别概率"].values()),
                })
                fig = px.bar(
                    probability,
                    x="概率",
                    y="类别",
                    orientation="h",
                    text=probability["概率"].map(lambda value: f"{value:.1%}"),
                    color_discrete_sequence=["#2d7b58"],
                    title="四类预测概率",
                )
                fig.update_layout(xaxis_tickformat=".0%", xaxis_range=[0, 1], height=330)
                st.plotly_chart(fig, use_container_width=True)
                if result["是否建议人工复核"] == "是":
                    st.warning(f'最大类别概率低于实验确定的复核阈值 {result.get("人工复核阈值", 0.65):.2f}，建议由植保人员复核并补拍叶背、病斑近景和整株环境。')
                else:
                    st.success("模型置信度达到当前辅助阈值；仍需结合田间调查和当地植保意见确认。")
        st.subheader("E11模型性能—效率证据")
        st.dataframe(experiments["visual"][["模型", "Accuracy", "Macro F1", "最低类别Recall", "模型大小_MB", "单张推理时间_ms"]].style.format({
            "Accuracy":"{:.4f}", "Macro F1":"{:.4f}", "最低类别Recall":"{:.4f}", "模型大小_MB":"{:.2f}", "单张推理时间_ms":"{:.1f}"
        }), use_container_width=True, hide_index=True)
        st.error("适用边界：训练图像多为受控背景叶片。自然果园中的遮挡、复杂背景、早期轻症和不同设备会造成域偏移；视觉结果不得自动映射主表0—3编码，也不得直接转换为农药、剂量或施药时机。")

elif page == "可信性验证":
    hero("可信性验证", "高分只是起点；重复验证、选择性复核和跨品种测试共同决定模型能否部署。", "EVIDENCE · 不确定性显式呈现")
    page_intro("50折分阶段性能与概率质量", "B阶段依赖类型确认，应被理解为条件化诊断，不能与A0/A1的提前预警混淆。", "E1 / E4")
    stage = experiments["stage"]
    st.dataframe(stage[["阶段", "阶段含义", "Macro F1_均值", "Macro F1_标准差", "高风险Recall_均值", "Log Loss_均值", "Brier Score_均值"]].style.format({
        c:"{:.4f}" for c in ["Macro F1_均值", "Macro F1_标准差", "高风险Recall_均值", "Log Loss_均值", "Brier Score_均值"]
    }), use_container_width=True, hide_index=True)
    left, right = st.columns(2)
    with left:
        st.subheader("留一品种跨域泛化")
        st.dataframe(experiments["leave_variety"].style.format({c:"{:.4f}" for c in ["Macro F1", "Macro Recall", "高风险Recall", "Log Loss", "Brier"]}), use_container_width=True, hide_index=True)
    with right:
        perm = experiments["permutation"]
        st.subheader("50轮标签置换否证")
        st.metric("置换Macro F1均值", f"{perm['置换Macro F1'].mean():.4f}")
        st.metric("真实A1 Macro F1", f"{perm['原模型真实Macro F1'].iloc[0]:.4f}")
        st.metric("经验p值", f"{perm['经验p值'].iloc[0]:.4f}")
    st.info("病虫害类型单变量预测力很强，因此只允许在可靠确认后的B阶段使用；B不能替代A0/A1提前预警。随机分层高分也不能替代跨品种、跨年份和跨地区验证。")

elif page == "异常地块清单":
    hero("异常地块复核清单", "把高风险、输入异常和防控响应异常集中到人工复核队列，提升有限巡查资源的使用效率。", "REVIEW QUEUE · 可筛选、可导出")
    page_intro("高风险与防控失效异常地块", "异常规则用于提示复核，不替代对病虫对象和发生程度的现场确认。", "REVIEW")
    st.caption("按异常规则数、模型A高风险概率与高用药高风险额外权重排序。")
    choice = st.multiselect("筛选触发规则", ["高用药高风险","高病株高虫口","高湿高土壤湿度","低日照高湿","高风险低置信度","双模型冲突","防控响应效率异常"])
    shown = anomalies.copy()
    if choice:
        shown = shown[shown[choice].any(axis=1)]
    a, b, c = st.columns(3)
    a.metric("当前候选地块", len(shown))
    b.metric("已选触发规则", len(choice))
    c.metric("清单总数", len(anomalies))
    st.dataframe(shown, use_container_width=True, hide_index=True)
    st.download_button("下载当前筛选清单", shown.to_csv(index=False).encode("utf-8-sig"), file_name="果盾智防_异常地块复核清单.csv", mime="text/csv")

elif page == "资源优化情景":
    hero("有限资源下的复核优先级", "以高风险覆盖和人工负担的平衡组织候选地块；结果属于规则情景，不等同于实测减药效果。", "E12 · RESOURCE PRIORITIZATION")
    page_intro("S0—S3有限人工资源策略", "S2 联合复核策略将高风险、不确定中风险、阶段冲突和异常规则纳入候选。", "SCENARIO ANALYSIS")
    strategy = experiments["strategy"]
    st.dataframe(strategy.style.format({"高风险覆盖率":"{:.1%}", "人工复核率":"{:.1%}", "高风险捕获效率":"{:.3f}"}), use_container_width=True, hide_index=True)
    fig = go.Figure()
    fig.add_bar(x=strategy["策略"], y=strategy["人工复核率"], name="人工复核率", marker_color="#91AA9E")
    fig.add_scatter(x=strategy["策略"], y=strategy["高风险覆盖率"], name="高风险覆盖率", mode="lines+markers", marker_color="#A96861")
    fig.update_layout(title="高风险覆盖—人工负担权衡", yaxis_tickformat=".0%", height=430, paper_bgcolor="white", plot_bgcolor="white", margin=dict(l=10,r=10,t=50,b=30), legend=dict(orientation="h", y=1.12))
    fig.update_yaxes(title=None, gridcolor="#EAF0EC")
    st.plotly_chart(fig, use_container_width=True)
    st.subheader("高风险概率阈值敏感性")
    st.dataframe(experiments["threshold"].style.format({"高风险概率阈值":"{:.2f}", "高风险Recall":"{:.1%}", "人工负担":"{:.1%}"}), use_container_width=True, hide_index=True)
    st.error("候选数与潜在避免干预数均属于规则情景模拟/决策情景估计，不代表真实生产实验测得的实际减药量或经济收益。")

elif page == "绿色防控知识":
    hero("绿色防控知识库", "将风险结果转化为可执行的巡查与生态调控方向，并保留具体用药处方的合规边界。", "KNOWLEDGE CONSTRAINT · 规则边界")
    page_intro("官方绿色防控原则知识库", "实际药剂选择、剂量和安全间隔期须以当地登记信息和植保意见为准。", "KNOWLEDGE BASE")
    crop = st.selectbox("果树品种", knowledge["果树品种"].tolist())
    record = knowledge[knowledge["果树品种"] == crop].iloc[0]
    for field in ["低风险建议","中风险建议","高风险建议","绿色防控","农业防治","生物防治","物理防治","化学防治原则","适用边界"]:
        st.markdown(f"**{field}**  \n{record[field]}")
    st.markdown(f'<div class="source">来源：{record["数据来源"]} · <a href="{record["官方网址"]}">官方链接</a> · {record["发布时间"]}</div>', unsafe_allow_html=True)

else:
    hero("区域—时段气象情景", "NASA POWER 洛川生长季气象数据只用于巡查窗口研判，不与无共同主键的主数据强行拼接。", "E13 · WEATHER CONTEXT")
    page_intro("NASA POWER 洛川区域—时段真实气象情景", "作为独立区域—时段情景使用，不是带标签的外部准确率验证。", "WEATHER WINDOW")
    files = list((ROOT / "data" / "validation").glob("NASA_POWER*.csv"))
    if not files:
        st.warning("外部数据尚未下载；请运行 src/external_data_loader.py。")
    else:
        weather = pd.read_csv(files[0], encoding="utf-8-sig")
        st.caption(f"{weather['地点'].iloc[0]}；仅作独立气象情景，不与主数据拼接。")
        metric = st.selectbox("指标", [c for c in weather.columns if c not in ["日期","地点","纬度","经度","数据类型","是否与主数据合并"]])
        fig = px.line(weather, x="日期", y=metric, title=f"2025年生长季 {metric}")
        fig.update_traces(line_color="#2d7b58")
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(weather.tail(20), use_container_width=True, hide_index=True)
        st.subheader("月度风险窗口与巡查响应")
        st.dataframe(experiments["weather"], use_container_width=True, hide_index=True)
        st.info("NASA POWER 为格点再分析/卫星同化数据；主数据无日期和位置，因此不能把这组数据包装成带标签外部准确率验证。")

footer()
