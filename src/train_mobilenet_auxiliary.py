"""E11：PlantVillage 苹果叶片 MobileNetV3-Small 冻结骨干迁移学习。

严格复用传统模型的近重复组隔离清单与独立测试集。视觉类别不映射到主表
病虫害编码，只作为人工确认前的辅助证据。
"""
from __future__ import annotations

import io
import json
import os
import pickle
import time
from pathlib import Path

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
from PIL import Image
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from torch import nn
from torch.utils.data import DataLoader, Dataset, TensorDataset
from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small

from competition_experiments import RESULT_FIGURES_DIR, RESULT_LOGS_DIR, RESULT_TABLES_DIR, _csv, _json, _save_figure
from config import MODELS_DIR, PROJECT_ROOT, RANDOM_STATE
from image_auxiliary import find_apple_dataset_root
from utils import setup_chinese_plotting


DATA_DIR = PROJECT_ROOT / "data" / "external" / "public_datasets" / "PlantVillage"
MANIFEST = DATA_DIR / "apple_subset_manifest.csv"
TRADITIONAL_CACHE = DATA_DIR / "apple_features_hog_hsv_lbp.npz"
DEEP_CACHE = DATA_DIR / "apple_features_mobilenet_v3_small_imagenet.npz"
MODEL_PATH = MODELS_DIR / "apple_leaf_mobilenet_v3_small.pth"


class ImagePathDataset(Dataset):
    def __init__(self, paths: list[Path], transform: object):
        self.paths = paths
        self.transform = transform

    def __len__(self) -> int:
        return len(self.paths)

    def __getitem__(self, index: int) -> torch.Tensor:
        with Image.open(self.paths[index]) as image:
            return self.transform(image.convert("RGB"))


def extract_deep_features(manifest: pd.DataFrame) -> tuple[np.ndarray, nn.Module, object, bool]:
    paths_key = manifest["relative_path"].astype(str).tolist()
    if DEEP_CACHE.exists():
        cached = np.load(DEEP_CACHE, allow_pickle=True)
        if cached["paths"].tolist() == paths_key:
            weights = MobileNet_V3_Small_Weights.DEFAULT
            backbone = mobilenet_v3_small(weights=None)
            state_path = DATA_DIR / "mobilenet_v3_small_backbone.pth"
            backbone.load_state_dict(torch.load(state_path, map_location="cpu", weights_only=True))
            feature_model = nn.Sequential(backbone.features, backbone.avgpool, nn.Flatten(1)).eval()
            return cached["features"].astype(np.float32), feature_model, weights.transforms(), True

    weights = MobileNet_V3_Small_Weights.DEFAULT
    pretrained = True
    try:
        backbone = mobilenet_v3_small(weights=weights)
    except Exception:
        pretrained = False
        backbone = mobilenet_v3_small(weights=None)
    transform = weights.transforms()
    root = find_apple_dataset_root()
    paths = [root / value for value in paths_key]
    dataset = ImagePathDataset(paths, transform)
    loader = DataLoader(dataset, batch_size=64, shuffle=False, num_workers=0)
    feature_model = nn.Sequential(backbone.features, backbone.avgpool, nn.Flatten(1)).eval()
    torch.set_num_threads(max(1, min(6, os.cpu_count() or 1)))
    parts = []
    with torch.inference_mode():
        for batch_no, batch in enumerate(loader, 1):
            parts.append(feature_model(batch).cpu().numpy().astype(np.float32))
            if batch_no % 10 == 0 or batch_no == len(loader):
                print(f"MobileNet特征提取：{min(batch_no*64, len(dataset))}/{len(dataset)}", flush=True)
    features = np.concatenate(parts, axis=0)
    np.savez_compressed(DEEP_CACHE, features=features, paths=np.asarray(paths_key, dtype=object), pretrained=np.asarray(pretrained))
    torch.save(backbone.state_dict(), DATA_DIR / "mobilenet_v3_small_backbone.pth")
    return features, feature_model, transform, pretrained


