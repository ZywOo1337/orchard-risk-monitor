"""重绘竞赛报告中的主文与附录图，统一为紧凑的论文多面板风格。"""

from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns


ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "results/tables"
PREDICTIONS = ROOT / "results/predictions"
OUT = ROOT / "results/figures"

BLUE = "#335F7D"
TEAL = "#5F8F79"
AMBER = "#C58B45"
RED = "#A9564F"
SLATE = "#71808D"
LIGHT_BLUE = "#AFC6D5"
LIGHT_TEAL = "#B8CEC2"
LIGHT_AMBER = "#DEC59B"
LIGHT_GRAY = "#D9DEE2"
BLACK = "#000000"
RISK_ORDER = ["低", "中", "高"]
RISK_COLORS = {"低": BLUE, "中": AMBER, "高": RED}
STAGE_ORDER = ["A0", "A1", "B"]
STAGE_LABELS = ["A0 环境初筛", "A1 监测更新", "B 类型确认"]
STAGE_COLORS = {"A0": TEAL, "A1": BLUE, "B": AMBER}


def configure() -> None:
    sns.set_theme(context="paper", style="ticks")
    mpl.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Microsoft YaHei", "SimHei", "Arial", "DejaVu Sans"],
            "axes.unicode_minus": False,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.facecolor": "white",
            "text.color": BLACK,
            "axes.labelcolor": BLACK,
            "axes.edgecolor": BLACK,
            "axes.titlecolor": BLACK,
            "xtick.color": BLACK,
            "ytick.color": BLACK,
            "axes.linewidth": 0.75,
            "axes.titlesize": 10.0,
            "axes.titleweight": "semibold",
            "axes.labelsize": 9.0,
            "xtick.labelsize": 8.0,
            "ytick.labelsize": 8.0,
            "legend.fontsize": 7.6,
            "legend.frameon": False,
            "grid.color": "#D8DDE1",
            "grid.linewidth": 0.55,
            "grid.alpha": 0.72,
        }
    )


def read(name: str, folder: Path = TABLES) -> pd.DataFrame:
    return pd.read_csv(folder / name)


def panel(ax: plt.Axes, label: str) -> None:
    ax.text(-0.09, 1.07, label, transform=ax.transAxes, fontsize=10.5, fontweight="bold", va="top")


def finish(ax: plt.Axes, grid: str | None = None) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.tick_params(direction="out", length=3, width=0.7)
    ax.grid(False)
    if grid:
        ax.grid(True, axis=grid, zorder=0)


def metric_limits(values, errors=None, lower_bound: float = 0.0, upper_bound: float = 1.01) -> tuple[float, float]:
    values = np.asarray(values, dtype=float)
    errors = np.zeros_like(values) if errors is None else np.nan_to_num(np.asarray(errors, dtype=float))
    low = float(np.nanmin(values - errors))
    high = float(np.nanmax(values + errors))
    span = max(high - low, 0.012)
    low = max(lower_bound, low - span * 0.28)
    high = min(upper_bound, high + span * 0.28)
    if high - low < 0.035:
        mid = (high + low) / 2
        low = max(lower_bound, mid - 0.0175)
        high = min(upper_bound, mid + 0.0175)
    return low, high


def save(fig: plt.Figure, filename: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / filename, dpi=360, bbox_inches="tight", pad_inches=0.06)
    plt.close(fig)


def annotate_points(ax: plt.Axes, xs, ys, fmt: str = ".3f", dy: float = 5) -> None:
    for x, y in zip(xs, ys):
        ax.annotate(format(float(y), fmt), (x, y), xytext=(0, dy), textcoords="offset points", ha="center", fontsize=7.4)


