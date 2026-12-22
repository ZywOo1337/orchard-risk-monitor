from __future__ import annotations

import json
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "academic_figures"
TABLES = ROOT / "outputs" / "tables"
DATA = ROOT / "data" / "processed" / "主数据_UTF8.csv"
SUMMARY = ROOT / "outputs" / "model_reports" / "完整分析摘要.json"
EXTERNAL = ROOT / "data" / "validation" / "NASA_POWER_洛川独立气象情景_2025生长季.csv"

BLUE = "#3B6EA8"
LIGHT_BLUE = "#AFC7DF"
AMBER = "#D9A441"
RED = "#B64A4A"
GRAY = "#7A7A7A"
LIGHT_GRAY = "#E8E8E8"
PALE = "#F7F7F7"
BLACK = "#000000"
RISK_ORDER = ["低", "中", "高"]
RISK_COLORS = {"低": BLUE, "中": AMBER, "高": RED}


def configure_style() -> None:
    sns.set_theme(style="white")
    mpl.rcParams.update(
        {
            "font.family": ["Noto Sans SC", "Microsoft YaHei", "DejaVu Sans"],
            "font.sans-serif": ["Noto Sans SC", "Microsoft YaHei", "SimSun", "DejaVu Sans"],
            "axes.unicode_minus": False,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.facecolor": "white",
            "text.color": BLACK,
            "axes.labelcolor": BLACK,
            "axes.edgecolor": BLACK,
            "xtick.color": BLACK,
            "ytick.color": BLACK,
            "axes.titlecolor": BLACK,
            "axes.linewidth": 0.8,
            "grid.color": "#D8D8D8",
            "grid.linewidth": 0.6,
            "grid.alpha": 0.65,
            "legend.frameon": False,
            "legend.fontsize": 8.5,
            "axes.titlesize": 10.5,
            "axes.labelsize": 9.5,
            "xtick.labelsize": 8.5,
            "ytick.labelsize": 8.5,
            "svg.fonttype": "none",
        }
    )


def finish_axes(ax: plt.Axes, grid_axis: str | None = None) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(BLACK)
    ax.spines["bottom"].set_color(BLACK)
    ax.tick_params(direction="out", length=3, width=0.7, colors=BLACK)
    if grid_axis:
        ax.grid(True, axis=grid_axis, zorder=0)
    else:
        ax.grid(False)


def panel_label(ax: plt.Axes, label: str) -> None:
    ax.text(-0.08, 1.06, label, transform=ax.transAxes, fontsize=11, fontweight="bold", va="top")


