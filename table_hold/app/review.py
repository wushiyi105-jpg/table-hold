"""AI 候位复核：判断当前桌图能否继续接客、解释卡点、生成交接单，并用只读工具做有限规划。

模型只读取本机从现场快照重算出的桌位、候位和可选桌位；不自动入座、不清台、
不改桌位配置。客组姓名、迎宾备注、Key 和设置文件不发送给模型。
"""

from __future__ import annotations

import copy
import json
from datetime import datetime, timezone
from typing import Any, Callable, Literal

from pydantic import BaseModel, Field, ValidationError

from table_hold.domain import board as rules
from table_hold.ports.model_client import ModelClient, ModelError

MAX_STEPS = 5
MAX_TEXT = 6000
LIMITS = (
    "只依据本机现场快照和桌位规则；不验证真实到店人数、儿童椅数量、后厨出菜速度、客人实际离店时间、员工排班或现场沟通。"
)
ALLOWED_TOOLS = {
    "board_context": "读取当前桌图摘要、空桌/占用/候位计数和无法安排数量；无参数。",
    "waiting_parties": "读取候位队列的人数、等待分钟、儿童椅需求和可选桌位；无参数。",
    "party_context": "读取一个候位客组；参数只能是本次队列里的 party。",
    "table_context": "读取一张桌的座位、儿童椅、区域、占用和合桌关系；参数只能是本次桌图里的 table。",
    "seat_basis": "读取安排规则、阻塞客组和下一步人工动作；无参数。",
    "finish": "资料足够时结束规划；无参数。",
}
PARTY_FIELDS = {"size", "wait_minutes", "need_chair", "status", "option_count", "option_labels", "blocked_reason"}
TABLE_FIELDS = {"seats", "chair", "zone", "status", "party_id", "combo"}


class ReviewError(ValueError):
    """用户可读的复核失败；页面保留现场并给重试入口。"""


class Citation(BaseModel):
    source: str = Field(default="", max_length=120)
    label: str = Field(default="", max_length=160)
    value: str = Field(default="", max_length=240)


class Judgment(BaseModel):
    severity: Literal["none", "low", "medium", "high"]
    categories: list[str] = Field(default_factory=list, max_length=8)
    rationale: str = Field(min_length=1, max_length=2000)
    citations: list[Citation] = Field(default_factory=list, max_length=12)
    uncertainties: list[str] = Field(default_factory=list, max_length=8)


class Explanation(BaseModel):
    summary: str = Field(min_length=1, max_length=2000)
    points: list[str] = Field(default_factory=list, max_length=8)
    citations: list[Citation] = Field(default_factory=list, max_length=12)
    uncertainty: str = Field(default="", max_length=600)


class Memo(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    body: str = Field(min_length=1, max_length=MAX_TEXT)
    citations: list[Citation] = Field(default_factory=list, max_length=12)


class PlanDecision(BaseModel):
    action: str = Field(min_length=1, max_length=40)
    args: dict[str, Any] = Field(default_factory=dict)
    reason: str = Field(default="", max_length=600)


def _num(value: Any, default: int | float = 0) -> int | float:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return value
    try:
        return float(value or default)
    except (TypeError, ValueError):
        return default


def _text(value: Any, limit: int = 240) -> str:
    return str(value if value is not None else "")[:limit]


def _bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).lower() in {"1", "true", "yes", "on"}


def _parse_time(value: Any) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(str(value))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=datetime.now().astimezone().tzinfo)
        return parsed
    except (TypeError, ValueError):
        return None


def _wait_minutes(party: dict[str, Any]) -> int:
    arrived = _parse_time(party.get("arrived_at"))
    if arrived is None:
        return 0
    try:
        delta = (datetime.now().astimezone() - arrived.astimezone()).total_seconds() / 60
        return max(0, int(delta))
    except (ValueError, TypeError):
        return 0


def _public_context(context: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in context.items() if not key.startswith("_")}


