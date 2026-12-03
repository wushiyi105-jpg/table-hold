from fastapi.testclient import TestClient

from table_hold.app import review
from table_hold.domain.board import seed_state
from table_hold.iface import web
from table_hold.iface.settings_store import SettingsStore


def _fp() -> str:
    from table_hold.iface import web
    return web.review_task.config_fingerprint(web.settings_store.ai_config() or {})


class ReviewModel:
    def __init__(self, plans, judgment=None, explanation=None, memo=None):
        self.plans = list(plans)
        self.judgment = judgment or {
            "severity": "low",
            "categories": ["候位"],
            "rationale": "本机快照显示仍有候位，需要人工确认。",
            "citations": [{"source": "summary"}, {"source": "party:P2.blocked_reason"}],
            "uncertainties": ["真实到店人数未验证。"],
        }
        self.explanation = explanation or {
            "summary": "仍有客组无法安排，先处理儿童椅桌。",
            "points": ["P2 需要儿童椅，但当前空桌没有儿童椅。"],
            "citations": [{"source": "summary"}],
            "uncertainty": "现场离店时间未验证。",
        }
        self.memo = memo or {
            "title": "候位复核单 · 儿童椅桌待处理",
            "body": (
                "## 当前桌图\n已排。\n\n"
                "## 需要先处理\n可直接入座。\n\n"
                "## 交接给下一班\n按候位顺序交接。\n\n"
                "## 边界\n只验证桌图规则。"
            ),
            "citations": [{"source": "summary"}],
        }

    def propose_fields(self, text: str):
        return {"fields": {}}

    def plan_trace(self, context, history):
        return self.plans.pop(0) if self.plans else {"action": "finish", "args": {}, "reason": "资料足够"}

    def judge_trace(self, context, history):
        return dict(self.judgment)

    def explain_trace(self, context, history, judgment):
        return dict(self.explanation)

    def generate_memo(self, context, history, judgment, explanation):
        return dict(self.memo)

    def test_connection(self):
        return None


class FailingReviewModel(ReviewModel):
    def plan_trace(self, context, history):
        from table_hold.ports.model_client import ModelError

        raise ModelError("timeout", "模型请求超过 20 秒")


def _record(state, record_id="board-review-1"):
    from table_hold.app.service import build_result

    result = build_result(state, "复核快照")
    return {
        "id": record_id,
        "status": "partial" if any(p["status"] == "waiting" for p in state["parties"]) else "ok",
        "result": result,
    }


def test_build_context_recomputes_seed_blocked_party():
    context = review.build_context(_record(seed_state()))
    assert context["counts"] == {
        "free": 4,
        "occupied": 2,
        "waiting": 4,
        "blocked": 1,
        "need_chair_waiting": 1,
        "long_wait": 0,
        "longest_wait": 18,
        "next_party_id": "P1",
    }
    blocked = [party for party in context["parties"] if party["status"] == "blocked"]
    assert blocked[0]["id"] == "P2"
    assert "儿童椅" in blocked[0]["blocked_reason"]
    assert "name" not in blocked[0]
    assert "note" not in blocked[0]


def test_execute_tool_is_allowlisted_and_does_not_read_arbitrary_records():
    context = review.build_context(_record(seed_state()))
    assert review.execute_tool("party_context", {"party": "P2"}, context)["status"] == "blocked"
    assert review.execute_tool("table_context", {"table": "T3"}, context)["status"] == "occupied"
    for name, args in [
        ("party_context", {"party": "P99"}),
        ("table_context", {"table": "T99"}),
        ("party_context", {"party": "P1", "path": "data/table.db"}),
        ("waiting_parties", {"sql": "select 1"}),
        ("unknown_tool", {}),
    ]:
        try:
            review.execute_tool(name, args, context)
        except review.ReviewError:
            pass
        else:
            raise AssertionError(f"{name} should be rejected")