def figure_stage_increment() -> None:
    df = read("E1_stage_increment.csv").set_index("阶段").loc[STAGE_ORDER]
    fig, axes = plt.subplots(1, 3, figsize=(8.15, 3.15), constrained_layout=True)
    specs = [
        ("Macro F1", "Macro F1_均值", "Macro F1_标准差", BLUE),
        ("高风险召回率", "高风险Recall_均值", "高风险Recall_标准差", RED),
    ]
    x = np.arange(3)
    for idx, (title, value_col, error_col, color) in enumerate(specs):
        ax = axes[idx]
        vals = df[value_col].to_numpy(float)
        errs = df[error_col].to_numpy(float)
        ax.errorbar(x, vals, yerr=errs, fmt="o-", color=color, ecolor=SLATE, capsize=3, lw=1.35, ms=5, zorder=3)
        ax.set_xticks(x, ["A0", "A1", "B"])
        ax.set_ylim(*metric_limits(vals, errs))
        ax.set_title(title)
        ax.set_xlabel("风险建模阶段")
        annotate_points(ax, x, vals)
        finish(ax, "y")
        panel(ax, f"({chr(97 + idx)})")

    ax = axes[2]
    for col, label, color, marker in [
        ("Log Loss_均值", "Log Loss", AMBER, "o"),
        ("Brier Score_均值", "Brier Score", TEAL, "s"),
    ]:
        ax.plot(x, df[col], marker=marker, color=color, lw=1.3, ms=4.7, label=label, zorder=3)
    ax.set_xticks(x, ["A0", "A1", "B"])
    ax.set_ylim(0, max(df["Log Loss_均值"].max(), df["Brier Score_均值"].max()) * 1.18)
    ax.set_title("概率质量（越低越好）")
    ax.set_xlabel("风险建模阶段")
    ax.legend(loc="upper right")
    finish(ax, "y")
    panel(ax, "(c)")
    save(fig, "fig_stage_increment.png")


def figure_model_comparison() -> None:
    df = read("E2_model_comparison.csv")
    model_order = ["Decision Tree", "Logistic Regression", "Random Forest", "XGBoost", "CatBoost"]
    short = {"Decision Tree": "DT", "Logistic Regression": "LR", "Random Forest": "RF", "XGBoost": "XGBoost", "CatBoost": "CatBoost"}
    fig, axes = plt.subplots(1, 3, figsize=(8.25, 3.55), constrained_layout=True, sharey=True)
    y = np.arange(len(model_order))
    for i, (ax, stage, title) in enumerate(zip(axes, STAGE_ORDER, STAGE_LABELS)):
        s = df[df["阶段"] == stage].set_index("模型").loc[model_order]
        vals = s["Macro F1_均值"].to_numpy(float)
        errs = s["Macro F1_标准差"].to_numpy(float)
        ax.errorbar(vals, y, xerr=errs, fmt="o", color=STAGE_COLORS[stage], ecolor=SLATE, capsize=3, ms=5, zorder=3)
        ax.set_yticks(y, [short[m] for m in model_order])
        ax.set_xlim(*metric_limits(vals, errs, lower_bound=0.80))
        ax.set_xlabel("Macro F1")
        ax.set_title(title)
        finish(ax, "x")
        panel(ax, f"({chr(97 + i)})")
    axes[0].set_ylabel("候选算法")
    save(fig, "fig_model_comparison.png")


def figure_feature_ablation() -> None:
    df = read("E3_feature_ablation.csv").set_index("特征方案").loc[["F0", "F1", "F2", "F3", "F4"]]
    x = np.arange(len(df))
    fig, axes = plt.subplots(1, 2, figsize=(7.65, 3.25), constrained_layout=True)
    ax = axes[0]
    vals = df["Macro F1_均值"].to_numpy(float)
    errs = df["Macro F1_标准差"].to_numpy(float)
    ax.errorbar(x, vals, yerr=errs, fmt="o-", color=BLUE, ecolor=SLATE, capsize=3, lw=1.25, ms=5, zorder=3)
    ax.set_xticks(x, df.index)
    ax.set_ylim(*metric_limits(vals, errs, lower_bound=0.94))
    ax.set_xlabel("特征方案")
    ax.set_ylabel("Macro F1")
    ax.set_title("判别性能与折间波动")
    annotate_points(ax, x, vals)
    finish(ax, "y")
    panel(ax, "(a)")

    ax = axes[1]
    colors = [BLUE if x == "F0" else LIGHT_BLUE for x in df.index]
    ax.scatter(df["特征数"], df["Log Loss_均值"], s=48, c=colors, edgecolor=BLACK, linewidth=0.5, zorder=3)
    for name, row in df.iterrows():
        ax.annotate(name, (row["特征数"], row["Log Loss_均值"]), xytext=(4, 4), textcoords="offset points", fontsize=7.8)
    ax.set_xlabel("输入特征数")
    ax.set_ylabel("Log Loss（越低越好）")
    ax.set_title("复杂度—概率质量权衡")
    finish(ax, "both")
    panel(ax, "(b)")
    save(fig, "fig_feature_ablation.png")