def _blocked_reason(state: dict[str, Any], party: dict[str, Any]) -> str:
    free = rules.free_tables(state)
    if not free:
        return "没有空桌"
    size = int(party["size"])
    capacities: list[int] = [int(table["seats"]) for table in free]
    for table in free:
        for group in table.get("combos", []):
            members: list[dict[str, Any]] = []
            complete = True
            for table_id in group:
                member = next((item for item in state["tables"] if item["id"] == table_id), None)
                if member is None or member.get("party_id") is not None:
                    complete = False
                    break
                members.append(member)
            if not complete:
                continue
            capacities.append(sum(int(member["seats"]) for member in members))
    if max(capacities, default=0) < size:
        return "没有容量足够的空桌或合桌"
    if _bool(party.get("need_chair")) and not any(_bool(table.get("chair")) for table in free):
        return "没有空余儿童椅桌"
    return "空桌或合桌组合不满足容量、占用条件"


def _party_rows(state: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for party in rules.waiting(state):
        options = rules.available_options(state, party)
        labels = [str(option.get("label", "")) for option in options if option.get("label")]
        row = {
            "id": _text(party.get("id"), 40),
            "size": int(_num(party.get("size"))),
            "wait_minutes": _wait_minutes(party),
            "need_chair": _bool(party.get("need_chair")),
            "status": "fit" if options else "blocked",
            "option_count": len(options),
            "option_labels": labels,
            "blocked_reason": "" if options else _blocked_reason(state, party),
        }
        rows.append(row)
    return rows


def _table_rows(state: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for table in state.get("tables", []):
        combo = []
        groups = table.get("combos") or []
        if groups:
            combo = [str(item) for item in groups[0]]
        rows.append(
            {
                "id": _text(table.get("id"), 40),
                "seats": int(_num(table.get("seats"))),
                "chair": _bool(table.get("chair")),
                "zone": _text(table.get("zone"), 60),
                "status": "occupied" if table.get("party_id") else "free",
                "party_id": _text(table.get("party_id"), 40),
                "combo": combo,
            }
        )
    return rows


def build_context(record: dict[str, Any]) -> dict[str, Any]:
    """以现场快照重建桌图；计数和可选桌位由领域层重新计算。"""
    result = record.get("result") or {}
    state = result.get("state")
    if (
        not isinstance(state, dict)
        or not isinstance(state.get("tables"), list)
        or not isinstance(state.get("parties"), list)
    ):
        raise ReviewError("这张现场快照缺少桌位或候位数据，先刷新工作台再复核。")
    state = copy.deepcopy(state)
    try:
        waiting = rules.waiting(state)
        tables = _table_rows(state)
        parties = _party_rows(state)
    except (KeyError, TypeError, ValueError) as exc:
        raise ReviewError(f"现场快照不完整，先刷新工作台：{exc}") from exc
    counts = {
        "free": len(rules.free_tables(state)),
        "occupied": len(rules.occupied_tables(state)),
        "waiting": len(waiting),
        "blocked": sum(1 for party in parties if party["status"] == "blocked"),
        "need_chair_waiting": sum(1 for party in parties if party["need_chair"]),
        "long_wait": sum(1 for party in parties if party["wait_minutes"] >= 30),
        "longest_wait": max((party["wait_minutes"] for party in parties), default=0),
        "next_party_id": _text(waiting[0]["id"]) if waiting else "",
    }
    summary = f"{counts['free']} 张空桌 · {counts['occupied']} 张占用 · {counts['waiting']} 组候位" + (
        f"；{counts['blocked']} 组暂无合规桌位" if counts["blocked"] else ""
    )
    metrics = [
        {"label": "空桌", "value": str(counts["free"]), "tone": "good" if counts["free"] else "bad"},
        {"label": "占用", "value": str(counts["occupied"]), "tone": "bad" if counts["occupied"] else ""},
        {"label": "候位", "value": str(counts["waiting"]), "tone": "bad" if counts["waiting"] else "good"},
        {"label": "无法安排", "value": str(counts["blocked"]), "tone": "bad" if counts["blocked"] else "good"},
    ]
    return {
        "record_id": _text(record.get("id"), 40),
        "title": _text(result.get("title", "候位与桌图"), 160),
        "summary": summary,
        "status": _text(record.get("status") or result.get("status"), 20),
        "status_label": {"ok": "队列已清", "partial": "仍有候位"}.get(
            _text(record.get("status") or result.get("status"), 20), _text(record.get("status"), 20)
        ),
        "counts": counts,
        "metrics": metrics,
        "tables": tables,
        "parties": parties,
        "source": {
            "record_id": _text(record.get("id"), 40),
            "created_at": _text(record.get("created_at"), 40),
        },
        "allowed_tools": ALLOWED_TOOLS,
        "limits": LIMITS,
        "_parties": parties,
        "_tables": tables,
    }


def _tool_board_context(context: dict[str, Any]) -> dict[str, Any]:
    counts = context["counts"]
    return {
        "title": context["title"],
        "summary": context["summary"],
        "status": context["status"],
        "status_label": context["status_label"],
        "metrics": context["metrics"],
        "counts": counts,
        "free_tables": [table["id"] for table in context["_tables"] if table["status"] == "free"],
        "waiting_ids": [party["id"] for party in context["_parties"]],
        "blocked_ids": [party["id"] for party in context["_parties"] if party["status"] == "blocked"],
        "quick_summary": (
            f"{counts['free']} 张空桌，{counts['occupied']} 张占用，{counts['waiting']} 组候位；"
            f"{counts['blocked']} 组暂无合规桌位，最长等待 {counts['longest_wait']} 分钟。"
        ),
    }


def _tool_waiting_parties(context: dict[str, Any]) -> dict[str, Any]:
    rows = context["_parties"]
    blocked = [party for party in rows if party["status"] == "blocked"]
    return {
        "parties": rows,
        "count": len(rows),
        "blocked_count": len(blocked),
        "blocked_ids": [party["id"] for party in blocked],
        "next_party_id": context["counts"]["next_party_id"],
        "summary": (
            f"{len(rows)} 组候位，{len(blocked)} 组暂无合规桌位；"
            + ("先看 " + "、".join(party["id"] for party in blocked[:4]) if blocked else "其余客组都有可选桌位。")
        ),
        "limits": LIMITS,
    }


def _tool_party_context(context: dict[str, Any], args: dict[str, Any]) -> dict[str, Any]:
    if set(args) - {"party"}:
        raise ReviewError("party_context 只接受 party 参数")
    party_id = _text(args.get("party"), 40).strip()
    if not party_id:
        raise ReviewError("party_context 需要本次队列里的 party")
    row = next((party for party in context["_parties"] if party["id"] == party_id), None)
    if row is None:
        raise ReviewError("客组不在本次候位队列中，不能读取任意记录")
    return {
        **row,
        "summary": (
            f"{party_id}：{row['size']} 人，已等 {row['wait_minutes']} 分钟"
            + ("，需要儿童椅" if row["need_chair"] else "")
            + (
                "；" + row["blocked_reason"]
                if row["status"] == "blocked"
                else "；可选 " + "、".join(row["option_labels"])
            )
        ),
        "meaning": "人数、等待时间和可选桌位来自本机现场快照与桌位规则，不是模型安排。",
    }


def _tool_table_context(context: dict[str, Any], args: dict[str, Any]) -> dict[str, Any]:
    if set(args) - {"table"}:
        raise ReviewError("table_context 只接受 table 参数")
    table_id = _text(args.get("table"), 40).strip().upper()
    if not table_id:
        raise ReviewError("table_context 需要本次桌图里的 table")
    row = next((table for table in context["_tables"] if table["id"] == table_id), None)
    if row is None:
        raise ReviewError("桌位不在本次桌图中，不能读取任意记录")
    return {
        **row,
        "summary": (
            f"{table_id}：{row['seats']} 座，{row['zone']}，"
            + ("有儿童椅" if row["chair"] else "无儿童椅")
            + ("，已占用 " + row["party_id"] if row["party_id"] else "，当前空桌")
            + ("；合桌 " + "+".join(row["combo"]) if row["combo"] else "")
        ),
        "meaning": "座位、儿童椅、区域和占用来自本机现场快照，不是模型改桌。",
    }


def _tool_seat_basis(context: dict[str, Any]) -> dict[str, Any]:
    counts = context["counts"]
    blocked = [party for party in context["_parties"] if party["status"] == "blocked"]
    actions: list[str] = []
    if blocked:
        first = blocked[0]
        actions.append(f"先处理 {first['id']}：{first['blocked_reason']}；核对清台、儿童椅桌或合桌关系后再人工确认。")
    if counts["long_wait"]:
        actions.append(f"有 {counts['long_wait']} 组等待超过 30 分钟，先安抚并说明预计安排。")
    if counts["waiting"]:
        actions.append("按到店顺序人工确认下一组；系统只给可选桌位，不自动入座。")
    if not actions:
        actions.append("队列已清空，继续按现场节奏接待新客。")
    next_party = next((party for party in context["_parties"] if party["id"] == counts["next_party_id"]), None)
    return {
        "counts": counts,
        "rules": (
            "容量不足不能入座；需要儿童椅时必须有儿童椅桌；多桌合桌必须已在桌位配置中；"
            "占用桌不能重复安排；最终必须由店员按键确认。"
        ),
        "can_seat_next": bool(next_party and next_party["status"] == "fit"),
        "next_party": next_party,
        "blocked_parties": blocked,
        "actions": actions,
        "limits": LIMITS,
        "summary": (
            f"{counts['blocked']} 组暂无合规桌位，不能直接安排。"
            if blocked
            else "当前候位都有可选桌位，仍需店员确认后入座。"
        ),
    }


def execute_tool(name: str, args: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    if name not in ALLOWED_TOOLS:
        raise ReviewError(f"未登记的工具：{name}")
    if not isinstance(args, dict):
        raise ReviewError("工具参数必须是对象")
    if name == "finish":
        return {"summary": "规划结束", "finished": True}
    if name not in {"party_context", "table_context"} and args:
        raise ReviewError(f"{name} 不接受参数")
    if name == "board_context":
        return _tool_board_context(context)
    if name == "waiting_parties":
        return _tool_waiting_parties(context)
    if name == "party_context":
        return _tool_party_context(context, args)
    if name == "table_context":
        return _tool_table_context(context, args)
    if name == "seat_basis":
        return _tool_seat_basis(context)
    raise ReviewError(f"未登记的工具：{name}")


def _as_text(value: Any) -> str:
    if isinstance(value, bool):
        return "是" if value else "否"
    if isinstance(value, list):
        return "、".join(str(item) for item in value) if value else "无"
    return str(value)


def _resolve_source(
    context: dict[str, Any],
    history: list[dict[str, Any]],
    source: str,
) -> tuple[str, str] | None:
    source = source.strip()
    if source == "summary":
        return "桌图摘要", context["summary"]
    if source.startswith("metric:"):
        label = source.split(":", 1)[1]
        metric = next((item for item in context["metrics"] if item["label"] == label), None)
        if metric is None:
            return None
        return f"指标 · {label}", metric["value"]
    if source.startswith("party:"):
        rest = source.split(":", 1)[1]
        party_id, _, field = rest.partition(".")
        row = next((item for item in context["_parties"] if item["id"] == party_id), None)
        if row is None:
            return None
        if not field:
            field = "status"
        if field not in PARTY_FIELDS:
            return None
        return f"客组 · {party_id} · {field}", _as_text(row.get(field, ""))
    if source.startswith("table:"):
        rest = source.split(":", 1)[1]
        table_id, _, field = rest.partition(".")
        row = next((item for item in context["_tables"] if item["id"] == table_id), None)
        if row is None:
            return None
        if not field:
            field = "status"
        if field not in TABLE_FIELDS:
            return None
        return f"桌位 · {table_id} · {field}", _as_text(row.get(field, ""))
    if source.startswith("tool:"):
        try:
            step_no = int(source.split(":", 1)[1])
        except ValueError:
            return None
        step = next((item for item in history if int(item.get("step", 0)) == step_no), None)
        if step is None or step.get("error"):
            return None
        return f"工具 {step['tool']} 第 {step_no} 步", str(step.get("summary") or "")[:200]
    return None


def _normalize_citations(
    context: dict[str, Any],
    history: list[dict[str, Any]],
    raw: list[Citation],
) -> tuple[list[dict[str, str]], list[str]]:
    citations: list[dict[str, str]] = []
    dropped: list[str] = []
    seen: set[str] = set()
    for citation in raw:
        source = citation.source.strip()
        if not source or source in seen:
            continue
        resolved = _resolve_source(context, history, source)
        if resolved is None:
            dropped.append(source)
            continue
        label, value = resolved
        citations.append({"source": source, "label": label, "value": value})
        seen.add(source)
    return citations, dropped


SEVERITY_RANK = {"none": 0, "low": 1, "medium": 2, "high": 3}


def _floor(context: dict[str, Any]) -> str:
    counts = context["counts"]
    if counts["blocked"]:
        return "high"
    if counts["longest_wait"] >= 30:
        return "high"
    if counts["longest_wait"] >= 20:
        return "medium"
    if counts["waiting"]:
        return "low"
    return "none"


def _parse_judgment(
    payload: dict[str, Any],
    context: dict[str, Any],
    history: list[dict[str, Any]],
) -> dict[str, Any]:
    try:
        judgment = Judgment.model_validate(payload)
    except ValidationError as exc:
        raise ReviewError(f"模型判断字段不符合约定：{exc.errors()[0].get('msg', '校验失败')}") from None
    citations, dropped = _normalize_citations(context, history, judgment.citations)
    floor = _floor(context)
    severity: str = judgment.severity
    if SEVERITY_RANK[severity] < SEVERITY_RANK[floor]:
        severity = floor
    counts = context["counts"]
    uncertainties = [str(item)[:400] for item in judgment.uncertainties] + [f"来源未定位：{item}" for item in dropped]
    if counts["blocked"]:
        note = f"当前有 {counts['blocked']} 组候位没有合规桌位，不能写成可直接入座。"
        if not any("无法安排" in item or "没有合规" in item or "不能直接" in item for item in uncertainties):
            uncertainties.append(note)
    if not any("真实到店" in item or "现场" in item for item in uncertainties):
        uncertainties.append(LIMITS)
    return {
        "severity": severity,
        "categories": [str(item)[:60] for item in judgment.categories],
        "rationale": judgment.rationale,
        "citations": citations,
        "uncertainties": uncertainties,
    }


def _parse_explanation(
    payload: dict[str, Any],
    context: dict[str, Any],
    history: list[dict[str, Any]],
) -> dict[str, Any]:
    try:
        explanation = Explanation.model_validate(payload)
    except ValidationError as exc:
        raise ReviewError(f"模型解释字段不符合约定：{exc.errors()[0].get('msg', '校验失败')}") from None
    citations, dropped = _normalize_citations(context, history, explanation.citations)
    counts = context["counts"]
    fact = (
        f"领域层结果：{counts['free']} 张空桌、{counts['occupied']} 张占用、"
        f"{counts['waiting']} 组候位；{counts['blocked']} 组没有合规桌位，"
        f"最长等待 {counts['longest_wait']} 分钟。"
    )
    points = [fact] + [str(item)[:500] for item in explanation.points]
    uncertainty = explanation.uncertainty
    if dropped:
        uncertainty = (uncertainty + "；" if uncertainty else "") + f"来源未定位：{', '.join(dropped)}"
    if not uncertainty:
        uncertainty = LIMITS
    return {
        "summary": explanation.summary,
        "points": points,
        "citations": citations,
        "uncertainty": uncertainty,
    }


def _append_block(body: str, text: str) -> str:
    if not text or text in body:
        return body
    room = MAX_TEXT - len(text) - 2
    if room <= 0:
        return text[:MAX_TEXT]
    return (body[:room].rstrip() + "\n\n" + text).strip()


def _replace_section(body: str, heading: str, content: str) -> str:
    """用领域层事实替换模型写的同名段落，避免模型改计数或等待时间。"""
    marker = f"## {heading}"
    lines = body.splitlines()
    out: list[str] = []
    skipping = False
    found = False
    for line in lines:
        if line.strip().startswith("## "):
            if line.strip() == marker:
                out.append(marker)
                out.append(content)
                out.append("")
                skipping = True
                found = True
                continue
            skipping = False
        if not skipping:
            out.append(line)
    if not found:
        out.append("")
        out.append(marker)
        out.append(content)
    return "\n".join(out).strip()


def _ensure_sections(body: str, context: dict[str, Any]) -> str:
    counts = context["counts"]
    facts = (
        f"{counts['free']} 张空桌、{counts['occupied']} 张占用、{counts['waiting']} 组候位；"
        f"{counts['blocked']} 组暂无合规桌位，最长等待 {counts['longest_wait']} 分钟。"
    )
    actions = _tool_seat_basis(context)["actions"]
    body = _replace_section(body, "当前桌图", facts)
    if counts["blocked"]:
        body = _replace_section(body, "需要先处理", "；".join(actions))
    sections = [
        ("需要先处理", "；".join(actions) if actions else "按现场节奏继续接待。"),
        ("交接给下一班", "交接现场快照 CSV/Markdown、候位顺序、阻塞客组和桌位占用情况；任何入座仍需店员确认。"),
        ("边界", LIMITS),
    ]
    for heading, content in sections:
        if f"## {heading}" not in body:
            body = _append_block(body, f"## {heading}\n{content}")
    if counts["blocked"] and "待处理" not in body:
        body = _append_block(body, f"待处理：{counts['blocked']} 组暂无合规桌位。")
    if counts["blocked"] and "可直接入座" in body:
        body = _append_block(body, "更正：当前仍有候位组没有合规桌位，不能写成“能直接入座”。")
    return body[:MAX_TEXT]


def _parse_memo(
    payload: dict[str, Any],
    context: dict[str, Any],
    history: list[dict[str, Any]],
) -> dict[str, Any]:
    try:
        memo = Memo.model_validate(payload)
    except ValidationError as exc:
        raise ReviewError(f"模型生成字段不符合约定：{exc.errors()[0].get('msg', '校验失败')}") from None
    citations, dropped = _normalize_citations(context, history, memo.citations)
    body = _ensure_sections(memo.body.strip(), context)
    if not body:
        raise ReviewError("模型没有生成可保存的候位交接单")
    return {
        "title": memo.title,
        "body": body,
        "citations": citations,
        "dropped_sources": dropped,
        "saved_at": "",
        "edited_at": "",
    }


def run_review(
    record: dict[str, Any], client: ModelClient, model_label: str = "", tool_executor: Callable[..., Any] | None = None
) -> dict[str, Any]:
    tool_call = tool_executor or execute_tool

    context = build_context(record)
    public = _public_context(context)
    first = tool_call("board_context", {}, context)
    history: list[dict[str, Any]] = [
        {
            "step": 1,
            "tool": "board_context",
            "args": {},
            "summary": first["quick_summary"],
            "result": first,
        }
    ]
    stop_reason = "max_steps"
    for step_no in range(2, MAX_STEPS + 1):
        try:
            raw = client.plan_trace(public, history)
            decision = PlanDecision.model_validate(raw)
        except ModelError:
            raise
        except ValidationError:
            stop_reason = "invalid_action"
            break
        if decision.action == "finish":
            stop_reason = "finished"
            history.append(
                {
                    "step": step_no,
                    "tool": "finish",
                    "args": {},
                    "summary": decision.reason or "模型判断资料已足够，结束规划",
                    "result": {},
                }
            )
            break
        key_args = json.dumps(decision.args, ensure_ascii=False, sort_keys=True)
        if any(
            item["tool"] == decision.action
            and json.dumps(item.get("args", {}), ensure_ascii=False, sort_keys=True) == key_args
            for item in history
        ):
            stop_reason = "duplicate_action"
            history.append(
                {
                    "step": step_no,
                    "tool": decision.action,
                    "args": decision.args,
                    "error": "重复调用同一工具和参数，已停止",
                    "summary": "重复动作，已停止",
                }
            )
            break
        try:
            tool_result = tool_call(decision.action, decision.args, context)
        except ReviewError as exc:
            stop_reason = "tool_error"
            history.append(
                {
                    "step": step_no,
                    "tool": decision.action,
                    "args": decision.args,
                    "error": str(exc),
                    "summary": f"工具失败：{exc}",
                }
            )
            continue
        history.append(
            {
                "step": step_no,
                "tool": decision.action,
                "args": decision.args,
                "summary": str(tool_result.get("summary") or "工具返回结果"),
                "result": tool_result,
            }
        )
    judgment = _parse_judgment(client.judge_trace(public, history), context, history)
    explanation = _parse_explanation(client.explain_trace(public, history, judgment), context, history)
    memo = _parse_memo(client.generate_memo(public, history, judgment, explanation), context, history)
    severity_label = {
        "none": "队列正常",
        "low": "可安排",
        "medium": "先核对",
        "high": "不可直接安排",
    }.get(judgment["severity"], judgment["severity"])
    return {
        "mode": "table-hold-review",
        "source_record_id": context["record_id"],
        "source": context["source"],
        "title": f"候位复核 · {context['title']}",
        "status": context["status"],
        "status_label": context["status_label"],
        "revision": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "model_label": model_label,
        "sent_scope": {
            "fields": "桌位号、座位数、儿童椅、区域、占用状态、候位号、人数、等待分钟、儿童椅需求、可选桌位、工具返回",
            "excluded": "客组姓名、迎宾备注、联系方式、模型 Base URL、模型名、Key、设置文件、服务器路径和原始表单对象",
        },
        "judgment": judgment,
        "explanation": explanation,
        "memo": memo,
        "tool_trace": history,
        "stop_reason": stop_reason,
        "severity_label": severity_label,
        "metrics": context["metrics"],
        "counts": context["counts"],
        "summary": f"{severity_label} · {judgment['rationale'][:80]}",
    }


def review_markdown(review: dict[str, Any]) -> str:
    memo = review.get("memo") or {}
    judgment = review.get("judgment") or {}
    explanation = review.get("explanation") or {}
    lines = [
        f"# {memo.get('title', '候位复核单')}",
        "",
        f"- 源快照：{review.get('source_record_id', '')}",
        f"- 判断：{review.get('severity_label', '')}",
        f"- 状态：{review.get('status_label', '')}",
        "",
        "## 判断",
        "",
        str(judgment.get("rationale", "")),
        "",
    ]
    for item in judgment.get("uncertainties", []):
        lines.append(f"- 待核实：{item}")
    lines += ["", "### 判断引用", ""]
    for item in judgment.get("citations", []):
        lines.append(f"- `{item['source']}` · {item['label']}：{item['value']}")
    lines += ["", "## 解释", "", str(explanation.get("summary", "")), ""]
    for item in explanation.get("points", []):
        lines.append(f"- {item}")
    if explanation.get("uncertainty"):
        lines += ["", f"待核实：{explanation['uncertainty']}"]
    lines += ["", "## 工具轨迹", "", "| 步 | 工具 | 返回摘要 | 错误 |", "| --- | --- | --- | --- |"]
    for step in review.get("tool_trace", []):
        lines.append(
            f"| {step.get('step', '')} | `{step.get('tool', '')}` | "
            f"{str(step.get('summary', '')).replace('|', '/')} | {str(step.get('error', '') or '').replace('|', '/')} |"
        )
    lines += ["", "## 候位交接单", "", str(memo.get("body", "")), ""]
    if memo.get("edited_at"):
        lines.append(f"最后编辑：{memo['edited_at']}")
    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "ALLOWED_TOOLS",
    "Citation",
    "Explanation",
    "Judgment",
    "Memo",
    "PlanDecision",
    "ReviewError",
    "build_context",
    "execute_tool",
    "review_markdown",
    "run_review",
]
