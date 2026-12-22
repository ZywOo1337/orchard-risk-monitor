"""批量地块研判与巡查队列生成。

模块只调用已经部署的分阶段模型及既有R/C定义，输出透明的巡查排序；不训练模型，
不把候选数量解释为田间减药效果，也不以批量结果替代人工确认。
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from competition_experiments import STAGES, reliability, risk_index
from config import RISK_ORDER
from decision_engine import make_decision


NUMERIC_LIMITS = {
    "平均气温": (-30.0, 60.0),
    "相对湿度": (0.0, 100.0),
    "降水量": (0.0, 500.0),
    "日照时数": (0.0, 24.0),
    "土壤湿度": (0.0, 100.0),
    "风速": (0.0, 80.0),
    "近7天病株数": (0.0, 999.0),
    "近7天虫口密度": (0.0, 999.0),
    "近30天用药次数": (0.0, 99.0),
}

OPERATIONAL_COLUMNS = ["地块编号", "果园/区域编码", "采集时间"]


def make_import_template(reference: pd.DataFrame, stage: str = "A1") -> pd.DataFrame:
    """生成包含运营元数据与模型输入的批量导入模板。"""
    features = STAGES[stage]["features"]
    row: dict[str, Any] = {
        "地块编号": "PLOT-001",
        "果园/区域编码": "ORCHARD-01",
        "采集时间": pd.Timestamp.now().floor("min").strftime("%Y-%m-%d %H:%M:%S"),
    }
    for column in features:
        if pd.api.types.is_numeric_dtype(reference[column]):
            row[column] = float(reference[column].median())
        else:
            row[column] = str(reference[column].mode().iloc[0])
    return pd.DataFrame([row])


def validate_batch_input(batch: pd.DataFrame, reference: pd.DataFrame, stage: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """验证上传模板；返回可研判数据与问题清单。"""
    frame = batch.copy()
    frame.columns = [str(column).replace("\ufeff", "").strip() for column in frame.columns]
    features = STAGES[stage]["features"]
    issues: list[dict[str, Any]] = []
    required = OPERATIONAL_COLUMNS + features
    missing = [column for column in required if column not in frame.columns]
    if missing:
        for column in missing:
            issues.append({"导入行": "全部", "字段": column, "问题": "缺少必填字段"})
        return pd.DataFrame(columns=required), pd.DataFrame(issues)

    frame = frame.loc[:, required].copy()
    frame.insert(0, "原始导入行", np.arange(2, len(frame) + 2))
    valid = pd.Series(True, index=frame.index)

    for column in ["地块编号", "果园/区域编码"]:
        values = frame[column].astype(str).str.strip()
        invalid = values.eq("") | values.eq("nan")
        for index in frame.index[invalid]:
            issues.append({"导入行": int(frame.at[index, "原始导入行"]), "字段": column, "问题": "运营标识不能为空"})
        valid &= ~invalid
        frame[column] = values

    observed = pd.to_datetime(frame["采集时间"], errors="coerce")
    invalid_time = observed.isna()
    for index in frame.index[invalid_time]:
        issues.append({"导入行": int(frame.at[index, "原始导入行"]), "字段": "采集时间", "问题": "无法识别为日期时间"})
    valid &= ~invalid_time
    frame["采集时间"] = observed.dt.strftime("%Y-%m-%d %H:%M:%S")

    duplicate_key = frame.duplicated(["地块编号", "采集时间"], keep=False) & ~invalid_time
    for index in frame.index[duplicate_key]:
        issues.append({"导入行": int(frame.at[index, "原始导入行"]), "字段": "地块编号+采集时间", "问题": "同一批次存在重复采集记录"})
    valid &= ~duplicate_key

    for column in features:
        if pd.api.types.is_numeric_dtype(reference[column]):
            converted = pd.to_numeric(frame[column], errors="coerce")
            invalid = converted.isna()
            low, high = NUMERIC_LIMITS.get(column, (-np.inf, np.inf))
            out_of_range = (~invalid) & ((converted < low) | (converted > high))
            for index in frame.index[invalid]:
                issues.append({"导入行": int(frame.at[index, "原始导入行"]), "字段": column, "问题": "无法识别为数值"})
            for index in frame.index[out_of_range]:
                issues.append({"导入行": int(frame.at[index, "原始导入行"]), "字段": column, "问题": f"超出可接受输入范围[{low}, {high}]"})
            valid &= ~invalid & ~out_of_range
            frame[column] = converted
        else:
            values = frame[column].astype(str).str.strip()
            allowed = set(reference[column].astype(str).unique())
            invalid = (~values.isin(allowed)) | values.eq("") | values.eq("nan")
            for index in frame.index[invalid]:
                issues.append({"导入行": int(frame.at[index, "原始导入行"]), "字段": column, "问题": "类别不在当前训练数据支持范围内"})
            valid &= ~invalid
            frame[column] = values

    return frame.loc[valid].reset_index(drop=True), pd.DataFrame(issues)


def _aligned_probabilities(model: Any, frame: pd.DataFrame, stage: str) -> np.ndarray:
    raw = np.asarray(model.predict_proba(frame[STAGES[stage]["features"]]), dtype=float)
    aligned = np.zeros((len(frame), 3), dtype=float)
    aligned[:, np.asarray(model.classes_, dtype=int)] = raw
    aligned = np.clip(aligned, 1e-12, 1.0)
    return aligned / aligned.sum(axis=1, keepdims=True)


def _ood_fields(reference: pd.DataFrame, frame: pd.DataFrame, stage: str) -> list[list[str]]:
    numeric = reference[STAGES[stage]["features"]].select_dtypes(include="number")
    q1, q3 = numeric.quantile(.25), numeric.quantile(.75)
    iqr = (q3 - q1).replace(0, 1.0)
    lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    result: list[list[str]] = []
    for _, row in frame.iterrows():
        flags = [column for column in numeric.columns if row[column] < lower[column] or row[column] > upper[column]]
        result.append(flags)
    return result


def build_patrol_queue(
    frame: pd.DataFrame,
    reference: pd.DataFrame,
    stage: str,
    model: Any,
    reliability_threshold: float,
    global_reference_factors: list[str] | None = None,
) -> pd.DataFrame:
    """生成透明的批量巡查队列。

    排序逻辑：一级为高风险；二级为低可靠度或分布外输入；其余为常规巡查。
    同等级内按风险指数R降序、可靠度C升序排列。
    """
    if frame.empty:
        return pd.DataFrame()
    probability = _aligned_probabilities(model, frame, stage)
    risks = [RISK_ORDER[int(index)] for index in probability.argmax(axis=1)]
    r_values = risk_index(probability)
    c_values = reliability(probability)
    all_ood = _ood_fields(reference, frame, stage)
    rows: list[dict[str, Any]] = []

    for position, (_, input_row) in enumerate(frame.iterrows()):
        risk = risks[position]
        r_value, c_value = float(r_values[position]), float(c_values[position])
        reasons: list[str] = []
        if risk == "高":
            reasons.append("高风险结果")
        if c_value < reliability_threshold:
            reasons.append(f"低可靠度C<{reliability_threshold:.1%}")
        if all_ood[position]:
            reasons.append("分布外输入：" + "、".join(all_ood[position]))
        needs_review = bool(reasons)
        if risk == "高":
            queue_level, queue_rank = "P1｜优先现场核查", 1
        elif needs_review:
            queue_level, queue_rank = "P2｜优先人工复核", 2
        else:
            queue_level, queue_rank = "P3｜常规巡查", 3
        decision = make_decision(
            input_row,
            risk,
            float(probability[position, 2]),
            c_value,
            needs_review,
            risk_probabilities={"低": probability[position, 0], "中": probability[position, 1], "高": probability[position, 2]},
            shap_key_factors=global_reference_factors,
        )
        rows.append({
            "原始导入行": int(input_row["原始导入行"]),
            "地块编号": str(input_row["地块编号"]),
            "果园/区域编码": str(input_row["果园/区域编码"]),
            "采集时间": str(input_row["采集时间"]),
            "阶段": stage,
            "巡查优先级": queue_level,
            "优先级排序值": queue_rank,
            "模型风险": risk,
            "风险指数R": round(r_value, 4),
            "预测可靠度C": round(c_value, 6),
            "低风险概率": round(float(probability[position, 0]), 6),
            "中风险概率": round(float(probability[position, 1]), 6),
            "高风险概率": round(float(probability[position, 2]), 6),
            "是否建议人工复核": "是" if needs_review else "否",
            "复核原因": "；".join(reasons) if reasons else "未触发高风险、低可靠度或分布外规则",
            "分布外字段": "；".join(all_ood[position]) if all_ood[position] else "无",
            "建议巡查频率": decision["建议巡查频率"],
            "建议复查时间": decision["建议复查时间"],
            "推荐防控优先级": decision["推荐防控优先级"],
            "主要致险因素": decision["主要致险因素"],
            "是否建议立即施药": decision["是否建议立即施药"],
        })

    queue = pd.DataFrame(rows).sort_values(
        ["优先级排序值", "风险指数R", "预测可靠度C"],
        ascending=[True, False, True],
        kind="stable",
    ).reset_index(drop=True)
    queue.insert(0, "巡查序号", np.arange(1, len(queue) + 1))
    return queue.drop(columns=["优先级排序值"])
