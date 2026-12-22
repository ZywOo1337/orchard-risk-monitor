from __future__ import annotations

import time
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    classification_report,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.preprocessing import label_binarize


def multiclass_brier(y_true: np.ndarray, proba: np.ndarray, n_classes: int = 3) -> float:
    onehot = np.eye(n_classes)[y_true]
    return float(np.mean(np.sum((proba - onehot) ** 2, axis=1)))


def evaluate_probabilistic_classifier(model, X, y) -> dict[str, Any]:
    started = time.perf_counter()
    proba = model.predict_proba(X)
    predict_time = time.perf_counter() - started
    pred = np.asarray(model.predict(X), dtype=int)
    y_bin = label_binarize(y, classes=[0, 1, 2])
    metrics = {
        "Accuracy": float(accuracy_score(y, pred)),
        "Macro Precision": float(precision_score(y, pred, average="macro", zero_division=0)),
        "Macro Recall": float(recall_score(y, pred, average="macro", zero_division=0)),
        "Macro F1": float(f1_score(y, pred, average="macro", zero_division=0)),
        "Weighted F1": float(f1_score(y, pred, average="weighted", zero_division=0)),
        "ROC-AUC": float(roc_auc_score(y, proba, multi_class="ovr", average="macro")),
        "PR-AUC": float(average_precision_score(y_bin, proba, average="macro")),
        "Log Loss": float(log_loss(y, proba, labels=[0, 1, 2])),
        "Brier Score": multiclass_brier(y, proba),
        "预测时间": float(predict_time),
        "混淆矩阵": confusion_matrix(y, pred).tolist(),
        "分类报告": classification_report(y, pred, labels=[0, 1, 2], target_names=["低", "中", "高"], output_dict=True, zero_division=0),
    }
    return metrics


def choose_review_threshold(y_true: np.ndarray, proba: np.ndarray) -> dict[str, float]:
    """在验证预测中选择兼顾覆盖率与错误捕获率的人工复核阈值。"""
    max_p = proba.max(axis=1)
    pred = proba.argmax(axis=1)
    errors = pred != y_true
    candidates = np.arange(0.45, 0.81, 0.01)
    rows = []
    for threshold in candidates:
        flagged = max_p < threshold
        coverage = float(flagged.mean())
        error_capture = float((flagged & errors).sum() / max(errors.sum(), 1))
        precision = float((flagged & errors).sum() / max(flagged.sum(), 1))
        utility = 0.55 * error_capture + 0.25 * precision - 0.20 * coverage
        rows.append((utility, threshold, coverage, error_capture, precision))
    best = max(rows, key=lambda x: x[0])
    return {
        "threshold": float(best[1]),
        "validation_flag_rate": float(best[2]),
        "validation_error_capture": float(best[3]),
        "validation_flag_precision": float(best[4]),
        "selection_rule": "0.55×错误捕获率 + 0.25×复核精度 - 0.20×复核覆盖率",
    }
