from pathlib import Path

import pandas as pd

from config import RAW_DATA_PATH


def load_raw_data(path: Path = RAW_DATA_PATH) -> pd.DataFrame:
    """读取原始 GB18030 CSV，不改变原文件。"""
    df = pd.read_csv(path, encoding="gb18030")
    df.columns = [str(c).strip() for c in df.columns]
    df["地块ID"] = df["地块ID"].astype(str).str.strip()
    df["果树品种"] = df["果树品种"].astype(str).str.strip()
    df["风险等级"] = df["风险等级"].astype(str).str.strip()
    df["病虫害类型"] = df["病虫害类型"].astype(str).str.strip()
    return df
