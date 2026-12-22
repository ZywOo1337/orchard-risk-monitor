from __future__ import annotations

import json
import math
import shutil
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from catboost import CatBoostClassifier, Pool
from scipy.stats import chi2_contingency
from sklearn.calibration import calibration_curve
from sklearn.inspection import PartialDependenceDisplay, permutation_importance
from sklearn.metrics import ConfusionMatrixDisplay, auc, precision_recall_curve, roc_curve
from sklearn.preprocessing import label_binarize
from statsmodels.stats.outliers_influence import variance_inflation_factor
from xgboost import DMatrix, XGBClassifier

from config import (
    DATA_DIR,
    DERIVED_NUMERIC_COLUMNS,
    FIGURES_DIR,
    FINAL_DIR,
    INT_TO_RISK,
    MODELS_DIR,
    OUTPUTS_DIR,
    PROCESSED_DIR,
    RAW_NUMERIC_COLUMNS,
    RISK_ORDER,
    RISK_TO_INT,
    TABLES_DIR,
    VALIDATION_DIR,
    ensure_directories,
)
from data_audit import cleaning_log, data_quality_tables, leakage_analysis
from data_loader import load_raw_data
from decision_engine import build_decision_table
from evaluate_models import evaluate_probabilistic_classifier
from external_data_loader import save_external_weather
from feature_engineering import add_descriptive_features
from scenario_analysis import DISCLAIMER, simulate_spray_scenarios
from train_models import ModelSystemResult, candidate_models, make_pipeline, train_model_system
from utils import PALETTE, save_figure, setup_chinese_plotting, write_json


def export_csv(frame: pd.DataFrame, name: str) -> Path:
    path = TABLES_DIR / f"{name}.csv"
    frame.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def build_prediction_frame(df: pd.DataFrame, result: ModelSystemResult) -> pd.DataFrame:
    proba = result.calibrated_model.predict_proba(df[result.feature_columns])
    pred = proba.argmax(axis=1)
    max_p = proba.max(axis=1)
    threshold = result.review_threshold["threshold"]
    out = pd.DataFrame({
        "地块ID": df["地块ID"].values,
        "低风险概率": proba[:, 0],
        "中风险概率": proba[:, 1],
        "高风险概率": proba[:, 2],
        "最终风险等级": [INT_TO_RISK[int(v)] for v in pred],
        "最大类别概率": max_p,
        "模型置信度": np.select([max_p < threshold, max_p < 0.80], ["低", "中"], default="高"),
        "是否建议人工复核": np.where(max_p < threshold, "是", "否"),
    })
    return out


def plot_leakage(leak: dict) -> None:
    setup_chinese_plotting()
    fig, ax = plt.subplots(figsize=(7.6, 5.4))
    sns.heatmap(leak["conditional_probability"], annot=True, fmt=".1%", cmap="YlOrRd", ax=ax,
                cbar_kws={"label": "P(风险等级 | 病虫害类型)"})
    ax.set_title("病虫害类型与风险等级条件概率")
    ax.set_xlabel("风险等级")
    ax.set_ylabel("病虫害类型编码")
    save_figure(fig, FIGURES_DIR / "01_病虫害类型_风险等级条件概率热力图")