def save(fig: plt.Figure, stem: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{stem}.png", dpi=360, bbox_inches="tight", pad_inches=0.06)
    fig.savefig(OUT / f"{stem}.svg", bbox_inches="tight", pad_inches=0.06)
    plt.close(fig)


def box(ax: plt.Axes, xy, width, height, text, facecolor=PALE, edgecolor=BLACK, fontsize=9.2):
    patch = FancyBboxPatch(
        xy,
        width,
        height,
        boxstyle="round,pad=0.015,rounding_size=0.025",
        linewidth=0.9,
        edgecolor=edgecolor,
        facecolor=facecolor,
    )
    ax.add_patch(patch)
    ax.text(xy[0] + width / 2, xy[1] + height / 2, text, ha="center", va="center", fontsize=fontsize)
    return patch


def arrow(ax: plt.Axes, start, end, color=GRAY, connectionstyle="arc3,rad=0"):
    ax.add_patch(
        FancyArrowPatch(
            start,
            end,
            arrowstyle="-|>",
            mutation_scale=11,
            linewidth=1.0,
            color=color,
            connectionstyle=connectionstyle,
        )
    )


def figure_01_research_design() -> None:
    fig, ax = plt.subplots(figsize=(7.2, 4.1))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    positions = [
        (0.04, 0.65), (0.375, 0.65), (0.71, 0.65),
        (0.71, 0.22), (0.375, 0.22), (0.04, 0.22),
    ]
    labels = [
        "原始证据\n300个地块 · 13个字段\n保留原文件与编码信息",
        "数据治理\n质量审计 · 字段字典\n时空主键与量纲边界",
        "双阶段建模\n模型A：环境—监测预警\n模型B：类型确认后诊断",
        "可信评估\n泄漏审计 · 概率质量\n消融、置换与外推",
        "决策转换\n风险分级 · 人工复核\nIPM措施约束",
        "应用闭环\n八模块系统 · 现场复查\n反馈形成新证据",
    ]
    colors = ["#F1F4F8", "#EDF3F8", "#E4EEF7", "#F5F1E8", "#F4EBEB", "#EDF2EE"]
    for (x, y), label, fc in zip(positions, labels, colors):
        box(ax, (x, y), 0.25, 0.22, label, facecolor=fc, fontsize=8.5)
    arrow(ax, (0.29, 0.76), (0.375, 0.76))
    arrow(ax, (0.625, 0.76), (0.71, 0.76))
    arrow(ax, (0.835, 0.65), (0.835, 0.44))
    arrow(ax, (0.71, 0.33), (0.625, 0.33))
    arrow(ax, (0.375, 0.33), (0.29, 0.33))
    ax.text(0.04, 0.94, "研究证据链", fontsize=10, fontweight="bold", va="center")
    ax.text(0.96, 0.94, "预测服务决策，复查反哺数据", fontsize=8.7, ha="right", va="center")
    ax.text(0.50, 0.07, "证据边界：不虚构时空键，不把规则情景写成田间实测；安全边界：模型不直接开具施药处方", fontsize=8.4, ha="center")
    save(fig, "图01_研究设计与证据链")


def figure_02_sample_structure(df: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.8), constrained_layout=True)
    counts = df["风险等级"].value_counts().reindex(RISK_ORDER)
    ax = axes[0]
    bars = ax.bar(RISK_ORDER, counts.values, color=[RISK_COLORS[x] for x in RISK_ORDER], width=0.62, zorder=3)
    for b, n in zip(bars, counts.values):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 3, f"{n}\n({n/len(df):.1%})", ha="center", va="bottom", fontsize=8.5)
    ax.set_ylabel("样本数")
    ax.set_xlabel("风险等级")
    ax.set_ylim(0, counts.max() * 1.24)
    ax.set_title("总体风险构成")
    finish_axes(ax, "y")
    panel_label(ax, "(a)")

    ax = axes[1]
    ct = pd.crosstab(df["果树品种"], df["风险等级"]).reindex(columns=RISK_ORDER)
    prop = ct.div(ct.sum(axis=1), axis=0)
    left = np.zeros(len(prop))
    for risk in RISK_ORDER:
        vals = prop[risk].values
        ax.barh(prop.index, vals, left=left, color=RISK_COLORS[risk], height=0.58, label=risk, zorder=3)
        for j, (v, lft, n) in enumerate(zip(vals, left, ct[risk].values)):
            if v >= 0.12:
                ax.text(lft + v / 2, j, str(n), ha="center", va="center", fontsize=8, color=BLACK)
        left += vals
    ax.set_xlim(0, 1)
    ax.set_xlabel("品种内比例")
    ax.set_ylabel("果树品种")
    ax.set_title("分品种风险构成")
    ax.legend(title="风险等级", ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.18))
    finish_axes(ax, "x")
    panel_label(ax, "(b)")
    save(fig, "图02_样本结构与风险构成")


def figure_03_key_distributions(df: pd.DataFrame) -> None:
    features = ["平均气温", "相对湿度", "降水量", "日照时数", "近7天病株数", "近7天虫口密度"]
    units = ["℃", "%", "原始量纲", "h", "株", "原始量纲"]
    fig, axes = plt.subplots(2, 3, figsize=(7.2, 5.7), constrained_layout=True)
    for idx, (ax, feature, unit) in enumerate(zip(axes.flat, features, units)):
        sns.boxplot(
            data=df,
            x="风险等级",
            y=feature,
            order=RISK_ORDER,
            hue="风险等级",
            palette=RISK_COLORS,
            width=0.58,
            linewidth=0.8,
            fliersize=1.8,
            legend=False,
            ax=ax,
        )
        sns.stripplot(
            data=df.sample(frac=1, random_state=42),
            x="风险等级",
            y=feature,
            order=RISK_ORDER,
            color="#333333",
            alpha=0.22,
            size=1.4,
            jitter=0.18,
            ax=ax,
        )
        ax.set_title(feature)
        ax.set_xlabel("风险等级")
        ax.set_ylabel(unit)
        finish_axes(ax, "y")
        panel_label(ax, f"({chr(97 + idx)})")
    save(fig, "图03_关键变量分层分布")


