"""支持 E1—E13 单独运行的轻量调度入口。"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from competition_experiments import (
    RESULT_PREDICTIONS_DIR,
    STAGES,
    TARGET,
    RISK_TO_INT,
    aggregate_oof,
    choose_deployment_model,
    run_e2,
    run_e3,
    run_e4_e1,
    run_e5,
    run_e6,
    run_e12,
    run_first_priority,
)
from competition_extended import read_configuration, run_e7, run_e8, run_e9, run_e10, run_e13, run_extended
from data_loader import load_raw_data


def _data():
    df = load_raw_data()
    return df, df[TARGET].map(RISK_TO_INT).to_numpy(int)


def _config_or_default() -> tuple[str, str]:
    try:
        return read_configuration()
    except FileNotFoundError:
        return "Logistic Regression", "F0"


def _read_oof(stage: str) -> pd.DataFrame:
    path = RESULT_PREDICTIONS_DIR / f"oof_predictions_{stage}.csv"
    if not path.exists():
        raise FileNotFoundError(f"缺少 {path.name}，请先运行 E4。")
    return pd.read_csv(path)


def run_named(name: str):
    code = name.upper().replace("-", "").replace("_", "")
    df, y = _data()
    model, scheme = _config_or_default()
    if code == "E1" or code == "E4":
        return run_e4_e1(df, y, model, scheme)
    if code == "E2":
        return run_e2(df, y)
    if code == "E3":
        return run_e3(df, y, model)
    if code == "E5":
        return run_e5(_read_oof("A1"))
    if code == "E6":
        return run_e6(df, y, _read_oof("A1"), model, scheme)
    if code == "E7":
        return run_e7(df, y, model, scheme)
    if code == "E8":
        return run_e8(df, y, model, scheme)
    if code == "E9":
        return run_e9(df, y, model, scheme)
    if code == "E10":
        return run_e10(df, y, model, scheme)
    if code == "E11":
        from train_mobilenet_auxiliary import main
        return main()
    if code == "E12":
        return run_e12(df, y, {stage: _read_oof(stage) for stage in STAGES})
    if code == "E13":
        return run_e13()
    if code in {"FIRST", "FIRSTPRIORITY"}:
        return run_first_priority()
    if code == "EXTENDED":
        return run_extended()
    raise ValueError(f"未知实验编号：{name}")