def plot_eda(df: pd.DataFrame) -> None:
    setup_chinese_plotting()
    sns.set_theme(style="whitegrid", font="Microsoft YaHei")
    order = RISK_ORDER
    colors = [PALETTE[x] for x in order]

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    counts = df["风险等级"].value_counts().reindex(order)
    axes[0].bar(counts.index, counts.values, color=colors)
    axes[0].set_title("风险等级分布")
    axes[0].set_ylabel("样本数")
    for i, v in enumerate(counts.values):
        axes[0].text(i, v + 2, f"{v}\n{v/len(df):.1%}", ha="center")
    cross = pd.crosstab(df["果树品种"], df["风险等级"], normalize="index").reindex(columns=order)
    cross.plot(kind="bar", stacked=True, color=colors, ax=axes[1])
    axes[1].set_title("各果树品种风险构成")
    axes[1].set_xlabel("")
    axes[1].set_ylabel("占比")
    axes[1].legend(title="风险等级", frameon=False)
    save_figure(fig, FIGURES_DIR / "02_风险与品种分布")

    weather = ["平均气温", "相对湿度", "降水量", "日照时数", "土壤湿度", "风速"]
    fig, axes = plt.subplots(2, 3, figsize=(14, 8.5))
    for ax, col in zip(axes.ravel(), weather):
        sns.boxplot(data=df, x="风险等级", y=col, order=order, palette=colors, ax=ax, showfliers=True)
        ax.set_title(f"不同风险等级的{col}")
        ax.set_xlabel("")
    fig.suptitle("气象与土壤环境分层比较", fontsize=16, y=1.01)
    fig.tight_layout()
    save_figure(fig, FIGURES_DIR / "03_环境特征箱线图矩阵")

    monitor = ["近7天病株数", "近7天虫口密度", "近30天用药次数"]
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.8))
    for ax, col in zip(axes, monitor):
        sns.violinplot(data=df, x="风险等级", y=col, order=order, palette=colors, inner="quartile", ax=ax)
        ax.set_title(f"{col}分布")
        ax.set_xlabel("")
    save_figure(fig, FIGURES_DIR / "04_病虫监测与用药小提琴图")

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    sns.scatterplot(data=df, x="近7天病株数", y="近7天虫口密度", hue="风险等级",
                    hue_order=order, palette=PALETTE, size="近30天用药次数", sizes=(35, 180), ax=axes[0])
    axes[0].set_title("病株—虫口压力与风险")
    sns.scatterplot(data=df, x="相对湿度", y="土壤湿度", hue="风险等级",
                    hue_order=order, palette=PALETTE, style="果树品种", ax=axes[1])
    axes[1].set_title("空气—土壤湿度耦合画像")
    save_figure(fig, FIGURES_DIR / "05_风险压力散点图")

    numeric = df.select_dtypes(include=np.number)
    fig, ax = plt.subplots(figsize=(11, 8.5))
    sns.heatmap(numeric.corr(method="spearman"), cmap="RdYlGn_r", center=0, ax=ax,
                cbar_kws={"label": "Spearman相关系数"})
    ax.set_title("数值变量Spearman相关性")
    save_figure(fig, FIGURES_DIR / "06_相关性热力图")

    fig, axes = plt.subplots(2, 3, figsize=(14, 8))
    for ax, col in zip(axes.ravel(), weather):
        for risk in order:
            sns.kdeplot(data=df[df["风险等级"] == risk], x=col, label=risk, color=PALETTE[risk], ax=ax, fill=False)
        ax.set_title(f"{col}密度")
    axes[0, 0].legend(title="风险")
    fig.tight_layout()
    save_figure(fig, FIGURES_DIR / "07_环境特征密度图矩阵")

    enriched = add_descriptive_features(df)
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    sns.boxplot(data=enriched, x="风险等级", y="病虫综合压力指数", order=order, palette=colors, ax=axes[0])
    axes[0].set_title("病虫综合压力与风险")
    sns.scatterplot(data=enriched, x="近30天用药次数", y="防控响应效率", hue="风险等级",
                    hue_order=order, palette=PALETTE, ax=axes[1])
    axes[1].axhline(0, color="#777777", lw=1)
    axes[1].set_title("用药次数与防控响应效率")
    save_figure(fig, FIGURES_DIR / "08_衍生压力特征分析")

    profiles = enriched.groupby("风险等级")[weather + monitor].mean().reindex(order)
    scaled = (profiles - profiles.min()) / (profiles.max() - profiles.min()).replace(0, 1)
    labels = scaled.columns.tolist()
    angles = np.linspace(0, 2 * np.pi, len(labels), endpoint=False).tolist()
    angles += angles[:1]
    fig, ax = plt.subplots(figsize=(8, 8), subplot_kw={"polar": True})
    for risk in order:
        values = scaled.loc[risk].tolist() + [scaled.loc[risk].iloc[0]]
        ax.plot(angles, values, label=risk, color=PALETTE[risk], linewidth=2)
        ax.fill(angles, values, color=PALETTE[risk], alpha=0.08)
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(labels, fontsize=9)
    ax.set_title("风险等级标准化画像雷达图", pad=22)
    ax.legend(loc="upper right", bbox_to_anchor=(1.2, 1.1))
    save_figure(fig, FIGURES_DIR / "09_风险画像雷达图")

    sample = enriched.groupby("风险等级", group_keys=False).apply(lambda x: x.sample(min(25, len(x)), random_state=42))
    pc_cols = ["平均气温", "相对湿度", "降水量", "土壤湿度", "近7天病株数", "近7天虫口密度"]
    pc = sample[pc_cols + ["风险等级"]].copy()
    pc[pc_cols] = (pc[pc_cols] - pc[pc_cols].min()) / (pc[pc_cols].max() - pc[pc_cols].min()).replace(0, 1)
    fig, ax = plt.subplots(figsize=(12, 5.5))
    for risk in order:
        subset = pc[pc["风险等级"] == risk]
        for _, row in subset.iterrows():
            ax.plot(range(len(pc_cols)), row[pc_cols], color=PALETTE[risk], alpha=0.22)
    ax.set_xticks(range(len(pc_cols)))
    ax.set_xticklabels(pc_cols)
    ax.set_ylabel("归一化值")
    ax.set_title("不同风险样本平行坐标画像（分层抽样）")
    save_figure(fig, FIGURES_DIR / "10_风险平行坐标图")