def figure_04_leakage(summary: dict) -> None:
    cond = pd.read_csv(TABLES / "标签泄漏_条件概率.csv", index_col=0).reindex(columns=RISK_ORDER)
    ablation = pd.read_csv(TABLES / "稳定性_特征消融.csv")
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.25), constrained_layout=True)
    cmap = LinearSegmentedColormap.from_list("bluegray", ["#FFFFFF", "#CBD9E6", BLUE])
    ax = axes[0]
    sns.heatmap(
        cond,
        annot=True,
        fmt=".2f",
        cmap=cmap,
        vmin=0,
        vmax=1,
        linewidths=0.6,
        linecolor="white",
        cbar_kws={"label": "P（风险等级｜病虫害类型）", "shrink": 0.78},
        ax=ax,
    )
    ax.set_xlabel("风险等级")
    ax.set_ylabel("病虫害类型编码")
    ax.set_title("后验类型与标签的条件关系")
    panel_label(ax, "(a)")

    ax = axes[1]
    labels = ["类型编码单变量", "病株单变量", "虫口单变量", "模型A完整输入"]
    values = [
        summary["leakage_analysis"]["single_variable_cv_macro_f1_mean"],
        float(ablation.loc[ablation["输入方案"] == "病株单变量", "CV Macro F1 Mean"].iloc[0]),
        float(ablation.loc[ablation["输入方案"] == "虫口单变量", "CV Macro F1 Mean"].iloc[0]),
        float(ablation.loc[ablation["输入方案"] == "模型A完整输入", "CV Macro F1 Mean"].iloc[0]),
    ]
    y = np.arange(len(labels))
    ax.hlines(y, 0.85, values, color="#A0A0A0", linewidth=1.0, zorder=1)
    ax.scatter(values, y, s=45, color=[RED, AMBER, AMBER, BLUE], edgecolor=BLACK, linewidth=0.5, zorder=3)
    for i, v in enumerate(values):
        ax.text(v + 0.004, i, f"{v:.3f}", va="center", fontsize=8.4)
    ax.set_yticks(y, labels)
    ax.set_xlim(0.84, 1.015)
    ax.set_xlabel("五折 CV Macro F1")
    ax.set_title(f"单字段可预测性（Cramér's V={summary['leakage_analysis']['cramers_v']:.3f}）")
    ax.invert_yaxis()
    finish_axes(ax, "x")
    panel_label(ax, "(b)")
    save(fig, "图04_标签泄漏与规则可分性审计")


def figure_05_correlation(df: pd.DataFrame) -> None:
    cols = ["平均气温", "相对湿度", "降水量", "日照时数", "土壤湿度", "风速", "近7天病株数", "近7天虫口密度", "近30天用药次数"]
    corr = df[cols].corr(method="spearman")
    mask = np.triu(np.ones_like(corr, dtype=bool), k=1)
    fig, ax = plt.subplots(figsize=(7.0, 5.65), constrained_layout=True)
    sns.heatmap(
        corr,
        mask=mask,
        cmap="vlag",
        center=0,
        vmin=-1,
        vmax=1,
        annot=True,
        fmt=".2f",
        annot_kws={"fontsize": 7.5},
        linewidths=0.5,
        linecolor="white",
        square=True,
        cbar_kws={"label": "Spearman ρ", "shrink": 0.72},
        ax=ax,
    )
    ax.set_xticklabels(ax.get_xticklabels(), rotation=42, ha="right")
    ax.set_yticklabels(ax.get_yticklabels(), rotation=0)
    save(fig, "图05_核心原始变量Spearman相关结构")


