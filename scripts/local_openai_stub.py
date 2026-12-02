"""本地 OpenAI 兼容桩，只用于 table-hold v0.1.5 截图与分支证据，不是真实模型。

启动：python scripts/local_openai_stub.py --port 8765
"""
from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any


def _plan(payload: dict[str, Any]) -> dict[str, Any]:
    user = json.loads(payload["messages"][-1]["content"])
    context = user.get("context") or {}
    history = user.get("history") or []
    used = [item.get("tool") for item in history]
    counts = context.get("counts") or {}
    last_result = (history[-1].get("result") if history else {}) or {}
    blocked = last_result.get("blocked_ids") or context.get("blocked_ids") or []
    if counts.get("blocked") and "waiting_parties" not in used:
        return {"action": "waiting_parties", "args": {}, "reason": "先确认哪些客组没有合规桌位"}
    if blocked and "party_context" not in used:
        return {"action": "party_context", "args": {"party": blocked[0]}, "reason": "核对阻塞客组"}
    if "seat_basis" not in used:
        return {"action": "seat_basis", "args": {}, "reason": "确认人工处理动作"}
    return {"action": "finish", "args": {}, "reason": "资料足够"}


def _judge(payload: dict[str, Any]) -> dict[str, Any]:
    user = json.loads(payload["messages"][-1]["content"])
    context = user.get("context") or {}
    counts = context.get("counts") or {}
    blocked = context.get("blocked_ids") or []
    if counts.get("blocked"):
        rationale = (
            f"本机快照：{counts.get('free', 0)} 张空桌、{counts.get('occupied', 0)} 张占用、"
            f"{counts.get('waiting', 0)} 组候位；{counts.get('blocked', 0)} 组没有合规桌位，不能直接安排。"
        )
        citations = [
            {"source": "summary"},
            {"source": f"party:{blocked[0]}.blocked_reason" if blocked else "summary"},
            {"source": "tool:2"},
        ]
        severity = "low"
        categories = ["无法安排", "儿童椅", "候位"]
    else:
        rationale = (
            f"本机快照：{counts.get('free', 0)} 张空桌、{counts.get('waiting', 0)} 组候位；"
            "没有阻塞客组，仍需店员确认后入座。"
        )
        citations = [{"source": "summary"}, {"source": "tool:2"}]
        severity = "low"
        categories = ["队列正常"]
    return {
        "severity": severity,
        "categories": categories,
        "rationale": rationale,
        "citations": citations,
        "uncertainties": ["真实到店人数、儿童椅数量和客人离店时间未验证。"],
    }


def _explain(payload: dict[str, Any]) -> dict[str, Any]:
    user = json.loads(payload["messages"][-1]["content"])
    context = user.get("context") or {}
    counts = context.get("counts") or {}
    if counts.get("blocked"):
        summary = "当前有客组无法安排，先处理儿童椅桌或清台，再按顺序叫号。"
        points = [
            f"{counts.get('blocked', 0)} 组没有合规桌位。",
            "检查儿童椅桌是否被占用；必要时清台、换桌或等位。",
            "等待时间只代表当前快照，不能代表客人真实离店时间。",
        ]
    else:
        summary = "当前候位都有可选桌位，按到店顺序人工确认。"
        points = ["没有阻塞客组。", "核对儿童椅、合桌关系和桌位占用后再入座。"]
    return {
        "summary": summary,
        "points": points,
        "citations": [{"source": "summary"}],
        "uncertainty": "真实到店人数、儿童椅数量和现场沟通未验证。",
    }


def _memo(payload: dict[str, Any]) -> dict[str, Any]:
    user = json.loads(payload["messages"][-1]["content"])
    context = user.get("context") or {}
    counts = context.get("counts") or {}
    blocked = context.get("blocked_ids") or []
    if counts.get("blocked"):
        body = (
            f"## 当前桌图\n{counts.get('free', 0)} 张空桌、{counts.get('occupied', 0)} 张占用、"
            f"{counts.get('waiting', 0)} 组候位；{counts.get('blocked', 0)} 组暂无合规桌位，"
            f"最长等待 {counts.get('longest_wait', 0)} 分钟。\n\n"
            f"## 需要先处理\n{'、'.join(blocked)} 需要先处理：核对儿童椅桌、清台或等位；待处理，不能直接安排。\n\n"
            "## 交接给下一班\n交接现场快照 CSV/Markdown、候位顺序、阻塞客组和桌位占用；任何入座仍需店员确认。\n\n"
            "## 边界\n本次只验证桌图规则和本机快照，没有验证真实到店人数、儿童椅数量、后厨速度或客人离店时间。"
        )
        title = "候位复核单 · 儿童椅桌待处理"
    else:
        body = (
            f"## 当前桌图\n{counts.get('free', 0)} 张空桌、{counts.get('occupied', 0)} 张占用、"
            f"{counts.get('waiting', 0)} 组候位；没有阻塞客组。\n\n"
            "## 需要先处理\n按到店顺序人工确认，核对儿童椅和合桌关系。\n\n"
            "## 交接给下一班\n交接现场快照和候位顺序；任何入座仍需店员确认。\n\n"
            "## 边界\n本次只验证桌图规则和本机快照，没有验证真实现场。"
        )
        title = "候位复核单 · 队列正常"
    return {"title": title, "body": body, "citations": [{"source": "summary"}]}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"ok":true}')

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length) or b"{}")
        messages = payload.get("messages") or []
        system = messages[0].get("content", "") if messages else ""
        if "只读复核规划器" in system:
            content = _plan(payload)
        elif "复核判断器" in system:
            content = _judge(payload)
        elif "解释器" in system:
            content = _explain(payload)
        elif "复核单生成器" in system:
            content = _memo(payload)
        else:
            content = {"ok": True}
        body = json.dumps({"choices": [{"message": {"content": json.dumps(content, ensure_ascii=False)}}]},
                          ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args: Any) -> None:
        return


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