def plot_model_diagnostics(result: ModelSystemResult, prefix: str) -> None:
    y = result.y_test
    p = result.calibrated_model.predict_proba(result.X_test)
    pred = p.argmax(axis=1)
    y_bin = label_binarize(y, classes=[0, 1, 2])

    fig, ax = plt.subplots(figsize=(6.4, 5.4))
    ConfusionMatrixDisplay.from_predictions(y, pred, display_labels=RISK_ORDER, cmap="YlGn", ax=ax, colorbar=False)
    ax.set_title(f"{prefix}混淆矩阵")
    save_figure(fig, OUTPUTS_DIR / "confusion_matrix" / f"{prefix}_混淆矩阵")

    fig, ax = plt.subplots(figsize=(6.6, 5.5))
    for i, label in enumerate(RISK_ORDER):
        fpr, tpr, _ = roc_curve(y_bin[:, i], p[:, i])
        ax.plot(fpr, tpr, lw=2, label=f"{label} AUC={auc(fpr,tpr):.3f}", color=PALETTE[label])
    ax.plot([0, 1], [0, 1], "--", color="#999999")
    ax.set(xlabel="假阳性率", ylabel="真阳性率", title=f"{prefix} One-vs-Rest ROC")
    ax.legend(frameon=False)
    save_figure(fig, OUTPUTS_DIR / "roc" / f"{prefix}_ROC")

    fig, ax = plt.subplots(figsize=(6.6, 5.5))
    for i, label in enumerate(RISK_ORDER):
        precision, recall, _ = precision_recall_curve(y_bin[:, i], p[:, i])
        ax.plot(recall, precision, lw=2, label=f"{label} AP={auc(recall,precision):.3f}", color=PALETTE[label])
    ax.set(xlabel="召回率", ylabel="精确率", title=f"{prefix} PR曲线")
    ax.legend(frameon=False)
    save_figure(fig, OUTPUTS_DIR / "pr" / f"{prefix}_PR")

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.5))
    for i, (ax, label) in enumerate(zip(axes, RISK_ORDER)):
        observed, predicted = calibration_curve(y_bin[:, i], p[:, i], n_bins=6, strategy="quantile")
        ax.plot(predicted, observed, "o-", color=PALETTE[label], label=label)
        ax.plot([0, 1], [0, 1], "--", color="#999999")
        ax.set(xlabel="平均预测概率", ylabel="实际发生率", title=f"{label}风险")
    fig.suptitle(f"{prefix}可靠性图")
    fig.tight_layout()
    save_figure(fig, OUTPUTS_DIR / "calibration" / f"{prefix}_可靠性图")


