"""高水平数据要素竞赛实验体系。

本模块在不改动原始数据的前提下，提供统一的分阶段输入、折内预处理、
重复交叉验证、OOF 概率、风险指数、可靠度与决策情景评估。所有学习型
预处理均位于 sklearn Pipeline 内，地块 ID 与风险标签不会进入特征。
"""
from __future__ import annotations

import io
import json
import math
import pickle
import platform
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy
import sklearn
from catboost import CatBoostClassifier
from scipy.stats import spearmanr
from sklearn.base import BaseEstimator, TransformerMixin, clone
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
)
from sklearn.model_selection import RepeatedStratifiedKFold, StratifiedKFold, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier
from xgboost import XGBClassifier

from config import (
    ID_COLUMN,
    MODELS_DIR,
    PEST_COLUMN,
    RANDOM_STATE,
    RESULT_FIGURES_DIR,
    RESULT_LOGS_DIR,
    RESULT_PREDICTIONS_DIR,
    RESULTS_DIR,
    RESULT_TABLES_DIR,
    RISK_ORDER,
    RISK_TO_INT,
    TARGET,
    VARIETY_COLUMN,
    ensure_directories,
)
from data_loader import load_raw_data
from utils import setup_chinese_plotting


ENV_NUMERIC = ["平均气温", "相对湿度", "降水量", "日照时数", "土壤湿度", "风速"]
MONITOR_NUMERIC = ["近7天病株数", "近7天虫口密度", "近30天用药次数"]
ENV_DERIVED = ["湿热胁迫指数", "高湿低光风险指数", "降水土壤湿度耦合", "温湿交互项", "风湿扩散指标"]
BIO_DERIVED = ["病株压力指数", "虫害压力指数", "病虫综合压力指数"]
MANAGEMENT_DERIVED = ["防控响应效率", "用药强度"]
VARIETY_INTERACTIONS = [
    f"品种_{variety}_{feature}交互"
    for variety in ["苹果", "梨", "柑橘", "桃"]
    for feature in ["平均气温", "相对湿度", "近7天病株数", "近7天虫口密度"]
]

STAGES = {
    "A0": {
        "label": "A0 环境风险初筛",
        "features": [VARIETY_COLUMN] + ENV_NUMERIC,
        "categorical": [VARIETY_COLUMN],
    },
    "A1": {
        "label": "A1 环境—监测联合更新",
        "features": [VARIETY_COLUMN] + ENV_NUMERIC + MONITOR_NUMERIC,
        "categorical": [VARIETY_COLUMN],
    },
    "B": {
        "label": "B 类型确认后综合诊断",
        "features": [VARIETY_COLUMN, PEST_COLUMN] + ENV_NUMERIC + MONITOR_NUMERIC,
        "categorical": [VARIETY_COLUMN, PEST_COLUMN],
    },
}

METRIC_COLUMNS = [
    "Accuracy",
    "Macro Precision",
    "Macro Recall",
    "Macro F1",
    "Weighted F1",
    "高风险Precision",
    "高风险Recall",
    "高风险F1",
    "Log Loss",
    "Brier Score",
]

COLORS = {
    "A0": "#8FB9AA",
    "A1": "#5F8F7A",
    "B": "#6E8299",
    "低": "#8EB7A2",
    "中": "#D1B27C",
    "高": "#B97870",
    "blue": "#7897B0",
    "gray": "#9AA39D",
    "red": "#B97870",
}


def _csv(frame: pd.DataFrame, name: str, folder: Path = RESULT_TABLES_DIR) -> Path:
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def _save_figure(fig: plt.Figure, name: str) -> Path:
    path = RESULT_FIGURES_DIR / name
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=360, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path


def _json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


class CompetitionFeatureEngineer(BaseEstimator, TransformerMixin):
    """按 F0—F4 方案构造特征；所有均值和标准差只在训练折拟合。"""

    def __init__(self, scheme: str = "F0") -> None:
        self.scheme = scheme

    def fit(self, X: pd.DataFrame, y: Any = None):
        frame = pd.DataFrame(X).copy()
        self.stats_: dict[str, tuple[float, float]] = {}
        for col in MONITOR_NUMERIC:
            if col in frame:
                values = pd.to_numeric(frame[col], errors="coerce")
                mean = float(values.mean()) if values.notna().any() else 0.0
                std = float(values.std(ddof=0)) if values.notna().any() else 1.0
                self.stats_[col] = (mean, std if np.isfinite(std) and std > 0 else 1.0)
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        frame = pd.DataFrame(X).copy()
        if self.scheme == "F0":
            return frame

        def n(col: str) -> pd.Series:
            return pd.to_numeric(frame[col], errors="coerce")

        if self.scheme in {"F1", "F4"}:
            t, rh, rain, sun, soil, wind = (n(c) for c in ENV_NUMERIC)
            frame["湿热胁迫指数"] = t * rh / 100.0
            frame["高湿低光风险指数"] = rh / (sun + 1.0)
            frame["降水土壤湿度耦合"] = rain * soil
            frame["温湿交互项"] = t * rh
            frame["风湿扩散指标"] = wind * rh

        has_monitor = all(c in frame for c in MONITOR_NUMERIC)
        if has_monitor and self.scheme in {"F2", "F4"}:
            disease, insects = n(MONITOR_NUMERIC[0]), n(MONITOR_NUMERIC[1])
            dm, ds = self.stats_[MONITOR_NUMERIC[0]]
            im, ins = self.stats_[MONITOR_NUMERIC[1]]
            frame["病株压力指数"] = (disease - dm) / ds
            frame["虫害压力指数"] = (insects - im) / ins
            frame["病虫综合压力指数"] = frame["病株压力指数"] + frame["虫害压力指数"]

        if has_monitor and self.scheme in {"F3", "F4"}:
            disease, insects, spray = (n(c) for c in MONITOR_NUMERIC)
            dm, ds = self.stats_[MONITOR_NUMERIC[0]]
            im, ins = self.stats_[MONITOR_NUMERIC[1]]
            sm, ss = self.stats_[MONITOR_NUMERIC[2]]
            pressure = (disease - dm) / ds + (insects - im) / ins
            frame["防控响应效率"] = pressure / (spray + 1.0)
            frame["用药强度"] = (spray - sm) / ss

        if self.scheme == "F4" and VARIETY_COLUMN in frame:
            variety = frame[VARIETY_COLUMN].astype(str)
            for name in ["苹果", "梨", "柑橘", "桃"]:
                mask = (variety == name).astype(float)
                for feature in ["平均气温", "相对湿度", "近7天病株数", "近7天虫口密度"]:
                    if feature in frame:
                        frame[f"品种_{name}_{feature}交互"] = mask * n(feature)
        return frame.replace([np.inf, -np.inf], np.nan)


