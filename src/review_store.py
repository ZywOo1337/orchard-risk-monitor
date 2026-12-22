"""人工复核记录的本地、可追溯存储。

复核记录用于形成“模型建议—人工确认—后续回看”的业务闭环；它不会自动写回
训练数据，也不会触发模型再训练，避免未经治理的人工输入污染实验标签。
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import pandas as pd

from config import OUTPUTS_DIR


REVIEW_DIR = OUTPUTS_DIR / "review_records"


def _json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if hasattr(value, "item"):
        return value.item()
    return value


def append_review_record(record: dict[str, Any]) -> dict[str, Any]:
    """追加一条JSONL复核记录，并返回带编号与时间戳的可导出副本。"""
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.now()
    payload = {
        "记录ID": f"RV-{now:%Y%m%d}-{uuid4().hex[:8].upper()}",
        "记录时间": now.strftime("%Y-%m-%d %H:%M:%S"),
        **_json_safe(record),
    }
    path = REVIEW_DIR / f"review_records_{now:%Y%m}.jsonl"
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False, default=str) + "\n")
    return payload


def load_review_records(limit: int = 200) -> pd.DataFrame:
    """读取本地复核记录；没有记录时返回结构稳定的空表。"""
    columns = [
        "记录ID", "记录时间", "决策单号", "地块编号", "果园/区域编码", "采集时间", "阶段", "模型风险", "人工确认风险", "复核结论",
        "处置状态", "是否采纳建议", "现场证据编号", "复核备注", "是否建议进入后续标注池",
    ]
    if not REVIEW_DIR.exists():
        return pd.DataFrame(columns=columns)
    rows: list[dict[str, Any]] = []
    for path in sorted(REVIEW_DIR.glob("review_records_*.jsonl"), reverse=True):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
            if len(rows) >= limit:
                break
        if len(rows) >= limit:
            break
    frame = pd.DataFrame(rows)
    if frame.empty:
        return pd.DataFrame(columns=columns)
    for col in columns:
        if col not in frame:
            frame[col] = ""
    return frame.sort_values("记录时间", ascending=False).reset_index(drop=True)