def figure_06_model_performance(summary: dict) -> None:
    rank = pd.read_csv(TABLES / "模型A排行榜.csv")
    compare = pd.read_csv(TABLES / "双模型性能对比.csv")
    cal_a = pd.read_csv(TABLES / "模型A概率校准比较.csv")
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 3.25), constrained_layout=True, gridspec_kw={"width_ratios": [1.15, 0.9, 1.0]})

    ax = axes[0]
    order = rank.sort_values("CV Mean", ascending=True)
    y = np.arange(len(order))
    ax.errorbar(order["CV Mean"], y, xerr=order["CV Std"], fmt="o", color=BLUE, ecolor=GRAY, capsize=3, markersize=4.5)
    ax.set_yticks(y, order["模型"].replace({"Logistic Regression": "Logistic", "Random Forest": "Random Forest", "Decision Tree": "Decision Tree"}))
    ax.set_xlim(0.90, 1.012)
    ax.set_xlabel("五折 CV Macro F1")
    ax.set_title("候选算法：均值 ± 标准差")
    finish_axes(ax, "x")
    panel_label(ax, "(a)")

    ax = axes[1]
    cm = np.array(summary["model_a"]["test_metrics"]["混淆矩阵"])
    sns.heatmap(cm, annot=True, fmt="d", cmap=LinearSegmentedColormap.from_list("cm", ["#FFFFFF", "#B8CCE0", BLUE]), cbar=False, square=True, linewidths=0.5, linecolor="white", ax=ax)
    ax.set_xticklabels(RISK_ORDER)
    ax.set_yticklabels(RISK_ORDER, rotation=0)
    ax.set_xlabel("预测标签")
    ax.set_ylabel("真实标签")
    ax.set_title("模型A固定测试集")
    panel_label(ax, "(b)")

    ax = axes[2]
    metrics = ["Log Loss", "Brier Score"]
    x = np.arange(len(metrics))
    width = 0.34
    a = compare.iloc[0]
    b = compare.iloc[1]
    ax.bar(x - width / 2, [a[m] for m in metrics], width, label="模型A", color=BLUE, zorder=3)
    ax.bar(x + width / 2, [b[m] for m in metrics], width, label="模型B", color=LIGHT_BLUE, edgecolor=BLACK, linewidth=0.5, zorder=3)
    ax.set_yscale("log")
    ax.set_xticks(x, metrics)
    ax.set_ylabel("指标值（对数尺度，越低越好）")
    ax.set_title("概率质量对比")
    ax.legend(loc="upper right")
    finish_axes(ax, "y")
    panel_label(ax, "(c)")
    save(fig, "图06_模型判别性能与概率质量")


def figure_07_robustness(summary: dict) -> None:
    repeated = pd.read_csv(TABLES / "稳定性_20次重复分层切分.csv")
    perm = pd.read_csv(TABLES / "稳定性_标签置换检验.csv")
    ablation = pd.read_csv(TABLES / "稳定性_特征消融.csv")
    loo = pd.read_csv(TABLES / "稳定性_留一品种外推.csv")
    fig, axes = plt.subplots(2, 2, figsize=(7.2, 5.6), constrained_layout=True)

    ax = axes[0, 0]
    ax.plot(repeated["随机种子"], repeated["Macro F1"], marker="o", markersize=3.5, linewidth=1.0, color=BLUE)
    ax.axhline(repeated["Macro F1"].mean(), color=RED, linestyle="--", linewidth=1.0, label=f"均值 {repeated['Macro F1'].mean():.3f}")
    ax.set_ylim(0.95, 1.005)
    ax.set_xlabel("随机种子")
    ax.set_ylabel("Macro F1")
    ax.set_title("20次重复分层切分")
    ax.legend(loc="lower left")
    finish_axes(ax, "y")
    panel_label(ax, "(a)")

    ax = axes[0, 1]
    order = ablation.sort_values("CV Macro F1 Mean", ascending=True)
    y = np.arange(len(order))
    ax.errorbar(order["CV Macro F1 Mean"], y, xerr=order["CV Macro F1 Std"], fmt="o", color=AMBER, ecolor=GRAY, capsize=3, markersize=4.5)
    ax.set_yticks(y, order["输入方案"])
    ax.set_xlim(0.89, 1.01)
    ax.set_xlabel("五折 CV Macro F1")
    ax.set_title("特征组消融")
    finish_axes(ax, "x")
    panel_label(ax, "(b)")

    ax = axes[1, 0]
    loo = loo.sort_values("Macro F1", ascending=True)
    bars = ax.barh(loo["留出果树品种"], loo["Macro F1"], color=[RED if v < 0.9 else BLUE for v in loo["Macro F1"]], zorder=3)
    for bar, v in zip(bars, loo["Macro F1"]):
        ax.text(v + 0.008, bar.get_y() + bar.get_height() / 2, f"{v:.3f}", va="center", fontsize=8.3)
    ax.set_xlim(0.78, 1.02)
    ax.set_xlabel("Macro F1")
    ax.set_title("留一品种外推")
    finish_axes(ax, "x")
    panel_label(ax, "(c)")

    ax = axes[1, 1]
    ax.hist(perm["置换标签CV Macro F1"], bins=np.linspace(0.18, 0.40, 9), color=LIGHT_BLUE, edgecolor=BLACK, linewidth=0.6)
    original = summary["model_a"]["review_threshold"]["randomized_search_best_cv_macro_f1"]
    ax.axvline(perm["置换标签CV Macro F1"].mean(), color=GRAY, linestyle="--", linewidth=1.1, label=f"置换均值 {perm['置换标签CV Macro F1'].mean():.3f}")
    ax.axvline(original, color=RED, linestyle="-", linewidth=1.4, label="原标签 1.000")
    ax.set_xlim(0.16, 1.03)
    ax.set_xlabel("五折 CV Macro F1")
    ax.set_ylabel("频数")
    ax.set_title("标签置换否证")
    ax.legend(loc="upper center", fontsize=7.7)
    finish_axes(ax, "y")
    panel_label(ax, "(d)")
    save(fig, "图07_稳健性与外推能力检验")