def figure_risk_distribution() -> None:
    sample = read("E5_risk_index_sample.csv", PREDICTIONS)
    fig, axes = plt.subplots(1, 2, figsize=(7.7, 3.55), constrained_layout=True)
    ax = axes[0]
    sns.violinplot(data=sample, x="真实风险等级", y="风险指数R", order=RISK_ORDER, hue="真实风险等级", palette=RISK_COLORS,
                   inner=None, cut=0, linewidth=0.7, legend=False, ax=ax)
    sns.boxplot(data=sample, x="真实风险等级", y="风险指数R", order=RISK_ORDER, width=0.22, showfliers=False,
                boxprops={"facecolor": "white", "edgecolor": BLACK, "linewidth": 0.7},
                medianprops={"color": BLACK, "linewidth": 1.1}, whiskerprops={"color": BLACK, "linewidth": 0.7},
                capprops={"color": BLACK, "linewidth": 0.7}, ax=ax)
    ax.set_xlabel("真实风险等级")
    ax.set_ylabel("连续风险指数 R")
    ax.set_ylim(-3, 103)
    ax.set_title("分层分布与稳健离散程度")
    finish(ax, "y")
    panel(ax, "(a)")

    ax = axes[1]
    for risk in RISK_ORDER:
        vals = np.sort(sample.loc[sample["真实风险等级"] == risk, "风险指数R"].to_numpy(float))
        ecdf = np.arange(1, len(vals) + 1) / len(vals)
        ax.plot(vals, ecdf, color=RISK_COLORS[risk], lw=1.5, label=f"{risk}风险")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 1.02)
    ax.set_xlabel("连续风险指数 R")
    ax.set_ylabel("经验累积分布")
    ax.set_title("三类风险指数的经验分布")
    ax.legend(loc="lower right")
    finish(ax, "both")
    panel(ax, "(b)")
    save(fig, "fig_risk_index_distribution.png")


def figure_risk_bins() -> None:
    df = read("E5_risk_index_validation.csv")
    labels = df["风险指数区间"].astype(str)
    x = np.arange(len(df))
    fig, axes = plt.subplots(1, 2, figsize=(7.75, 3.25), constrained_layout=True)
    ax = axes[0]
    bars = ax.bar(x, df["样本数"], color=SLATE, width=0.64, zorder=3)
    for bar, value in zip(bars, df["样本数"]):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 3, str(int(value)), ha="center", fontsize=7.8)
    ax.set_xticks(x, labels, rotation=22, ha="right")
    ax.set_ylim(0, df["样本数"].max() * 1.18)
    ax.set_ylabel("样本数")
    ax.set_title("各风险指数区间的样本支持度")
    finish(ax, "y")
    panel(ax, "(a)")

    ax = axes[1]
    bottom = np.zeros(len(df))
    for risk, col in zip(RISK_ORDER, ["低风险比例", "中风险比例", "高风险比例"]):
        vals = df[col].to_numpy(float)
        ax.bar(x, vals, bottom=bottom, color=RISK_COLORS[risk], width=0.64, label=f"{risk}风险", zorder=3)
        for i, (v, b) in enumerate(zip(vals, bottom)):
            if v >= 0.13:
                ax.text(i, b + v / 2, f"{v:.0%}", ha="center", va="center", fontsize=7.2)
        bottom += vals
    ax.set_xticks(x, labels, rotation=22, ha="right")
    ax.set_ylim(0, 1)
    ax.set_ylabel("区间内真实风险构成")
    ax.set_title("风险指数分箱的单调校验")
    ax.legend(ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.26))
    finish(ax, "y")
    panel(ax, "(b)")
    save(fig, "fig_risk_index_bins.png")


def figure_selective_prediction() -> None:
    df = read("E6_selective_prediction.csv").sort_values("自动覆盖率", ascending=False)
    x = df["自动覆盖率"].to_numpy(float) * 100
    fig, axes = plt.subplots(1, 2, figsize=(7.7, 3.25), constrained_layout=True)
    for i, (ax, col, title, color) in enumerate([
        (axes[0], "自动部分Macro F1", "自动样本的Macro F1", BLUE),
        (axes[1], "自动部分高风险Recall", "自动样本的高风险召回率", RED),
    ]):
        vals = df[col].to_numpy(float)
        ax.plot(x, vals, "o-", color=color, lw=1.45, ms=4.5, zorder=3)
        ax.invert_xaxis()
        ax.set_ylim(*metric_limits(vals, lower_bound=0.88))
        ax.set_xlabel("自动覆盖率（%）")
        ax.set_ylabel(title)
        ax.set_title("降低覆盖率后的选择性性能")
        annotate_points(ax, x, vals)
        finish(ax, "both")
        panel(ax, f"({chr(97 + i)})")
    save(fig, "fig_coverage_performance.png")


