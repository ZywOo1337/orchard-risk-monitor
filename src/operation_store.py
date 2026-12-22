"""试点运行所需的本地运营台账。

该模块使用 SQLite 保存研判记录、批次和巡查任务，使系统重启后仍可追溯。
运营台账与训练数据严格分离：任何现场记录都不会自动进入训练集或触发再训练。
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

from config import OUTPUTS_DIR, PROJECT_ROOT


DEFAULT_DB_PATH = OUTPUTS_DIR / "operation_db" / "orchard_operations.sqlite3"
TASK_STATUSES = (
    "待派发",
    "待巡查",
    "已巡查待复核",
    "已复核待处置",
    "已处置待回访",
    "已关闭",
)
RESPONSIBLE_ROLES = ("未指定", "巡查人员", "植保审核人员", "果园管理人员")
SETTINGS_PATH = PROJECT_ROOT / "settings" / "operation_settings.json"


def load_operation_settings() -> dict[str, Any]:
    defaults: dict[str, Any] = {"task_due_hours": {"P1": 24, "P2": 48, "P3": 168}}
    if not SETTINGS_PATH.is_file():
        return defaults
    loaded = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    due_hours = loaded.get("task_due_hours", {})
    loaded["task_due_hours"] = {
        priority: int(due_hours.get(priority, defaults["task_due_hours"][priority]))
        for priority in ("P1", "P2", "P3")
    }
    return loaded


TASK_DUE_HOURS = load_operation_settings()["task_due_hours"]


def _json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if hasattr(value, "item"):
        return value.item()
    return value


def _connect(db_path: str | Path | None = None) -> sqlite3.Connection:
    path = Path(db_path or DEFAULT_DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=20)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA foreign_keys=ON")
    return connection


@contextmanager
def _connection(db_path: str | Path | None = None):
    """提交事务并可靠关闭连接，避免 Windows 下数据库文件长期被占用。"""
    connection = _connect(db_path)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_operation_db(db_path: str | Path | None = None) -> Path:
    """创建或升级本地台账结构，返回数据库路径。"""
    path = Path(db_path or DEFAULT_DB_PATH)
    with _connection(path) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS decision_records (
                decision_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                plot_id TEXT NOT NULL,
                orchard_code TEXT NOT NULL,
                observed_at TEXT NOT NULL,
                input_source TEXT NOT NULL,
                stage TEXT NOT NULL,
                model_file TEXT NOT NULL,
                input_hash TEXT NOT NULL,
                risk TEXT NOT NULL,
                risk_index REAL NOT NULL,
                reliability REAL NOT NULL,
                review_required INTEGER NOT NULL,
                review_reasons_json TEXT NOT NULL,
                input_json TEXT NOT NULL,
                output_json TEXT NOT NULL,
                status TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS patrol_batches (
                batch_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                stage TEXT NOT NULL,
                source_file TEXT NOT NULL,
                row_count INTEGER NOT NULL,
                input_hash TEXT NOT NULL,
                summary_json TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS patrol_tasks (
                task_id TEXT PRIMARY KEY,
                batch_id TEXT NOT NULL,
                source_row INTEGER NOT NULL,
                plot_id TEXT NOT NULL,
                orchard_code TEXT NOT NULL,
                observed_at TEXT NOT NULL,
                priority TEXT NOT NULL,
                risk TEXT NOT NULL,
                risk_index REAL NOT NULL,
                reliability REAL NOT NULL,
                review_required INTEGER NOT NULL,
                review_reasons TEXT NOT NULL,
                suggested_frequency TEXT NOT NULL,
                due_at TEXT NOT NULL,
                status TEXT NOT NULL,
                responsible_role TEXT NOT NULL,
                notes TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(batch_id, source_row),
                FOREIGN KEY(batch_id) REFERENCES patrol_batches(batch_id)
            );

            CREATE INDEX IF NOT EXISTS idx_decision_plot_time
                ON decision_records(plot_id, observed_at);
            CREATE INDEX IF NOT EXISTS idx_task_status_priority
                ON patrol_tasks(status, priority, due_at);
            """
        )
    return path


