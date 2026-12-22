from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def _risk_drivers(row: pd.Series) -> list[str]:
    drivers = []
    if row.get("相对湿度", 0) >= 80:
        drivers.append("空气湿度偏高")
    if row.get("土壤湿度", 0) >= 35:
        drivers.append("土壤湿度偏高")
    if row.get("降水量", 0) >= 15:
        drivers.append("近期降水偏多")
    if row.get("日照时数", 99) <= 4.5:
        drivers.append("低日照、通风透光风险")
    if row.get("近7天病株数", 0) >= 5:
        drivers.append("近7天病株压力高")
    if row.get("近7天虫口密度", 0) >= 5:
        drivers.append("近7天虫口密度高")
    if row.get("近30天用药次数", 0) >= 4 and (
        row.get("近7天病株数", 0) >= 5 or row.get("近7天虫口密度", 0) >= 5
    ):
        drivers.append("高用药后病虫压力仍高")
    return drivers[:4] or ["当前输入未触发显著单项阈值，需结合模型综合判断"]


def make_decision(
    row: pd.Series,
    predicted_risk: str,
    high_probability: float,
    confidence: float,
    needs_review: bool,
    risk_probabilities: dict[str, float] | None = None,
    shap_key_factors: list[str] | None = None,
) -> dict[str, Any]:
    drivers = _risk_drivers(row)
    high_use_failure = bool(
        row.get("近30天用药次数", 0) >= 4
        and (row.get("近7天病株数", 0) >= 5 or row.get("近7天虫口密度", 0) >= 5)
    )
    wet = bool(row.get("相对湿度", 0) >= 80 or row.get("土壤湿度", 0) >= 35)
    low_light = bool(row.get("日照时数", 99) <= 4.5)

    if predicted_risk == "高":
        patrol, recheck, priority = "每日巡查", "24—48小时内复查", "一级：快速核查与综合干预"
        immediate = "达到当地防治指标且完成病虫种类确认后，考虑精准化学防治；不建议仅凭模型直接施药"
    elif predicted_risk == "中":
        patrol, recheck, priority = "每2—3天巡查", "3天内复查", "二级：缩短巡查周期、绿色防控优先"
        immediate = "暂不默认立即施药；先核实发生程度并对照当地阈值"
    else:
        patrol, recheck, priority = "每5—7天巡查", "一周内复查或天气突变后复查", "三级：监测与生态调控"
        immediate = "不建议立即施药，优先监测与预防"

    probabilities = risk_probabilities or {"高": float(high_probability)}
    shap_factors = shap_key_factors or ["近7天病株数", "降水量", "日照时数", "相对湿度"]

    return {
        "当前风险等级": predicted_risk,
        "低风险概率": round(float(probabilities.get("低", 0.0)), 6),
        "中风险概率": round(float(probabilities.get("中", 0.0)), 6),
        "高风险概率": round(float(high_probability), 6),
        "模型置信度": round(float(confidence), 6),
        "病虫害类型输入": str(row.get("病虫害类型", "未提供")),
        "全局参考关注因素（非本次因果解释）": "；".join(shap_factors[:6]),
        "主要致险因素": "；".join(drivers),
        "建议巡查频率": patrol,
        "建议复查时间": recheck,
        "推荐防控优先级": priority,
        "是否建议立即施药": immediate,
        "是否建议绿色防控": "是",
        "是否建议生物防治": "优先咨询当地植保人员并按已确认害虫选择合法登记措施",
        "是否建议物理防治": "是，优先采用诱捕、阻隔、清园等与对象匹配的措施",
        "是否建议农业防治": "是，落实清园、合理修剪、肥水管理和健康栽培",
        "是否建议清除病枝病叶": "是，确认病残体后及时规范清除并避免二次传播",
        "是否建议改善通风透光": "是" if wet or low_light else "保持当前管理并持续观察",
        "是否建议调整灌溉": "是，避免进一步增加根区湿度" if wet else "按土壤墒情管理",
        "是否建议加强排水": "是" if row.get("土壤湿度", 0) >= 35 or row.get("降水量", 0) >= 15 else "常规检查排水系统",
        "是否存在防控失效迹象": "是，需排查时机、覆盖、抗性或病虫识别偏差" if high_use_failure else "未触发高用药高压力规则",
        "是否建议专家复核": "是" if needs_review or predicted_risk == "高" or high_use_failure else "常规情况下否",
        "用药合规提示": "主数据未提供病虫名称映射与当地登记信息，本系统不输出药名、浓度、剂量或安全间隔期。",
    }


def build_decision_table(df: pd.DataFrame, shap_key_factors: list[str] | None = None) -> pd.DataFrame:
    records = []
    for _, row in df.iterrows():
        decision = make_decision(
            row,
            str(row["最终风险等级"]),
            float(row["高风险概率"]),
            float(row["最大类别概率"]),
            str(row["是否建议人工复核"]) == "是",
            risk_probabilities={
                "低": float(row.get("低风险概率", 0.0)),
                "中": float(row.get("中风险概率", 0.0)),
                "高": float(row.get("高风险概率", 0.0)),
            },
            shap_key_factors=shap_key_factors,
        )
        records.append({"地块ID": row["地块ID"], **decision})
    return pd.DataFrame(records)