def figure_error_capture() -> None:
    df = read("E6_selective_prediction.csv").sort_values("人工复核率")
    review = df["人工复核率"].to_numpy(float) * 100
    captured = df["进入复核的错误数"].to_numpy(int)
    total = int(df["全部错误数"].max())
    fig, axes = plt.subplots(1, 2, figsize=(7.65, 3.25), constrained_layout=True)
    ax = axes[0]
    vals = df["错误捕获率"].to_numpy(float) * 100
    ax.plot(review, vals, "o-", color=RED, lw=1.5, ms=4.5, zorder=3)
    annotate_points(ax, review, vals, fmt=".0f", dy=5)
    ax.set_xlim(-1, 31)
    ax.set_ylim(-2, 105)
    ax.set_xlabel("人工复核率（%）")
    ax.set_ylabel("错误捕获率（%）")
    ax.set_title("复核预算—错误捕获曲线")
    finish(ax, "both")
    panel(ax, "(a)")

    ax = axes[1]
    pos = np.arange(len(df))
    remaining = total - captured
    ax.bar(pos, captured, color=RED, width=0.62, label="已捕获错误", zorder=3)
    ax.bar(pos, remaining, bottom=captured, color=LIGHT_GRAY, width=0.62, label="未捕获错误", zorder=3)
    ax.set_xticks(pos, [f"{v:.0f}%" for v in review])
    ax.set_ylim(0, total * 1.12)
    ax.set_xlabel("人工复核率")
    ax.set_ylabel("错误样本数")
    ax.set_title(f"{total}个错误的捕获与残留")
    ax.legend(loc="upper left")
    finish(ax, "y")
    panel(ax, "(b)")
    save(fig, "fig_error_capture.png")


def figure_shap() -> None:
    imp = read("E10_global_feature_importance.csv").head(10)
    stability = read("E10_feature_stability.csv").set_index("特征")
    order = imp.sort_values("平均绝对线性SHAP", ascending=True)
    y = np.arange(len(order))
    fig, axes = plt.subplots(1, 2, figsize=(7.85, 4.15), constrained_layout=True, sharey=True)
    ax = axes[0]
    bars = ax.barh(y, order["平均绝对线性SHAP"], color=BLUE, height=0.62, zorder=3)
    ax.set_yticks(y, order["特征"])
    ax.set_xlabel("平均绝对线性SHAP")
    ax.set_title("全局贡献强度")
    for bar, value in zip(bars, order["平均绝对线性SHAP"]):
        ax.text(value + order["平均绝对线性SHAP"].max() * 0.018, bar.get_y() + bar.get_height()/2, f"{value:.2f}", va="center", fontsize=7.0)
    ax.set_xlim(0, order["平均绝对线性SHAP"].max() * 1.18)
    finish(ax, "x")
    panel(ax, "(a)")

    ax = axes[1]
    s = stability.reindex(order["特征"])
    ax.scatter(s["平均排名"], y, s=28 + s["进入Top5次数"] * 0.65, c=s["进入Top10次数"], cmap="Blues", vmin=0, vmax=50,
               edgecolor=BLACK, linewidth=0.4, zorder=3)
    for yy, (rank, top10) in enumerate(zip(s["平均排名"], s["进入Top10次数"])):
        ax.annotate(f"{rank:.1f} / {int(top10)}", (rank, yy), xytext=(5, 0), textcoords="offset points", va="center", fontsize=6.9)
    ax.set_xlabel("平均排名（越小越稳定）")
    ax.set_title("50次重复模型的排名 / Top10次数")
    ax.set_xlim(0, max(12, float(s["平均排名"].max()) + 2))
    finish(ax, "x")
    panel(ax, "(b)")
    save(fig, "fig_shap_top10.png")


