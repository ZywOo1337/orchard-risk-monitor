"""训练 PlantVillage 苹果叶片四分类辅助模型并生成可审计成果。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from PIL import Image
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    log_loss,
)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from config import MODELS_DIR, OUTPUTS_DIR, PROJECT_ROOT
from image_auxiliary import (
    FEATURE_VERSION,
    extract_image_features,
    find_apple_dataset_root,
    list_apple_images,
    perceptual_dhash,
)
from utils import setup_chinese_plotting


RANDOM_STATE = 42
DATASET_DIR = PROJECT_ROOT / "data" / "external" / "public_datasets" / "PlantVillage"
MANIFEST_PATH = DATASET_DIR / "apple_subset_manifest.csv"
CACHE_PATH = DATASET_DIR / "apple_features_hog_hsv_lbp.npz"
RESULT_DIR = OUTPUTS_DIR / "image_auxiliary"


class UnionFind:
    def __init__(self, size: int):
        self.parent = list(range(size))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def near_duplicate_groups(labels: list[str], hashes: list[int], max_distance: int = 2) -> list[str]:
    """在同一类别内合并汉明距离很小的图像，减少近重复泄漏。"""
    groups = [""] * len(labels)
    for label in sorted(set(labels)):
        indices = [i for i, value in enumerate(labels) if value == label]
        union = UnionFind(len(indices))
        for left in range(len(indices)):
            h_left = hashes[indices[left]]
            for right in range(left + 1, len(indices)):
                if (h_left ^ hashes[indices[right]]).bit_count() <= max_distance:
                    union.union(left, right)
        for local_idx, global_idx in enumerate(indices):
            groups[global_idx] = f"{label}:{union.find(local_idx)}"
    return groups


def load_or_extract(records: list[dict]) -> tuple[np.ndarray, list[int]]:
    expected_paths = [r["relative_path"] for r in records]
    if CACHE_PATH.exists():
        cached = np.load(CACHE_PATH, allow_pickle=True)
        if cached["paths"].tolist() == expected_paths and str(cached["version"].item()) == FEATURE_VERSION:
            return cached["features"], cached["hashes"].astype(np.uint64).tolist()

    features, hashes = [], []
    total = len(records)
    for index, record in enumerate(records, 1):
        with Image.open(record["path"]) as image:
            rgb = image.convert("RGB")
            features.append(extract_image_features(rgb))
            hashes.append(perceptual_dhash(rgb))
        if index % 250 == 0 or index == total:
            print(f"特征提取：{index}/{total}")
    matrix = np.vstack(features)
    np.savez_compressed(
        CACHE_PATH,
        features=matrix,
        hashes=np.asarray(hashes, dtype=np.uint64),
        paths=np.asarray(expected_paths, dtype=object),
        version=np.asarray(FEATURE_VERSION),
    )
    return matrix, hashes


def main() -> int:
    setup_chinese_plotting()
    RESULT_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    root = find_apple_dataset_root()
    records = list_apple_images(root)
    if len(records) != 3171:
        raise AssertionError(f"苹果子集应为3171张，实际为{len(records)}张")

    features, hashes = load_or_extract(records)
    labels = [r["label_zh"] for r in records]
    groups = near_duplicate_groups(labels, hashes, max_distance=2)
    splitter = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    train_idx, test_idx = next(splitter.split(features, labels, groups))

    manifest = pd.DataFrame([{k: v for k, v in r.items() if k != "path"} for r in records])
    manifest["dhash64"] = [f"{value:016x}" for value in hashes]
    manifest["近重复组"] = groups
    manifest["划分"] = "训练"
    manifest.loc[test_idx, "划分"] = "独立测试"
    manifest.to_csv(MANIFEST_PATH, index=False, encoding="utf-8-sig")

    X_train, X_test = features[train_idx], features[test_idx]
    y_train = np.asarray(labels)[train_idx]
    y_test = np.asarray(labels)[test_idx]
    candidates = {
        "多项逻辑回归": Pipeline([
            ("scale", StandardScaler()),
            ("model", LogisticRegression(C=2.0, max_iter=3000, class_weight="balanced", random_state=RANDOM_STATE)),
        ]),
        "RBF-SVM": Pipeline([
            ("scale", StandardScaler()),
            ("model", SVC(C=8.0, gamma="scale", probability=True, class_weight="balanced", random_state=RANDOM_STATE)),
        ]),
    }
    rows = []
    fitted = {}
    for name, model in candidates.items():
        print(f"训练候选模型：{name}")
        model.fit(X_train, y_train)
        pred = model.predict(X_test)
        proba = model.predict_proba(X_test)
        rows.append({
            "模型": name,
            "Accuracy": accuracy_score(y_test, pred),
            "Macro F1": f1_score(y_test, pred, average="macro"),
            "Log Loss": log_loss(y_test, proba, labels=model.classes_),
        })
        fitted[name] = model
    leaderboard = pd.DataFrame(rows).sort_values(["Macro F1", "Log Loss"], ascending=[False, True])
    leaderboard.to_csv(RESULT_DIR / "候选模型对比.csv", index=False, encoding="utf-8-sig")
    best_name = str(leaderboard.iloc[0]["模型"])
    best = fitted[best_name]
    pred = best.predict(X_test)
    proba = best.predict_proba(X_test)
    classes = list(best.classes_)

    report = classification_report(y_test, pred, labels=classes, output_dict=True, zero_division=0)
    pd.DataFrame(report).T.to_csv(RESULT_DIR / "分类性能明细.csv", encoding="utf-8-sig")
    matrix = confusion_matrix(y_test, pred, labels=classes)
    pd.DataFrame(matrix, index=classes, columns=classes).to_csv(
        RESULT_DIR / "混淆矩阵.csv", encoding="utf-8-sig"
    )
    fig, ax = plt.subplots(figsize=(7.2, 6.2))
    sns.heatmap(matrix, annot=True, fmt="d", cmap="Blues", xticklabels=classes, yticklabels=classes, ax=ax)
    ax.set(xlabel="预测类别", ylabel="真实类别", title="PlantVillage苹果叶片独立测试混淆矩阵")
    fig.tight_layout()
    fig.savefig(RESULT_DIR / "苹果叶片混淆矩阵.png", dpi=300, bbox_inches="tight")
    plt.close(fig)

    counts = manifest.groupby(["label_zh", "划分"]).size().unstack(fill_value=0)
    counts.plot(kind="bar", figsize=(8.2, 5.0), color=["#3A7D5D", "#D99B20"])
    plt.xlabel("")
    plt.ylabel("图像数")
    plt.title("PlantVillage苹果叶片类别与数据划分")
    plt.xticks(rotation=0)
    plt.tight_layout()
    plt.savefig(RESULT_DIR / "苹果叶片数据分布.png", dpi=300, bbox_inches="tight")
    plt.close()

    maximum = proba.max(axis=1)
    threshold = 0.65
    metrics = {
        "status": "ok",
        "dataset": "PlantVillage apple subset",
        "source_images": len(records),
        "train_images": int(len(train_idx)),
        "test_images": int(len(test_idx)),
        "near_duplicate_groups": int(len(set(groups))),
        "split_policy": "StratifiedGroupKFold; dHash Hamming distance <= 2 kept in one group",
        "best_model": best_name,
        "accuracy": float(accuracy_score(y_test, pred)),
        "macro_f1": float(f1_score(y_test, pred, average="macro")),
        "log_loss": float(log_loss(y_test, proba, labels=classes)),
        "review_threshold": threshold,
        "review_rate": float((maximum < threshold).mean()),
        "evidence_boundary": "受控背景叶片数据；不等同于自然果园跨域性能，不直接生成施药处方。",
    }
    (RESULT_DIR / "苹果叶片模型指标.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    joblib.dump({
        "model": best,
        "feature_version": FEATURE_VERSION,
        "classes": classes,
        "review_threshold": threshold,
        "metrics": metrics,
    }, MODELS_DIR / "apple_leaf_auxiliary_model.pkl")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"[失败] {type(exc).__name__}: {exc}")
        sys.exit(1)
