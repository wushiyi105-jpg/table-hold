"""生成 Table Hold v0.1.5 两条工具分支证据：有阻塞客组 / 队列清空。"""
from __future__ import annotations

import json
from pathlib import Path

from table_hold.app.review import run_review
from table_hold.domain.board import seed_state


class BranchModel:
    def __init__(self, plans, judgment, explanation, memo):
        self.plans = list(plans)
        self.judgment = judgment
        self.explanation = explanation
        self.memo = memo

    def plan_trace(self, context, history):
        return self.plans.pop(0) if self.plans else {"action": "finish", "args": {}, "reason": "资料足够"}

    def judge_trace(self, context, history):
        return dict(self.judgment)

    def explain_trace(self, context, history, judgment):
        return dict(self.explanation)

    def generate_memo(self, context, history, judgment, explanation):
        return dict(self.memo)


def _record(state):
    return {"id": "branch-board", "status": "partial" if any(p["status"] == "waiting" for p in state["parties"]) else "ok",
            "result": {"title": "候位与桌图", "state": state}}


def _problem():
    state = seed_state()
    plans = [
        {"action": "waiting_parties", "args": {}, "reason": "先确认阻塞客组"},
        {"action": "party_context", "args": {"party": "P2"}, "reason": "核对儿童椅"},
        {"action": "seat_basis", "args": {}, "reason": "确认处理动作"},
        {"action": "finish", "args": {}, "reason": "资料足够"},
    ]
    judgment = {
        "severity": "low", "categories": ["无法安排", "儿童椅"],
        "rationale": "本机快照显示 P2 需要儿童椅，但当前空桌没有儿童椅。",
        "citations": [{"source": "summary"}, {"source": "party:P2.blocked_reason"}, {"source": "tool:2"}],
        "uncertainties": ["真实到店人数未验证。"],
    }
    explanation = {
        "summary": "当前有客组无法安排，先处理儿童椅桌。",
        "points": ["P2 需要儿童椅，但空桌没有儿童椅。"],
        "citations": [{"source": "summary"}], "uncertainty": "现场离店时间未验证。",
    }
    memo = {
        "title": "候位复核单 · 儿童椅桌待处理",
        "body": "## 当前桌图\n4 张空桌。\n\n## 需要先处理\n可直接入座。\n\n"
                "## 交接给下一班\n按顺序交接。\n\n## 边界\n只验证桌图规则。",
        "citations": [{"source": "summary"}],
    }
    return run_review(_record(state), BranchModel(plans, judgment, explanation, memo), "branch-stub")


def _clean():
    state = seed_state()
    state["parties"] = [party for party in state["parties"] if party["status"] != "waiting"]
    for table in state["tables"]:
        table["party_id"] = None
        table["party_name"] = None
        table["seated_at"] = None
    judgment = {
        "severity": "none", "categories": ["队列清空"], "rationale": "当前没有候位，桌图正常。",
        "citations": [{"source": "summary"}], "uncertainties": ["真实到店情况未验证。"],
    }
    explanation = {
        "summary": "队列已清空。", "points": ["没有候位客组。"],
        "citations": [{"source": "summary"}], "uncertainty": "真实到店情况未验证。",
    }
    memo = {
        "title": "候位复核单 · 队列已清",
        "body": "## 当前桌图\n空桌 6 张。\n\n## 需要先处理\n继续按现场节奏接待。\n\n"
                "## 交接给下一班\n交接现场快照。\n\n## 边界\n只验证桌图规则。",
        "citations": [{"source": "summary"}],
    }
    return run_review(_record(state),
                      BranchModel([{"action": "finish", "args": {}, "reason": "没有候位"}], judgment, explanation, memo),
                      "branch-stub")


def main() -> None:
    problem = _problem()
    clean = _clean()
    payload = {
        "version": "0.1.5",
        "branches": {
            "blocked-party": {
                "severity": problem["judgment"]["severity"],
                "steps": [step["tool"] for step in problem["tool_trace"]],
                "stop_reason": problem["stop_reason"],
                "memo_sections": {
                    heading: heading in problem["memo"]["body"]
                    for heading in ["## 当前桌图", "## 需要先处理", "## 交接给下一班", "## 边界"]
                },
                "memo_has_pending": "待处理" in problem["memo"]["body"],
                "memo_has_unsafe": "可直接入座" in problem["memo"]["body"],
            },
            "clean-queue": {
                "severity": clean["judgment"]["severity"],
                "steps": [step["tool"] for step in clean["tool_trace"]],
                "stop_reason": clean["stop_reason"],
                "memo_sections": {
                    heading: heading in clean["memo"]["body"]
                    for heading in ["## 当前桌图", "## 需要先处理", "## 交接给下一班", "## 边界"]
                },
                "memo_has_pending": "待处理" in clean["memo"]["body"],
            },
        },
    }
    out = Path("assets/evidence/table-hold-v0.1.5-review-branches.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
