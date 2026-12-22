from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency, zscore
from sklearn.feature_selection import mutual_info_classif
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression

from config import ID_COLUMN, PEST_COLUMN, RISK_ORDER, RISK_TO_INT, TARGET


def cramers_v(table: pd.DataFrame) -> float:
    chi2 = chi2_contingency(table)[0]
    n = table.to_numpy().sum()
    phi2 = chi2 / n
    r, k = table.shape
    phi2corr = max(0.0, phi2 - ((k - 1) * (r - 1)) / max(n - 1, 1))
    rcorr = r - ((r - 1) ** 2) / max(n - 1, 1)
    kcorr = k - ((k - 1) ** 2) / max(n - 1, 1)
    denom = max(min(kcorr - 1, rcorr - 1), 1e-12)
    return float(math.sqrt(phi2corr / denom))


def leakage_analysis(df: pd.DataFrame) -> dict[str, Any]:
    table = pd.crosstab(df[PEST_COLUMN], df[TARGET]).reindex(columns=RISK_ORDER, fill_value=0)
    chi2, p_value, dof, expected = chi2_contingency(table)
    y = df[TARGET].map(RISK_TO_INT).to_numpy()
    pest_codes = pd.Categorical(df[PEST_COLUMN]).codes.reshape(-1, 1)
    mi = float(mutual_info_classif(pest_codes, y, discrete_features=True, random_state=42)[0])

    pre = ColumnTransformer(
        [("cat", Pipeline([("impute", SimpleImputer(strategy="most_frequent")),
                           ("onehot", OneHotEncoder(handle_unknown="ignore"))]), [PEST_COLUMN])]
    )
    single_model = Pipeline([
        ("pre", pre),
        ("model", LogisticRegression(max_iter=2000, class_weight="balanced", random_state=42)),
    ])
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    scores = cross_validate(
        single_model,
        df[[PEST_COLUMN]],
        y,
        cv=cv,
        scoring={"accuracy": "accuracy", "macro_f1": "f1_macro", "macro_recall": "recall_macro"},
    )
    condition = table.div(table.sum(axis=1), axis=0)
    dominant = {
        str(idx): {"风险等级": str(row.idxmax()), "条件概率": float(row.max())}
        for idx, row in condition.iterrows()
    }
    return {
        "crosstab": table,
        "conditional_probability": condition,
        "chi_square": float(chi2),
        "p_value": float(p_value),
        "degrees_of_freedom": int(dof),
        "cramers_v": cramers_v(table),
        "mutual_information": mi,
        "single_variable_cv_accuracy_mean": float(scores["test_accuracy"].mean()),
        "single_variable_cv_accuracy_std": float(scores["test_accuracy"].std()),
        "single_variable_cv_macro_f1_mean": float(scores["test_macro_f1"].mean()),
        "single_variable_cv_macro_recall_mean": float(scores["test_macro_recall"].mean()),
        "dominant_mapping": dominant,
        "expected": expected,
    }


def data_quality_tables(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    overview = pd.DataFrame(
        [
            ["样本数", len(df), "原始记录数"],
            ["字段数", df.shape[1], "含ID、候选后验变量和标签"],
            ["缺失单元格", int(df.isna().sum().sum()), "按原始读取结果"],
            ["完全重复行", int(df.duplicated().sum()), "不含仅ID不同的近重复"],
            ["唯一地块ID", int(df[ID_COLUMN].nunique()), "与样本数一致则不入模"],
            ["风险类别数", int(df[TARGET].nunique()), "低/中/高三级"],
            ["是否含时间字段", "否", "无法做时间外推或按时段方案实证"],
            ["是否含地区字段", "否", "无法做区域分层或空间制图"],
            ["是否含经纬度", "否", "不得虚构空间分布"],
        ],
        columns=["检查项", "结果", "解释"],
    )
    fields = pd.DataFrame(
        {
            "字段名": df.columns,
            "数据类型": [str(df[c].dtype) for c in df.columns],
            "非空数": [int(df[c].notna().sum()) for c in df.columns],
            "缺失数": [int(df[c].isna().sum()) for c in df.columns],
            "缺失率": [float(df[c].isna().mean()) for c in df.columns],
            "唯一值数": [int(df[c].nunique(dropna=False)) for c in df.columns],
            "角色": [
                "标识字段" if c == ID_COLUMN else
                "目标标签" if c == TARGET else
                "候选后验/诊断字段" if c == PEST_COLUMN else
                "类别特征" if df[c].dtype == "object" else "数值特征"
                for c in df.columns
            ],
        }
    )
    numeric = df.select_dtypes(include=np.number)
    desc = numeric.describe(percentiles=[0.01, 0.25, 0.5, 0.75, 0.99]).T.reset_index(names="字段名")
    desc["偏度"] = [float(numeric[c].skew()) for c in numeric.columns]
    iqr_counts = []
    z_counts = []
    for c in numeric.columns:
        q1, q3 = numeric[c].quantile([0.25, 0.75])
        iqr = q3 - q1
        iqr_counts.append(int(((numeric[c] < q1 - 1.5 * iqr) | (numeric[c] > q3 + 1.5 * iqr)).sum()))
        z = np.abs(zscore(numeric[c], nan_policy="omit"))
        z_counts.append(int(np.nansum(z > 3)))
    desc["IQR异常数"] = iqr_counts
    desc["Z绝对值大于3数量"] = z_counts
    categories = []
    for c in df.select_dtypes(include="object").columns:
        for value, count in df[c].value_counts(dropna=False).items():
            categories.append([c, value, int(count), float(count / len(df))])
    category_dist = pd.DataFrame(categories, columns=["字段名", "类别", "数量", "占比"])
    corr = numeric.corr(method="spearman").reset_index(names="字段名")
    return {"概览": overview, "字段审查": fields, "数值统计": desc, "类别分布": category_dist, "Spearman相关": corr}


def cleaning_log(df: pd.DataFrame) -> pd.DataFrame:
    rows = [
        ["编码", "原CSV为GB18030", "统一另存为UTF-8-SIG", len(df), "不改动原文件"],
        ["缺失值", int(df.isna().sum().sum()), "未插补", len(df), "无缺失"],
        ["完全重复", int(df.duplicated().sum()), "未删除", len(df), "无完全重复"],
        ["地块ID", df[ID_COLUMN].nunique(), "保留用于追踪、模型中排除", len(df), "唯一标识不提供可泛化信息"],
        ["病虫害类型", df[PEST_COLUMN].nunique(), "转为字符串类别；仅模型B使用", len(df), "疑似后验变量，需双模型隔离"],
        ["异常值", "按IQR与Z-score标记", "保留并进入异常地块识别", len(df), "无业务上限/采集规则，禁止机械删除"],
        ["标签", sorted(df[TARGET].unique()), "映射为低=0、中=1、高=2", len(df), "固定顺序用于概率输出"],
    ]
    return pd.DataFrame(rows, columns=["处理环节", "检查结果", "处理动作", "处理后样本数", "依据"])
