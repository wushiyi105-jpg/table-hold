"""FastAPI + Jinja 页面装配。"""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.concurrency import run_in_threadpool

from table_hold.adapters.db import init_db, store
from table_hold.adapters.model_api import OpenAICompatibleClient
from table_hold.app import review_task, service
from table_hold.app.assistant import generate_draft
from table_hold.app.review import ReviewError, build_context, review_markdown
from table_hold.app.service import BoardError
from table_hold.iface.config import PRODUCT
from table_hold.iface.settings_store import SettingsError, SettingsStore
from table_hold.ports.model_client import ModelClient, ModelError

ROOT = Path(__file__).resolve().parents[2]
SETTINGS_PATH = ROOT / "data" / "settings.json"
SLUG = PRODUCT.get("slug") or PRODUCT.get("repo") or "table-hold"
KIND = "table-board"
settings_store = SettingsStore(SETTINGS_PATH)
TEMPLATES = Jinja2Templates(directory=str(ROOT / "templates"))
TEMPLATES.env.globals["config_fingerprint"] = (
    lambda: review_task.config_fingerprint(settings_store.ai_config() or {})
)
TEMPLATES.env.globals["current_destination"] = lambda: review_task.destination_label(settings_store.ai_config() or {})
TEMPLATES.env.globals["current_model"] = lambda: (settings_store.ai_config() or {}).get("model", "")
TEMPLATES.env.globals["p"] = PRODUCT
try:
    _dist_version = __import__("importlib.metadata", fromlist=["version"]).version
    PRODUCT["version"] = _dist_version(PRODUCT.get("slug") or PRODUCT["name"].lower())
except Exception:
    pass

app = FastAPI(title=PRODUCT["name"])
app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")
init_db()


def load_settings() -> dict[str, Any]:
    return settings_store.read()


def save_settings(display_name: str, unit: str) -> None:
    settings_store.save_profile(display_name, unit)


def build_model_client(config: dict[str, str]) -> ModelClient:
    return OpenAICompatibleClient(
        config["base_url"],
        config["model"],
        config["api_key"],
        ROOT / "prompts" / f"{SLUG}_extract.md",
    )


def _save_draft(text: str) -> dict[str, Any]:
    config = settings_store.ai_config()
    if config is None:
        raise SettingsError("尚未保存完整的 Base URL、模型名和 Key")
    draft = generate_draft(text, build_model_client(config), PRODUCT["fields"], config["model"])
    draft_id = uuid4().hex[:12]
    store.save("assistant-draft", "draft", draft["fields"], draft, draft_id)
    draft["draft_id"] = draft_id
    return draft


def _render(
    request: Request, selected: str = "", error: str = "", status_code: int = 200, draft: dict[str, Any] | None = None
):
    board = service.view(selected)
    values = (draft or {}).get("fields", {})
    return TEMPLATES.TemplateResponse(
        request,
        "index.html",
        {
            "b": board,
            "selected": selected,
            "error": error,
            "draft": draft,
            "values": values,
            "records": store.list(KIND, 8),
            "notice": (board.get("latest") or {}).get("result", {}).get("summary", ""),
        },
        status_code=status_code,
    )


REVIEW_KIND = "table-hold-review"


def _review_error(code: str, message: str) -> dict[str, str]:
    return {"code": code, "message": message}


def _board_record(record_id: str) -> dict[str, Any] | None:
    rec = store.get(record_id)
    if rec is None or rec["kind"] != KIND or not isinstance(rec["result"].get("state"), dict):
        return None
    return rec


def _latest_board_record() -> dict[str, Any] | None:
    rec = store.latest(KIND)
    if rec is None:
        service.view()
        rec = store.latest(KIND)
    return rec


def _review_page(
    rec: dict[str, Any],
    *,
    memo_title: str | None = None,
    memo_body: str | None = None,
    conflict: bool = False,
    error: dict[str, str] | None = None,
    notice: str = "",
    revision: int | None = None,
) -> dict[str, Any]:
    review = rec["result"]
    memo = dict(review.get("memo") or {})
    if memo_title is not None:
        memo["title"] = memo_title
    if memo_body is not None:
        memo["body"] = memo_body
    return {
        "rec": rec,
        "review": review,
        "memo": memo,
        "revision": revision if revision is not None else int(review.get("revision", 1) or 1),
        "conflict": conflict,
        "error": error,
        "notice": notice,
    }