def train_torch_head(
    features: np.ndarray, labels: np.ndarray, train_idx: np.ndarray, n_classes: int
) -> tuple[nn.Module, np.ndarray, np.ndarray, float]:
    torch.manual_seed(RANDOM_STATE)
    np.random.seed(RANDOM_STATE)
    x_train = torch.tensor(features[train_idx], dtype=torch.float32)
    y_train = torch.tensor(labels[train_idx], dtype=torch.long)
    counts = np.bincount(labels[train_idx], minlength=n_classes)
    class_weights = torch.tensor(len(train_idx) / (n_classes * np.maximum(counts, 1)), dtype=torch.float32)
    head = nn.Sequential(
        nn.Linear(features.shape[1], 256),
        nn.Hardswish(),
        nn.Dropout(.15),
        nn.Linear(256, n_classes),
    )
    optimizer = torch.optim.AdamW(head.parameters(), lr=2e-3, weight_decay=1e-3)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=24)
    loss_fn = nn.CrossEntropyLoss(weight=class_weights, label_smoothing=.03)
    generator = torch.Generator().manual_seed(RANDOM_STATE)
    loader = DataLoader(TensorDataset(x_train, y_train), batch_size=128, shuffle=True, generator=generator)
    started = time.perf_counter()
    head.train()
    for epoch in range(24):
        losses = []
        for xb, yb in loader:
            optimizer.zero_grad(set_to_none=True)
            loss = loss_fn(head(xb), yb)
            loss.backward()
            optimizer.step()
            losses.append(float(loss.detach()))
        scheduler.step()
        if (epoch + 1) % 6 == 0:
            print(f"分类头训练：epoch {epoch+1}/24，loss={np.mean(losses):.4f}", flush=True)
    elapsed = time.perf_counter() - started
    head.eval()
    return head, counts, class_weights.numpy(), elapsed


def evaluate_torch_head(head: nn.Module, features: np.ndarray, test_idx: np.ndarray) -> np.ndarray:
    with torch.inference_mode():
        logits = head(torch.tensor(features[test_idx], dtype=torch.float32))
        return torch.softmax(logits, dim=1).numpy()


def traditional_comparison(
    manifest: pd.DataFrame, label_codes: np.ndarray, classes: list[str]
) -> tuple[list[dict], list[dict]]:
    cached = np.load(TRADITIONAL_CACHE, allow_pickle=True)
    paths = cached["paths"].tolist()
    if paths != manifest["relative_path"].astype(str).tolist():
        raise RuntimeError("传统特征缓存与当前近重复组清单顺序不一致。")
    features = cached["features"]
    train_idx = np.flatnonzero(manifest["划分"].to_numpy() == "训练")
    test_idx = np.flatnonzero(manifest["划分"].to_numpy() == "独立测试")
    y_text = np.asarray(classes, dtype=object)[label_codes]
    candidates = {
        "HOG+HSV+LBP 逻辑回归": Pipeline([
            ("scale", StandardScaler()),
            ("model", LogisticRegression(C=2.0, max_iter=3000, class_weight="balanced", random_state=RANDOM_STATE)),
        ]),
        "HOG+HSV+LBP RBF-SVM": Pipeline([
            ("scale", StandardScaler()),
            ("model", SVC(C=8.0, gamma="scale", probability=True, class_weight="balanced", random_state=RANDOM_STATE)),
        ]),
    }
    rows, details = [], []
    for name, model in candidates.items():
        started = time.perf_counter(); model.fit(features[train_idx], y_text[train_idx]); train_time = time.perf_counter() - started
        started = time.perf_counter(); proba_raw = model.predict_proba(features[test_idx]); infer = time.perf_counter() - started
        class_to_index = {name: i for i, name in enumerate(classes)}
        proba = np.zeros((len(test_idx), len(classes)))
        for j, label in enumerate(model.classes_): proba[:, class_to_index[str(label)]] = proba_raw[:, j]
        pred = proba.argmax(axis=1); true = label_codes[test_idx]
        report = classification_report(true, pred, labels=np.arange(len(classes)), target_names=classes, output_dict=True, zero_division=0)
        size_kb = len(pickle.dumps(model, protocol=pickle.HIGHEST_PROTOCOL)) / 1024
        recalls = [report[c]["recall"] for c in classes]
        rows.append({
            "模型": name, "Accuracy": accuracy_score(true, pred),
            "Macro Precision": precision_score(true, pred, average="macro", zero_division=0),
            "Macro Recall": recall_score(true, pred, average="macro", zero_division=0),
            "Macro F1": f1_score(true, pred, average="macro", zero_division=0),
            "最低类别Recall": min(recalls), "Log Loss": log_loss(true, proba, labels=np.arange(len(classes))),
            "训练时间_s": train_time, "模型大小_MB": size_kb / 1024,
            "单张推理时间_ms": 1000 * infer / len(test_idx), "CPU批量推理时间_s": infer,
            "训练图像数": len(train_idx), "测试图像数": len(test_idx), "近重复组隔离": "是",
        })
        for label in classes:
            details.append({"模型": name, "类别": label, **{k: report[label][k] for k in ["precision", "recall", "f1-score", "support"]}})
    return rows, details


