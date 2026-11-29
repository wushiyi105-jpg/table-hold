"""CI 用：确认 v0.1.2 样本库升级后旧记录和现场状态仍可读。"""
from __future__ import annotations

import json
import os
import sqlite3

from table_hold.app import service

DB = os.environ["TABLE_HOLD_DB"]
conn = sqlite3.connect(DB)
tables = {row[0] for row in conn.execute("select name from sqlite_master where type='table'")}
assert "alembic_version" in tables, "升级后应有 alembic_version"
version = conn.execute("select version_num from alembic_version").fetchone()[0]
assert version == "0001", version

rows = conn.execute("select id, kind, status, result from records order by created_at").fetchall()
assert len(rows) == 36, len(rows)
assert rows[-1][0] == "147bdab36d70", rows[-1][0]
state = json.loads(rows[-1][3])["state"]
assert len(state["tables"]) == 6
assert len([p for p in state["parties"] if p["status"] == "waiting"]) == 4
assert [t["id"] for t in state["tables"]] == ["T1", "T2", "T3", "T4", "T5", "T6"]

current = service.get_state()
assert current["version"] == 1
assert len(current["tables"]) == 6
assert len([p for p in current["parties"] if p["status"] == "waiting"]) == 4
print(json.dumps({
    "alembic_version": version,
    "records": len(rows),
    "latest_record": rows[-1][0],
    "tables": len(current["tables"]),
    "waiting": len([p for p in current["parties"] if p["status"] == "waiting"]),
    "state_version": current["version"],
}, ensure_ascii=False))