def _drive_task(state: dict[str, Any], rec: dict[str, Any], config: dict[str, str]) -> dict[str, Any]:
    def save(st: dict[str, Any], expected: int) -> None:
        review_task.save_task(st, expected)

    state = review_task.drive(state, rec, build_model_client(config), config, save)
    if state["status"] == "done" and not state.get("review_id"):
        _save_completed_review(state)
        return state
    expected = int(state["version"])
    state["version"] = expected + 1
    review_task.save_task(state, expected)
    return state


def _save_completed_review(state: dict[str, Any]) -> str:
    if state.get("review_id"):
        return str(state["review_id"])
    review = dict(state.get("result") or {})
    review["revision"] = 1
    review_id = f"review-{state['task_id']}"
    store.save(REVIEW_KIND, "ok", {"table_board_id": state["run_id"], "consent": "yes"}, review, review_id)
    expected = int(state["version"])
    state["version"] = expected + 1
    state["review_id"] = review_id
    review_task.save_task(state, expected)
    return review_id


@app.get("/app/review", response_class=HTMLResponse)
def review_consent(request: Request, record: str = ""):
    rec = _board_record(record) if record else _latest_board_record()
    if rec is None:
        return PlainTextResponse("还没有可复核的桌图；先刷新工作台", status_code=404)
    try:
        board = build_context(rec)
    except ReviewError as exc:
        return PlainTextResponse(str(exc), status_code=422)
    return TEMPLATES.TemplateResponse(
        request,
        "review_consent.html",
        {
            "rec": rec,
            "board": board,
            "ai": settings_store.ai_view(),
            "error": None,
        },
    )


@app.post("/app/review")
async def review_run(request: Request):
    form = await request.form()
    rec = _board_record(str(form.get("record_id") or ""))
    if rec is None:
        return PlainTextResponse("这张桌图不能做 AI 复核；先刷新工作台", status_code=404)
    try:
        board = build_context(rec)
    except ReviewError as exc:
        return PlainTextResponse(str(exc), status_code=422)
    if str(form.get("confirm_send") or "") != "yes":
        return TEMPLATES.TemplateResponse(
            request,
            "review_consent.html",
            {
                "rec": rec,
                "board": board,
                "ai": settings_store.ai_view(),
                "error": _review_error("not_confirmed", "没有确认发送范围；没有向模型发请求。"),
            },
            status_code=400,
        )
    view = settings_store.ai_view()
    if not view["configured"]:
        return TEMPLATES.TemplateResponse(
            request,
            "review_consent.html",
            {
                "rec": rec,
                "board": board,
                "ai": view,
                "error": _review_error("not_configured", "尚未保存完整的模型地址、模型名和 Key；桌图没有变化。"),
            },
            status_code=422,
        )
    try:
        config = settings_store.ai_config()
        if config is None or str(form.get("config_fingerprint") or "") != review_task.config_fingerprint(config):
            return PlainTextResponse("确认页已过期；请重新打开确认页后再发送。", status_code=409)
        if config is None:
            raise ReviewError("模型 Key 无法读取；请重新录入。")
        record_id = str(rec["id"])
        state = review_task.new_task(rec, config, f"review:{record_id}", record_id)
        state, _created = review_task.create_task(state)
        if state["status"] == "done":
            return RedirectResponse(f"/app/reviews/{_save_completed_review(state)}?created=1", status_code=303)
        state = await run_in_threadpool(_drive_task, state, rec, config)
        if state["status"] != "done":
            return RedirectResponse(f"/app/review-tasks/{state['task_id']}", status_code=303)
        return RedirectResponse(f"/app/reviews/{_save_completed_review(state)}?created=1", status_code=303)
    except ModelError as exc:
        return TEMPLATES.TemplateResponse(
            request,
            "review_consent.html",
            {
                "rec": rec,
                "board": board,
                "ai": view,
                "error": _review_error(exc.code, exc.message),
            },
            status_code=422,
        )
    except (ReviewError, SettingsError) as exc:
        return TEMPLATES.TemplateResponse(
            request,
            "review_consent.html",
            {
                "rec": rec,
                "board": board,
                "ai": view,
                "error": _review_error("review_error", str(exc)),
            },
            status_code=422,
        )


