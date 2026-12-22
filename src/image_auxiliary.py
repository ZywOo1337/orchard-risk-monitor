"""PlantVillage 苹果叶片辅助识别的可复用数据与特征工具。"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from PIL import Image
from skimage import color
from skimage.feature import hog, local_binary_pattern

from config import PROJECT_ROOT


PLANTVILLAGE_DIR = PROJECT_ROOT / "data" / "external" / "public_datasets" / "PlantVillage"
APPLE_CLASS_INFO = {
    "Apple___Apple_scab": ("苹果黑星病", "apple_scab"),
    "Apple___Black_rot": ("苹果黑腐病", "black_rot"),
    "Apple___Cedar_apple_rust": ("雪松苹果锈病", "cedar_apple_rust"),
    "Apple___healthy": ("健康叶片", "healthy"),
}
IMAGE_SIZE = 128
FEATURE_VERSION = "hog-hsv-lbp-v1"
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")


def find_apple_dataset_root(base: Path = PLANTVILLAGE_DIR) -> Path:
    """定位同时包含四个苹果类别目录的数据根目录。"""
    candidates = [base, *[p for p in base.rglob("*") if p.is_dir()]] if base.exists() else []
    expected = set(APPLE_CLASS_INFO)
    for candidate in candidates:
        children = {p.name for p in candidate.iterdir() if p.is_dir()}
        if expected.issubset(children):
            return candidate
    raise FileNotFoundError(
        f"未在 {base} 下找到完整苹果子集，期望目录：{sorted(expected)}"
    )


def list_apple_images(root: Path | None = None) -> list[dict[str, Any]]:
    root = root or find_apple_dataset_root()
    records: list[dict[str, Any]] = []
    for class_dir, (label_zh, label_en) in APPLE_CLASS_INFO.items():
        folder = root / class_dir
        for path in sorted(folder.iterdir()):
            if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg", ".png"}:
                records.append({
                    "path": path,
                    "relative_path": path.relative_to(root).as_posix(),
                    "class_dir": class_dir,
                    "label_zh": label_zh,
                    "label_en": label_en,
                })
    return records


def perceptual_dhash(image: Image.Image, hash_size: int = 8) -> int:
    """64位差值哈希，用于阻止近重复图像跨训练/测试集。"""
    gray = image.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.BILINEAR)
    values = np.asarray(gray, dtype=np.int16)
    bits = (values[:, 1:] > values[:, :-1]).ravel()
    result = 0
    for bit in bits:
        result = (result << 1) | int(bit)
    return result


def extract_image_features(image_or_path: Image.Image | str | Path) -> np.ndarray:
    """提取形状、颜色和纹理特征，保持训练端与应用端一致。"""
    if isinstance(image_or_path, Image.Image):
        image = image_or_path.copy()
    else:
        with Image.open(image_or_path) as opened:
            image = opened.convert("RGB")
    image = image.convert("RGB").resize((IMAGE_SIZE, IMAGE_SIZE), Image.Resampling.LANCZOS)
    rgb = np.asarray(image, dtype=np.float32) / 255.0
    gray = color.rgb2gray(rgb)

    hog_features = hog(
        gray,
        orientations=9,
        pixels_per_cell=(16, 16),
        cells_per_block=(2, 2),
        block_norm="L2-Hys",
        feature_vector=True,
    )
    hsv = color.rgb2hsv(rgb)
    histograms = []
    for channel in range(3):
        hist, _ = np.histogram(hsv[..., channel], bins=16, range=(0.0, 1.0), density=False)
        histograms.append(hist.astype(np.float32) / max(float(hist.sum()), 1.0))
    moments = np.concatenate([
        rgb.reshape(-1, 3).mean(axis=0),
        rgb.reshape(-1, 3).std(axis=0),
        np.quantile(rgb.reshape(-1, 3), [0.1, 0.5, 0.9], axis=0).ravel(),
    ])
    lbp = local_binary_pattern((gray * 255).astype(np.uint8), P=8, R=1, method="uniform")
    lbp_hist, _ = np.histogram(lbp, bins=np.arange(11), range=(0, 10), density=False)
    lbp_hist = lbp_hist.astype(np.float32) / max(float(lbp_hist.sum()), 1.0)
    return np.concatenate([hog_features, *histograms, moments, lbp_hist]).astype(np.float32)


def load_auxiliary_bundle(path: Path | None = None) -> dict[str, Any]:
    model_path = path or PROJECT_ROOT / "models" / "apple_leaf_auxiliary_model.pkl"
    bundle = joblib.load(model_path)
    if bundle.get("feature_version") != FEATURE_VERSION:
        raise ValueError("苹果叶片模型与当前特征版本不兼容，请重新训练。")
    return bundle


def predict_leaf_image(
    image: Image.Image,
    bundle: dict[str, Any] | None = None,
) -> dict[str, Any]:
    bundle = bundle or load_auxiliary_bundle()
    features = extract_image_features(image).reshape(1, -1)
    probabilities = bundle["model"].predict_proba(features)[0]
    classes = list(bundle["model"].classes_)
    order = np.argsort(probabilities)[::-1]
    top = int(order[0])
    maximum = float(probabilities[top])
    return {
        "预测类别": classes[top],
        "最大类别概率": maximum,
        "是否建议人工复核": "是" if maximum < float(bundle.get("review_threshold", 0.65)) else "否",
        "类别概率": {classes[i]: float(probabilities[i]) for i in order},
    }


def load_mobilenet_bundle(path: Path | None = None) -> dict[str, Any]:
    """加载冻结骨干MobileNetV3-Small与迁移学习分类头。"""
    import torch
    from torch import nn
    from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small

    model_path = path or PROJECT_ROOT / "models" / "apple_leaf_mobilenet_v3_small.pth"
    state = torch.load(model_path, map_location="cpu", weights_only=False)
    base = mobilenet_v3_small(weights=None)
    feature_model = nn.Sequential(base.features, base.avgpool, nn.Flatten(1))
    feature_model.load_state_dict(state["backbone_state_dict"])
    head = nn.Sequential(
        nn.Linear(576, 256), nn.Hardswish(), nn.Dropout(.15), nn.Linear(256, len(state["classes"]))
    )
    head.load_state_dict(state["head_state_dict"])
    feature_model.eval(); head.eval()
    return {
        "feature_model": feature_model,
        "head": head,
        "transform": MobileNet_V3_Small_Weights.DEFAULT.transforms(),
        "classes": list(state["classes"]),
        "review_threshold": float(state.get("review_threshold", .75)),
        "evidence_boundary": state.get("evidence_boundary", "苹果叶片辅助证据"),
    }


def predict_leaf_image_mobilenet(image: Image.Image, bundle: dict[str, Any] | None = None) -> dict[str, Any]:
    """使用E11最终MobileNet模型输出四类概率与复核提示。"""
    import torch

    bundle = bundle or load_mobilenet_bundle()
    tensor = bundle["transform"](image.convert("RGB")).unsqueeze(0)
    with torch.inference_mode():
        probabilities = torch.softmax(bundle["head"](bundle["feature_model"](tensor)), dim=1)[0].numpy()
    classes = bundle["classes"]
    order = np.argsort(probabilities)[::-1]
    top = int(order[0]); maximum = float(probabilities[top])
    return {
        "预测类别": classes[top],
        "最大类别概率": maximum,
        "是否建议人工复核": "是" if maximum < bundle["review_threshold"] else "否",
        "人工复核阈值": bundle["review_threshold"],
        "类别概率": {classes[i]: float(probabilities[i]) for i in order},
    }
