"""应用用例：保存桌位现场，执行登记、入座、过号与清台。"""
from __future__ import annotations

import csv
import io
from datetime import datetime
from typing import Any
from uuid import uuid4

from table_hold.adapters.db import store
from table_hold.domain import board as rules
from table_hold.domain.board import BoardError
from table_hold.domain.engine import run as legacy_run
from table_hold.domain.reconcile import DomainError

KIND = "table-board"


def _parse_time(value: str) -> datetime:
    try:
        return datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return datetime.now().astimezone()


def _wait_minutes(party: dict[str, Any]) -> int:
    arrived = _parse_time(party.get("arrived_at", ""))
    try:
        delta = (datetime.now().astimezone() - arrived.astimezone()).total_seconds() / 60
        return max(0, int(delta))
    except (ValueError, TypeError):
        return 0


def _state() -> dict[str, Any]:
    rec = store.latest(KIND)
    if rec and rec["result"].get("state"):
        return rec["result"]["state"]
    state = rules.seed_state()
    _save(state, "初始化种子桌位", "seed")
    return state


def _save(state: dict[str, Any], message: str, action: str) -> dict[str, Any]:
    result = build_result(state, message)
    record_id = uuid4().hex[:12]
    status = "partial" if rules.waiting(state) else "ok"
    store.save(KIND, status, {"action": action, "message": message}, result, record_id)
    result["record_id"] = record_id
    return result


def get_state() -> dict[str, Any]:
    return _state()


def build_result(state: dict[str, Any], message: str = "") -> dict[str, Any]:
    tables = []
    for table in state["tables"]:
        tables.append([
            table["id"], table["seats"], "有" if table["chair"] else "无",
            "占用" if table.get("party_id") else "空桌",
            table.get("party_name") or "—",
            "+".join(table.get("combos", [[]])[0]) if table.get("combos") else "—",
        ])
    queue = []
    for party in rules.waiting(state):
        queue.append([
            party["id"], party["name"], party["size"], party["arrived_at"][11:16],
            f"{_wait_minutes(party)} 分钟", "儿童椅" if party["need_chair"] else (party["note"] or "无"),
        ])
    sections = [
        {"type": "table", "heading": "桌位现场", "columns": ["桌位", "座位", "儿童椅", "状态", "客组", "合桌"], "rows": tables},
        {"type": "table", "heading": "候位队列", "columns": ["客组", "名称", "人数", "到店", "等待", "需求"], "rows": queue},
    ]
    metrics = [
        {"label": "空桌", "value": str(len(rules.free_tables(state))), "tone": "good"},
        {"label": "占用", "value": str(len(rules.occupied_tables(state))), "tone": "bad" if rules.occupied_tables(state) else ""},
        {"label": "候位", "value": str(len(rules.waiting(state))), "tone": "bad" if rules.waiting(state) else "good"},
    ]
    return {
        "title": "候位与桌图",
        "summary": message or rules.summary(state),
        "metrics": metrics,
        "sections": sections,
        "state": state,
        "artifact": {"filename": "候位现场.csv", "content": _csv(state)},
    }


def _csv(state: dict[str, Any]) -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["section", "id", "name", "seats", "chair", "status", "party", "combo", "arrival", "wait", "need"])
    for table in state["tables"]:
        writer.writerow(["桌位", table["id"], "", table["seats"], "有" if table["chair"] else "无",
                         "占用" if table.get("party_id") else "空桌", table.get("party_name") or "",
                         "+".join(table.get("combos", [[]])[0]) if table.get("combos") else "",
                         "", "", ""])
    for party in rules.waiting(state):
        writer.writerow(["候位", party["id"], party["name"], party["size"], "有" if party["need_chair"] else "无",
                         "候位", "", "", party["arrived_at"][11:16], f"{_wait_minutes(party)} 分钟",
                         "儿童椅" if party["need_chair"] else (party["note"] or "无")])
    return out.getvalue()