def figure_repeated_cv() -> None:
    folds = read("E4_repeated_cv_all_folds.csv")
    fig, axes = plt.subplots(1, 2, figsize=(7.75, 3.45), constrained_layout=True)
    ax = axes[0]
    sns.violinplot(data=folds, x="阶段", y="Macro F1", order=STAGE_ORDER, hue="阶段", palette=STAGE_COLORS,
                   cut=0, inner=None, linewidth=0.7, legend=False, ax=ax)
    sns.boxplot(data=folds, x="阶段", y="Macro F1", order=STAGE_ORDER, width=0.2, showfliers=False,
                boxprops={"facecolor": "white", "edgecolor": BLACK, "linewidth": 0.7}, medianprops={"color": BLACK, "linewidth": 1.0},
                whiskerprops={"color": BLACK, "linewidth": 0.7}, capprops={"color": BLACK, "linewidth": 0.7}, ax=ax)
    vals = folds["Macro F1"].to_numpy(float)
    ax.set_ylim(max(0.88, vals.min() - 0.015), 1.005)
    ax.set_xlabel("风险建模阶段")
    ax.set_ylabel("Macro F1")
    ax.set_title("5折×10次的性能分布")
    finish(ax, "y")
    panel(ax, "(a)")

    ax = axes[1]
    for stage in STAGE_ORDER:
        s = folds[folds["阶段"] == stage]
        ax.scatter(s["Log Loss"], s["Brier Score"], s=21, alpha=0.62, color=STAGE_COLORS[stage], label=stage, edgecolor="none")
    ax.set_xlabel("Log Loss")
    ax.set_ylabel("Brier Score")
    ax.set_title("折级概率质量联合分布")
    ax.legend(title="阶段", loc="upper right")
    finish(ax, "both")
    panel(ax, "(b)")
    save(fig, "fig_repeated_cv.png")


def figure_visual_comparison() -> None:
    df = read("E11_visual_model_comparison.csv").copy()
    per_class = read("E11_visual_per_class_metrics.csv")
    order = ["HOG+HSV+LBP 逻辑回归", "HOG+HSV+LBP RBF-SVM", "MobileNetV3-Small 冻结骨干迁移学习"]
    labels = ["传统LR", "传统RBF-SVM", "MobileNetV3"]
    df = df.set_index("模型").loc[order]
    x = np.arange(3)
    fig, axes = plt.subplots(1, 3, figsize=(8.55, 3.5), constrained_layout=True, gridspec_kw={"width_ratios": [1.0, 0.95, 1.25]})
    ax = axes[0]
    for col, label, color, marker in [("Macro F1", "Macro F1", BLUE, "o"), ("最低类别Recall", "最低类别Recall", RED, "s")]:
        ax.plot(x, df[col], marker=marker, color=color, lw=1.25, ms=4.5, label=label, zorder=3)
    values = np.r_[df["Macro F1"].to_numpy(float), df["最低类别Recall"].to_numpy(float)]
    ax.set_ylim(max(0.82, values.min() - 0.025), min(1.01, values.max() + 0.018))
    ax.set_xticks(x, labels, rotation=20, ha="right")
    ax.set_ylabel("测试集指标")
    ax.set_title("总体与最弱类别性能")
    ax.legend(loc="lower right")
    finish(ax, "y")
    panel(ax, "(a)")

    ax = axes[1]
    ax.scatter(df["模型大小_MB"], df["单张推理时间_ms"], s=55, c=[SLATE, AMBER, BLUE], edgecolor=BLACK, linewidth=0.45, zorder=3)
    for lab, (_, row) in zip(labels, df.iterrows()):
        ax.annotate(lab, (row["模型大小_MB"], row["单张推理时间_ms"]), xytext=(4, 4), textcoords="offset points", fontsize=7.0)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("模型大小（MB，对数）")
    ax.set_ylabel("单张推理时间（ms，对数）")
    ax.set_title("部署效率权衡")
    finish(ax, "both")
    panel(ax, "(b)")

    ax = axes[2]
    classes = ["健康叶片", "苹果黑星病", "苹果黑腐病", "雪松苹果锈病"]
    pivot = per_class.pivot(index="模型", columns="类别", values="recall").reindex(index=order, columns=classes)
    sns.heatmap(pivot, annot=True, fmt=".2f", cmap=sns.light_palette(BLUE, as_cmap=True), vmin=0.82, vmax=1.0,
                linewidths=0.6, linecolor="white", cbar_kws={"label": "Recall", "shrink": 0.72}, ax=ax)
    ax.set_yticklabels(labels, rotation=0)
    ax.set_xticklabels(["健康", "黑星病", "黑腐病", "锈病"], rotation=22, ha="right")
    ax.set_xlabel("叶片类别")
    ax.set_ylabel("")
    ax.set_title("逐类别召回率")
    panel(ax, "(c)")
    save(fig, "fig_visual_comparison.png")


