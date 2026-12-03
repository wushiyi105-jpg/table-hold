"""SQLite 适配器。业务层不导入这里。"""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, cast
from uuid import uuid4

from sqlalchemy import JSON, DateTime, String, create_engine, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = Path(os.getenv("TABLE_HOLD_DB", str(ROOT / "data" / "table-hold.db")))


class Base(DeclarativeBase):
    pass


class Record(Base):
    __tablename__ = "records"
    id: Mapped[str] = mapped_column(String(24), primary_key=True)
    kind: Mapped[str] = mapped_column(String(48), index=True)
    status: Mapped[str] = mapped_column(String(16), default="ok")
    fields: Mapped[dict[str, Any]] = mapped_column(JSON)
    result: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


DB_PATH.parent.mkdir(parents=True, exist_ok=True)
engine = create_engine(f"sqlite:///{DB_PATH}", future=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, class_=Session)


def init_db() -> None:
    Base.metadata.create_all(engine)


def _local_time(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone().isoformat()


class SqlStore:
    def atomic_update(
        self,
        kind: str,
        initial_state: dict[str, Any],
        fields: dict[str, Any],
        apply: Callable[[dict[str, Any]], tuple[dict[str, Any], str, dict[str, Any]]],
        build_result: Callable[[dict[str, Any], str], dict[str, Any]],
        status_fn: Callable[[dict[str, Any]], str],
    ) -> dict[str, Any]:
        """在同一个 SQLite 写事务里完成读、校验、写。

        `BEGIN IMMEDIATE` 先取得写锁，第二个并发请求会等第一个提交后再读到新状态；
        因此两组同时抢同一张桌时，后到的一组会按新状态被业务规则拒绝。
        """
        conn = sqlite3.connect(str(DB_PATH), timeout=8, isolation_level=None)
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT result FROM records WHERE kind = ? ORDER BY created_at DESC, rowid DESC LIMIT 1",
                (kind,),
            ).fetchone()
            state = json.loads(row[0]).get("state") if row else None
            if not state:
                state = initial_state
            state, message, extra = apply(state)
            state["version"] = int(state.get("version", 1)) + 1
            result = build_result(state, message)
            result.update(extra)
            record_id = uuid4().hex[:12]
            status = status_fn(state)
            now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f")
            record_fields = {**fields, "message": message, "state_version": state["version"]}
            conn.execute(
                "INSERT INTO records (id, kind, status, fields, result, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    record_id,
                    kind,
                    status,
                    json.dumps(record_fields, ensure_ascii=False),
                    json.dumps(result, ensure_ascii=False),
                    now,
                    now,
                ),
            )
            conn.execute("COMMIT")
            result["record_id"] = record_id
            return result
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            raise
        finally:
            conn.close()

    def save(self, kind: str, status: str, fields: dict[str, Any], result: dict[str, Any], record_id: str) -> str:
        with SessionLocal.begin() as db:
            if db.get(Record, record_id) is not None:
                return record_id
            db.add(Record(id=record_id, kind=kind, status=status, fields=fields, result=result))
        return record_id

    def update_result(
        self,
        record_id: str,
        result: dict[str, Any],
        status: str | None = None,
        expected_revision: int | None = None,
    ) -> bool:
        """按期望 revision 原子更新复核记录，不碰源桌图记录。"""
        with SessionLocal.begin() as db:
            if expected_revision is None:
                row = db.get(Record, record_id)
                if row is None:
                    return False
                row.result = result
                if status is not None:
                    row.status = status
                row.updated_at = datetime.now(timezone.utc)
                return True
            changed = cast(CursorResult[Any], db.execute(
                update(Record)
                .where(
                    Record.id == record_id,
                    Record.kind == "table-hold-review",
                    Record.result["revision"].as_integer() == expected_revision,
                )
                .values(result=result, status=status or "ok", updated_at=datetime.now(timezone.utc))
            ))
            return changed.rowcount == 1

    def get(self, record_id: str) -> dict[str, Any] | None:
        with SessionLocal() as db:
            row = db.get(Record, record_id)
            if row is None:
                return None
            return {
                "id": row.id,
                "kind": row.kind,
                "status": row.status,
                "fields": row.fields,
                "result": row.result,
                "created_at": _local_time(row.created_at),
            }

    def list(self, kind: str, limit: int = 20) -> list[dict[str, Any]]:
        with SessionLocal() as db:
            rows = db.scalars(
                select(Record).where(Record.kind == kind).order_by(Record.created_at.desc()).limit(limit)
            ).all()
            return [
                {
                    "id": r.id,
                    "status": r.status,
                    "summary": r.result.get("summary", ""),
                    "created_at": _local_time(r.created_at),
                }
                for r in rows
            ]

    def latest(self, kind: str) -> dict[str, Any] | None:
        with SessionLocal() as db:
            row = db.scalars(
                select(Record).where(Record.kind == kind).order_by(Record.created_at.desc()).limit(1)
            ).first()
            if row is None:
                return None
            return {
                "id": row.id,
                "kind": row.kind,
                "status": row.status,
                "fields": row.fields,
                "result": row.result,
                "created_at": _local_time(row.created_at),
            }


store = SqlStore()