def view(selected_id: str = "") -> dict[str, Any]:
    state = _state()
    selected = None
    if selected_id:
        found = next((p for p in state["parties"] if p["id"] == selected_id and p["status"] == "waiting"), None)
        if found:
            selected = {**found, "wait_minutes": _wait_minutes(found)}
    queue = []
    for party in rules.waiting(state):
        queue.append({**party, "wait_minutes": _wait_minutes(party), "is_next": False})
    if queue:
        queue[0]["is_next"] = True
    options = rules.available_options(state, selected) if selected else []
    fit_ids = {table_id for option in options for table_id in option["table_ids"]}
    tables = []
    for table in state["tables"]:
        group = table["combos"][0] if table.get("combos") else []
        others = [table_id for table_id in group if table_id != table["id"]]
        combo = "+".join(others)
        tables.append({**table, "status": "occupied" if table.get("party_id") else "free",
                       "combo_label": combo, "fit": table["id"] in fit_ids})
    return {
        "state": state,
        "tables": tables,
        "queue": queue,
        "selected": selected,
        "options": options,
        "fit_ids": fit_ids,
        "free_count": len(rules.free_tables(state)),
        "occupied_count": len(rules.occupied_tables(state)),
        "waiting_count": len(queue),
        "next": queue[0] if queue else None,
        "summary": rules.summary(state),
        "latest": store.latest(KIND),
    }


def _status(state: dict[str, Any]) -> str:
    return "partial" if rules.waiting(state) else "ok"


def act(action: str, **payload: Any) -> dict[str, Any]:
    party_id = ""

    def apply(state: dict[str, Any]) -> tuple[dict[str, Any], str, dict[str, Any]]:
        nonlocal party_id
        message = ""
        if action == "register":
            state, party_id = rules.register(state, payload.get("name", ""), payload.get("size", ""),
                                             payload.get("note", ""), payload.get("need_chair", False),
                                             payload.get("arrival", ""))
            message = f"已登记 {party_id}，可继续安排桌位"
        elif action == "seat":
            state, message = rules.seat(state, payload.get("party_id", ""), payload.get("table_ids", ""))
        elif action == "skip":
            state, message = rules.skip(state, payload.get("party_id", ""))
        elif action == "clear":
            state, message = rules.clear_table(state, payload.get("table_id", ""))
        elif action == "reset":
            state = rules.seed_state()
            message = "已恢复种子桌位与候位"
        elif action == "configure":
            state, message = rules.configure_tables(
                state,
                payload.get("tables", []),
                payload.get("groups", []),
            )
        else:
            raise BoardError("未知操作")
        _sync(state)
        extra = {"party_id": party_id} if party_id else {}
        return state, message, extra

    saved = store.atomic_update(
        KIND,
        rules.seed_state(),
        {"action": action},
        apply,
        build_result,
        _status,
    )
    return saved


def _sync(state: dict[str, Any]) -> None:
    """让桌位上的客组字段跟随后续状态，防止快照不一致。"""
    for table in state["tables"]:
        if table.get("party_id"):
            party = next((p for p in state["parties"] if p["id"] == table["party_id"]), None)
            if party is None or party["status"] != "seated":
                table["party_id"] = None
                table["party_name"] = None
                table["seated_at"] = None


def sample_result() -> dict[str, Any]:
    return build_result(rules.seed_state(), "样例：6 桌，2 桌占用，4 组候位，其中 1 组需要儿童椅。")


def execute(fields: dict[str, Any]) -> dict[str, Any]:
    """旧 CSV 文本入口保留给兼容 CLI，不与现场状态混用。"""
    result = legacy_run(fields)
    return {"id": uuid4().hex[:12], "kind": "table-hold", "status": result.get("status", "ok"),
            "created_at": datetime.now().astimezone().isoformat(), "fields": fields, "result": result,
            "summary": result.get("summary", "")}


__all__ = ["BoardError", "DomainError", "get_state", "view", "act", "build_result", "sample_result", "execute"]