def numeric_features(stage: str, scheme: str) -> list[str]:
    base = ENV_NUMERIC + (MONITOR_NUMERIC if stage != "A0" else [])
    extra: list[str] = []
    if scheme in {"F1", "F4"}:
        extra += ENV_DERIVED
    if stage != "A0" and scheme in {"F2", "F4"}:
        extra += BIO_DERIVED
    if stage != "A0" and scheme in {"F3", "F4"}:
        extra += MANAGEMENT_DERIVED
    if scheme == "F4":
        allowed = set(STAGES[stage]["features"])
        extra += [x for x in VARIETY_INTERACTIONS if x.split("_")[-1].replace("交互", "") in allowed]
    return base + extra


def make_model(name: str) -> Any:
    models = {
        "Logistic Regression": LogisticRegression(
            max_iter=4000, C=1.0, class_weight="balanced", random_state=RANDOM_STATE
        ),
        "Decision Tree": DecisionTreeClassifier(
            max_depth=5, min_samples_leaf=4, class_weight="balanced", random_state=RANDOM_STATE
        ),
        "Random Forest": RandomForestClassifier(
            n_estimators=220, max_depth=7, min_samples_leaf=2,
            class_weight="balanced_subsample", random_state=RANDOM_STATE, n_jobs=1
        ),
        "XGBoost": XGBClassifier(
            n_estimators=140, max_depth=3, learning_rate=0.05, subsample=0.85,
            colsample_bytree=0.85, objective="multi:softprob", eval_metric="mlogloss",
            random_state=RANDOM_STATE, n_jobs=1, tree_method="hist"
        ),
        "CatBoost": CatBoostClassifier(
            iterations=160, depth=5, learning_rate=0.05, loss_function="MultiClass",
            random_seed=RANDOM_STATE, verbose=False, allow_writing_files=False, thread_count=1
        ),
    }
    return models[name]


def make_competition_pipeline(stage: str, model_name: str, scheme: str = "F0") -> Pipeline:
    numeric = numeric_features(stage, scheme)
    categorical = STAGES[stage]["categorical"]
    pre = ColumnTransformer(
        [
            ("num", Pipeline([
                ("imputer", SimpleImputer(strategy="median")),
                ("scale", StandardScaler()),
            ]), numeric),
            ("cat", Pipeline([
                ("imputer", SimpleImputer(strategy="most_frequent")),
                ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
            ]), categorical),
        ],
        remainder="drop",
        verbose_feature_names_out=True,
    )
    return Pipeline([
        ("features", CompetitionFeatureEngineer(scheme)),
        ("preprocess", pre),
        ("model", make_model(model_name)),
    ])


def _aligned_proba(model: Any, X: pd.DataFrame) -> np.ndarray:
    raw = np.asarray(model.predict_proba(X), dtype=float)
    classes = np.asarray(model.classes_, dtype=int)
    out = np.zeros((len(X), 3), dtype=float)
    out[:, classes] = raw
    out = np.clip(out, 1e-12, 1.0)
    return out / out.sum(axis=1, keepdims=True)


def multiclass_brier(y: np.ndarray, proba: np.ndarray) -> float:
    return float(np.mean(np.sum((np.eye(3)[y] - proba) ** 2, axis=1)))


def metric_row(y: np.ndarray, proba: np.ndarray) -> dict[str, float]:
    pred = proba.argmax(axis=1)
    return {
        "Accuracy": float(accuracy_score(y, pred)),
        "Macro Precision": float(precision_score(y, pred, labels=[0, 1, 2], average="macro", zero_division=0)),
        "Macro Recall": float(recall_score(y, pred, labels=[0, 1, 2], average="macro", zero_division=0)),
        "Macro F1": float(f1_score(y, pred, labels=[0, 1, 2], average="macro", zero_division=0)),
        "Weighted F1": float(f1_score(y, pred, labels=[0, 1, 2], average="weighted", zero_division=0)),
        "高风险Precision": float(precision_score(y, pred, labels=[2], average="macro", zero_division=0)),
        "高风险Recall": float(recall_score(y, pred, labels=[2], average="macro", zero_division=0)),
        "高风险F1": float(f1_score(y, pred, labels=[2], average="macro", zero_division=0)),
        "Log Loss": float(log_loss(y, proba, labels=[0, 1, 2])),
        "Brier Score": multiclass_brier(y, proba),
    }


