"""桌位匹配：容量、儿童椅、合桌与先到先得。"""
from __future__ import annotations

from typing import Any

from ._base import finish, list_section, rows, table_section


def run(fields: dict[str, Any]) -> dict[str, Any]:
    tables = rows(str(fields.get("tables", "")), ("table", "seats", "chair", "combo"), "桌位")
    parties = rows(str(fields.get("parties", "")), ("party", "size", "arrival", "need"), "客组")
    free = {t["table"]: t for t in tables}
    out, waiting = [], []
    for p in sorted(parties, key=lambda r: r["arrival"]):
        size = int(p["size"])
        need_chair = "儿童椅" in p["need"]
        chosen = None
        for t in sorted(free.values(), key=lambda r: int(r["seats"])):
            if int(t["seats"]) >= size and (not need_chair or t["chair"].upper() == "Y"):
                chosen = [t["table"]]
                break
        if not chosen and p["need"].strip() == "":
            for t in sorted(free.values(), key=lambda r: int(r["seats"])):
                parts = t["combo"].split("+") if t["combo"] else []
                if len(parts) > 1 and all(x in free for x in parts) and sum(int(free[x]["seats"]) for x in parts) >= size:
                    chosen = parts
                    break
        if chosen:
            for name in chosen:
                free.pop(name, None)
            out.append([p["party"], size, p["arrival"], p["need"] or "无", "已安排", "+".join(chosen)])
        else:
            waiting.append(f"{p['party']} {size} 人：没有满足硬约束的空桌")
            out.append([p["party"], size, p["arrival"], p["need"] or "无", "候位", "—"])
    status = "partial" if waiting else "ok"
    summary = f"{len(out) - len(waiting)} 组可入座，{len(waiting)} 组继续候位。"
    sections = [table_section("候位与桌位", ["客组", "人数", "到达", "需求", "状态", "桌位"], out),
                list_section("继续候位", waiting or ["全部可安排。"])]
    return finish(status, "候位桌图", summary,
                  [{"label": "客组", "value": str(len(out))}, {"label": "可入座", "value": str(len(out) - len(waiting))},
                   {"label": "候位", "value": str(len(waiting)), "tone": "bad" if waiting else "good"}],
                  sections, "候位安排.csv", ["party", "size", "arrival", "need", "status", "table"], out)
