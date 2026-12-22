from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from config import INT_TO_RISK


class RiskPredictor:
    def __init__(self, model_path: Path, threshold: float):
        self.model = joblib.load(model_path)
        self.threshold = float(threshold)

    def predict(self, frame: pd.DataFrame) -> pd.DataFrame:
        proba = self.model.predict_proba(frame)
        pred = proba.argmax(axis=1)
        maximum = proba.max(axis=1)
        return pd.DataFrame({
            "低风险概率": proba[:, 0],
            "中风险概率": proba[:, 1],
            "高风险概率": proba[:, 2],
            "最终风险等级": [INT_TO_RISK[int(x)] for x in pred],
            "最大类别概率": maximum,
            "模型置信度": pd.cut(maximum, bins=[-np.inf, self.threshold, 0.8, np.inf], labels=["低", "中", "高"]),
            "是否建议人工复核": np.where(maximum < self.threshold, "是", "否"),
        })