def feature_selection_table(df: pd.DataFrame, result_a: ModelSystemResult) -> pd.DataFrame:
    from sklearn.feature_selection import f_classif, mutual_info_classif
    from sklearn.ensemble import RandomForestClassifier

    enriched = add_descriptive_features(df)
    y = df["风险等级"].map(RISK_TO_INT).to_numpy()
    cols = RAW_NUMERIC_COLUMNS + DERIVED_NUMERIC_COLUMNS
    X = enriched[cols].replace([np.inf, -np.inf], np.nan).fillna(enriched[cols].median())
    fvals, pvals = f_classif(X, y)
    mi = mutual_info_classif(X, y, random_state=42)
    rf = RandomForestClassifier(n_estimators=400, random_state=42, class_weight="balanced", n_jobs=-1).fit(X, y)
    perm = permutation_importance(
        result_a.best_uncalibrated,
        result_a.X_test,
        result_a.y_test,
        n_repeats=20,
        scoring="f1_macro",
        random_state=42,
        n_jobs=-1,
    )
    raw_perm = dict(zip(result_a.feature_columns, perm.importances_mean))
    rows = []
    rank_corr = pd.Series([abs(enriched[c].corr(pd.Series(y), method="spearman")) for c in cols], index=cols)
    for i, col in enumerate(cols):
        rows.append({
            "特征": col,
            "目标Spearman绝对值": float(rank_corr[col]),
            "互信息": float(mi[i]),
            "ANOVA_F": float(fvals[i]),
            "ANOVA_p": float(pvals[i]),
            "随机森林重要性": float(rf.feature_importances_[i]),
            "模型A原始特征Permutation重要性": float(raw_perm.get(col, np.nan)),
        })
    table = pd.DataFrame(rows)
    score_cols = ["目标Spearman绝对值", "互信息", "ANOVA_F", "随机森林重要性"]
    for c in score_cols:
        table[f"{c}_排名"] = table[c].rank(ascending=False, method="min")
    table["综合平均排名"] = table[[f"{c}_排名" for c in score_cols]].mean(axis=1)
    return table.sort_values("综合平均排名").reset_index(drop=True)


def vif_table(df: pd.DataFrame) -> pd.DataFrame:
    enriched = add_descriptive_features(df)
    cols = RAW_NUMERIC_COLUMNS + DERIVED_NUMERIC_COLUMNS[:10]
    X = enriched[cols].astype(float).replace([np.inf, -np.inf], np.nan).fillna(0)
    X = (X - X.mean()) / X.std(ddof=0).replace(0, 1)
    values = []
    for i, col in enumerate(cols):
        try:
            vif = float(variance_inflation_factor(X.to_numpy(), i))
        except Exception:
            vif = float("inf")
        values.append([col, vif, "高共线性" if vif >= 10 else "关注" if vif >= 5 else "可接受"])
    return pd.DataFrame(values, columns=["特征", "VIF", "判断"])


