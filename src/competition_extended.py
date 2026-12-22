"""竞赛实验第二、三优先级：鲁棒性、泛化、否证、解释与气象情景。"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency
from sklearn.compose import ColumnTransformer
from sklearn.feature_selection import mutual_info_classif
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import RepeatedStratifiedKFold, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from competition_experiments import (
    COLORS,
    ENV_NUMERIC,
    ID_COLUMN,
    METRIC_COLUMNS,
    MONITOR_NUMERIC,
    RANDOM_STATE,
    RESULT_FIGURES_DIR,
    RESULT_LOGS_DIR,
    RESULT_PREDICTIONS_DIR,
    RESULT_TABLES_DIR,
    RESULTS_DIR,
    RISK_ORDER,
    STAGES,
    TARGET,
    VARIETY_COLUMN,
    _aligned_proba,
    _csv,
    _json,
    _save_figure,
    leave_one_variety_predictions,
    make_competition_pipeline,
    metric_row,
    perturb_numeric,
    reliability,
    risk_index,
)
from config import PEST_COLUMN, RISK_TO_INT, VALIDATION_DIR, ensure_directories
from data_loader import load_raw_data
from utils import setup_chinese_plotting


def read_configuration() -> tuple[str, str]:
    path = RESULTS_DIR / "environment_and_parameters.json"
    if not path.exists():
        raise FileNotFoundError("请先运行 competition_experiments.py 完成第一优先级实验。")
    data = json.loads(path.read_text(encoding="utf-8"))
    return str(data["deployment_candidate"]), str(data["recommended_feature_scheme"])


def _prediction_frame(
    df: pd.DataFrame,
    y: np.ndarray,
    indices: np.ndarray,
    p: np.ndarray,
    source: str,
    fold: int,
) -> pd.DataFrame:
    return pd.DataFrame({
        "预测来源": source,
        "折": fold,
        "原始索引": indices,
        ID_COLUMN: df.iloc[indices][ID_COLUMN].to_numpy(),
        "真实标签编码": y[indices],
        "预测标签编码": p.argmax(axis=1),
        "低风险概率": p[:, 0],
        "中风险概率": p[:, 1],
        "高风险概率": p[:, 2],
        "风险指数R": risk_index(p),
        "预测可靠度C": reliability(p),
    })


def run_e7(df: pd.DataFrame, y: np.ndarray, model_name: str, scheme: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """仅扰动各折测试数据；训练折保持干净，插补器在 Pipeline 内拟合。"""
    splitter = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    X = df[STAGES["A1"]["features"]].copy()
    caches: list[tuple[int, Any, np.ndarray, np.ndarray, pd.DataFrame]] = []
    clean_parts: list[pd.DataFrame] = []
    for fold, (train_idx, test_idx) in enumerate(splitter.split(X, y), 1):
        pipe = make_competition_pipeline("A1", model_name, scheme).fit(X.iloc[train_idx], y[train_idx])
        clean_p = _aligned_proba(pipe, X.iloc[test_idx])
        clean_parts.append(_prediction_frame(df, y, test_idx, clean_p, "干净基线", fold))
        caches.append((fold, pipe, train_idx, test_idx, X.iloc[test_idx].copy()))
    clean = pd.concat(clean_parts, ignore_index=True)
    review_threshold = float(clean["预测可靠度C"].quantile(.20))

    all_parts = [clean]
    noise_rows = []
    for level in [0.0, .05, .10, .20]:
        parts = []
        for fold, pipe, train_idx, test_idx, test_x in caches:
            rng = np.random.default_rng(RANDOM_STATE + fold * 100 + int(level * 1000))
            stressed = test_x if level == 0 else perturb_numeric(test_x, level, rng)
            p = _aligned_proba(pipe, stressed)
            parts.append(_prediction_frame(df, y, test_idx, p, f"噪声±{int(level*100)}%", fold))
        predictions = pd.concat(parts, ignore_index=True)
        prob = predictions[["低风险概率", "中风险概率", "高风险概率"]].to_numpy()
        metrics = metric_row(predictions["真实标签编码"].to_numpy(int), prob)
        predictions["是否人工复核"] = predictions["预测可靠度C"] < review_threshold
        noise_rows.append({
            "噪声水平": f"±{int(level*100)}%", "相对扰动": level,
            "Macro F1": metrics["Macro F1"], "Macro Recall": metrics["Macro Recall"],
            "高风险Recall": metrics["高风险Recall"], "Brier": metrics["Brier Score"],
            "人工复核率": float(predictions["是否人工复核"].mean()), "固定可靠度阈值": review_threshold,
        })
        if level > 0:
            all_parts.append(predictions)
    noise = pd.DataFrame(noise_rows)
    _csv(noise, "E7_noise_robustness.csv")

    missing_rows = []
    for level in [.05, .10, .20]:
        parts = []
        for fold, pipe, train_idx, test_idx, test_x in caches:
            rng = np.random.default_rng(RANDOM_STATE + fold * 200 + int(level * 1000))
            stressed = test_x.copy()
            cols = ENV_NUMERIC + MONITOR_NUMERIC
            stressed = stressed.astype({col: "float64" for col in cols})
            mask = rng.random((len(stressed), len(cols))) < level
            stressed.loc[:, cols] = stressed[cols].mask(mask)
            p = _aligned_proba(pipe, stressed)
            parts.append(_prediction_frame(df, y, test_idx, p, f"缺失{int(level*100)}%", fold))
        predictions = pd.concat(parts, ignore_index=True)
        prob = predictions[["低风险概率", "中风险概率", "高风险概率"]].to_numpy()
        metrics = metric_row(predictions["真实标签编码"].to_numpy(int), prob)
        predictions["是否人工复核"] = predictions["预测可靠度C"] < review_threshold
        missing_rows.append({
            "缺失率": level, "Macro F1": metrics["Macro F1"], "Macro Recall": metrics["Macro Recall"],
            "高风险Recall": metrics["高风险Recall"], "Brier": metrics["Brier Score"],
            "人工复核率": float(predictions["是否人工复核"].mean()), "固定可靠度阈值": review_threshold,
        })
        all_parts.append(predictions)
    missing = pd.DataFrame(missing_rows)
    _csv(missing, "E7_missing_robustness.csv")

    ood_parts = []
    ood_summary_rows = []
    for scenario in ["高湿低光边界", "高温干旱边界", "多变量上界压力"]:
        scenario_parts = []
        detected_flags = []
        for fold, pipe, train_idx, test_idx, test_x in caches:
            train_num = X.iloc[train_idx][ENV_NUMERIC + MONITOR_NUMERIC].astype(float)
            q1, q3 = train_num.quantile(.25), train_num.quantile(.75)
            iqr = (q3 - q1).replace(0, 1)
            lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            stressed = test_x.copy()
            if scenario == "高湿低光边界":
                stressed["相对湿度"] = min(100.0, float(upper["相对湿度"] + .2 * iqr["相对湿度"]))
                stressed["土壤湿度"] = min(100.0, float(upper["土壤湿度"] + .2 * iqr["土壤湿度"]))
                stressed["日照时数"] = max(0.0, float(lower["日照时数"] - .2 * iqr["日照时数"]))
                stressed["降水量"] = max(0.0, float(upper["降水量"] + .2 * iqr["降水量"]))
            elif scenario == "高温干旱边界":
                stressed["平均气温"] = float(upper["平均气温"] + .2 * iqr["平均气温"])
                stressed["相对湿度"] = max(0.0, float(lower["相对湿度"] - .2 * iqr["相对湿度"]))
                stressed["土壤湿度"] = max(0.0, float(lower["土壤湿度"] - .2 * iqr["土壤湿度"]))
            else:
                for col in ENV_NUMERIC + MONITOR_NUMERIC:
                    value = float(upper[col] + .2 * iqr[col])
                    if col in {"相对湿度", "土壤湿度"}:
                        value = min(value, 100.0)
                    stressed[col] = max(value, 0.0) if col != "平均气温" else value
            numeric = stressed[ENV_NUMERIC + MONITOR_NUMERIC].astype(float)
            detected = numeric.lt(lower, axis=1).any(axis=1) | numeric.gt(upper, axis=1).any(axis=1)
            p = _aligned_proba(pipe, stressed)
            part = _prediction_frame(df, y, test_idx, p, f"OOD-{scenario}", fold)
            part["异常类型"] = scenario
            part["异常识别"] = detected.to_numpy()
            part["是否人工复核"] = detected.to_numpy() | (part["预测可靠度C"] < review_threshold)
            scenario_parts.append(part)
            detected_flags.extend(detected.tolist())
        scenario_frame = pd.concat(scenario_parts, ignore_index=True)
        ood_parts.append(scenario_frame)
        ood_summary_rows.append({
            "异常类型": scenario, "样本数": len(scenario_frame), "异常识别率": float(np.mean(detected_flags)),
            "人工复核率": float(scenario_frame["是否人工复核"].mean()),
            "平均可靠度": float(scenario_frame["预测可靠度C"].mean()),
        })
    ood = pd.DataFrame(ood_summary_rows)
    _csv(ood, "E7_ood_stress.csv")
    ood_detail = pd.concat(ood_parts, ignore_index=True)
    all_parts.append(ood_detail)
    robustness_predictions = pd.concat(all_parts, ignore_index=True, sort=False)
    _csv(robustness_predictions, "robustness_predictions.csv", RESULT_PREDICTIONS_DIR)

    fig, ax = plt.subplots(figsize=(8.8, 5.7))
    ax.plot(noise["相对扰动"] * 100, noise["Macro F1"], marker="o", label="Macro F1", color="#648A78")
    ax.plot(noise["相对扰动"] * 100, noise["高风险Recall"], marker="s", label="高风险Recall", color="#A96C64")
    ax.set(title="数值噪声扰动鲁棒性", xlabel="相对噪声幅度（%）", ylabel="性能", ylim=(0, 1.05))
    ax.legend(frameon=False); ax.grid(alpha=.25); fig.tight_layout()
    _save_figure(fig, "fig_noise_robustness.png")

    fig, ax = plt.subplots(figsize=(8.8, 5.7))
    ax.plot(missing["缺失率"] * 100, missing["Macro F1"], marker="o", label="Macro F1", color="#648A78")
    ax.plot(missing["缺失率"] * 100, missing["高风险Recall"], marker="s", label="高风险Recall", color="#A96C64")
    ax.plot(missing["缺失率"] * 100, missing["人工复核率"], marker="^", label="人工复核率", color="#7B8792")
    ax.set(title="随机缺失数据鲁棒性", xlabel="随机缺失率（%）", ylabel="比例", ylim=(0, 1.05))
    ax.legend(frameon=False); ax.grid(alpha=.25); fig.tight_layout()
    _save_figure(fig, "fig_missing_robustness.png")
    return noise, missing, ood


def run_e8(df: pd.DataFrame, y: np.ndarray, model_name: str, scheme: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    predictions = leave_one_variety_predictions(df, y, model_name, scheme)
    rows = []
    for variety, g in predictions.groupby("留出品种", sort=False):
        p = g[["低风险概率", "中风险概率", "高风险概率"]].to_numpy()
        m = metric_row(g["真实标签编码"].to_numpy(int), p)
        rows.append({
            "留出品种": variety, "样本数": len(g), "Macro F1": m["Macro F1"],
            "Macro Recall": m["Macro Recall"], "高风险Recall": m["高风险Recall"],
            "Log Loss": m["Log Loss"], "Brier": m["Brier Score"],
        })
    summary = pd.DataFrame(rows)
    _csv(summary, "E8_leave_one_variety.csv")
    _csv(predictions, "leave_one_variety_predictions.csv", RESULT_PREDICTIONS_DIR)

    fig, ax = plt.subplots(figsize=(8.8, 5.7))
    x = np.arange(len(summary)); width = .36
    ax.bar(x - width/2, summary["Macro F1"], width, color="#82A694", label="Macro F1")
    ax.bar(x + width/2, summary["高风险Recall"], width, color="#B77B73", label="高风险Recall")
    ax.set_xticks(x, summary["留出品种"])
    ax.set(title="留一品种跨域泛化性能", xlabel="完整留出的果树品种", ylabel="性能", ylim=(0, 1.05))
    ax.legend(frameon=False); ax.grid(axis="y", alpha=.25); fig.tight_layout()
    _save_figure(fig, "fig_leave_one_variety.png")
    return summary, predictions


def _single_feature_pipeline(column: str, categorical: bool) -> Pipeline:
    if categorical:
        pre = ColumnTransformer([("cat", Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]), [column])])
    else:
        pre = ColumnTransformer([("num", Pipeline([
            ("imputer", SimpleImputer(strategy="median")), ("scale", StandardScaler()),
        ]), [column])])
    return Pipeline([("preprocess", pre), ("model", LogisticRegression(max_iter=4000, class_weight="balanced", random_state=RANDOM_STATE))])


def _fivefold_probabilities(pipe_factory: Any, X: pd.DataFrame, y: np.ndarray) -> np.ndarray:
    out = np.zeros((len(X), 3), dtype=float)
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    for train, test in cv.split(X, y):
        pipe = pipe_factory().fit(X.iloc[train], y[train])
        out[test] = _aligned_proba(pipe, X.iloc[test])
    return out


def run_e9(df: pd.DataFrame, y: np.ndarray, model_name: str, scheme: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    cross = pd.crosstab(df[PEST_COLUMN], df[TARGET])
    chi2, p_value, dof, _ = chi2_contingency(cross)
    n = cross.to_numpy().sum()
    phi2 = chi2 / n
    r, k = cross.shape
    cramer_v = math.sqrt(phi2 / max(min(k - 1, r - 1), 1))
    pest_codes = pd.factorize(df[PEST_COLUMN])[0].reshape(-1, 1)
    mutual_info = float(mutual_info_classif(pest_codes, y, discrete_features=True, random_state=RANDOM_STATE)[0])
    stats = pd.DataFrame([{
        "检验": "病虫害类型×风险等级", "卡方统计量": chi2, "自由度": dof, "p值": p_value,
        "Cramers V": cramer_v, "互信息": mutual_info, "样本数": n,
    }])
    _csv(cross.reset_index(), "E9_leakage_crosstab.csv")
    conditional = pd.crosstab(df[PEST_COLUMN], df[TARGET], normalize="index").reset_index()
    _csv(conditional, "E9_leakage_conditional_probability.csv")
    _csv(stats, "E9_leakage_statistics.csv")

    variants = [
        ("病虫害类型单变量", df[[PEST_COLUMN]], lambda: _single_feature_pipeline(PEST_COLUMN, True)),
        ("病株数单变量", df[["近7天病株数"]], lambda: _single_feature_pipeline("近7天病株数", False)),
        ("虫口密度单变量", df[["近7天虫口密度"]], lambda: _single_feature_pipeline("近7天虫口密度", False)),
        ("完整A1", df[STAGES["A1"]["features"]], lambda: make_competition_pipeline("A1", model_name, scheme)),
        ("完整B", df[STAGES["B"]["features"]], lambda: make_competition_pipeline("B", model_name, scheme)),
    ]
    single_rows = []
    for name, X, factory in variants:
        p = _fivefold_probabilities(factory, X, y)
        single_rows.append({"输入方案": name, **metric_row(y, p)})
    single = pd.DataFrame(single_rows)
    _csv(single, "E9_single_variable_predictability.csv")

    true_score = float(single.loc[single["输入方案"] == "完整A1", "Macro F1"].iloc[0])
    X = df[STAGES["A1"]["features"]]
    permutation_rows = []
    rng = np.random.default_rng(RANDOM_STATE)
    for round_no in range(1, 51):
        shuffled = rng.permutation(y)
        p = _fivefold_probabilities(lambda: make_competition_pipeline("A1", model_name, scheme), X, shuffled)
        score = float(f1_score(shuffled, p.argmax(axis=1), labels=[0, 1, 2], average="macro", zero_division=0))
        permutation_rows.append({"置换轮次": round_no, "置换Macro F1": score, "原模型真实Macro F1": true_score})
    permutation = pd.DataFrame(permutation_rows)
    permutation["置换均值"] = permutation["置换Macro F1"].mean()
    permutation["置换标准差"] = permutation["置换Macro F1"].std(ddof=1)
    permutation["置换最大值"] = permutation["置换Macro F1"].max()
    permutation["置换最小值"] = permutation["置换Macro F1"].min()
    permutation["经验p值"] = (1 + (permutation["置换Macro F1"] >= true_score).sum()) / (1 + len(permutation))
    _csv(permutation, "E9_permutation_test.csv")

    fig, ax = plt.subplots(figsize=(8.8, 5.7))
    ax.hist(permutation["置换Macro F1"], bins=12, color="#A8BAB1", edgecolor="white", alpha=.9)
    ax.axvline(true_score, color="#A45F59", lw=2.4, label=f"真实标签：{true_score:.3f}")
    ax.set(title="标签置换否证：置换得分分布与真实模型得分", xlabel="Macro F1", ylabel="频数")
    ax.legend(frameon=False); ax.grid(axis="y", alpha=.2); fig.tight_layout()
    _save_figure(fig, "fig_permutation.png")
    return single, permutation


def _clean_feature_name(name: str) -> str:
    return name.replace("num__", "").replace("cat__", "").replace("果树品种_", "品种=").replace("病虫害类型_", "类型=")


def run_e10(df: pd.DataFrame, y: np.ndarray, model_name: str, scheme: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    if model_name != "Logistic Regression":
        raise RuntimeError(f"当前一致解释实现要求部署模型为逻辑回归，实际选择为 {model_name}。")
    X = df[STAGES["A1"]["features"]]
    pipe = make_competition_pipeline("A1", model_name, scheme).fit(X, y)
    engineered = pipe.named_steps["features"].transform(X)
    transformed = np.asarray(pipe.named_steps["preprocess"].transform(engineered), dtype=float)
    names = [_clean_feature_name(x) for x in pipe.named_steps["preprocess"].get_feature_names_out()]
    estimator: LogisticRegression = pipe.named_steps["model"]
    coef = np.asarray(estimator.coef_, dtype=float)
    centered = transformed - transformed.mean(axis=0, keepdims=True)
    linear_shap = centered[:, None, :] * coef[None, :, :]
    mean_abs_shap = np.mean(np.abs(linear_shap), axis=(0, 1))
    mean_abs_coef = np.mean(np.abs(coef), axis=0)
    global_table = pd.DataFrame({
        "特征": names, "平均绝对线性SHAP": mean_abs_shap, "平均绝对标准化系数": mean_abs_coef,
        "解释模型": "A1最终部署逻辑回归（同一Pipeline）",
    }).sort_values("平均绝对线性SHAP", ascending=False).reset_index(drop=True)
    global_table["全局排名"] = np.arange(1, len(global_table) + 1)
    _csv(global_table, "E10_global_feature_importance.csv")

    p = _aligned_proba(pipe, X)
    high_sample = int(np.argmax(p[:, 2])); low_sample = int(np.argmax(p[:, 0]))
    local_rows = []
    for sample_type, sample_idx, class_idx in [("高风险代表样本", high_sample, 2), ("低风险代表样本", low_sample, 0)]:
        values = linear_shap[sample_idx, class_idx]
        for rank, j in enumerate(np.argsort(np.abs(values))[::-1][:12], 1):
            local_rows.append({
                "样本类型": sample_type, "原始索引": sample_idx, ID_COLUMN: df.iloc[sample_idx][ID_COLUMN],
                "解释类别": RISK_ORDER[class_idx], "排名": rank, "特征": names[j],
                "线性SHAP贡献": values[j], "标准化系数": coef[class_idx, j],
            })
    _csv(pd.DataFrame(local_rows), "E10_local_explanations.csv")

    splitter = RepeatedStratifiedKFold(n_splits=5, n_repeats=10, random_state=RANDOM_STATE)
    rank_records: dict[str, list[float]] = {name: [] for name in names}
    top5 = {name: 0 for name in names}; top10 = {name: 0 for name in names}; importance = {name: [] for name in names}
    for train, test in splitter.split(X, y):
        fold_pipe = make_competition_pipeline("A1", model_name, scheme).fit(X.iloc[train], y[train])
        fold_names = [_clean_feature_name(x) for x in fold_pipe.named_steps["preprocess"].get_feature_names_out()]
        fold_coef = np.mean(np.abs(np.asarray(fold_pipe.named_steps["model"].coef_)), axis=0)
        order = np.argsort(-fold_coef)
        ranks = np.empty(len(order), dtype=int); ranks[order] = np.arange(1, len(order) + 1)
        for j, name in enumerate(fold_names):
            importance.setdefault(name, []).append(float(fold_coef[j]))
            rank_records.setdefault(name, []).append(float(ranks[j]))
            if ranks[j] <= 5: top5[name] = top5.get(name, 0) + 1
            if ranks[j] <= 10: top10[name] = top10.get(name, 0) + 1
    stability = pd.DataFrame([{
        "特征": name, "进入Top5次数": top5.get(name, 0), "进入Top10次数": top10.get(name, 0),
        "平均排名": float(np.mean(rank_records.get(name, [np.nan]))),
        "平均绝对标准化系数": float(np.mean(importance.get(name, [np.nan]))), "重复模型数": 50,
    } for name in importance]).sort_values(["进入Top5次数", "平均排名"], ascending=[False, True]).reset_index(drop=True)
    _csv(stability, "E10_feature_stability.csv")
    joblib.dump(pipe, Path(RESULTS_DIR).parent / "models" / "competition_A1_deployment_model.pkl")

    top = global_table.head(10).sort_values("平均绝对线性SHAP")
    fig, ax = plt.subplots(figsize=(9, 6.4))
    ax.barh(top["特征"], top["平均绝对线性SHAP"], color="#789C89")
    ax.set(title="A1部署逻辑回归：全局 SHAP Top10", xlabel="平均 |线性SHAP值|（三类别综合）")
    ax.grid(axis="x", alpha=.25); fig.tight_layout()
    _save_figure(fig, "fig_shap_top10.png")

    stable_top = stability.head(12).sort_values("进入Top10次数")
    fig, ax = plt.subplots(figsize=(9, 6.4))
    ax.barh(stable_top["特征"], stable_top["进入Top10次数"], color="#8097A6")
    ax.set(title="特征重要性稳定性（50个重复交叉验证模型）", xlabel="进入 Top10 的次数", xlim=(0, 50))
    ax.grid(axis="x", alpha=.25); fig.tight_layout()
    _save_figure(fig, "fig_feature_stability.png")
    return global_table, stability


def _longest_run(flag: pd.Series) -> int:
    best = current = 0
    for value in flag.astype(bool):
        current = current + 1 if value else 0
        best = max(best, current)
    return best


def run_e13() -> tuple[pd.DataFrame, pd.DataFrame]:
    files = sorted(VALIDATION_DIR.glob("NASA_POWER*洛川*.csv"))
    if not files:
        raise FileNotFoundError("未找到洛川 NASA POWER 真实气象情景数据。")
    data = pd.read_csv(files[0])
    data["日期"] = pd.to_datetime(data["日期"])
    data["月份"] = data["日期"].dt.to_period("M").astype(str)
    rh = data["相对湿度_百分比"]
    rain = data["降水量_毫米"]
    temp = data["日平均气温_摄氏度"]
    solar = data["地表太阳辐射_千瓦时每平方米每天"]
    wind = data["2米风速_米每秒"]
    data["连续高湿窗口"] = rh.rolling(3, min_periods=3).min().ge(75)
    data["连续降雨窗口"] = rain.rolling(3, min_periods=3).sum().ge(10)
    data["高温窗口"] = temp.ge(28)
    data["低光窗口"] = solar.le(solar.quantile(.20))
    data["风速异常窗口"] = wind.ge(wind.quantile(.90))
    indicators = ["连续高湿窗口", "连续降雨窗口", "高温窗口", "低光窗口", "风速异常窗口"]
    data["环境风险窗口得分"] = data[indicators].sum(axis=1)
    data["情景风险变化"] = pd.cut(data["环境风险窗口得分"], [-1, 0, 1, 5], labels=["平稳", "关注", "上升"])
    _csv(data, "E13_daily_weather_windows.csv", RESULT_PREDICTIONS_DIR)

    rows = []
    for month, g in data.groupby("月份"):
        counts = {c: int(g[c].sum()) for c in indicators}
        active = [name.replace("窗口", "") for name, count in counts.items() if count > 0]
        score = int((g["环境风险窗口得分"] >= 2).sum())
        if score >= 3:
            change, priority, response = "明显上升", "高", "24—48小时内加密巡查"
        elif int((g["环境风险窗口得分"] >= 1).sum()) >= 5:
            change, priority, response = "阶段性上升", "中", "3日内复核并关注连续天气"
        else:
            change, priority, response = "总体平稳", "常规", "按5—7日周期巡查"
        advice = "优先排水、改善通风透光并开展病叶巡查" if counts["连续高湿窗口"] + counts["连续降雨窗口"] else "维持监测，天气转折后复核"
        rows.append({
            "区域": "陕西省延安市洛川县", "时段": month,
            "环境状态": "、".join(active) if active else "未触发主要连续窗口",
            "情景风险变化": change, "巡查优先级": priority, "建议响应时间": response,
            "防控建议类型": advice, "月均温_摄氏度": float(g["日平均气温_摄氏度"].mean()),
            "月均相对湿度_%": float(g["相对湿度_百分比"].mean()), "月累计降水_mm": float(g["降水量_毫米"].sum()),
            "连续高湿天窗数": counts["连续高湿窗口"], "连续降雨天窗数": counts["连续降雨窗口"],
            "高风险窗口天数": score, "数据定位": "区域—时段真实情景适配分析，不是外部准确率验证",
        })
    scenarios = pd.DataFrame(rows)
    _csv(scenarios, "E13_regional_temporal_scenarios.csv")

    fig, ax1 = plt.subplots(figsize=(12, 6.2))
    ax1.fill_between(data["日期"], data["环境风险窗口得分"], color="#9BB4A7", alpha=.55, step="mid")
    ax1.set(xlabel="日期", ylabel="环境风险窗口得分", title="洛川 2025 生长季区域—时段真实气象情景")
    ax1.set_ylim(0, max(3, int(data["环境风险窗口得分"].max()) + 1))
    ax2 = ax1.twinx()
    ax2.plot(data["日期"], data["相对湿度_百分比"], color="#6F8CA0", lw=1.2, alpha=.75, label="相对湿度")
    ax2.set_ylabel("相对湿度（%）")
    ax1.grid(alpha=.2); fig.tight_layout()
    _save_figure(fig, "fig_regional_scenario.png")
    return scenarios, data


def run_extended() -> dict[str, Any]:
    ensure_directories(); setup_chinese_plotting()
    model_name, scheme = read_configuration()
    df = load_raw_data(); y = df[TARGET].map(RISK_TO_INT).to_numpy(int)
    started = time.perf_counter()
    e7_noise, e7_missing, e7_ood = run_e7(df, y, model_name, scheme)
    e8, _ = run_e8(df, y, model_name, scheme)
    e9_single, e9_perm = run_e9(df, y, model_name, scheme)
    e10_global, e10_stability = run_e10(df, y, model_name, scheme)
    e13, _ = run_e13()
    result = {
        "status": "success", "elapsed_seconds": time.perf_counter() - started,
        "deployment_model": model_name, "feature_scheme": scheme,
        "E7": {"noise": e7_noise.to_dict("records"), "missing": e7_missing.to_dict("records"), "ood": e7_ood.to_dict("records")},
        "E8": e8.to_dict("records"),
        "E9": {"single": e9_single.to_dict("records"), "permutation_mean": float(e9_perm["置换Macro F1"].mean())},
        "E10_top10": e10_global.head(10).to_dict("records"),
        "E13": e13.to_dict("records"),
    }
    _json(RESULT_LOGS_DIR / "extended_run.json", result)
    print(json.dumps({"status": "success", "elapsed_seconds": result["elapsed_seconds"], "model": model_name, "scheme": scheme}, ensure_ascii=False, indent=2))
    return result


if __name__ == "__main__":
    run_extended()