def risk_index(proba: np.ndarray) -> np.ndarray:
    return 100.0 * (proba[:, 2] + 0.5 * proba[:, 1])


def reliability(proba: np.ndarray) -> np.ndarray:
    p = np.clip(proba, 1e-12, 1.0)
    entropy = -np.sum(p * np.log(p), axis=1)
    return np.clip(1.0 - entropy / math.log(3.0), 0.0, 1.0)


def _model_size_kb(model: Any) -> float:
    try:
        return len(pickle.dumps(model, protocol=pickle.HIGHEST_PROTOCOL)) / 1024.0
    except Exception:
        buffer = io.BytesIO()
        joblib.dump(model, buffer)
        return buffer.tell() / 1024.0


@dataclass
class CVOutput:
    folds: pd.DataFrame
    predictions: pd.DataFrame


def run_cv(
    df: pd.DataFrame,
    y: np.ndarray,
    stage: str,
    model_name: str,
    scheme: str,
    splits: Iterable[tuple[np.ndarray, np.ndarray]],
    collect_predictions: bool = True,
) -> CVOutput:
    X = df[STAGES[stage]["features"]].copy()
    fold_rows: list[dict[str, Any]] = []
    prediction_rows: list[dict[str, Any]] = []
    for split_no, (train_idx, test_idx) in enumerate(splits):
        repeat_no, fold_no = split_no // 5 + 1, split_no % 5 + 1
        pipe = make_competition_pipeline(stage, model_name, scheme)
        started = time.perf_counter()
        pipe.fit(X.iloc[train_idx], y[train_idx])
        train_time = time.perf_counter() - started
        started = time.perf_counter()
        proba = _aligned_proba(pipe, X.iloc[test_idx])
        infer_time = time.perf_counter() - started
        row: dict[str, Any] = {
            "阶段": stage,
            "阶段含义": STAGES[stage]["label"],
            "模型": model_name,
            "特征方案": scheme,
            "重复": repeat_no,
            "折": fold_no,
            "训练样本数": len(train_idx),
            "测试样本数": len(test_idx),
            **metric_row(y[test_idx], proba),
            "训练时间_s": train_time,
            "推理时间_s": infer_time,
            "单样本推理时间_ms": 1000.0 * infer_time / max(len(test_idx), 1),
            "模型大小_KB": _model_size_kb(pipe),
        }
        fold_rows.append(row)
        if collect_predictions:
            pred = proba.argmax(axis=1)
            r = risk_index(proba)
            c = reliability(proba)
            for j, idx in enumerate(test_idx):
                prediction_rows.append({
                    "阶段": stage,
                    "重复": repeat_no,
                    "折": fold_no,
                    "原始索引": int(idx),
                    ID_COLUMN: df.iloc[idx][ID_COLUMN],
                    "真实标签编码": int(y[idx]),
                    "真实风险等级": RISK_ORDER[int(y[idx])],
                    "预测标签编码": int(pred[j]),
                    "预测风险等级": RISK_ORDER[int(pred[j])],
                    "低风险概率": proba[j, 0],
                    "中风险概率": proba[j, 1],
                    "高风险概率": proba[j, 2],
                    "风险指数R": r[j],
                    "预测可靠度C": c[j],
                })
    return CVOutput(pd.DataFrame(fold_rows), pd.DataFrame(prediction_rows))


def aggregate_oof(detail: pd.DataFrame) -> pd.DataFrame:
    key = ["阶段", "原始索引", ID_COLUMN, "真实标签编码", "真实风险等级"]
    probs = detail.groupby(key, as_index=False)[["低风险概率", "中风险概率", "高风险概率"]].mean()
    p = probs[["低风险概率", "中风险概率", "高风险概率"]].to_numpy()
    pred = p.argmax(axis=1)
    probs["预测标签编码"] = pred
    probs["预测风险等级"] = [RISK_ORDER[i] for i in pred]
    probs["风险指数R"] = risk_index(p)
    probs["预测可靠度C"] = reliability(p)
    counts = detail.groupby(key, as_index=False).size().rename(columns={"size": "OOF重复预测次数"})
    return probs.merge(counts, on=key, how="left").sort_values("原始索引").reset_index(drop=True)


def summarise_folds(folds: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for keys, group in folds.groupby(group_cols, sort=False):
        if not isinstance(keys, tuple):
            keys = (keys,)
        row = dict(zip(group_cols, keys))
        for col in METRIC_COLUMNS + ["训练时间_s", "单样本推理时间_ms", "模型大小_KB"]:
            row[f"{col}_均值"] = float(group[col].mean())
            row[f"{col}_标准差"] = float(group[col].std(ddof=1))
        row["评估折数"] = len(group)
        rows.append(row)
    return pd.DataFrame(rows)


def run_e2(df: pd.DataFrame, y: np.ndarray) -> tuple[pd.DataFrame, pd.DataFrame]:
    splits = list(StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE).split(df, y))
    outputs = []
    for stage in STAGES:
        for model_name in ["Logistic Regression", "Decision Tree", "Random Forest", "XGBoost", "CatBoost"]:
            outputs.append(run_cv(df, y, stage, model_name, "F0", splits, collect_predictions=False).folds)
    all_folds = pd.concat(outputs, ignore_index=True)
    summary = summarise_folds(all_folds, ["阶段", "阶段含义", "模型", "特征方案"])
    _csv(summary, "E2_model_comparison.csv")
    _csv(all_folds, "E2_model_comparison_all_folds.csv")

    fig, axes = plt.subplots(1, 3, figsize=(16, 5), sharey=True)
    for ax, stage in zip(axes, STAGES):
        s = summary[summary["阶段"] == stage].sort_values("Macro F1_均值")
        ax.barh(s["模型"], s["Macro F1_均值"], xerr=s["Macro F1_标准差"],
                color=COLORS[stage], alpha=0.88, ecolor="#606B66", capsize=3)
        ax.set_title(STAGES[stage]["label"])
        ax.set_xlabel("Macro F1（5折均值±标准差）")
        ax.set_xlim(0, 1.05)
        ax.grid(axis="x", alpha=.25)
    fig.suptitle("候选算法在三阶段任务中的 Macro F1 比较", fontsize=15)
    fig.tight_layout()
    _save_figure(fig, "fig_model_comparison.png")
    return summary, all_folds