def save_decision_record(
    ticket: dict[str, Any],
    operational_metadata: dict[str, Any],
    record: dict[str, Any],
    db_path: str | Path | None = None,
) -> bool:
    """保存一条单地块研判；同一决策单号重复提交时不重复插入。"""
    initialize_operation_db(db_path)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    reasons = record.get("复核原因", [])
    status = "待人工复核" if record.get("复核状态") == "建议人工复核" else "待巡查"
    values = (
        ticket["决策单号"],
        ticket["生成时间"],
        str(operational_metadata["地块编号"]).strip(),
        str(operational_metadata.get("果园/区域编码", "未提供")).strip() or "未提供",
        str(operational_metadata["采集时间"]),
        str(operational_metadata.get("数据来源", "人工巡查")),
        str(record["阶段"]),
        str(ticket["部署模型"]),
        str(ticket["输入指纹"]),
        str(record["最终风险"]),
        float(record["风险指数R"]),
        float(record["预测可靠度C"]),
        1 if record.get("复核状态") == "建议人工复核" else 0,
        json.dumps(_json_safe(reasons), ensure_ascii=False),
        json.dumps(_json_safe(record.get("输入", {})), ensure_ascii=False),
        json.dumps(_json_safe(record), ensure_ascii=False),
        status,
        now,
    )
    with _connection(db_path) as connection:
        cursor = connection.execute(
            """
            INSERT OR IGNORE INTO decision_records (
                decision_id, created_at, plot_id, orchard_code, observed_at, input_source,
                stage, model_file, input_hash, risk, risk_index, reliability,
                review_required, review_reasons_json, input_json, output_json, status, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            values,
        )
    return cursor.rowcount > 0


def save_patrol_batch(
    ticket: dict[str, Any],
    queue: pd.DataFrame,
    source_file: str,
    db_path: str | Path | None = None,
) -> tuple[str, int]:
    """将批量研判结果写入任务台账；重复批次不会生成重复任务。"""
    initialize_operation_db(db_path)
    batch_id = str(ticket["批次单号"])
    created_at = str(ticket["生成时间"])
    summary = {
        "记录数": int(len(queue)),
        "P1": int(queue["巡查优先级"].astype(str).str.startswith("P1").sum()),
        "P2": int(queue["巡查优先级"].astype(str).str.startswith("P2").sum()),
        "P3": int(queue["巡查优先级"].astype(str).str.startswith("P3").sum()),
    }
    inserted = 0
    with _connection(db_path) as connection:
        connection.execute(
            """
            INSERT OR IGNORE INTO patrol_batches
                (batch_id, created_at, stage, source_file, row_count, input_hash, summary_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                batch_id,
                created_at,
                str(queue["阶段"].iloc[0]),
                source_file,
                int(len(queue)),
                str(ticket["输入指纹"]),
                json.dumps(summary, ensure_ascii=False),
            ),
        )
        for _, row in queue.iterrows():
            priority_code = str(row["巡查优先级"]).split("｜", 1)[0]
            observed_at = pd.to_datetime(row["采集时间"]).to_pydatetime()
            due_at = observed_at + timedelta(hours=TASK_DUE_HOURS.get(priority_code, 168))
            source_row = int(row["原始导入行"])
            task_id = f"TASK-{batch_id[-12:]}-{source_row:04d}"
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cursor = connection.execute(
                """
                INSERT OR IGNORE INTO patrol_tasks (
                    task_id, batch_id, source_row, plot_id, orchard_code, observed_at,
                    priority, risk, risk_index, reliability, review_required, review_reasons,
                    suggested_frequency, due_at, status, responsible_role, notes,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task_id,
                    batch_id,
                    source_row,
                    str(row["地块编号"]),
                    str(row["果园/区域编码"]),
                    pd.to_datetime(row["采集时间"]).strftime("%Y-%m-%d %H:%M:%S"),
                    str(row["巡查优先级"]),
                    str(row["模型风险"]),
                    float(row["风险指数R"]),
                    float(row["预测可靠度C"]),
                    1 if str(row["是否建议人工复核"]) == "是" else 0,
                    str(row["复核原因"]),
                    str(row["建议巡查频率"]),
                    due_at.strftime("%Y-%m-%d %H:%M:%S"),
                    "待派发",
                    "未指定",
                    "",
                    now,
                    now,
                ),
            )
            inserted += max(cursor.rowcount, 0)
    return batch_id, inserted


def load_patrol_tasks(limit: int = 1000, db_path: str | Path | None = None) -> pd.DataFrame:
    initialize_operation_db(db_path)
    with _connection(db_path) as connection:
        frame = pd.read_sql_query(
            """
            SELECT task_id AS 任务编号, batch_id AS 批次单号, plot_id AS 地块编号,
                   orchard_code AS 果园区域, observed_at AS 采集时间, priority AS 巡查优先级,
                   risk AS 模型风险, risk_index AS 风险指数R, reliability AS 预测可靠度C,
                   CASE review_required WHEN 1 THEN '是' ELSE '否' END AS 是否人工复核,
                   review_reasons AS 复核原因, suggested_frequency AS 建议巡查频率,
                   due_at AS 任务截止时间, status AS 任务状态,
                   responsible_role AS 责任角色, notes AS 任务备注, updated_at AS 更新时间
            FROM patrol_tasks
            ORDER BY CASE substr(priority,1,2) WHEN 'P1' THEN 1 WHEN 'P2' THEN 2 ELSE 3 END,
                     due_at ASC
            LIMIT ?
            """,
            connection,
            params=(int(limit),),
        )
    return frame


def load_decision_records(limit: int = 1000, db_path: str | Path | None = None) -> pd.DataFrame:
    """读取可供运营回看的单地块研判台账。"""
    initialize_operation_db(db_path)
    with _connection(db_path) as connection:
        frame = pd.read_sql_query(
            """
            SELECT decision_id AS 决策单号, created_at AS 生成时间, plot_id AS 地块编号,
                   orchard_code AS 果园区域, observed_at AS 采集时间, input_source AS 数据来源,
                   stage AS 阶段, risk AS 模型风险, risk_index AS 风险指数R,
                   reliability AS 预测可靠度C,
                   CASE review_required WHEN 1 THEN '是' ELSE '否' END AS 是否人工复核,
                   status AS 业务状态, input_hash AS 输入指纹, model_file AS 部署模型,
                   updated_at AS 更新时间
            FROM decision_records
            ORDER BY observed_at DESC, created_at DESC
            LIMIT ?
            """,
            connection,
            params=(int(limit),),
        )
    return frame


def update_decision_status(
    decision_id: str,
    status: str,
    db_path: str | Path | None = None,
) -> bool:
    """人工复核完成后同步更新研判记录的业务状态。"""
    with _connection(db_path) as connection:
        cursor = connection.execute(
            "UPDATE decision_records SET status = ?, updated_at = ? WHERE decision_id = ?",
            (status, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), decision_id),
        )
    return cursor.rowcount > 0


def update_patrol_task(
    task_id: str,
    status: str,
    responsible_role: str,
    notes: str,
    db_path: str | Path | None = None,
) -> bool:
    if status not in TASK_STATUSES:
        raise ValueError(f"不支持的任务状态：{status}")
    if responsible_role not in RESPONSIBLE_ROLES:
        raise ValueError(f"不支持的责任角色：{responsible_role}")
    with _connection(db_path) as connection:
        cursor = connection.execute(
            """
            UPDATE patrol_tasks
            SET status = ?, responsible_role = ?, notes = ?, updated_at = ?
            WHERE task_id = ?
            """,
            (status, responsible_role, notes.strip(), datetime.now().strftime("%Y-%m-%d %H:%M:%S"), task_id),
        )
    return cursor.rowcount > 0


def load_operation_summary(db_path: str | Path | None = None) -> dict[str, int]:
    initialize_operation_db(db_path)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _connection(db_path) as connection:
        decisions = connection.execute("SELECT COUNT(*) FROM decision_records").fetchone()[0]
        open_tasks = connection.execute("SELECT COUNT(*) FROM patrol_tasks WHERE status <> '已关闭'").fetchone()[0]
        p1_open = connection.execute(
            "SELECT COUNT(*) FROM patrol_tasks WHERE status <> '已关闭' AND priority LIKE 'P1%'"
        ).fetchone()[0]
        pending_review = connection.execute(
            """SELECT COUNT(*) FROM patrol_tasks
               WHERE status IN ('待派发','待巡查','已巡查待复核') AND review_required = 1"""
        ).fetchone()[0]
        overdue = connection.execute(
            "SELECT COUNT(*) FROM patrol_tasks WHERE status IN ('待派发','待巡查') AND due_at < ?",
            (now,),
        ).fetchone()[0]
    return {
        "研判记录": int(decisions),
        "未关闭任务": int(open_tasks),
        "P1待办": int(p1_open),
        "待人工复核": int(pending_review),
        "逾期任务": int(overdue),
    }
