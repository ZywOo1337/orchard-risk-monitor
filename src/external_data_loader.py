from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import requests

from config import EXTERNAL_DIR, VALIDATION_DIR


NASA_API = "https://power.larc.nasa.gov/api/temporal/daily/point"
NASA_DOCS = "https://power.larc.nasa.gov/docs/services/api/temporal/daily/"
GEOCODER = "https://nominatim.openstreetmap.org/search"


def geocode_demo_location(query: str = "洛川县, 延安市, 陕西省, 中国") -> dict:
    response = requests.get(
        GEOCODER,
        params={"q": query, "format": "jsonv2", "limit": 1},
        headers={"User-Agent": "smart-orchard-pest-warning-competition-project/1.0"},
        timeout=30,
    )
    response.raise_for_status()
    items = response.json()
    if not items:
        raise RuntimeError(f"未能解析外部演示地点：{query}")
    return items[0]


def fetch_nasa_power(start: str = "20250401", end: str = "20250930") -> tuple[pd.DataFrame, dict]:
    """下载独立真实气象情景数据；不与无时空键的主数据拼接。"""
    location = geocode_demo_location()
    lat, lon = float(location["lat"]), float(location["lon"])
    params = {
        "parameters": "T2M,T2M_MAX,T2M_MIN,RH2M,PRECTOTCORR,WS2M,ALLSKY_SFC_SW_DWN,GWETTOP",
        "community": "AG",
        "longitude": lon,
        "latitude": lat,
        "start": start,
        "end": end,
        "format": "JSON",
        "time-standard": "LST",
    }
    response = requests.get(NASA_API, params=params, timeout=90)
    response.raise_for_status()
    payload = response.json()
    parameter = payload["properties"]["parameter"]
    dates = sorted(next(iter(parameter.values())).keys())
    frame = pd.DataFrame({"日期": pd.to_datetime(dates, format="%Y%m%d")})
    mapping = {
        "T2M": "日平均气温_摄氏度",
        "T2M_MAX": "日最高气温_摄氏度",
        "T2M_MIN": "日最低气温_摄氏度",
        "RH2M": "相对湿度_百分比",
        "PRECTOTCORR": "降水量_毫米",
        "WS2M": "2米风速_米每秒",
        "ALLSKY_SFC_SW_DWN": "地表太阳辐射_千瓦时每平方米每天",
        "GWETTOP": "表层土壤湿润度_0至1",
    }
    for code, column in mapping.items():
        frame[column] = [parameter[code].get(d, None) for d in dates]
    frame.insert(1, "地点", location.get("display_name", "洛川县外部演示点"))
    frame.insert(2, "纬度", lat)
    frame.insert(3, "经度", lon)
    frame["数据类型"] = "真实公开再分析/卫星同化气象数据（独立情景验证）"
    frame["是否与主数据合并"] = "否：主数据无时间与空间键"
    metadata = {
        "dataset": "NASA POWER Daily API",
        "source_institution": "NASA Langley Research Center POWER Project",
        "api_url": response.url,
        "documentation": NASA_DOCS,
        "geocoder_url": response.request.url if False else GEOCODER,
        "geocoding_query": "洛川县, 延安市, 陕西省, 中国",
        "geocoding_result": location,
        "start": start,
        "end": end,
        "usage": "独立真实气象输入与环境情景分析；不作为主模型外部标签验证",
        "limitations": "主数据缺少日期、地区、经纬度，且NASA POWER为格点产品，不能与主表逐行匹配。",
    }
    return frame, metadata


def save_external_weather() -> tuple[Path, Path]:
    EXTERNAL_DIR.mkdir(parents=True, exist_ok=True)
    VALIDATION_DIR.mkdir(parents=True, exist_ok=True)
    frame, metadata = fetch_nasa_power()
    out = VALIDATION_DIR / "NASA_POWER_洛川独立气象情景_2025生长季.csv"
    frame.to_csv(out, index=False, encoding="utf-8-sig")
    meta = EXTERNAL_DIR / "NASA_POWER_下载元数据.json"
    meta.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return out, meta


if __name__ == "__main__":
    weather, metadata = save_external_weather()
    print(weather)
    print(metadata)
