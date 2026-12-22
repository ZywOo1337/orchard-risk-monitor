from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import RandomizedSearchCV, StratifiedKFold, cross_validate, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier
from xgboost import XGBClassifier

from config import (
    CV_FOLDS,
    DERIVED_NUMERIC_COLUMNS,
    MODEL_A_FEATURES,
    MODEL_B_FEATURES,
    RANDOM_STATE,
    RAW_NUMERIC_COLUMNS,
    TEST_SIZE,
)
from evaluate_models import choose_review_threshold, evaluate_probabilistic_classifier, multiclass_brier
from feature_engineering import AgriculturalFeatureEngineer


@dataclass
class ModelSystemResult:
    name: str
    feature_columns: list[str]
    train_index: np.ndarray
    test_index: np.ndarray
    X_train: pd.DataFrame
    X_test: pd.DataFrame
    y_train: np.ndarray
    y_test: np.ndarray
    leaderboard: pd.DataFrame
    calibration_comparison: pd.DataFrame
    best_name: str
    best_params: dict[str, Any]
    best_uncalibrated: Any
    calibrated_model: Any
    test_metrics: dict[str, Any]
    review_threshold: dict[str, float]


def make_preprocessor(categorical_columns: list[str]) -> ColumnTransformer:
    numeric_pipe = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scale", StandardScaler()),
    ])
    categorical_pipe = Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
    ])
    return ColumnTransformer(
        [
            ("num", numeric_pipe, RAW_NUMERIC_COLUMNS + DERIVED_NUMERIC_COLUMNS),
            ("cat", categorical_pipe, categorical_columns),
        ],
        remainder="drop",
        verbose_feature_names_out=True,
    )


def candidate_models() -> dict[str, Any]:
    return {
        "Logistic Regression": LogisticRegression(
            max_iter=4000, class_weight="balanced", random_state=RANDOM_STATE, multi_class="auto"
        ),
        "Decision Tree": DecisionTreeClassifier(
            max_depth=5, min_samples_leaf=4, class_weight="balanced", random_state=RANDOM_STATE
        ),
        "Random Forest": RandomForestClassifier(
            n_estimators=260, max_depth=7, min_samples_leaf=2, class_weight="balanced_subsample",
            random_state=RANDOM_STATE, n_jobs=-1
        ),
        "XGBoost": XGBClassifier(
            n_estimators=180, max_depth=3, learning_rate=0.05, subsample=0.85,
            colsample_bytree=0.85, objective="multi:softprob", eval_metric="mlogloss",
            random_state=RANDOM_STATE, n_jobs=-1
        ),
        "CatBoost": CatBoostClassifier(
            iterations=180, depth=5, learning_rate=0.05, loss_function="MultiClass",
            random_seed=RANDOM_STATE, verbose=False, allow_writing_files=False,
            thread_count=-1
        ),
    }


def make_pipeline(estimator: Any, categorical_columns: list[str]) -> Pipeline:
    return Pipeline([
        ("features", AgriculturalFeatureEngineer()),
        ("preprocess", make_preprocessor(categorical_columns)),
        ("model", estimator),
    ])


def tuning_space(model_name: str) -> dict[str, list[Any]]:
    spaces = {
        "Logistic Regression": {"model__C": np.logspace(-2, 2, 20).tolist()},
        "Decision Tree": {
            "model__max_depth": [3, 4, 5, 6, 7, None],
            "model__min_samples_leaf": [2, 3, 4, 5, 8, 10],
            "model__criterion": ["gini", "entropy"],
        },
        "Random Forest": {
            "model__n_estimators": [180, 260, 360, 480],
            "model__max_depth": [4, 5, 6, 7, 9, None],
            "model__min_samples_leaf": [1, 2, 3, 4, 6],
            "model__max_features": ["sqrt", "log2", 0.7],
        },
        "XGBoost": {
            "model__n_estimators": [120, 180, 260, 360],
            "model__max_depth": [2, 3, 4, 5],
            "model__learning_rate": [0.02, 0.04, 0.06, 0.1],
            "model__subsample": [0.7, 0.85, 1.0],
            "model__colsample_bytree": [0.7, 0.85, 1.0],
        },
        "CatBoost": {
            "model__iterations": [120, 180, 260, 360],
            "model__depth": [3, 4, 5, 6, 7],
            "model__learning_rate": [0.02, 0.04, 0.06, 0.1],
            "model__l2_leaf_reg": [2, 3, 5, 8, 12],
        },
    }
    return spaces[model_name]


