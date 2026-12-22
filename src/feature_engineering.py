from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin


class AgriculturalFeatureEngineer(BaseEstimator, TransformerMixin):
    """在每个训练折内部拟合标准化参数，避免病虫压力特征泄漏。"""

    def fit(self, X: pd.DataFrame, y=None):
        frame = pd.DataFrame(X).copy()
        self.means_ = {
            "病株": float(frame["近7天病株数"].mean()),
            "虫口": float(frame["近7天虫口密度"].mean()),
            "用药": float(frame["近30天用药次数"].mean()),
        }
        self.stds_ = {
            "病株": float(frame["近7天病株数"].std(ddof=0)) or 1.0,
            "虫口": float(frame["近7天虫口密度"].std(ddof=0)) or 1.0,
            "用药": float(frame["近30天用药次数"].std(ddof=0)) or 1.0,
        }
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        frame = pd.DataFrame(X).copy()
        t = frame["平均气温"].astype(float)
        rh = frame["相对湿度"].astype(float)
        rain = frame["降水量"].astype(float)
        sun = frame["日照时数"].astype(float)
        soil = frame["土壤湿度"].astype(float)
        wind = frame["风速"].astype(float)
        disease = frame["近7天病株数"].astype(float)
        insects = frame["近7天虫口密度"].astype(float)
        spray = frame["近30天用药次数"].astype(float)

        frame["湿热胁迫指数"] = t * rh / 100.0
        frame["高湿低光风险指数"] = rh / (sun + 1.0)
        frame["降水土壤湿度耦合"] = rain * soil
        frame["温湿交互项"] = t * rh
        frame["风湿扩散指标"] = wind * rh
        frame["病株压力指数"] = (disease - self.means_["病株"]) / self.stds_["病株"]
        frame["虫害压力指数"] = (insects - self.means_["虫口"]) / self.stds_["虫口"]
        frame["病虫综合压力指数"] = frame["病株压力指数"] + frame["虫害压力指数"]
        frame["防控响应效率"] = frame["病虫综合压力指数"] / (spray + 1.0)
        frame["用药强度"] = (spray - self.means_["用药"]) / self.stds_["用药"]

        variety = frame["果树品种"].astype(str)
        for name in ["苹果", "梨", "柑橘", "桃"]:
            mask = (variety == name).astype(float)
            for feature in ["平均气温", "相对湿度", "近7天病株数", "近7天虫口密度"]:
                frame[f"品种_{name}_{feature}交互"] = mask * frame[feature].astype(float)
        return frame.replace([np.inf, -np.inf], np.nan)


def add_descriptive_features(df: pd.DataFrame) -> pd.DataFrame:
    """仅用于最终描述性数据集；模型训练使用上方折内拟合转换器。"""
    engineer = AgriculturalFeatureEngineer().fit(df)
    return engineer.transform(df)