def full_image_inference_ms(feature_model: nn.Module, head: nn.Module, transform: object, image_path: Path) -> float:
    with Image.open(image_path) as image:
        tensor = transform(image.convert("RGB")).unsqueeze(0)
    with torch.inference_mode():
        for _ in range(3):
            _ = head(feature_model(tensor))
        times = []
        for _ in range(15):
            started = time.perf_counter(); _ = head(feature_model(tensor)); times.append(time.perf_counter() - started)
    return 1000.0 * float(np.median(times))


def main() -> dict:
    setup_chinese_plotting(); MODELS_DIR.mkdir(parents=True, exist_ok=True)
    manifest = pd.read_csv(MANIFEST)
    if len(manifest) != 3171:
        raise AssertionError(f"苹果视觉清单应有3171张，实际{len(manifest)}张")
    classes = sorted(manifest["label_zh"].unique().tolist())
    class_to_code = {name: i for i, name in enumerate(classes)}
    labels = manifest["label_zh"].map(class_to_code).to_numpy(int)
    train_idx = np.flatnonzero(manifest["划分"].to_numpy() == "训练")
    test_idx = np.flatnonzero(manifest["划分"].to_numpy() == "独立测试")

    started = time.perf_counter()
    features, feature_model, transform, pretrained = extract_deep_features(manifest)
    extraction_time = time.perf_counter() - started
    head, counts, class_weights, head_train_time = train_torch_head(features, labels, train_idx, len(classes))
    started = time.perf_counter(); proba = evaluate_torch_head(head, features, test_idx); batch_infer = time.perf_counter() - started
    pred = proba.argmax(axis=1); true = labels[test_idx]
    report = classification_report(true, pred, labels=np.arange(len(classes)), target_names=classes, output_dict=True, zero_division=0)
    errors = pred != true
    threshold_candidates = []
    for threshold in np.arange(.50, .951, .01):
        flagged = proba.max(axis=1) < threshold
        error_capture = float((flagged & errors).sum() / max(errors.sum(), 1))
        flag_precision = float((flagged & errors).sum() / max(flagged.sum(), 1))
        flag_rate = float(flagged.mean())
        utility = .55 * error_capture + .25 * flag_precision - .20 * flag_rate
        threshold_candidates.append((utility, threshold, flag_rate, error_capture, flag_precision))
    _, review_threshold, review_rate, error_capture, flag_precision = max(threshold_candidates)
    root = find_apple_dataset_root()
    single_ms = full_image_inference_ms(feature_model, head, transform, root / manifest.iloc[test_idx[0]]["relative_path"])
    state = {
        "backbone_state_dict": feature_model.state_dict(), "head_state_dict": head.state_dict(),
        "classes": classes, "weights": "MobileNet_V3_Small_Weights.DEFAULT" if pretrained else "未预训练随机初始化",
        "review_threshold": float(review_threshold),
        "split_policy": "复用dHash近重复组隔离的独立测试集", "evidence_boundary": "受控背景叶片辅助证据，不映射主表类型编码",
    }
    torch.save(state, MODEL_PATH)
    model_size_mb = MODEL_PATH.stat().st_size / 1024 / 1024
    recalls = [report[c]["recall"] for c in classes]
    mobile_row = {
        "模型": "MobileNetV3-Small 冻结骨干迁移学习", "Accuracy": accuracy_score(true, pred),
        "Macro Precision": precision_score(true, pred, average="macro", zero_division=0),
        "Macro Recall": recall_score(true, pred, average="macro", zero_division=0),
        "Macro F1": f1_score(true, pred, average="macro", zero_division=0),
        "最低类别Recall": min(recalls), "Log Loss": log_loss(true, proba, labels=np.arange(len(classes))),
        "训练时间_s": head_train_time, "特征提取时间_s": extraction_time, "模型大小_MB": model_size_mb,
        "单张推理时间_ms": single_ms, "CPU批量推理时间_s": batch_infer,
        "训练图像数": len(train_idx), "测试图像数": len(test_idx), "近重复组隔离": "是",
        "人工复核阈值": float(review_threshold), "测试集复核率": review_rate,
        "测试集错误捕获率": error_capture, "测试集复核精度": flag_precision,
    }
    rows, details = traditional_comparison(manifest, labels, classes)
    rows.append(mobile_row)
    for label in classes:
        details.append({"模型": mobile_row["模型"], "类别": label, **{k: report[label][k] for k in ["precision", "recall", "f1-score", "support"]}})
    comparison = pd.DataFrame(rows).sort_values("Macro F1", ascending=False).reset_index(drop=True)
    _csv(comparison, "E11_visual_model_comparison.csv")
    _csv(pd.DataFrame(details), "E11_visual_per_class_metrics.csv")
    predictions = pd.DataFrame({
        "relative_path": manifest.iloc[test_idx]["relative_path"].to_numpy(),
        "真实类别": [classes[i] for i in true], "预测类别": [classes[i] for i in pred],
        **{f"概率_{label}": proba[:, i] for i, label in enumerate(classes)},
    })
    _csv(predictions, "E11_mobilenet_test_predictions.csv", RESULT_TABLES_DIR.parent / "predictions")

    fig, ax = plt.subplots(figsize=(9.8, 6.2))
    sizes = comparison["模型大小_MB"].to_numpy(float)
    times = comparison["单张推理时间_ms"].to_numpy(float)
    ax.scatter(sizes, comparison["Macro F1"], s=80 + 25*np.sqrt(np.maximum(times, .01)),
               c=["#789C89", "#8199AA", "#B27A72"], alpha=.8, edgecolor="white")
    label_specs = {
        "MobileNetV3-Small 冻结骨干迁移学习": ("MobileNetV3-Small\n冻结迁移", (0, -24), "center"),
        "HOG+HSV+LBP RBF-SVM": ("HOG+HSV+LBP\nRBF-SVM", (-8, -25), "right"),
        "HOG+HSV+LBP 逻辑回归": ("HOG+HSV+LBP\n逻辑回归", (8, -25), "left"),
    }
    for _, row in comparison.iterrows():
        label, offset, align = label_specs[row["模型"]]
        ax.annotate(
            label,
            (row["模型大小_MB"], row["Macro F1"]),
            xytext=offset,
            textcoords="offset points",
            ha=align,
            va="top",
            fontsize=8.5,
            linespacing=1.05,
        )
    ax.set_xscale("log")
    ax.set(title="苹果叶片视觉模型性能—效率对比", xlabel="模型大小（MB，对数刻度）", ylabel="Macro F1", ylim=(0, 1.035))
    ax.set_title("苹果叶片视觉模型性能—效率对比", pad=14)
    ax.grid(alpha=.25); fig.tight_layout(); _save_figure(fig, "fig_visual_comparison.png")

    result = {
        "status": "success", "pretrained": pretrained, "classes": classes,
        "train_images": len(train_idx), "test_images": len(test_idx), "near_duplicate_groups": int(manifest["近重复组"].nunique()),
        "mobilenet": mobile_row, "comparison": comparison.to_dict("records"),
        "evidence_boundary": "视觉模块是独立辅助证据，不能自动映射为主表0—3编码或直接生成施药处方。",
    }
    _json(RESULT_LOGS_DIR / "E11_visual_run.json", result)
    print(json.dumps({"status": "success", "pretrained": pretrained, "mobilenet_macro_f1": mobile_row["Macro F1"], "elapsed_s": extraction_time + head_train_time}, ensure_ascii=False, indent=2))
    return result


if __name__ == "__main__":
    main()