def clean_feature_name(name: str) -> str:
    return name.replace("num__", "").replace("cat__", "")


def figure_08_shap() -> None:
    shap = pd.read_csv(TABLES / "SHAP_Top特征.csv").head(12).copy()
    shap["特征"] = shap["特征"].map(clean_feature_name)
    ablation = pd.read_csv(TABLES / "稳定性_特征消融.csv")
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 4.3), constrained_layout=True, gridspec_kw={"width_ratios": [1.35, 0.95]})
    ax = axes[0]
    order = shap.sort_values("平均绝对SHAP", ascending=True)
    bars = ax.barh(order["特征"], order["平均绝对SHAP"], color=BLUE, height=0.62, zorder=3)
    for bar, v in zip(bars, order["平均绝对SHAP"]):
        ax.text(v + max(order["平均绝对SHAP"]) * 0.018, bar.get_y() + bar.get_height()/2, f"{v:.3f}", va="center", fontsize=7.7)
    ax.set_xlabel("平均绝对 SHAP 值")
    ax.set_title("TreeSHAP 全局贡献排序")
    ax.set_xlim(0, order["平均绝对SHAP"].max() * 1.22)
    finish_axes(ax, "x")
    panel_label(ax, "(a)")

    ax = axes[1]
    focus = ablation.set_index("输入方案").loc[["病株单变量", "虫口单变量", "环境变量组", "近期监测组", "模型A完整输入"]].reset_index()
    x = np.arange(len(focus))
    ax.errorbar(x, focus["CV Macro F1 Mean"], yerr=focus["CV Macro F1 Std"], fmt="o", color=AMBER, ecolor=GRAY, capsize=3, markersize=5)
    ax.set_xticks(x, focus["输入方案"], rotation=45, ha="right")
    ax.set_ylim(0.90, 1.01)
    ax.set_ylabel("五折 CV Macro F1")
    ax.set_title("消融证据复核")
    finish_axes(ax, "y")
    panel_label(ax, "(b)")
    save(fig, "图08_SHAP解释与消融证据互证")


