"""面向试点运行的决策追溯凭证。

本模块不参与模型训练或预测，也不改变既有实验结果。它为单地块研判和
批量巡查结果生成可导出的本地凭证，明确记录输入摘要、模型文件、规则版本
与证据边界，便于人工复核、任务流转和审计回看。
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any


SYSTEM_VERSION = "试点运行版 2026.08"
EVIDENCE_BOUNDARY = (
    "系统提供辅助决策：不替代田间调查、实验室鉴定和当地植保机构意见；"
    "不输出具体药名、剂量或安全间隔期。"
)


def _json_safe(value: Any) -> Any:
    """把numpy、pandas等标量转换为稳定的JSON兼容值。"""
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if hasattr(value, "item"):
        return value.item()
    return value


def _fingerprint(payload: dict[str, Any]) -> str:
    encoded = json.dumps(_json_safe(payload), ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()[:12].upper()


def make_decision_ticket(
    *,
    stage: str,
    input_snapshot: dict[str, Any],
    result_summary: dict[str, Any],
) -> dict[str, Any]:
    """生成单地块决策凭证；编号用于追溯，不代表监管或处方编号。"""
    now = datetime.now()
    payload = {
        "阶段": stage,
        "输入摘要": _json_safe(input_snapshot),
        "结果摘要": _json_safe(result_summary),
    }
    fingerprint = _fingerprint(payload)
    return {
        "决策单号": f"GDZF-{stage}-{now:%Y%m%d%H%M%S}-{fingerprint[:6]}",
        "生成时间": now.strftime("%Y-%m-%d %H:%M:%S"),
        "系统版本": SYSTEM_VERSION,
        "部署模型": f"competition_{stage}_deployment_model.pkl",
        "输入指纹": fingerprint,
        "追溯说明": "输入快照、风险概率、R/C、复核原因和行动建议共同构成一次本地决策留档。",
        "证据边界": EVIDENCE_BOUNDARY,
    }


def make_batch_ticket(*, stage: str, batch_size: int, queue_summary: dict[str, Any]) -> dict[str, Any]:
    """生成批次队列凭证；仅描述本次导入和排序规则。"""
    now = datetime.now()
    payload = {"阶段": stage, "批次记录数": batch_size, "队列摘要": _json_safe(queue_summary)}
    fingerprint = _fingerprint(payload)
    return {
        "批次单号": f"GDZF-BATCH-{stage}-{now:%Y%m%d%H%M%S}-{fingerprint[:6]}",
        "生成时间": now.strftime("%Y-%m-%d %H:%M:%S"),
        "系统版本": SYSTEM_VERSION,
        "部署模型": f"competition_{stage}_deployment_model.pkl",
        "输入指纹": fingerprint,
        "排序规则": "P1高风险优先现场核查 → P2低可靠度或分布外输入优先复核 → P3常规巡查；同级内按R降序、C升序。",
        "证据边界": "队列是当前批次的巡查优先级，不代表实际减药量、经济收益或田间干预效果。",
    }