def figure_decision_strategy() -> None:
    df = read("E12_decision_strategy.csv")
    short = ["S0", "S1", "S2", "S3-10", "S3-20", "S3-30"]
    x = np.arange(len(df))
    fig, axes = plt.subplots(1, 3, figsize=(8.55, 3.2), constrained_layout=True)
    ax = axes[0]
    bars = ax.bar(x, df["候选地块数"], color=[SLATE, BLUE, TEAL, LIGHT_AMBER, AMBER, RED], width=0.64, zorder=3)
    for bar, value in zip(bars, df["候选地块数"]):
        ax.text(bar.get_x() + bar.get_width()/2, value + 6, str(int(value)), ha="center", fontsize=7.2)
    ax.set_xticks(x, short, rotation=28, ha="right")
    ax.set_ylim(0, 330)
    ax.set_ylabel("候选地块数")
    ax.set_title("人工候选规模")
    finish(ax, "y")
    panel(ax, "(a)")

    ax = axes[1]
    coverage = df["高风险覆盖率"].to_numpy(float) * 100
    ax.plot(x, coverage, "o-", color=RED, lw=1.3, ms=4.5, zorder=3)
    ax.set_xticks(x, short, rotation=28, ha="right")
    ax.set_ylim(15, 104)
    ax.set_ylabel("高风险覆盖率（%）")
    ax.set_title("高风险覆盖能力")
    annotate_points(ax, x, coverage, fmt=".0f")
    finish(ax, "y")
    panel(ax, "(b)")

    ax = axes[2]
    ax.scatter(df["潜在避免非必要干预数"], df["高风险漏报数"], s=45 + df["候选地块数"] * 0.22,
               c=[SLATE, BLUE, TEAL, LIGHT_AMBER, AMBER, RED], edgecolor=BLACK, linewidth=0.45, zorder=3)
    for lab, (_, row) in zip(short, df.iterrows()):
        ax.annotate(lab, (row["潜在避免非必要干预数"], row["高风险漏报数"]), xytext=(4, 3), textcoords="offset points", fontsize=7.0)
    ax.set_xlabel("潜在避免非必要干预数")
    ax.set_ylabel("高风险漏报数")
    ax.set_title("负担—漏报权衡")
    finish(ax, "both")
    panel(ax, "(c)")
    save(fig, "fig_decision_strategy.png")


def figure_regional_scenario() -> None:
    monthly = read("E13_regional_temporal_scenarios.csv")
    daily = read("E13_daily_weather_windows.csv", PREDICTIONS)
    daily["日期"] = pd.to_datetime(daily["日期"])
    fig = plt.figure(figsize=(8.2, 5.45), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, height_ratios=[1.2, 1.0])
    ax = fig.add_subplot(gs[0, :])
    dates = mdates.date2num(daily["日期"].dt.to_pydatetime())
    score = daily["环境风险窗口得分"].to_numpy(float)
    ax.fill_between(dates, score, color=LIGHT_TEAL, alpha=0.85, step="mid")
    ax.plot(dates, score, color=TEAL, lw=0.8)
    ax.set_ylim(0, max(3.2, score.max() + 0.3))
    ax.set_ylabel("环境风险窗口得分")
    ax.set_title("日尺度复合环境风险窗口")
    ax.xaxis_date()
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m月"))
    finish(ax, "y")
    panel(ax, "(a)")

    ax = fig.add_subplot(gs[1, 0])
    months = monthly["时段"].str[-2:].astype(int).astype(str) + "月"
    x = np.arange(len(monthly))
    width = 0.25
    for offset, col, label, color in [
        (-width, "连续高湿天窗数", "连续高湿", BLUE),
        (0, "连续降雨天窗数", "连续降雨", TEAL),
        (width, "高风险窗口天数", "高风险窗口", RED),
    ]:
        ax.bar(x + offset, monthly[col], width, label=label, color=color, zorder=3)
    ax.set_xticks(x, months)
    ax.set_ylabel("触发天数")
    ax.set_title("月尺度窗口构成")
    ax.legend(ncol=1, loc="upper left")
    finish(ax, "y")
    panel(ax, "(b)")

    ax = fig.add_subplot(gs[1, 1])
    sizes = 32 + monthly["月累计降水_mm"].to_numpy(float) * 0.55
    sc = ax.scatter(monthly["月均温_摄氏度"], monthly["月均相对湿度_%"], s=sizes,
                    c=monthly["高风险窗口天数"], cmap=sns.light_palette(RED, as_cmap=True),
                    edgecolor=BLACK, linewidth=0.45, zorder=3)
    for month, (_, row) in zip(months, monthly.iterrows()):
        ax.annotate(month, (row["月均温_摄氏度"], row["月均相对湿度_%"]), xytext=(4, 3), textcoords="offset points", fontsize=7.0)
    ax.set_xlabel("月均温（℃）")
    ax.set_ylabel("月均相对湿度（%）")
    ax.set_title("温湿—降水—高风险窗口")
    cbar = fig.colorbar(sc, ax=ax, shrink=0.78, pad=0.02)
    cbar.set_label("高风险窗口天数", fontsize=8)
    finish(ax, "both")
    panel(ax, "(c)")
    save(fig, "fig_regional_scenario.png")