def test_run_review_problem_branch_uses_five_steps_and_forces_high():
    model = ReviewModel(
        [
            {"action": "waiting_parties", "args": {}, "reason": "先看阻塞客组"},
            {"action": "party_context", "args": {"party": "P2"}, "reason": "核对儿童椅"},
            {"action": "seat_basis", "args": {}, "reason": "确认处理动作"},
            {"action": "finish", "args": {}, "reason": "资料足够"},
        ]
    )
    result = review.run_review(_record(seed_state()), model, "fake-model")
    assert result["judgment"]["severity"] == "high"
    assert result["severity_label"] == "不可直接安排"
    assert [step["tool"] for step in result["tool_trace"]] == [
        "board_context",
        "waiting_parties",
        "party_context",
        "seat_basis",
        "finish",
    ]
    assert result["stop_reason"] == "finished"
    assert "待处理" in result["memo"]["body"]
    assert "可直接入座" not in result["memo"]["body"]
    assert "当前桌图" in result["memo"]["body"]
    assert "P2" in result["memo"]["body"]


def test_run_review_clean_branch_uses_two_steps():
    state = seed_state()
    state["parties"] = [party for party in state["parties"] if party["status"] != "waiting"]
    for table in state["tables"]:
        table["party_id"] = None
        table["party_name"] = None
        table["seated_at"] = None
    model = ReviewModel(
        [{"action": "finish", "args": {}, "reason": "没有候位"}],
        judgment={
            "severity": "none",
            "categories": ["队列清空"],
            "rationale": "当前没有候位，桌图正常。",
            "citations": [{"source": "summary"}],
            "uncertainties": ["真实到店情况未验证。"],
        },
        explanation={
            "summary": "队列已清空。",
            "points": ["没有候位客组。"],
            "citations": [{"source": "summary"}],
            "uncertainty": "真实到店情况未验证。",
        },
        memo={
            "title": "候位复核单 · 队列已清",
            "body": (
                "## 当前桌图\n空桌 6 张。\n\n"
                "## 需要先处理\n继续按现场节奏接待。\n\n"
                "## 交接给下一班\n交接现场快照。\n\n"
                "## 边界\n只验证桌图规则。"
            ),
            "citations": [{"source": "summary"}],
        },
    )
    result = review.run_review(_record(state), model, "fake-model")
    assert result["judgment"]["severity"] == "none"
    assert len(result["tool_trace"]) == 2
    assert result["tool_trace"][1]["tool"] == "finish"
    assert "待处理" not in result["memo"]["body"]


def test_review_web_confirm_save_conflict_and_export(tmp_path, monkeypatch):
    store = SettingsStore(tmp_path / "settings.json")
    store.save_ai("https://example.com/v1", "fake-model", "sk-test-1234")
    monkeypatch.setattr(web, "settings_store", store)
    record = _record(seed_state())
    web.store.save("table-board", "partial", {}, record["result"], record["id"])
    monkeypatch.setattr(
        web,
        "build_model_client",
        lambda config: ReviewModel(
            [
                {"action": "waiting_parties", "args": {}, "reason": "先看阻塞客组"},
                {"action": "party_context", "args": {"party": "P2"}, "reason": "核对儿童椅"},
                {"action": "seat_basis", "args": {}, "reason": "确认处理动作"},
                {"action": "finish", "args": {}, "reason": "资料足够"},
            ]
        ),
    )
    client = TestClient(web.app)
    consent = client.get(f"/app/review?record={record['id']}")
    assert consent.status_code == 200
    assert "先确认" in consent.text
    assert "不会发送" in consent.text

    not_confirmed = client.post("/app/review", data={"record_id": record["id"]})
    assert not_confirmed.status_code == 400
    assert "没有确认发送范围" in not_confirmed.text

    started = client.post(
        "/app/review", data={"record_id": record["id"], "confirm_send": "yes", "config_fingerprint": _fp()}, follow_redirects=False
    )
    assert started.status_code == 303
    assert started.headers["location"].startswith("/app/reviews/review-")
    review_id = started.headers["location"].split("?", 1)[0].rsplit("/", 1)[-1]
    detail = client.get(f"/app/reviews/{review_id}?created=1")
    assert detail.status_code == 200
    assert "候位复核" in detail.text
    assert "不可直接安排" in detail.text
    assert "5 步" in detail.text
    assert "P2" in detail.text

    saved = client.post(
        f"/app/reviews/{review_id}/memo",
        data={
            "expected_revision": "1",
            "memo_title": "交接班复核单",
            "memo_body": "## 当前桌图\n4 张空桌。\n\n## 需要先处理\nP2 等儿童椅桌。\n\n## 交接给下一班\n按顺序交接。\n\n## 边界\n只验证桌图规则。",
        },
        follow_redirects=False,
    )
    assert saved.status_code == 303
    saved_page = client.get(f"/app/reviews/{review_id}?saved=1")
    assert "复核单已保存" in saved_page.text
    assert "revision 2" in saved_page.text

    incomplete = client.post(
        f"/app/reviews/{review_id}/memo",
        data={
            "expected_revision": "2",
            "memo_title": "缺段复核单",
            "memo_body": "## 当前桌图\n只有一段。",
        },
        follow_redirects=False,
    )
    assert incomplete.status_code == 400
    assert "复核单缺少段落" in incomplete.text
    assert "revision 2" in client.get(f"/app/reviews/{review_id}").text

    old = client.post(
        f"/app/reviews/{review_id}/memo",
        data={
            "expected_revision": "1",
            "memo_title": "旧页面这次编辑不能丢",
            "memo_body": "## 当前桌图\n旧页面正文。",
        },
        follow_redirects=False,
    )
    assert old.status_code == 409
    assert "旧页面这次编辑不能丢" in old.text
    assert "当前版本：2" in old.text

    exported = client.get(f"/app/reviews/{review_id}/export.md")
    assert exported.status_code == 200
    assert "候位交接单" in exported.text
    assert "P2" in exported.text