def train_model_system(df: pd.DataFrame, y: np.ndarray, system_name: str) -> ModelSystemResult:
    if system_name == "模型A_环境先验预警":
        features = MODEL_A_FEATURES
        categorical = ["果树品种"]
    else:
        features = MODEL_B_FEATURES
        categorical = ["果树品种", "病虫害类型"]

    X = df[features].copy()
    indices = np.arange(len(df))
    train_idx, test_idx = train_test_split(
        indices, test_size=TEST_SIZE, stratify=y, random_state=RANDOM_STATE
    )
    X_train, X_test = X.iloc[train_idx].copy(), X.iloc[test_idx].copy()
    y_train, y_test = y[train_idx], y[test_idx]
    cv = StratifiedKFold(n_splits=CV_FOLDS, shuffle=True, random_state=RANDOM_STATE)
    rows = []
    fitted_base: dict[str, Any] = {}

    for model_name, estimator in candidate_models().items():
        pipe = make_pipeline(estimator, categorical)
        started = time.perf_counter()
        scores = cross_validate(
            pipe,
            X_train,
            y_train,
            cv=cv,
            scoring={
                "accuracy": "accuracy",
                "macro_precision": "precision_macro",
                "macro_recall": "recall_macro",
                "macro_f1": "f1_macro",
                "weighted_f1": "f1_weighted",
                "roc_auc": "roc_auc_ovr_weighted",
                "neg_log_loss": "neg_log_loss",
            },
            n_jobs=1,
            return_train_score=False,
        )
        cv_wall = time.perf_counter() - started
        pipe.fit(X_train, y_train)
        fitted_base[model_name] = pipe
        test = evaluate_probabilistic_classifier(pipe, X_test, y_test)
        rows.append({
            "模型": model_name,
            "Accuracy": test["Accuracy"],
            "Macro Precision": test["Macro Precision"],
            "Macro Recall": test["Macro Recall"],
            "Macro F1": test["Macro F1"],
            "Weighted F1": test["Weighted F1"],
            "ROC-AUC": test["ROC-AUC"],
            "PR-AUC": test["PR-AUC"],
            "Log Loss": test["Log Loss"],
            "Brier Score": test["Brier Score"],
            "CV Mean": float(scores["test_macro_f1"].mean()),
            "CV Std": float(scores["test_macro_f1"].std()),
            "训练时间": float(scores["fit_time"].sum()),
            "预测时间": test["预测时间"],
            "CV总墙钟时间": cv_wall,
        })

    leaderboard = pd.DataFrame(rows).sort_values(["CV Mean", "Macro F1"], ascending=False).reset_index(drop=True)
    best_name = str(leaderboard.iloc[0]["模型"])
    base_pipe = make_pipeline(candidate_models()[best_name], categorical)
    search = RandomizedSearchCV(
        base_pipe,
        param_distributions=tuning_space(best_name),
        n_iter=12,
        scoring="f1_macro",
        cv=cv,
        random_state=RANDOM_STATE,
        n_jobs=1,
        refit=True,
        return_train_score=False,
    )
    search.fit(X_train, y_train)
    tuned_pipe = search.best_estimator_

    inner_train_idx, cal_idx = train_test_split(
        np.arange(len(X_train)), test_size=0.25, stratify=y_train, random_state=RANDOM_STATE + 7
    )
    X_inner = X_train.iloc[inner_train_idx]
    y_inner = y_train[inner_train_idx]
    X_cal = X_train.iloc[cal_idx]
    y_cal = y_train[cal_idx]
    calibration_rows = []
    for method in ["sigmoid", "isotonic"]:
        calibrator = CalibratedClassifierCV(clone(tuned_pipe), method=method, cv=3)
        calibrator.fit(X_inner, y_inner)
        p = calibrator.predict_proba(X_cal)
        calibration_rows.append({
            "校准方法": method,
            "验证集Brier": multiclass_brier(y_cal, p),
            "验证集Macro F1": float(f1_score(y_cal, calibrator.predict(X_cal), average="macro")),
        })
    uncal_inner = clone(tuned_pipe).fit(X_inner, y_inner)
    p_uncal = uncal_inner.predict_proba(X_cal)
    calibration_rows.append({
        "校准方法": "uncalibrated",
        "验证集Brier": multiclass_brier(y_cal, p_uncal),
        "验证集Macro F1": float(f1_score(y_cal, uncal_inner.predict(X_cal), average="macro")),
    })
    calibration_comparison = pd.DataFrame(calibration_rows).sort_values("验证集Brier").reset_index(drop=True)
    selected_method = str(calibration_comparison.iloc[0]["校准方法"])
    if selected_method == "uncalibrated":
        calibrated = clone(tuned_pipe).fit(X_train, y_train)
    else:
        calibrated = CalibratedClassifierCV(clone(tuned_pipe), method=selected_method, cv=5)
        calibrated.fit(X_train, y_train)

    tuned_pipe.fit(X_train, y_train)
    test_metrics = evaluate_probabilistic_classifier(calibrated, X_test, y_test)
    review_threshold = choose_review_threshold(y_cal, (
        CalibratedClassifierCV(clone(tuned_pipe), method=selected_method, cv=3).fit(X_inner, y_inner).predict_proba(X_cal)
        if selected_method != "uncalibrated" else p_uncal
    ))
    review_threshold["calibration_method"] = selected_method
    review_threshold["randomized_search_best_cv_macro_f1"] = float(search.best_score_)

    return ModelSystemResult(
        name=system_name,
        feature_columns=features,
        train_index=train_idx,
        test_index=test_idx,
        X_train=X_train,
        X_test=X_test,
        y_train=y_train,
        y_test=y_test,
        leaderboard=leaderboard,
        calibration_comparison=calibration_comparison,
        best_name=best_name,
        best_params=search.best_params_,
        best_uncalibrated=tuned_pipe,
        calibrated_model=calibrated,
        test_metrics=test_metrics,
        review_threshold=review_threshold,
    )