@app.get("/app/review-tasks/{task_id}", response_class=HTMLResponse)
def review_task_page(request: Request, task_id: str):
    state = review_task.get_task(task_id)
    if state is None:
        return PlainTextResponse("复核任务不存在", status_code=404)
    return TEMPLATES.TemplateResponse(request, "review_task.html", {"task": state})


@app.post("/app/review-tasks/{task_id}/advance")
def review_task_advance(task_id: str):
    state = review_task.get_task(task_id)
    if state is None:
        return RedirectResponse("/app", status_code=303)
    rec = _board_record(str(state["run_id"]))
    config = settings_store.ai_config()
    if rec is None or config is None:
        return RedirectResponse(f"/app/review-tasks/{task_id}", status_code=303)
    if state["status"] == "done":
        return RedirectResponse(f"/app/reviews/{_save_completed_review(state)}?created=1", status_code=303)
    if state["status"] in ("paused", "failed"):
        try:
            review_task.resume_task(state)
        except review_task.TaskConflict:
            pass
        state = review_task.get_task(task_id) or state
    try:
        state = _drive_task(state, rec, config)
    except review_task.TaskConflict:
        state = review_task.get_task(task_id) or state
    if state["status"] == "done":
        return RedirectResponse(f"/app/reviews/{_save_completed_review(state)}?created=1", status_code=303)
    return RedirectResponse(f"/app/review-tasks/{task_id}", status_code=303)


@app.post("/app/review-tasks/{task_id}/cancel")
def review_task_cancel(task_id: str):
    state = review_task.get_task(task_id)
    if state is not None and state["status"] in ("running", "paused", "failed"):
        try:
            review_task.cancel_task(state, int(state["version"]))
        except review_task.TaskConflict:
            pass
    return RedirectResponse(f"/app/review-tasks/{task_id}", status_code=303)


@app.post("/app/review-tasks/{task_id}/reconfirm")
def review_task_reconfirm(task_id: str, config_fingerprint: str = Form("")):
    state = review_task.get_task(task_id)
    if state is None:
        return RedirectResponse("/app", status_code=303)
    config = settings_store.ai_config()
    if config is None:
        return RedirectResponse(f"/app/review-tasks/{task_id}", status_code=303)
    if state["status"] != "config_changed":
        return RedirectResponse(f"/app/review-tasks/{task_id}", status_code=303)
    if config_fingerprint != review_task.config_fingerprint(config):
        return PlainTextResponse("确认页已过期；请重新打开任务页后再确认。", status_code=409)
    expected = int(state["version"])
    state["version"] = expected + 1
    state["status"] = "running"
    state["config_fingerprint"] = review_task.config_fingerprint(config)
    state["destination"] = review_task.destination_label(config)
    state["model_label"] = config["model"]
    state["deadline_at"] = (datetime.now(timezone.utc) + review_task.TASK_TTL).isoformat()
    state["last_error"] = ""
    review_task.save_task(state, expected)
    return RedirectResponse(f"/app/review-tasks/{task_id}", status_code=303)


@app.post("/app/review-tasks/{task_id}/resume")
def review_task_resume(task_id: str):
    state = review_task.get_task(task_id)
    if state is not None:
        try:
            review_task.resume_task(state)
        except review_task.TaskConflict:
            pass
    return review_task_advance(task_id)


@app.get("/app/reviews/{review_id}", response_class=HTMLResponse)
def review_detail(request: Request, review_id: str):
    rec = store.get(review_id)
    if rec is None or rec["kind"] != REVIEW_KIND:
        return PlainTextResponse("复核记录不存在", status_code=404)
    return TEMPLATES.TemplateResponse(
        request,
        "review.html",
        _review_page(
            rec,
            notice=(
                "模型已完成复核。"
                if request.query_params.get("created") == "1"
                else "复核单已保存。"
                if request.query_params.get("saved") == "1"
                else ""
            ),
        ),
    )