def test_review_model_failure_keeps_consent_page(tmp_path, monkeypatch):
    store = SettingsStore(tmp_path / "settings.json")
    store.save_ai("https://example.com/v1", "fake-model", "sk-test-1234")
    monkeypatch.setattr(web, "settings_store", store)
    record = _record(seed_state(), "board-review-fail")
    web.store.save("table-board", "partial", {}, record["result"], record["id"])
    monkeypatch.setattr(web, "build_model_client", lambda config: FailingReviewModel([]))
    client = TestClient(web.app)
    response = client.post("/app/review", data={"record_id": record["id"], "confirm_send": "yes", "config_fingerprint": _fp()})
    assert response.status_code == 200
    assert "模型请求超过 20 秒" in response.text
    assert "复核已暂停" in response.text


class FeedbackModel(ReviewModel):
    """同一张桌图里按上一步工具的真实返回值改选动作。"""

    def __init__(self) -> None:
        super().__init__([])

    def plan_trace(self, context, history):
        last = history[-1]
        if last["tool"] == "board_context":
            return {"action": "waiting_parties", "args": {}, "reason": "先读候位清单"}
        if last["tool"] == "waiting_parties":
            if last.get("error"):
                return {"action": "finish", "args": {}, "reason": "候位清单读取失败，停止并请人工确认"}
            blocked = last.get("result", {}).get("blocked_ids") or []
            if blocked:
                return {"action": "party_context", "args": {"party": blocked[0]}, "reason": "读到阻塞客组，核对第一组"}
            return {"action": "seat_basis", "args": {}, "reason": "工具返回无阻塞，改看安排依据"}
        return {"action": "finish", "args": {}, "reason": "资料足够"}


def test_same_planner_branches_on_controlled_tool_result(monkeypatch):
    record = _record(seed_state())
    real = review.execute_tool
    mode = {"value": "dirty"}

    def controlled(name, args, context):
        if name == "waiting_parties":
            if mode["value"] == "error":
                raise review.ReviewError("候位清单暂时不可读")
            if mode["value"] == "clean":
                return {
                    "parties": [],
                    "count": 0,
                    "blocked_count": 0,
                    "blocked_ids": [],
                    "next_party_id": "",
                    "summary": "没有候位客组。",
                }
        return real(name, args, context)

    monkeypatch.setattr(review, "execute_tool", controlled)
    model = FeedbackModel()

    dirty = review.run_review(record, model, "fake-model")
    assert dirty["tool_trace"][1]["tool"] == "waiting_parties"
    assert dirty["tool_trace"][2]["tool"] == "party_context"
    assert dirty["tool_trace"][2]["args"]["party"] == dirty["tool_trace"][1]["result"]["blocked_ids"][0]

    mode["value"] = "clean"
    clean = review.run_review(record, model, "fake-model")
    assert clean["tool_trace"][1]["result"]["blocked_ids"] == []
    assert clean["tool_trace"][2]["tool"] == "seat_basis"

    mode["value"] = "error"
    failed = review.run_review(record, model, "fake-model")
    assert "不可读" in failed["tool_trace"][1]["error"]
    assert failed["tool_trace"][2]["tool"] == "finish"
    assert "读取失败" in failed["tool_trace"][2]["summary"]