def native_tree_shap(result: ModelSystemResult, df: pd.DataFrame) -> dict:
    """使用XGBoost原生 pred_contribs 生成 TreeSHAP，避免依赖额外shap包。"""
    explain_pipe = make_pipeline(candidate_models()["XGBoost"], ["果树品种"])
    explain_pipe.fit(result.X_train, result.y_train)
    engineered = explain_pipe.named_steps["features"].transform(result.X_test)
    transformed = explain_pipe.named_steps["preprocess"].transform(engineered)
    feature_names = explain_pipe.named_steps["preprocess"].get_feature_names_out().tolist()
    estimator: XGBClassifier = explain_pipe.named_steps["model"]
    contrib = estimator.get_booster().predict(DMatrix(transformed, feature_names=feature_names), pred_contribs=True)
    if contrib.ndim == 2:
        contrib = contrib[:, None, :]
    shap_values = contrib[:, :, :-1]
    base_values = contrib[:, :, -1]
    mean_abs = np.mean(np.abs(shap_values), axis=(0, 1))
    top_idx = np.argsort(mean_abs)[::-1][:15]

    fig, ax = plt.subplots(figsize=(8, 6.5))
    ax.barh(np.array(feature_names)[top_idx][::-1], mean_abs[top_idx][::-1], color="#3A7D5D")
    ax.set_title("模型A解释模型 TreeSHAP 全局重要性")
    ax.set_xlabel("平均 |SHAP值|（三类别综合）")
    save_figure(fig, OUTPUTS_DIR / "shap" / "SHAP_summary_bar")

    for class_idx, label in enumerate(RISK_ORDER):
        class_mean = np.mean(np.abs(shap_values[:, class_idx, :]), axis=0)
        idx = np.argsort(class_mean)[::-1][:10]
        fig, ax = plt.subplots(figsize=(8, 5.5))
        ax.barh(np.array(feature_names)[idx][::-1], class_mean[idx][::-1], color=PALETTE[label])
        ax.set_title(f"{label}风险类别 TreeSHAP Top 10")
        ax.set_xlabel("平均 |SHAP值|")
        save_figure(fig, OUTPUTS_DIR / "shap" / f"SHAP_{label}风险_Top10")

    high_idx = 2
    top_high = np.argsort(np.mean(np.abs(shap_values[:, high_idx, :]), axis=0))[::-1][:10]
    fig, ax = plt.subplots(figsize=(9, 6))
    rng = np.random.default_rng(42)
    for pos, j in enumerate(top_high[::-1]):
        vals = shap_values[:, high_idx, j]
        feat = transformed[:, j]
        norm = (feat - np.nanmin(feat)) / (np.nanmax(feat) - np.nanmin(feat) + 1e-9)
        ax.scatter(vals, np.full_like(vals, pos) + rng.normal(0, 0.08, len(vals)), c=norm,
                   cmap="RdYlGn_r", s=28, alpha=0.75, edgecolor="none")
    ax.axvline(0, color="#777777", lw=1)
    ax.set_yticks(range(len(top_high)))
    ax.set_yticklabels(np.array(feature_names)[top_high][::-1])
    ax.set_xlabel("对高风险输出的SHAP贡献")
    ax.set_title("高风险 TreeSHAP Beeswarm")
    save_figure(fig, OUTPUTS_DIR / "shap" / "SHAP_高风险_beeswarm")

    p = explain_pipe.predict_proba(result.X_test)
    sample = int(np.argmax(p[:, 2]))
    contributions = shap_values[sample, 2, :]
    idx = np.argsort(np.abs(contributions))[::-1][:10]
    fig, ax = plt.subplots(figsize=(9, 5.5))
    colors = ["#C4473A" if v > 0 else "#3478A8" for v in contributions[idx][::-1]]
    ax.barh(np.array(feature_names)[idx][::-1], contributions[idx][::-1], color=colors)
    ax.axvline(0, color="#555555", lw=1)
    ax.set_title(f"单样本高风险 TreeSHAP Waterfall替代图（测试集序号{sample}）")
    ax.set_xlabel("SHAP贡献（正值推动高风险）")
    save_figure(fig, OUTPUTS_DIR / "shap" / "SHAP_单样本_waterfall")

    humidity_candidates = [i for i, n in enumerate(feature_names) if n.endswith("__相对湿度")]
    if humidity_candidates:
        j = humidity_candidates[0]
        fig, ax = plt.subplots(figsize=(7, 5.5))
        ax.scatter(result.X_test["相对湿度"], shap_values[:, 2, j], c=result.X_test["平均气温"],
                   cmap="YlOrRd", s=48, alpha=0.8)
        ax.axhline(0, color="#777777", lw=1)
        ax.set(xlabel="相对湿度（原始值）", ylabel="高风险SHAP贡献", title="相对湿度对高风险的SHAP依赖")
        save_figure(fig, OUTPUTS_DIR / "shap" / "SHAP_湿度_dependence")

    variety_effect = []
    for variety in sorted(result.X_test["果树品种"].unique()):
        mask = result.X_test["果树品种"].to_numpy() == variety
        variety_effect.append([variety, float(np.mean(np.abs(shap_values[mask, 2, :])))])
    variety_table = pd.DataFrame(variety_effect, columns=["果树品种", "高风险平均绝对SHAP贡献"])
    export_csv(variety_table, "不同果树品种SHAP贡献差异")

    fig, ax = plt.subplots(figsize=(8.5, 5.5))
    PartialDependenceDisplay.from_estimator(
        explain_pipe,
        result.X_train,
        features=["相对湿度", "土壤湿度"],
        target=2,
        kind="both",
        subsample=40,
        random_state=42,
        ax=ax,
    )
    fig.suptitle("高风险 PDP 与 ICE")
    fig.tight_layout()
    save_figure(fig, OUTPUTS_DIR / "shap" / "PDP_ICE_湿度")

    table = pd.DataFrame({"特征": feature_names, "平均绝对SHAP": mean_abs}).sort_values("平均绝对SHAP", ascending=False)
    export_csv(table, "SHAP_Top特征")
    joblib.dump(explain_pipe, MODELS_DIR / "environment_explain_xgboost.pkl")
    return {
        "explain_model": "XGBoost（与模型A相同输入与训练集；用于原生TreeSHAP）",
        "top_features": table.head(10).to_dict("records"),
    }


