from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import LeaveOneGroupOut, StratifiedKFold, cross_val_score, train_test_split

from config import MODEL_A_FEATURES, RISK_TO_INT, TABLES_DIR
from data_loader import load_raw_data
from train_models import make_pipeline


def run() -> None:
    df = load_raw_data()
    y = df["风险等级"].map(RISK_TO_INT).to_numpy()
    estimator = LogisticRegression(max_iter=4000, class_weight="balanced", random_state=42)

    repeated = []
    for seed in range(20):
        train_idx, test_idx = train_test_split(np.arange(len(df)), test_size=.2, stratify=y, random_state=seed)
        pipe = make_pipeline(clone(estimator), ["果树品种"])
        pipe.fit(df.iloc[train_idx][MODEL_A_FEATURES], y[train_idx])
        pred = pipe.predict(df.iloc[test_idx][MODEL_A_FEATURES])
        repeated.append([seed, accuracy_score(y[test_idx], pred), f1_score(y[test_idx], pred, average="macro")])
    pd.DataFrame(repeated, columns=["随机种子", "Accuracy", "Macro F1"]).to_csv(
        TABLES_DIR / "稳定性_20次重复分层切分.csv", index=False, encoding="utf-8-sig"
    )

    ablations = {
        "环境变量组": ["果树品种", "平均气温", "相对湿度", "降水量", "日照时数", "土壤湿度", "风速"],
        "近期监测组": ["果树品种", "近7天病株数", "近7天虫口密度", "近30天用药次数"],
        "病株单变量": ["近7天病株数"],
        "虫口单变量": ["近7天虫口密度"],
        "模型A完整输入": MODEL_A_FEATURES,
    }
    # 单变量/消融使用简单折内预处理；缺少特征工程所需列时补入中位数后只让模型读取指定列并不适用。
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler
    rows = []
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    for name, cols in ablations.items():
        cats = [c for c in cols if c == "果树品种"]
        nums = [c for c in cols if c != "果树品种"]
        transformers = []
        if nums:
            transformers.append(("num", Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), nums))
        if cats:
            transformers.append(("cat", Pipeline([("impute", SimpleImputer(strategy="most_frequent")), ("onehot", OneHotEncoder(handle_unknown="ignore"))]), cats))
        pre = ColumnTransformer(transformers)
        pipe = Pipeline([("pre", pre), ("model", clone(estimator))])
        acc = cross_val_score(pipe, df[cols], y, cv=cv, scoring="accuracy")
        f1 = cross_val_score(pipe, df[cols], y, cv=cv, scoring="f1_macro")
        rows.append([name, "、".join(cols), acc.mean(), acc.std(), f1.mean(), f1.std()])
    pd.DataFrame(rows, columns=["输入方案", "字段", "CV Accuracy Mean", "CV Accuracy Std", "CV Macro F1 Mean", "CV Macro F1 Std"]).to_csv(
        TABLES_DIR / "稳定性_特征消融.csv", index=False, encoding="utf-8-sig"
    )

    logo = LeaveOneGroupOut()
    variety_rows = []
    X = df[MODEL_A_FEATURES]
    groups = df["果树品种"].to_numpy()
    for train_idx, test_idx in logo.split(X, y, groups):
        held = groups[test_idx][0]
        pipe = make_pipeline(clone(estimator), ["果树品种"])
        pipe.fit(X.iloc[train_idx], y[train_idx])
        pred = pipe.predict(X.iloc[test_idx])
        variety_rows.append([held, len(test_idx), accuracy_score(y[test_idx], pred), f1_score(y[test_idx], pred, average="macro")])
    pd.DataFrame(variety_rows, columns=["留出果树品种", "测试样本数", "Accuracy", "Macro F1"]).to_csv(
        TABLES_DIR / "稳定性_留一品种外推.csv", index=False, encoding="utf-8-sig"
    )

    rng = np.random.default_rng(42)
    perm_rows = []
    for i in range(20):
        shuffled = rng.permutation(y)
        pipe = make_pipeline(clone(estimator), ["果树品种"])
        score = cross_val_score(pipe, X, shuffled, cv=cv, scoring="f1_macro").mean()
        perm_rows.append([i, score])
    pd.DataFrame(perm_rows, columns=["置换轮次", "置换标签CV Macro F1"]).to_csv(
        TABLES_DIR / "稳定性_标签置换检验.csv", index=False, encoding="utf-8-sig"
    )


if __name__ == "__main__":
    run()