@app.post("/app/reviews/{review_id}/memo")
async def review_memo_save(request: Request, review_id: str):
    rec = store.get(review_id)
    if rec is None or rec["kind"] != REVIEW_KIND:
        return PlainTextResponse("复核记录不存在", status_code=404)
    form = await request.form()
    title = str(form.get("memo_title") or "").strip()
    body = str(form.get("memo_body") or "").strip()
    try:
        expected = int(str(form.get("expected_revision") or "0"))
    except ValueError:
        expected = 0
    review = rec["result"]
    current = int(review.get("revision", 1) or 1)
    if expected != current:
        return TEMPLATES.TemplateResponse(
            request,
            "review.html",
            _review_page(
                rec,
                memo_title=title,
                memo_body=body,
                conflict=True,
                revision=current,
                error=_review_error("revision_conflict", "这个页面已过期；已保留你这次输入，并回填当前版本号。"),
            ),
            status_code=409,
        )
    if not title or not body:
        return TEMPLATES.TemplateResponse(
            request,
            "review.html",
            _review_page(
                rec,
                memo_title=title,
                memo_body=body,
                error=_review_error("empty_memo", "复核单标题和正文都不能为空。"),
            ),
            status_code=400,
        )
    missing = [heading for heading in ("当前桌图", "需要先处理", "交接给下一班", "边界") if f"## {heading}" not in body]
    if missing:
        return TEMPLATES.TemplateResponse(
            request,
            "review.html",
            _review_page(
                rec,
                memo_title=title,
                memo_body=body,
                error=_review_error("missing_sections", "复核单缺少段落：" + "、".join(missing)),
            ),
            status_code=400,
        )
    memo = dict(review.get("memo") or {})
    memo["title"] = title
    memo["body"] = body
    memo["edited_at"] = datetime.now(timezone.utc).isoformat()
    review["memo"] = memo
    review["revision"] = current + 1
    if not store.update_result(review_id, review, status="ok", expected_revision=current):
        latest = store.get(review_id) or rec
        current_latest = int((latest.get("result") or {}).get("revision", 1) or 1)
        return TEMPLATES.TemplateResponse(
            request,
            "review.html",
            _review_page(
                latest,
                memo_title=title,
                memo_body=body,
                conflict=True,
                revision=current_latest,
                error=_review_error("revision_conflict", "这个页面已过期；已保留你这次输入，并回填当前版本号。"),
            ),
            status_code=409,
        )
    return RedirectResponse(f"/app/reviews/{review_id}?saved=1", status_code=303)


@app.get("/app/reviews/{review_id}/export.md", response_class=PlainTextResponse)
def review_export(review_id: str):
    rec = store.get(review_id)
    if rec is None or rec["kind"] != REVIEW_KIND:
        return PlainTextResponse("复核记录不存在", status_code=404)
    return PlainTextResponse(
        review_markdown(rec["result"]),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{review_id}.md"'},
    )


@app.get("/", response_class=HTMLResponse)
def landing(request: Request):
    return TEMPLATES.TemplateResponse(request, "landing.html", {"sample": service.sample_result()})


@app.get("/app", response_class=HTMLResponse)
def workbench(request: Request, party: str = "", draft: str = "", notice: str = ""):
    draft_rec = store.get(draft) if draft else None
    if draft_rec and draft_rec["kind"] != "assistant-draft":
        draft_rec = None
    return _render(request, selected=party, draft=draft_rec)


@app.post("/app/parties")
async def register_party(request: Request):
    form = await request.form()
    payload = {
        "name": str(form.get("name", "")),
        "size": str(form.get("size", "")),
        "note": str(form.get("note", "")),
        "arrival": str(form.get("arrival", "")),
        "need_chair": str(form.get("need_chair", "")) in {"on", "1", "true", "yes"},
    }
    try:
        data = service.act("register", **payload)
    except BoardError as exc:
        return _render(request, error=str(exc), status_code=400)
    party_id = data.get("party_id", "")
    return RedirectResponse(f"/app?party={party_id}", status_code=303)