def anomaly_table(df: pd.DataFrame, pred_a: pd.DataFrame, pred_b: pd.DataFrame) -> pd.DataFrame:
    enriched = add_descriptive_features(df)
    q = enriched[["近30天用药次数", "近7天病株数", "近7天虫口密度", "相对湿度", "土壤湿度", "防控响应效率"]].quantile(0.75)
    low_sun = enriched["日照时数"].quantile(0.25)
    flags = pd.DataFrame({"地块ID": df["地块ID"]})
    flags["高用药高风险"] = (enriched["近30天用药次数"] >= q["近30天用药次数"]) & (pred_a["最终风险等级"] == "高")
    flags["高病株高虫口"] = (enriched["近7天病株数"] >= q["近7天病株数"]) & (enriched["近7天虫口密度"] >= q["近7天虫口密度"])
    flags["高湿高土壤湿度"] = (enriched["相对湿度"] >= q["相对湿度"]) & (enriched["土壤湿度"] >= q["土壤湿度"])
    flags["低日照高湿"] = (enriched["日照时数"] <= low_sun) & (enriched["相对湿度"] >= q["相对湿度"])
    flags["高风险低置信度"] = (pred_a["最终风险等级"] == "高") & (pred_a["是否建议人工复核"] == "是")
    flags["双模型冲突"] = pred_a["最终风险等级"].to_numpy() != pred_b["最终风险等级"].to_numpy()
    flags["防控响应效率异常"] = enriched["防控响应效率"] >= q["防控响应效率"]
    flag_cols = flags.columns[1:]
    flags["异常规则数"] = flags[flag_cols].sum(axis=1)
    flags["模型A高风险概率"] = pred_a["高风险概率"]
    flags["模型A风险"] = pred_a["最终风险等级"]
    flags["模型B风险"] = pred_b["最终风险等级"]
    flags["优先级分数"] = flags["异常规则数"] + 2 * flags["模型A高风险概率"] + flags["高用药高风险"].astype(int)
    flags["触发规则"] = flags.apply(lambda r: "；".join([c for c in flag_cols if r[c]]) or "未触发", axis=1)
    out = pd.concat([flags, enriched[["果树品种", "病虫害类型", "近7天病株数", "近7天虫口密度", "近30天用药次数", "相对湿度", "土壤湿度", "日照时数"]]], axis=1)
    return out[out["异常规则数"] > 0].sort_values("优先级分数", ascending=False).reset_index(drop=True)