def figure_09_scenario(df: pd.DataFrame) -> None:
    scenario = pd.read_csv(TABLES / "减药增效情景比较.csv")
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.15), constrained_layout=True)
    ax = axes[0]
    values = scenario["本轮施药候选地块数"].to_numpy()
    bars = ax.bar(["统一施药基线", "风险分级方案"], values, color=[GRAY, BLUE], width=0.58, zorder=3)
    for bar, v in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width()/2, v + 7, f"{v}个", ha="center", fontsize=8.8)
    ax.annotate("潜在减少候选地块次 233\n（规则情景，不是实测减药率）", xy=(1, 67), xytext=(0.34, 210), ha="center", fontsize=8.2, arrowprops={"arrowstyle":"->", "color":BLACK, "lw":0.8})
    ax.set_ylim(0, 330)
    ax.set_ylabel("本轮施药候选地块数")
    ax.set_title("管理对象规模变化")
    finish_axes(ax, "y")
    panel_label(ax, "(a)")

    ax = axes[1]
    counts = df["风险等级"].value_counts().reindex(RISK_ORDER)
    ax.barh(["风险分级方案"], [counts["低"]], color=RISK_COLORS["低"], label=f"低风险 {counts['低']}")
    ax.barh(["风险分级方案"], [counts["中"]], left=[counts["低"]], color=RISK_COLORS["中"], label=f"中风险 {counts['中']}")
    ax.barh(["风险分级方案"], [counts["高"]], left=[counts["低"] + counts["中"]], color=RISK_COLORS["高"], label=f"高风险 {counts['高']}")
    ax.text(counts["低"]/2, 0, "监测预防", ha="center", va="center", fontsize=8.2)
    ax.text(counts["低"] + counts["中"]/2, 0, "缩短巡查", ha="center", va="center", fontsize=8.2)
    ax.text(counts["低"] + counts["中"] + counts["高"]/2, 0, "核查后候选", ha="center", va="center", fontsize=8.2)
    ax.set_xlim(0, len(df))
    ax.set_xlabel("地块数")
    ax.set_title("不同风险层的管理动作")
    ax.legend(ncol=1, loc="lower center", bbox_to_anchor=(0.5, -0.48))
    finish_axes(ax, "x")
    panel_label(ax, "(b)")
    save(fig, "图09_减药增效规则情景")


def figure_10_decision_loop() -> None:
    fig, ax = plt.subplots(figsize=(7.2, 4.3))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    boxes = [
        ((0.04, 0.65), 0.25, 0.20, "环境与监测输入\n范围校验 · 缺失检查", "#EEF3F8"),
        ((0.375, 0.65), 0.25, 0.20, "模型A先验预警\n三级概率 · 不确定性", "#E5EEF7"),
        ((0.71, 0.65), 0.25, 0.20, "现场复核\n对象 · 发生期 · 阈值", "#F6F0E5"),
        ((0.71, 0.25), 0.25, 0.20, "模型B综合诊断\n仅在类型可信后调用", "#F5EAEA"),
        ((0.375, 0.25), 0.25, 0.20, "IPM分级处置\n非化学措施优先\n化学防治受阈值约束", "#EDF2EE"),
        ((0.04, 0.25), 0.25, 0.20, "结构化复查\n效果 · 成本 · 安全事件\n形成下一轮训练证据", "#F3F3F3"),
    ]
    for xy, w, h, text, fc in boxes:
        box(ax, xy, w, h, text, facecolor=fc, fontsize=8.6)
    arrow(ax, (0.29, 0.75), (0.375, 0.75))
    arrow(ax, (0.625, 0.75), (0.71, 0.75))
    arrow(ax, (0.835, 0.65), (0.835, 0.45))
    arrow(ax, (0.71, 0.35), (0.625, 0.35))
    arrow(ax, (0.375, 0.35), (0.29, 0.35))
    arrow(ax, (0.165, 0.25), (0.165, 0.12))
    arrow(ax, (0.165, 0.12), (0.04, 0.65), connectionstyle="arc3,rad=-0.24")
    ax.text(0.50, 0.54, "低置信度、双模型冲突或输入超界：转人工复核或拒答", fontsize=8.6, ha="center", va="center")
    ax.text(0.91, 0.53, "类型已确认", fontsize=7.8, ha="center")
    ax.text(0.50, 0.08, "模型只排序管理优先级；具体施药须同时满足对象确认、当地阈值、登记信息与安全要求", fontsize=8.3, ha="center")
    save(fig, "图10_风险预警与精准防控闭环")