@app.post("/app/seat")
def seat_party(request: Request, party_id: str = Form(""), table_ids: str = Form("")):
    try:
        service.act("seat", party_id=party_id, table_ids=table_ids)
    except BoardError as exc:
        return _render(request, selected=party_id, error=str(exc), status_code=409)
    return RedirectResponse("/app", status_code=303)


@app.post("/app/skip")
def skip_party(party_id: str = Form("")):
    try:
        service.act("skip", party_id=party_id)
    except BoardError:
        return RedirectResponse("/app", status_code=303)
    return RedirectResponse("/app", status_code=303)


@app.post("/app/clear")
def clear_table(table_id: str = Form("")):
    try:
        service.act("clear", table_id=table_id)
    except BoardError:
        return RedirectResponse("/app", status_code=303)
    return RedirectResponse("/app", status_code=303)


@app.post("/app/reset")
def reset_board():
    service.act("reset")
    return RedirectResponse("/app", status_code=303)


@app.get("/app/tables", response_class=HTMLResponse)
def table_config(request: Request, saved: int = 0, error: str = ""):
    board = service.view()
    return _render_tables(request, board, saved=bool(saved), error=error)


@app.post("/app/tables")
async def save_table_config(request: Request):
    form = await request.form()
    board = service.view()
    entries = []
    groups = []
    for table in board["state"]["tables"]:
        table_id = table["id"]
        entries.append(
            {
                "id": table_id,
                "seats": str(form.get(f"seats_{table_id}", "")),
                "zone": str(form.get(f"zone_{table_id}", "")),
                "chair": str(form.get(f"chair_{table_id}", "")) in {"on", "1", "true", "yes"},
            }
        )
        combo = str(form.get(f"combo_{table_id}", "")).strip()
        if combo:
            groups.append(combo)
    try:
        service.act("configure", tables=entries, groups=groups)
    except BoardError as exc:
        return _render_tables(request, board, error=str(exc), status_code=400)
    return RedirectResponse("/app/tables?saved=1", status_code=303)


def _render_tables(
    request: Request, board: dict[str, Any], *, saved: bool = False, error: str = "", status_code: int = 200
):
    rows = []
    for table in board["tables"]:
        combo = table["combos"][0] if table.get("combos") else []
        rows.append({**table, "combo_value": "+".join(combo)})
    return TEMPLATES.TemplateResponse(
        request,
        "tables.html",
        {
            "p": PRODUCT,
            "b": board,
            "rows": rows,
            "saved": saved,
            "error": error,
        },
        status_code=status_code,
    )


@app.get("/app/records", response_class=HTMLResponse)
def record_list(request: Request):
    return TEMPLATES.TemplateResponse(
        request,
        "list.html",
        {
            "records": store.list(KIND, 40),
            "records_kind": "现场快照",
        },
    )


@app.get("/app/records/{record_id}.md", response_class=PlainTextResponse)
def export_md(record_id: str):
    rec = store.get(record_id)
    if rec is None:
        return PlainTextResponse("记录不存在", status_code=404)
    return PlainTextResponse(
        _markdown(rec),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{record_id}.md"'},
    )