def choose_deployment_model(e2: pd.DataFrame) -> str:
    a1 = e2[e2["阶段"] == "A1"].copy().sort_values("Macro F1_均值", ascending=False)
    best = a1.iloc[0]
    lr = a1[a1["模型"] == "Logistic Regression"].iloc[0]
    tolerance = max(0.01, float(best["Macro F1_标准差"]))
    if float(best["Macro F1_均值"] - lr["Macro F1_均值"]) <= tolerance:
        return "Logistic Regression"
    a1["综合秩"] = (
        .35 * a1["Macro F1_均值"].rank(ascending=False)
        + .25 * a1["高风险Recall_均值"].rank(ascending=False)
        + .15 * a1["Log Loss_均值"].rank()
        + .15 * a1["Brier Score_均值"].rank()
        + .05 * a1["训练时间_s_均值"].rank()
        + .05 * a1["模型大小_KB_均值"].rank()
    )
    return str(a1.sort_values("综合秩").iloc[0]["模型"])


def run_e3(df: pd.DataFrame, y: np.ndarray, model_name: str) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    splitter = RepeatedStratifiedKFold(n_splits=5, n_repeats=3, random_state=RANDOM_STATE)
    splits = list(splitter.split(df, y))
    outputs = [run_cv(df, y, "A1", model_name, scheme, splits, False).folds for scheme in ["F0", "F1", "F2", "F3", "F4"]]
    all_folds = pd.concat(outputs, ignore_index=True)
    summary = summarise_folds(all_folds, ["阶段", "模型", "特征方案"])
    summary["特征数"] = summary["特征方案"].map({
        s: len(numeric_features("A1", s)) + len(STAGES["A1"]["categorical"]) for s in ["F0", "F1", "F2", "F3", "F4"]
    })
    best_value = float(summary["Macro F1_均值"].max())
    best_scheme = str(summary.sort_values(["Macro F1_均值", "特征数"], ascending=[False, True]).iloc[0]["特征方案"])
    f0_value = float(summary.loc[summary["特征方案"] == "F0", "Macro F1_均值"].iloc[0])
    if best_value - f0_value <= 0.005:
        best_scheme = "F0"
    summary["推荐保留"] = np.where(summary["特征方案"] == best_scheme, "是", "否")
    _csv(summary, "E3_feature_ablation.csv")
    _csv(all_folds, "E3_feature_ablation_all_folds.csv")

    order = ["F0", "F1", "F2", "F3", "F4"]
    s = summary.set_index("特征方案").loc[order]
    fig, ax = plt.subplots(figsize=(8.5, 5.6))
    ax.bar(order, s["Macro F1_均值"], yerr=s["Macro F1_标准差"], color="#8EAF9D", capsize=4)
    ax.set(title="特征工程 F0—F4 增益与稳定性", xlabel="特征方案", ylabel="Macro F1（15折均值±标准差）", ylim=(0, 1.05))
    for i, v in enumerate(s["Macro F1_均值"]):
        ax.text(i, min(v + .025, 1.02), f"{v:.3f}", ha="center", fontsize=10)
    ax.grid(axis="y", alpha=.25)
    fig.tight_layout()
    _save_figure(fig, "fig_feature_ablation.png")
    return summary, all_folds, best_scheme


