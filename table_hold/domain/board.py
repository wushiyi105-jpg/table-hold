"""桌位与候位纯规则：容量、儿童椅、合桌、占用和过号。"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

ID_PREFIX = "P"


class BoardError(ValueError):
    """可纠正的现场操作错误。"""


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def seed_state() -> dict[str, Any]:
    now = datetime.now().astimezone()
    def arrived(minutes: int) -> str:
        return (now - timedelta(minutes=minutes)).isoformat(timespec="seconds")

    tables = [
        {"id": "T1", "seats": 2, "chair": False, "zone": "窗边", "combos": [["T1", "T2"]]},
        {"id": "T2", "seats": 2, "chair": False, "zone": "窗边", "combos": [["T1", "T2"]]},
        {"id": "T3", "seats": 4, "chair": True, "zone": "中区", "combos": []},
        {"id": "T4", "seats": 4, "chair": False, "zone": "中区", "combos": [["T4", "T5"]]},
        {"id": "T5", "seats": 6, "chair": False, "zone": "里侧", "combos": [["T4", "T5"]]},
        {"id": "T6", "seats": 8, "chair": True, "zone": "包间", "combos": []},
    ]
    parties = [
        {"id": "P1", "name": "两位女士", "size": 2, "arrived_at": arrived(18), "note": "靠窗", "need_chair": False,
         "status": "waiting", "table": None, "seated_at": None},
        {"id": "P2", "name": "一家四口", "size": 4, "arrived_at": arrived(13), "note": "需要儿童椅", "need_chair": True,
         "status": "waiting", "table": None, "seated_at": None},
        {"id": "P3", "name": "三位同事", "size": 3, "arrived_at": arrived(8), "note": "", "need_chair": False,
         "status": "waiting", "table": None, "seated_at": None},
        {"id": "P4", "name": "六人聚餐", "size": 6, "arrived_at": arrived(4), "note": "", "need_chair": False,
         "status": "waiting", "table": None, "seated_at": None},
        {"id": "P5", "name": "王先生", "size": 4, "arrived_at": arrived(32), "note": "", "need_chair": False,
         "status": "seated", "table": "T3", "seated_at": arrived(26)},
        {"id": "P6", "name": "包厢客人", "size": 7, "arrived_at": arrived(48), "note": "", "need_chair": False,
         "status": "seated", "table": "T6", "seated_at": arrived(39)},
    ]
    state: dict[str, Any] = {"version": 1, "tables": tables, "parties": parties, "events": [
        {"at": arrived(26), "type": "seat", "text": "P5 王先生 4 人入座 T3"},
        {"at": arrived(39), "type": "seat", "text": "P6 包厢客人 7 人入座 T6"},
    ]}
    _sync_tables(state)
    return state


def _sync_tables(state: dict[str, Any]) -> None:
    for table in state["tables"]:
        table["party_id"] = None
        table["party_name"] = None
        table["seated_at"] = None
    for party in state["parties"]:
        if party["status"] == "seated" and party.get("table"):
            for table in state["tables"]:
                if table["id"] == party["table"]:
                    table["party_id"] = party["id"]
                    table["party_name"] = party["name"]
                    table["seated_at"] = party.get("seated_at")


def _find_table(state: dict[str, Any], table_id: str) -> dict[str, Any]:
    for table in state["tables"]:
        if table["id"] == table_id:
            return table
    raise BoardError(f"桌位不存在：{table_id}")


def _find_party(state: dict[str, Any], party_id: str) -> dict[str, Any]:
    for party in state["parties"]:
        if party["id"] == party_id:
            return party
    raise BoardError(f"客组不存在：{party_id}")


def _event(state: dict[str, Any], kind: str, text: str) -> None:
    state["events"].append({"at": now_iso(), "type": kind, "text": text})
    state["events"] = state["events"][-80:]


def waiting(state: dict[str, Any]) -> list[dict[str, Any]]:
    return sorted([p for p in state["parties"] if p["status"] == "waiting"], key=lambda p: p["arrived_at"])


def next_party(state: dict[str, Any]) -> dict[str, Any] | None:
    queue = waiting(state)
    return queue[0] if queue else None


def free_tables(state: dict[str, Any]) -> list[dict[str, Any]]:
    return [t for t in state["tables"] if t["party_id"] is None]


def occupied_tables(state: dict[str, Any]) -> list[dict[str, Any]]:
    return [t for t in state["tables"] if t["party_id"] is not None]


def party_for_table(state: dict[str, Any], table: dict[str, Any]) -> dict[str, Any] | None:
    if not table.get("party_id"):
        return None
    for party in state["parties"]:
        if party["id"] == table["party_id"]:
            return party
    return None


def available_options(state: dict[str, Any], party: dict[str, Any]) -> list[dict[str, Any]]:
    size = int(party["size"])
    need_chair = bool(party["need_chair"])
    options: dict[tuple[str, ...], dict[str, Any]] = {}
    for table in state["tables"]:
        if table["party_id"] is not None or table["seats"] < size:
            continue
        if need_chair and not table["chair"]:
            continue
        key = (table["id"],)
        options[key] = {"table_ids": [table["id"]], "label": table["id"], "combo": False,
                        "seats": table["seats"], "zone": table["zone"]}
    for table in state["tables"]:
        for group in table.get("combos", []):
            key = tuple(sorted(group))
            if key in options:
                continue
            members = []
            try:
                members = [_find_table(state, item) for item in key]
            except BoardError:
                continue
            if any(member["party_id"] is not None for member in members):
                continue
            total = sum(int(member["seats"]) for member in members)
            if total < size:
                continue
            if need_chair and not any(member["chair"] for member in members):
                continue
            options[key] = {"table_ids": list(key), "label": "+".join(key), "combo": True,
                            "seats": total, "zone": members[0]["zone"]}
    ordered = sorted(options.values(), key=lambda item: (item["combo"], item["seats"], item["label"]))
    best = ordered[0]["seats"] if ordered else 0
    return [item for item in ordered if item["seats"] <= max(best + 2, size + 2)]


def register(state: dict[str, Any], name: str, size: str, note: str, need_chair: bool, arrival: str = "") -> tuple[dict[str, Any], str]:
    name = name.strip()
    if not name:
        raise BoardError("请填写客组名称")
    try:
        size_int = int(str(size).strip())
    except ValueError as exc:
        raise BoardError("人数必须是整数") from exc
    if size_int < 1 or size_int > 12:
        raise BoardError("人数需在 1–12 人之间")
    if any(p["name"] == name and p["status"] == "waiting" for p in state["parties"]):
        raise BoardError(f"候位队列里已有“{name}”，请用不同名称")
    existing = {p["id"] for p in state["parties"]}
    number = 1
    while f"{ID_PREFIX}{number}" in existing:
        number += 1
    party_id = f"{ID_PREFIX}{number}"
    if arrival:
        try:
            clock = datetime.strptime(arrival, "%H:%M")
            arrived_at = datetime.now().astimezone().replace(hour=clock.hour, minute=clock.minute, second=0, microsecond=0).isoformat()
        except ValueError as exc:
            raise BoardError("到店时间格式应为 HH:MM") from exc
    else:
        arrived_at = now_iso()
    state["parties"].append({"id": party_id, "name": name, "size": size_int, "arrived_at": arrived_at,
                             "note": note.strip(), "need_chair": bool(need_chair), "status": "waiting",
                             "table": None, "seated_at": None})
    _event(state, "register", f"{party_id} {name} {size_int} 人登记候位")
    return state, party_id


def seat(state: dict[str, Any], party_id: str, table_ids: str) -> tuple[dict[str, Any], str]:
    party = _find_party(state, party_id)
    if party["status"] != "waiting":
        raise BoardError(f"{party['name']} 不在候位状态")
    ids = [item.strip() for item in table_ids.replace("+", ",").split(",") if item.strip()]
    if not ids:
        raise BoardError("请选择要安排的桌位")
    if len(set(ids)) != len(ids):
        raise BoardError("桌位选择重复")
    tables = [_find_table(state, table_id) for table_id in ids]
    configured = set()
    for table in state["tables"]:
        for group in table.get("combos", []):
            configured.add(tuple(sorted(group)))
    if len(ids) > 1 and tuple(sorted(ids)) not in configured:
        raise BoardError("这几张桌没有配置合桌关系")
    for table in tables:
        if table["party_id"] is not None:
            occupant = table.get("party_name") or table["party_id"]
            raise BoardError(f"{table['id']} 已被占用（{occupant}）")
    total = sum(int(table["seats"]) for table in tables)
    if total < int(party["size"]):
        raise BoardError(f"{'+'.join(ids)} 共 {total} 座，放不下 {party['size']} 人")
    if party["need_chair"] and not any(table["chair"] for table in tables):
        raise BoardError("这组需要儿童椅，所选桌位没有儿童椅")
    for table in tables:
        table["party_id"] = party["id"]
        table["party_name"] = party["name"]
        table["seated_at"] = now_iso()
    party["status"] = "seated"
    party["table"] = "+".join(ids)
    party["seated_at"] = now_iso()
    _event(state, "seat", f"{party['id']} {party['name']} {party['size']} 人入座 {'+'.join(ids)}")
    return state, f"{party['name']} 已入座 {'+'.join(ids)}"


def skip(state: dict[str, Any], party_id: str) -> tuple[dict[str, Any], str]:
    party = _find_party(state, party_id)
    if party["status"] != "waiting":
        raise BoardError(f"{party['name']} 不在候位状态，不能过号")
    party["status"] = "skipped"
    _event(state, "skip", f"{party['id']} {party['name']} 已过号")
    return state, f"{party['name']} 已过号，桌位仍留给后续客人"


def clear_table(state: dict[str, Any], table_id: str) -> tuple[dict[str, Any], str]:
    table = _find_table(state, table_id)
    if table["party_id"] is None:
        raise BoardError(f"{table_id} 是空桌，不需要清台")
    party = party_for_table(state, table)
    if party:
        party["status"] = "completed"
    label = table.get("party_name") or table["party_id"]
    _event(state, "clear", f"{table_id} 清台，{label} 离店")
    table["party_id"] = None
    table["party_name"] = None
    table["seated_at"] = None
    return state, f"{table_id} 已清台，重新可安排"


def configure_tables(state: dict[str, Any], entries: list[dict[str, Any]],
                     groups: list[str]) -> tuple[dict[str, Any], str]:
    """保存桌位容量、儿童椅、区域和合桌关系；不改动当前占用。"""
    known = {table["id"] for table in state["tables"]}
    submitted = {str(entry.get("id", "")) for entry in entries}
    if submitted != known:
        raise BoardError("桌位配置必须覆盖全部桌位")
    for entry in entries:
        table = _find_table(state, str(entry.get("id", "")))
        try:
            seats = int(str(entry.get("seats", "")).strip())
        except ValueError as exc:
            raise BoardError(f"{table['id']} 的座位数必须是整数") from exc
        if seats < 1 or seats > 12:
            raise BoardError(f"{table['id']} 的座位数需在 1–12 之间")
        party = party_for_table(state, table)
        if party and seats < int(party["size"]):
            raise BoardError(f"{table['id']} 正在接待 {party['size']} 人，不能缩到 {seats} 座")
        zone = str(entry.get("zone", "")).strip()
        if not zone:
            raise BoardError(f"{table['id']} 的区域不能为空")
        if len(zone) > 24:
            raise BoardError(f"{table['id']} 的区域名称过长")
    group_set: set[tuple[str, ...]] = set()
    member_group: dict[str, tuple[str, ...]] = {}
    for raw in groups:
        text = str(raw).strip()
        if not text:
            continue
        parts = [part.strip().upper() for part in text.replace("，", "+").replace(",", "+").split("+") if part.strip()]
        if len(parts) < 2:
            raise BoardError("合桌组至少要有两张桌，例如 T1+T2")
        if len(set(parts)) != len(parts):
            raise BoardError("合桌组里的桌位不能重复")
        unknown = [part for part in parts if part not in known]
        if unknown:
            raise BoardError(f"合桌组里有未知桌位：{', '.join(unknown)}")
        group = tuple(sorted(parts))
        if group in group_set:
            continue
        group_set.add(group)
        for table_id in group:
            if table_id in member_group:
                raise BoardError(f"{table_id} 同时出现在两条合桌关系中")
            member_group[table_id] = group
    for entry in entries:
        table = _find_table(state, str(entry.get("id", "")))
        table["seats"] = int(str(entry.get("seats", "")).strip())
        table["zone"] = str(entry.get("zone", "")).strip()
        table["chair"] = bool(entry.get("chair"))
        table["combos"] = []
    for group in sorted(group_set):
        for table_id in group:
            _find_table(state, table_id)["combos"].append(list(group))
    _event(state, "configure", f"保存 {len(entries)} 张桌、{len(group_set)} 组合桌关系")
    return state, f"已保存 {len(entries)} 张桌、{len(group_set)} 组合桌关系"


def summary(state: dict[str, Any]) -> str:
    return f"{len(free_tables(state))} 张空桌 · {len(occupied_tables(state))} 张占用 · {len(waiting(state))} 组候位"


__all__ = ["BoardError", "seed_state", "waiting", "next_party", "free_tables", "occupied_tables",
           "party_for_table", "available_options", "register", "seat", "skip", "clear_table", "configure_tables",
           "summary", "now_iso"]