def figure_appendix_robustness(filename: str, source: str, xcol: str, xlabel: str) -> None:
    df = read(source)
    x = np.arange(len(df))
    labels = df[xcol].astype(str)
    fig, axes = plt.subplots(1, 2, figsize=(7.65, 3.15), constrained_layout=True)
    ax = axes[0]
    all_values = []
    for col, label, color, marker in [
        ("Macro F1", "Macro F1", BLUE, "o"),
        ("Macro Recall", "Macro Recall", TEAL, "s"),
        ("高风险Recall", "高风险Recall", RED, "^")]:
        ax.plot(x, df[col], marker=marker, color=color, lw=1.2, ms=4, label=label, zorder=3)
        all_values.extend(df[col].tolist())
    ax.set_xticks(x, labels)
    ax.set_ylim(max(0.70, min(all_values) - 0.035), min(1.01, max(all_values) + 0.02))
    ax.set_xlabel(xlabel)
    ax.set_ylabel("性能")
    ax.set_title("判别性能退化")
    ax.legend(loc="lower left")
    finish(ax, "both")
    panel(ax, "(a)")

    ax = axes[1]
    ax.plot(x, df["Brier"], "o-", color=AMBER, lw=1.2, ms=4, label="Brier")
    ax2 = ax.twinx()
    ax2.plot(x, df["人工复核率"] * 100, "s--", color=SLATE, lw=1.1, ms=4, label="人工复核率")
    ax.set_xticks(x, labels)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Brier Score")
    ax2.set_ylabel("人工复核率（%）")
    ax.set_title("概率质量与复核负担")
    finish(ax, "y")
    ax2.spines["top"].set_visible(False)
    ax2.grid(False)
    lines = ax.lines + ax2.lines
    ax.legend(lines, [line.get_label() for line in lines], loc="upper left")
    panel(ax, "(b)")
    save(fig, filename)


def figure_leave_one_variety() -> None:
    df = read("E8_leave_one_variety.csv")
    x = np.arange(len(df))
    fig, axes = plt.subplots(1, 2, figsize=(7.55, 3.15), constrained_layout=True)
    ax = axes[0]
    values = []
    for col, label, color, marker in [("Macro F1", "Macro F1", BLUE, "o"), ("高风险Recall", "高风险Recall", RED, "s")]:
        ax.plot(x, df[col], marker=marker, color=color, lw=1.25, ms=4.5, label=label)
        values.extend(df[col].tolist())
    ax.set_xticks(x, df["留出品种"])
    ax.set_ylim(max(0.64, min(values) - 0.04), 1.015)
    ax.set_ylabel("性能")
    ax.set_title("跨品种判别性能")
    ax.legend(loc="lower right")
    finish(ax, "y")
    panel(ax, "(a)")

    ax = axes[1]
    width = 0.36
    ax.bar(x - width/2, df["Log Loss"], width, color=AMBER, label="Log Loss", zorder=3)
    ax.bar(x + width/2, df["Brier"], width, color=LIGHT_BLUE, edgecolor=BLACK, linewidth=0.45, label="Brier", zorder=3)
    ax.set_xticks(x, df["留出品种"])
    ax.set_ylabel("概率损失（越低越好）")
    ax.set_title("跨品种概率质量")
    ax.legend(loc="upper right")
    finish(ax, "y")
    panel(ax, "(b)")
    save(fig, "fig_leave_one_variety.png")