def run_e4_e1(
    df: pd.DataFrame, y: np.ndarray, model_name: str, scheme: str
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, pd.DataFrame]]:
    splitter = RepeatedStratifiedKFold(n_splits=5, n_repeats=10, random_state=RANDOM_STATE)
    splits = list(splitter.split(df, y))
    fold_parts, detail_parts = [], []
    oof: dict[str, pd.DataFrame] = {}
    for stage in STAGES:
        stage_scheme = scheme if stage != "A0" else (scheme if scheme in {"F0", "F1", "F4"} else "F0")
        out = run_cv(df, y, stage, model_name, stage_scheme, splits, True)
        fold_parts.append(out.folds)
        detail_parts.append(out.predictions)
        oof[stage] = aggregate_oof(out.predictions)
        _csv(oof[stage], f"oof_predictions_{stage}.csv", RESULT_PREDICTIONS_DIR)
    folds = pd.concat(fold_parts, ignore_index=True)
    detail = pd.concat(detail_parts, ignore_index=True)
    summary = summarise_folds(folds, ["阶段", "阶段含义", "模型", "特征方案"])
    _csv(folds, "E4_repeated_cv_all_folds.csv")
    _csv(summary, "E4_repeated_cv_summary.csv")
    _csv(detail, "E4_repeated_oof_detail.csv", RESULT_PREDICTIONS_DIR)

    e1 = summary[[
        "阶段", "阶段含义", "模型", "特征方案", "评估折数",
        *[f"{m}_均值" for m in METRIC_COLUMNS],
        *[f"{m}_标准差" for m in METRIC_COLUMNS],
    ]].copy()
    e1["相对A0_MacroF1增量"] = e1["Macro F1_均值"] - float(e1.loc[e1["阶段"] == "A0", "Macro F1_均值"].iloc[0])
    e1["相对上一阶段_MacroF1增量"] = e1["Macro F1_均值"].diff().fillna(0)
    _csv(e1, "E1_stage_increment.csv")

    train_idx, test_idx = train_test_split(np.arange(len(df)), test_size=.2, stratify=y, random_state=RANDOM_STATE)
    fixed = []
    for stage in STAGES:
        stage_scheme = scheme if stage != "A0" else (scheme if scheme in {"F0", "F1", "F4"} else "F0")
        X = df[STAGES[stage]["features"]]
        pipe = make_competition_pipeline(stage, model_name, stage_scheme).fit(X.iloc[train_idx], y[train_idx])
        fixed.append({"阶段": stage, **metric_row(y[test_idx], _aligned_proba(pipe, X.iloc[test_idx]))})
    _csv(pd.DataFrame(fixed), "E4_fixed_split_consistency.csv")

    fig, ax = plt.subplots(figsize=(9, 5.8))
    x = np.arange(3)
    width = .23
    for i, metric in enumerate(["Macro F1", "高风险Recall", "1-Brier"]):
        if metric == "1-Brier":
            values = 1 - e1["Brier Score_均值"].to_numpy()
            errors = e1["Brier Score_标准差"].to_numpy()
        else:
            values = e1[f"{metric}_均值"].to_numpy()
            errors = e1[f"{metric}_标准差"].to_numpy()
        ax.bar(x + (i - 1) * width, values, width, yerr=errors, capsize=3,
               label=metric, color=["#8FB9AA", "#7897B0", "#C6A879"][i])
    ax.set_xticks(x, ["A0 环境", "A1 环境+监测", "B +类型确认"])
    ax.set(ylabel="50折均值", title="A0—A1—B 分阶段信息增量", ylim=(0, 1.05))
    ax.legend(frameon=False, ncol=3)
    ax.grid(axis="y", alpha=.25)
    fig.tight_layout()
    _save_figure(fig, "fig_stage_increment.png")

    fig, ax = plt.subplots(figsize=(10, 5.8))
    data = [folds.loc[folds["阶段"] == stage, "Macro F1"].to_numpy() for stage in STAGES]
    bp = ax.boxplot(data, patch_artist=True, tick_labels=["A0", "A1", "B"], showmeans=True)
    for patch, stage in zip(bp["boxes"], STAGES):
        patch.set_facecolor(COLORS[stage]); patch.set_alpha(.75)
    ax.set(title="重复分层交叉验证的 Macro F1 分布（5折×10次）", xlabel="风险建模阶段", ylabel="Macro F1", ylim=(0, 1.05))
    ax.grid(axis="y", alpha=.25)
    fig.tight_layout()
    _save_figure(fig, "fig_repeated_cv.png")
    return e1, summary, oof