def main() -> None:
    ensure_directories()
    setup_chinese_plotting()
    df = load_raw_data()
    df.to_csv(PROCESSED_DIR / "主数据_UTF8.csv", index=False, encoding="utf-8-sig")

    if not any(VALIDATION_DIR.glob("NASA_POWER*.csv")):
        try:
            save_external_weather()
        except Exception as exc:
            write_json(OUTPUTS_DIR / "model_reports" / "external_download_error.json", {"error": str(exc)})

    quality = data_quality_tables(df)
    for name, frame in quality.items():
        export_csv(frame, f"数据质量_{name}")
    export_csv(cleaning_log(df), "数据清洗日志")

    leak = leakage_analysis(df)
    export_csv(leak["crosstab"].reset_index(), "标签泄漏_交叉表")
    export_csv(leak["conditional_probability"].reset_index(), "标签泄漏_条件概率")
    leak_json = {k: v for k, v in leak.items() if not isinstance(v, (pd.DataFrame, np.ndarray))}
    write_json(OUTPUTS_DIR / "model_reports" / "标签泄漏统计.json", leak_json)
    plot_leakage(leak)
    plot_eda(df)

    y = df["风险等级"].map(RISK_TO_INT).to_numpy()
    result_a = train_model_system(df, y, "模型A_环境先验预警")
    result_b = train_model_system(df, y, "模型B_综合诊断")

    joblib.dump(result_a.calibrated_model, MODELS_DIR / "environment_warning_model.pkl")
    joblib.dump(result_b.calibrated_model, MODELS_DIR / "comprehensive_diagnosis_model.pkl")
    joblib.dump(result_a.best_uncalibrated, MODELS_DIR / "environment_pipeline.pkl")
    joblib.dump(result_b.best_uncalibrated, MODELS_DIR / "comprehensive_pipeline.pkl")

    export_csv(result_a.leaderboard, "模型A排行榜")
    export_csv(result_b.leaderboard, "模型B排行榜")
    export_csv(result_a.calibration_comparison, "模型A概率校准比较")
    export_csv(result_b.calibration_comparison, "模型B概率校准比较")
    plot_model_diagnostics(result_a, "模型A")
    plot_model_diagnostics(result_b, "模型B")

    pred_a = build_prediction_frame(df, result_a)
    pred_b = build_prediction_frame(df, result_b)
    pred_a.to_csv(PROCESSED_DIR / "模型A_全样本风险概率.csv", index=False, encoding="utf-8-sig")
    pred_b.to_csv(PROCESSED_DIR / "模型B_全样本风险概率.csv", index=False, encoding="utf-8-sig")

    enriched = add_descriptive_features(df)
    standardized = pd.concat([enriched, pred_a.drop(columns=["地块ID"]).add_prefix("模型A_")], axis=1)
    standardized.to_csv(PROCESSED_DIR / "标准化最终数据集.csv", index=False, encoding="utf-8-sig")

    selection = feature_selection_table(df, result_a)
    export_csv(selection, "特征筛选结果")
    export_csv(vif_table(df), "VIF共线性检查")
    shap_summary = native_tree_shap(result_a, df)
    shap_key_factors = [
        str(item["特征"]).split("__")[-1]
        for item in shap_summary["top_features"][:6]
    ]

    decisions = build_decision_table(
        pd.concat([df, pred_a.drop(columns=["地块ID"])], axis=1),
        shap_key_factors=shap_key_factors,
    )
    decisions.to_csv(PROCESSED_DIR / "精准防控建议.csv", index=False, encoding="utf-8-sig")

    scenario_summary, scenario_indicators = simulate_spray_scenarios(pred_a)
    export_csv(scenario_summary, "减药增效情景比较")
    export_csv(scenario_indicators, "减药增效情景指标")
    anomalies = anomaly_table(df, pred_a, pred_b)
    export_csv(anomalies, "异常地块清单")

    comparison = pd.DataFrame([
        ["模型A_环境先验预警", result_a.best_name, result_a.test_metrics["Accuracy"], result_a.test_metrics["Macro F1"], result_a.test_metrics["Macro Recall"], result_a.test_metrics["ROC-AUC"], result_a.test_metrics["Log Loss"], result_a.test_metrics["Brier Score"]],
        ["模型B_综合诊断", result_b.best_name, result_b.test_metrics["Accuracy"], result_b.test_metrics["Macro F1"], result_b.test_metrics["Macro Recall"], result_b.test_metrics["ROC-AUC"], result_b.test_metrics["Log Loss"], result_b.test_metrics["Brier Score"]],
    ], columns=["体系", "最佳基础模型", "Accuracy", "Macro F1", "Macro Recall", "ROC-AUC", "Log Loss", "Brier Score"])
    comparison["相对模型A的Macro F1变化"] = comparison["Macro F1"] - comparison.iloc[0]["Macro F1"]
    export_csv(comparison, "双模型性能对比")

    metadata = {
        "data_rows": len(df),
        "data_columns": df.shape[1],
        "risk_distribution": df["风险等级"].value_counts().to_dict(),
        "leakage_analysis": leak_json,
        "model_a": {
            "best_base_model": result_a.best_name,
            "best_params": result_a.best_params,
            "test_metrics": result_a.test_metrics,
            "review_threshold": result_a.review_threshold,
            "excluded_features": ["地块ID", "病虫害类型", "风险等级"],
        },
        "model_b": {
            "best_base_model": result_b.best_name,
            "best_params": result_b.best_params,
            "test_metrics": result_b.test_metrics,
            "review_threshold": result_b.review_threshold,
            "added_feature": "病虫害类型（诊断后变量）",
        },
        "explainability": shap_summary,
        "scenario_disclaimer": DISCLAIMER,
        "external_validation": "NASA POWER 独立真实气象情景；因主数据无时空键，不拼接、不作为带标签外部性能验证。",
    }
    write_json(MODELS_DIR / "model_metadata.json", metadata)
    write_json(OUTPUTS_DIR / "model_reports" / "完整分析摘要.json", metadata)
    print(json.dumps({
        "status": "ok",
        "model_a_macro_f1": result_a.test_metrics["Macro F1"],
        "model_b_macro_f1": result_b.test_metrics["Macro F1"],
        "cramers_v": leak_json["cramers_v"],
        "single_feature_accuracy": leak_json["single_variable_cv_accuracy_mean"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