def figure_permutation() -> None:
    df = read("E9_permutation_test.csv")
    scores = df["置换Macro F1"].to_numpy(float)
    true_score = float(df["原模型真实Macro F1"].iloc[0])
    fig, axes = plt.subplots(1, 2, figsize=(7.55, 3.05), constrained_layout=True)
    ax = axes[0]
    ax.hist(scores, bins=10, color=LIGHT_TEAL, edgecolor=BLACK, linewidth=0.5)
    ax.axvline(scores.mean(), color=SLATE, ls="--", lw=1.2, label=f"均值 {scores.mean():.3f}")
    ax.set_xlim(scores.min() - 0.02, scores.max() + 0.02)
    ax.set_xlabel("置换标签 Macro F1")
    ax.set_ylabel("频数")
    ax.set_title("零假设下的得分分布")
    ax.legend(loc="upper right")
    finish(ax, "y")
    panel(ax, "(a)")

    ax = axes[1]
    ax.errorbar([0], [scores.mean()], yerr=[scores.std(ddof=1)], fmt="o", color=SLATE, ecolor=SLATE, capsize=4, label="置换均值±标准差")
    ax.scatter([1], [true_score], s=55, color=RED, edgecolor=BLACK, linewidth=0.45, label="真实标签模型", zorder=3)
    ax.set_xticks([0, 1], ["置换标签", "真实标签"])
    ax.set_ylim(0.20, 1.03)
    ax.set_ylabel("Macro F1")
    ax.set_title("真实得分与置换基线")
    ax.legend(loc="center left")
    finish(ax, "y")
    panel(ax, "(b)")
    save(fig, "fig_permutation.png")


def figure_feature_stability() -> None:
    df = read("E10_feature_stability.csv").head(12).sort_values("进入Top10次数")
    y = np.arange(len(df))
    fig, axes = plt.subplots(1, 2, figsize=(7.75, 4.2), constrained_layout=True, sharey=True)
    ax = axes[0]
    ax.barh(y, df["进入Top5次数"], color=TEAL, height=0.58, label="Top5", zorder=3)
    ax.scatter(df["进入Top10次数"], y, color=BLUE, s=24, label="Top10", zorder=4)
    ax.set_yticks(y, df["特征"])
    ax.set_xlim(0, 52)
    ax.set_xlabel("进入次数（共50次）")
    ax.set_title("Top5 / Top10稳定出现频率")
    ax.legend(loc="lower right")
    finish(ax, "x")
    panel(ax, "(a)")

    ax = axes[1]
    ax.scatter(df["平均排名"], y, s=28 + df["平均绝对标准化系数"] * 22, c=df["平均绝对标准化系数"], cmap="Blues",
               edgecolor=BLACK, linewidth=0.45, zorder=3)
    ax.set_xlabel("平均排名（越小越稳定）")
    ax.set_title("平均排名与系数强度")
    finish(ax, "x")
    panel(ax, "(b)")
    save(fig, "fig_feature_stability.png")


def figure_threshold_tradeoff() -> None:
    df = read("E12_threshold_sensitivity.csv")
    x = df["高风险概率阈值"].to_numpy(float)
    fig, axes = plt.subplots(1, 2, figsize=(7.55, 3.1), constrained_layout=True)
    ax = axes[0]
    recall = df["高风险Recall"].to_numpy(float)
    ax.plot(x, recall, "o-", color=RED, lw=1.35, ms=4.5)
    ax.set_ylim(max(0.88, recall.min() - 0.025), 1.015)
    ax.set_xlabel("高风险概率阈值")
    ax.set_ylabel("高风险Recall")
    ax.set_title("阈值—高风险召回")
    annotate_points(ax, x, recall)
    finish(ax, "both")
    panel(ax, "(a)")

    ax = axes[1]
    ax.plot(x, df["候选数"], "o-", color=BLUE, lw=1.3, ms=4.3, label="候选数")
    ax.plot(x, df["潜在避免非必要干预数"], "s--", color=TEAL, lw=1.2, ms=4.0, label="潜在避免数")
    ax.set_xlabel("高风险概率阈值")
    ax.set_ylabel("地块数")
    ax.set_title("阈值—人工负担")
    ax.legend(loc="center right")
    finish(ax, "both")
    panel(ax, "(b)")
    save(fig, "fig_threshold_tradeoff.png")


def build_all() -> None:
    configure()
    figure_stage_increment()
    figure_model_comparison()
    figure_feature_ablation()
    figure_risk_distribution()
    figure_risk_bins()
    figure_selective_prediction()
    figure_error_capture()
    figure_shap()
    figure_repeated_cv()
    figure_visual_comparison()
    figure_decision_strategy()
    figure_regional_scenario()
    figure_appendix_robustness("fig_noise_robustness.png", "E7_noise_robustness.csv", "噪声水平", "相对数值扰动")
    figure_appendix_robustness("fig_missing_robustness.png", "E7_missing_robustness.csv", "缺失率", "随机缺失率")
    figure_leave_one_variety()
    figure_permutation()
    figure_feature_stability()
    figure_threshold_tradeoff()


if __name__ == "__main__":
    build_all()
    print(OUT)