@app.get("/app/records/{record_id}.csv", response_class=PlainTextResponse)
def export_csv(record_id: str):
    rec = store.get(record_id)
    if rec is None:
        return PlainTextResponse("记录不存在", status_code=404)
    content = rec["result"].get("artifact", {}).get("content", "")
    if not content:
        rows = [{"label": m["label"], "value": m["value"]} for m in rec["result"].get("metrics", [])]
        out = io.StringIO()
        writer = csv.DictWriter(out, fieldnames=["label", "value"])
        writer.writeheader()
        writer.writerows(rows)
        content = out.getvalue()
    filename = f"table-board-{record_id}.csv"
    return PlainTextResponse(
        content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/app/records/{record_id}", response_class=HTMLResponse)
def record_detail(request: Request, record_id: str):
    rec = store.get(record_id)
    if rec is None:
        return PlainTextResponse("记录不存在", status_code=404)
    return TEMPLATES.TemplateResponse(request, "record.html", {"rec": rec})


def _markdown(rec: dict[str, Any]) -> str:
    lines = [f"# {rec['result']['title']}", "", rec["result"]["summary"], ""]
    for metric in rec["result"].get("metrics", []):
        lines.append(f"- **{metric['label']}**：{metric['value']}")
    for section in rec["result"].get("sections", []):
        lines += ["", f"## {section['heading']}"]
        if section.get("type") == "table":
            lines.append("| " + " | ".join(section["columns"]) + " |")
            lines.append("| " + " | ".join("---" for _ in section["columns"]) + " |")
            for row in section["rows"]:
                lines.append("| " + " | ".join(str(value) for value in row) + " |")
        elif section.get("type") == "list":
            for item in section.get("items", []):
                lines.append(f"- {item}")
        else:
            lines.append(section.get("text", ""))
    return "\n".join(lines) + "\n"


@app.get("/app/assistant")
def assistant_page(request: Request):
    return TEMPLATES.TemplateResponse(
        request,
        "assistant.html",
        {"p": PRODUCT, "ai": settings_store.ai_view(), "text": "", "proposal": None, "draft_id": "", "error": ""},
    )


@app.post("/app/assistant")
def assistant_run(request: Request, text: str = Form("")):
    ai = settings_store.ai_view()
    try:
        draft = _save_draft(text)
    except SettingsError as exc:
        return TEMPLATES.TemplateResponse(
            request,
            "assistant.html",
            {"p": PRODUCT, "ai": ai, "text": text, "proposal": None, "draft_id": "", "error": str(exc)},
        )
    except ModelError as exc:
        return TEMPLATES.TemplateResponse(
            request,
            "assistant.html",
            {"p": PRODUCT, "ai": ai, "text": text, "proposal": None, "draft_id": "", "error": exc.message},
        )
    return TEMPLATES.TemplateResponse(
        request,
        "assistant.html",
        {"p": PRODUCT, "ai": ai, "text": text, "proposal": draft, "draft_id": draft["draft_id"], "error": ""},
    )


@app.get("/app/me", response_class=HTMLResponse)
def me(request: Request):
    return TEMPLATES.TemplateResponse(request, "me.html", {"settings": load_settings()})


@app.get("/app/settings")
def settings_page(request: Request):
    return TEMPLATES.TemplateResponse(
        request, "settings.html", {"p": PRODUCT, "settings": load_settings(), "ai": settings_store.ai_view()}
    )


@app.post("/app/settings")
def save_profile(display_name: str = Form("本机用户"), unit: str = Form("件")):
    save_settings(display_name, unit)
    return RedirectResponse("/app/settings", status_code=303)


@app.get("/app/settings/ai")
def ai_settings_page(request: Request, saved: int = 0):
    return TEMPLATES.TemplateResponse(
        request, "settings_ai.html", {"p": PRODUCT, "ai": settings_store.ai_view(), "error": "", "saved": bool(saved)}
    )


@app.post("/app/settings/ai")
def save_ai(base_url: str = Form(""), model: str = Form(""), api_key: str = Form("")):
    settings_store.save_ai(base_url, model, api_key)
    return RedirectResponse("/app/settings/ai?saved=1", status_code=303)


@app.post("/app/settings/ai/test")
def test_ai(request: Request):
    config = settings_store.ai_config()
    if config is None:
        return TEMPLATES.TemplateResponse(
            request,
            "settings_ai.html",
            {
                "p": PRODUCT,
                "ai": settings_store.ai_view(),
                "error": "先保存 Base URL、模型名和 Key，再测试",
                "saved": False,
            },
        )
    try:
        build_model_client(config).test_connection()
    except (ModelError, SettingsError) as exc:
        message = exc.message if isinstance(exc, ModelError) else str(exc)
        settings_store.mark_test(False, message)
        return TEMPLATES.TemplateResponse(
            request,
            "settings_ai.html",
            {"p": PRODUCT, "ai": settings_store.ai_view(), "error": message, "saved": False},
        )
    settings_store.mark_test(True)
    return RedirectResponse("/app/settings/ai?saved=1", status_code=303)


@app.post("/app/settings/ai/delete-key")
def delete_ai_key():
    settings_store.delete_key()
    return RedirectResponse("/app/settings/ai?saved=1", status_code=303)


@app.get("/help", response_class=HTMLResponse)
def help_page(request: Request):
    return TEMPLATES.TemplateResponse(request, "help.html", {})