def run_e5(oof_a1: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    sample = oof_a1.copy()
    bins = [0, 20, 40, 60, 80, 100.000001]
    labels = ["[0,20)", "[20,40)", "[40,60)", "[60,80)", "[80,100]"]
    sample["风险指数区间"] = pd.cut(sample["风险指数R"], bins=bins, labels=labels, right=False, include_lowest=True)
    rows = []
    for label in labels:
        g = sample[sample["风险指数区间"].astype(str) == label]
        n = len(g)
        rows.append({
            "风险指数区间": label,
            "样本数": n,
            "低风险比例": float((g["真实标签编码"] == 0).mean()) if n else np.nan,
            "中风险比例": float((g["真实标签编码"] == 1).mean()) if n else np.nan,
            "高风险比例": float((g["真实标签编码"] == 2).mean()) if n else np.nan,
        })
    validation = pd.DataFrame(rows)
    rho, p_value = spearmanr(sample["真实标签编码"], sample["风险指数R"])
    group_stats = sample.groupby("真实风险等级", observed=True)["风险指数R"].agg(["count", "mean", "median", "std"]).reset_index()
    group_stats["Spearman_rho"] = float(rho)
    group_stats["Spearman_p"] = float(p_value)
    _csv(validation, "E5_risk_index_validation.csv")
    _csv(group_stats, "E5_risk_index_group_statistics.csv")
    _csv(sample, "E5_risk_index_sample.csv", RESULT_PREDICTIONS_DIR)

    ordered = [sample.loc[sample["真实风险等级"] == risk, "风险指数R"] for risk in RISK_ORDER]
    fig, ax = plt.subplots(figsize=(8.5, 5.8))
    violin = ax.violinplot(ordered, showmeans=True, showmedians=True)
    for body, risk in zip(violin["bodies"], RISK_ORDER):
        body.set_facecolor(COLORS[risk]); body.set_alpha(.65)
    ax.set_xticks([1, 2, 3], ["真实低风险", "真实中风险", "真实高风险"])
    ax.set(title=f"连续风险指数在真实风险等级中的分布（Spearman ρ={rho:.3f}）", ylabel="风险指数 R（0—100）")
    ax.grid(axis="y", alpha=.25)
    fig.tight_layout()
    _save_figure(fig, "fig_risk_index_distribution.png")

    fig, ax1 = plt.subplots(figsize=(9, 5.7))
    ax1.bar(validation["风险指数区间"], validation["样本数"], color="#A9BDB2", label="样本数")
    ax1.set(xlabel="风险指数区间", ylabel="样本数", title="风险指数分箱与真实高风险比例")
    ax2 = ax1.twinx()
    ax2.plot(validation["风险指数区间"], validation["高风险比例"], marker="o", lw=2.2, color="#A65E59", label="真实高风险比例")
    ax2.set_ylabel("真实高风险比例")
    ax2.set_ylim(0, 1.05)
    fig.tight_layout()
    _save_figure(fig, "fig_risk_index_bins.png")
    return validation, group_stats


def leave_one_variety_predictions(df: pd.DataFrame, y: np.ndarray, model_name: str, scheme: str) -> pd.DataFrame:
    rows = []
    X = df[STAGES["A1"]["features"]]
    for variety in ["苹果", "梨", "桃", "柑橘"]:
        test = np.flatnonzero(df[VARIETY_COLUMN].to_numpy() == variety)
        train = np.flatnonzero(df[VARIETY_COLUMN].to_numpy() != variety)
        pipe = make_competition_pipeline("A1", model_name, scheme).fit(X.iloc[train], y[train])
        p = _aligned_proba(pipe, X.iloc[test])
        for j, idx in enumerate(test):
            rows.append({
                "预测来源": "留一品种", "留出品种": variety, "原始索引": int(idx), ID_COLUMN: df.iloc[idx][ID_COLUMN],
                "真实标签编码": int(y[idx]), "低风险概率": p[j, 0], "中风险概率": p[j, 1], "高风险概率": p[j, 2],
            })
    out = pd.DataFrame(rows)
    p = out[["低风险概率", "中风险概率", "高风险概率"]].to_numpy()
    out["预测标签编码"] = p.argmax(axis=1)
    out["风险指数R"] = risk_index(p)
    out["预测可靠度C"] = reliability(p)
    return out


def perturb_numeric(X: pd.DataFrame, level: float, rng: np.random.Generator) -> pd.DataFrame:
    out = X.copy()
    for col in ENV_NUMERIC + MONITOR_NUMERIC:
        if col not in out:
            continue
        values = pd.to_numeric(out[col], errors="coerce").to_numpy(float)
        values = values * (1.0 + rng.uniform(-level, level, len(values)))
        if col != "平均气温":
            values = np.maximum(values, 0.0)
        if col in {"相对湿度", "土壤湿度"}:
            values = np.minimum(values, 100.0)
        out[col] = values
    return out


def fixed_stress_predictions(
    df: pd.DataFrame, y: np.ndarray, model_name: str, scheme: str, kind: str, level: float
) -> pd.DataFrame:
    train, test = train_test_split(np.arange(len(df)), test_size=.2, stratify=y, random_state=RANDOM_STATE)
    X = df[STAGES["A1"]["features"]].copy()
    pipe = make_competition_pipeline("A1", model_name, scheme).fit(X.iloc[train], y[train])
    rng = np.random.default_rng(RANDOM_STATE + int(level * 1000) + (1 if kind == "missing" else 0))
    stressed = X.iloc[test].copy()
    if kind == "noise":
        stressed = perturb_numeric(stressed, level, rng)
        source = f"数值噪声±{int(level*100)}%"
    else:
        mask = rng.random((len(stressed), len(ENV_NUMERIC + MONITOR_NUMERIC))) < level
        cols = ENV_NUMERIC + MONITOR_NUMERIC
        stressed = stressed.astype({col: "float64" for col in cols})
        stressed.loc[:, cols] = stressed[cols].mask(mask)
        source = f"随机缺失{int(level*100)}%"
    p = _aligned_proba(pipe, stressed)
    out = pd.DataFrame({
        "预测来源": source,
        "原始索引": test,
        ID_COLUMN: df.iloc[test][ID_COLUMN].to_numpy(),
        "真实标签编码": y[test],
        "预测标签编码": p.argmax(axis=1),
        "低风险概率": p[:, 0], "中风险概率": p[:, 1], "高风险概率": p[:, 2],
        "风险指数R": risk_index(p), "预测可靠度C": reliability(p),
    })
    return out


def selective_table(source: pd.DataFrame, source_name: str = "综合可靠度样本池") -> pd.DataFrame:
    y = source["真实标签编码"].to_numpy(int)
    p = source[["低风险概率", "中风险概率", "高风险概率"]].to_numpy(float)
    pred = p.argmax(axis=1)
    c = source["预测可靠度C"].to_numpy(float)
    errors = pred != y
    order = np.argsort(-c)
    rows = []
    for coverage in [1.00, .95, .90, .80, .70]:
        n_auto = max(1, int(math.floor(len(source) * coverage)))
        auto = order[:n_auto]
        review = order[n_auto:]
        auto_metrics = metric_row(y[auto], p[auto])
        captured = int(errors[review].sum()) if len(review) else 0
        rows.append({
            "预测来源": source_name,
            "自动覆盖率": coverage,
            "人工复核率": 1.0 - coverage,
            "自动样本数": n_auto,
            "人工复核样本数": len(source) - n_auto,
            "自动部分Macro F1": auto_metrics["Macro F1"],
            "自动部分高风险Recall": auto_metrics["高风险Recall"],
            "错误捕获率": captured / max(int(errors.sum()), 1),
            "进入复核的错误数": captured,
            "全部错误数": int(errors.sum()),
        })
    return pd.DataFrame(rows)


def run_e6(
    df: pd.DataFrame, y: np.ndarray, oof_a1: pd.DataFrame, model_name: str, scheme: str
) -> tuple[pd.DataFrame, pd.DataFrame]:
    base = oof_a1.rename(columns={"真实标签编码": "真实标签编码"}).copy()
    base["预测来源"] = "重复交叉验证OOF"
    loo = leave_one_variety_predictions(df, y, model_name, scheme)
    noise = fixed_stress_predictions(df, y, model_name, scheme, "noise", .10)
    missing = fixed_stress_predictions(df, y, model_name, scheme, "missing", .10)
    keep = ["预测来源", "原始索引", ID_COLUMN, "真实标签编码", "预测标签编码", "低风险概率", "中风险概率", "高风险概率", "风险指数R", "预测可靠度C"]
    sources = pd.concat([base[keep], loo[keep], noise[keep], missing[keep]], ignore_index=True)
    combined = selective_table(sources)
    by_source = pd.concat([selective_table(g, name) for name, g in sources.groupby("预测来源")], ignore_index=True)
    _csv(combined, "E6_selective_prediction.csv")
    _csv(by_source, "E6_selective_prediction_by_source.csv")
    _csv(sources, "E6_reliability_sources.csv", RESULT_PREDICTIONS_DIR)

    fig, ax = plt.subplots(figsize=(8.5, 5.6))
    ax.plot(combined["自动覆盖率"] * 100, combined["自动部分Macro F1"], marker="o", lw=2.2, color="#678D7B")
    ax.invert_xaxis()
    ax.set(title="自动覆盖率—Macro F1 选择性预测曲线", xlabel="自动覆盖率（%）", ylabel="自动部分 Macro F1", ylim=(0, 1.05))
    ax.grid(alpha=.25)
    fig.tight_layout()
    _save_figure(fig, "fig_coverage_performance.png")

    fig, ax = plt.subplots(figsize=(8.5, 5.6))
    ax.plot(combined["人工复核率"] * 100, combined["错误捕获率"] * 100, marker="o", lw=2.2, color="#A76C64")
    ax.set(title="人工复核率—错误捕获率曲线", xlabel="人工复核率（%）", ylabel="错误捕获率（%）", ylim=(0, 105))
    ax.grid(alpha=.25)
    fig.tight_layout()
    _save_figure(fig, "fig_error_capture.png")
    return combined, sources


def run_e12(df: pd.DataFrame, y: np.ndarray, oof: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
    a0, a1, b = (oof[s].sort_values("原始索引").reset_index(drop=True) for s in ["A0", "A1", "B"])
    p = a1[["低风险概率", "中风险概率", "高风险概率"]].to_numpy()
    pred = p.argmax(axis=1)
    r = a1["风险指数R"].to_numpy(float)
    c = a1["预测可靠度C"].to_numpy(float)
    conflict = (
        a0["预测标签编码"].to_numpy() != a1["预测标签编码"].to_numpy()
    ) | (
        a1["预测标签编码"].to_numpy() != b["预测标签编码"].to_numpy()
    )
    numeric = df[ENV_NUMERIC + MONITOR_NUMERIC].astype(float)
    q1, q3 = numeric.quantile(.25), numeric.quantile(.75)
    iqr = (q3 - q1).replace(0, 1)
    anomaly_count = ((numeric.lt(q1 - 1.5 * iqr)) | (numeric.gt(q3 + 1.5 * iqr))).sum(axis=1).to_numpy()
    priority = pd.DataFrame({
        "风险指数秩": pd.Series(r).rank(pct=True),
        "高风险概率秩": pd.Series(p[:, 2]).rank(pct=True),
        "低可靠度秩": pd.Series(1 - c).rank(pct=True),
        "阶段冲突": conflict.astype(float),
        "异常规则归一化": anomaly_count / max(anomaly_count.max(), 1),
    }).mean(axis=1).to_numpy()
    true_high = y == 2
    uncertain_cut = float(np.quantile(c, .25))
    s2 = (pred == 2) | ((pred == 1) & ((c <= uncertain_cut) | (p[:, 2] >= .30))) | conflict | (anomaly_count >= 2)
    masks: list[tuple[str, np.ndarray, str]] = [
        ("S0 统一防控基准", np.ones(len(df), dtype=bool), "全部地块进入规则情景候选"),
        ("S1 仅高风险优先", pred == 2, "A1 OOF预测为高风险"),
        ("S2 高风险+不确定中风险联合复核", s2, "高风险、低可靠度或近阈值中风险、阶段冲突、异常规则联合"),
    ]
    for rate in [.10, .20, .30]:
        k = int(math.ceil(len(df) * rate))
        idx = np.argsort(-priority)[:k]
        mask = np.zeros(len(df), dtype=bool); mask[idx] = True
        masks.append((f"S3 Top-{int(rate*100)}%", mask, "五项等权百分位秩聚合，无经验权重调参"))
    rows = []
    total_high = int(true_high.sum())
    for name, mask, rule in masks:
        captured = int((mask & true_high).sum())
        rows.append({
            "策略": name, "排序或入选规则": rule, "候选地块数": int(mask.sum()), "人工复核地块数": int(mask.sum()),
            "高风险覆盖率": captured / max(total_high, 1), "高风险漏报数": total_high - captured,
            "人工复核率": float(mask.mean()), "潜在避免非必要干预数": int((~mask).sum()),
            "高风险捕获效率": captured / max(int(mask.sum()), 1), "结果性质": "规则情景模拟/决策情景估计，非田间实测减药效果",
        })
    strategies = pd.DataFrame(rows)
    _csv(strategies, "E12_decision_strategy.csv")

    threshold_rows = []
    for threshold in [.30, .40, .50, .60, .70]:
        mask = p[:, 2] >= threshold
        captured = int((mask & true_high).sum())
        threshold_rows.append({
            "高风险概率阈值": threshold, "候选数": int(mask.sum()), "高风险Recall": captured / max(total_high, 1),
            "高风险漏报数": total_high - captured, "潜在避免非必要干预数": int((~mask).sum()), "人工负担": float(mask.mean()),
        })
    thresholds = pd.DataFrame(threshold_rows)
    _csv(thresholds, "E12_threshold_sensitivity.csv")

    decision_detail = pd.DataFrame({
        "原始索引": np.arange(len(df)), ID_COLUMN: df[ID_COLUMN], "真实风险等级": df[TARGET],
        "A0预测": a0["预测风险等级"], "A1预测": a1["预测风险等级"], "B预测": b["预测风险等级"],
        "高风险概率": p[:, 2], "风险指数R": r, "预测可靠度C": c, "阶段冲突": conflict,
        "异常规则数": anomaly_count, "等权秩综合优先级": priority,
    }).sort_values("等权秩综合优先级", ascending=False)
    _csv(decision_detail, "E12_decision_priority_detail.csv", RESULT_PREDICTIONS_DIR)

    fig, ax1 = plt.subplots(figsize=(11, 6))
    x = np.arange(len(strategies))
    ax1.bar(x, strategies["人工复核率"] * 100, color="#9BB5A8", label="人工复核率")
    ax1.set_ylabel("人工复核率（%）")
    ax1.set_xticks(x, [x.replace(" ", "\n", 1) for x in strategies["策略"]], fontsize=9)
    ax2 = ax1.twinx()
    ax2.plot(x, strategies["高风险覆盖率"] * 100, color="#A76560", marker="o", lw=2.2, label="高风险覆盖率")
    ax2.set_ylabel("高风险覆盖率（%）"); ax2.set_ylim(0, 105)
    ax1.set_title("减药决策策略 S0—S3：覆盖与人工负担权衡")
    fig.tight_layout()
    _save_figure(fig, "fig_decision_strategy.png")

    fig, ax1 = plt.subplots(figsize=(9, 5.8))
    ax1.plot(thresholds["高风险概率阈值"], thresholds["高风险Recall"] * 100, marker="o", color="#A76560", label="高风险Recall")
    ax1.set(xlabel="高风险概率阈值", ylabel="高风险Recall（%）", title="风险阈值—高风险覆盖—人工负担关系")
    ax2 = ax1.twinx()
    ax2.plot(thresholds["高风险概率阈值"], thresholds["人工负担"] * 100, marker="s", color="#6E8F9E", label="人工负担")
    ax2.set_ylabel("人工负担（%）")
    ax1.grid(alpha=.25)
    fig.tight_layout()
    _save_figure(fig, "fig_threshold_tradeoff.png")
    return strategies, thresholds


def save_environment(model_name: str, scheme: str) -> None:
    payload = {
        "python": sys.version,
        "platform": platform.platform(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "scipy": scipy.__version__,
        "scikit_learn": sklearn.__version__,
        "random_state": RANDOM_STATE,
        "repeated_cv": {"n_splits": 5, "n_repeats": 10, "total_test_folds": 50},
        "deployment_candidate": model_name,
        "recommended_feature_scheme": scheme,
    }
    _json(RESULTS_DIR / "environment_and_parameters.json", payload)


def run_first_priority() -> dict[str, Any]:
    ensure_directories()
    for path in [RESULT_TABLES_DIR, RESULT_FIGURES_DIR, RESULT_PREDICTIONS_DIR, RESULT_LOGS_DIR]:
        path.mkdir(parents=True, exist_ok=True)
    setup_chinese_plotting()
    df = load_raw_data()
    y = df[TARGET].map(RISK_TO_INT).to_numpy(int)
    started = time.perf_counter()
    e2, _ = run_e2(df, y)
    model_name = choose_deployment_model(e2)
    e3, _, scheme = run_e3(df, y, model_name)
    e1, e4, oof = run_e4_e1(df, y, model_name, scheme)
    e5, e5_stats = run_e5(oof["A1"])
    e6, reliability_sources = run_e6(df, y, oof["A1"], model_name, scheme)
    e12, thresholds = run_e12(df, y, oof)
    for stage in STAGES:
        stage_scheme = scheme if stage != "A0" else (scheme if scheme in {"F0", "F1", "F4"} else "F0")
        final_model = make_competition_pipeline(stage, model_name, stage_scheme).fit(df[STAGES[stage]["features"]], y)
        joblib.dump(final_model, MODELS_DIR / f"competition_{stage}_deployment_model.pkl")
    save_environment(model_name, scheme)
    result = {
        "status": "success",
        "elapsed_seconds": time.perf_counter() - started,
        "deployment_model": model_name,
        "feature_scheme": scheme,
        "E1": e1.to_dict("records"),
        "E3": e3.to_dict("records"),
        "E4": e4.to_dict("records"),
        "E5": e5_stats.to_dict("records"),
        "E6": e6.to_dict("records"),
        "E12": e12.to_dict("records"),
        "artifacts": {
            "tables": len(list(RESULT_TABLES_DIR.glob("E*.csv"))),
            "figures": len(list(RESULT_FIGURES_DIR.glob("*.png"))),
            "predictions": len(list(RESULT_PREDICTIONS_DIR.glob("*.csv"))),
        },
    }
    _json(RESULT_LOGS_DIR / "first_priority_run.json", result)
    print(json.dumps({
        "status": result["status"], "elapsed_seconds": result["elapsed_seconds"],
        "deployment_model": model_name, "feature_scheme": scheme, "artifacts": result["artifacts"],
    }, ensure_ascii=False, indent=2))
    return result


if __name__ == "__main__":
    run_first_priority()