def figure_11_external_scenario() -> None:
    ext = pd.read_csv(EXTERNAL)
    date_col = next((c for c in ext.columns if "日期" in c or c.lower() in {"date", "time"}), ext.columns[0])
    ext[date_col] = pd.to_datetime(ext[date_col])
    temp_col = next((c for c in ext.columns if "温" in c), None)
    humidity_col = next((c for c in ext.columns if "湿" in c and "土壤" not in c), None)
    rain_col = next((c for c in ext.columns if "降水" in c or "PRECTOT" in c.upper()), None)
    fig, axes = plt.subplots(2, 1, figsize=(7.2, 4.6), constrained_layout=True, sharex=True)
    ax = axes[0]
    if temp_col:
        ax.plot(ext[date_col], ext[temp_col], color=RED, linewidth=1.0, label=temp_col)
    if humidity_col:
        ax2 = ax.twinx()
        ax2.plot(ext[date_col], ext[humidity_col], color=BLUE, linewidth=0.9, alpha=0.9, label=humidity_col)
        ax2.set_ylabel("相对湿度（%）", color=BLACK)
        ax2.tick_params(colors=BLACK)
        ax2.spines["top"].set_visible(False)
    ax.set_ylabel("平均气温（℃）")
    ax.set_title("洛川2025年生长季温湿变化")
    finish_axes(ax, "y")
    panel_label(ax, "(a)")

    ax = axes[1]
    if rain_col:
        ax.bar(ext[date_col], ext[rain_col], color=LIGHT_BLUE, width=1.0, linewidth=0)
        monthly = ext.set_index(date_col)[rain_col].resample("MS").sum()
        ax2 = ax.twinx()
        ax2.plot(monthly.index, monthly.values, color=BLUE, marker="o", linewidth=1.0, label="月累计降水")
        ax2.set_ylabel("月累计降水量", color=BLACK)
        ax2.tick_params(colors=BLACK)
        ax2.spines["top"].set_visible(False)
        ax2.legend(loc="upper right")
    ax.set_ylabel("日降水量")
    ax.set_xlabel("日期")
    ax.set_title("日降水序列与月累计变化")
    finish_axes(ax, "y")
    panel_label(ax, "(b)")
    save(fig, "图11_NASA_POWER外部气象情景")


def figure_12_system_architecture() -> None:
    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    layers = [
        (0.06, 0.73, 0.88, 0.17, "展示层", "综合驾驶舱 · 单地块预警 · 叶片辅助识别 · 双模型审计\n异常地块 · 减药情景 · 防控知识库 · 气象情景", "#F2F5F8"),
        (0.06, 0.51, 0.88, 0.17, "决策层", "概率阈值 · 人工复核与拒答 · 异常规则\nIPM知识库 · 分级巡查 · 现场反馈", "#F7F2E9"),
        (0.06, 0.29, 0.88, 0.17, "模型层", "表格特征Pipeline · 模型A先验 · 模型B诊断\n叶片辅助模型 · TreeSHAP解释 · 稳健性验证", "#EBF1F7"),
        (0.06, 0.07, 0.88, 0.17, "数据层", "raw原始证据 · processed标准数据\nexternal知识/叶片图像 · validation气象情景", "#F1F1F1"),
    ]
    for x, y, w, h, name, content, fc in layers:
        box(ax, (x, y), w, h, "", facecolor=fc)
        ax.text(x + 0.09, y + h / 2, name, ha="center", va="center", fontsize=9.5, fontweight="bold")
        ax.plot([x + 0.18, x + 0.18], [y + 0.025, y + h - 0.025], color="#A0A0A0", linewidth=0.8)
        ax.text(x + 0.21, y + h / 2, content, ha="left", va="center", fontsize=8.5, linespacing=1.45)
    for y0, y1 in [(0.73, 0.68), (0.51, 0.46), (0.29, 0.24)]:
        arrow(ax, (0.50, y0), (0.50, y1), color=GRAY)
    ax.text(0.50, 0.96, "统一成果读取 · 版本记录 · 自检与审计", ha="center", va="center", fontsize=8.8)
    save(fig, "图12_系统分层架构")


def main() -> None:
    configure_style()
    df = pd.read_csv(DATA)
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    figure_01_research_design()
    figure_02_sample_structure(df)
    figure_03_key_distributions(df)
    figure_04_leakage(summary)
    figure_05_correlation(df)
    figure_06_model_performance(summary)
    figure_07_robustness(summary)
    figure_08_shap()
    figure_09_scenario(df)
    figure_10_decision_loop()
    figure_11_external_scenario()
    figure_12_system_architecture()
    print(f"Generated 12 academic figures in {OUT}")


if __name__ == "__main__":
    main()
