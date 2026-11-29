"""FastAPI + Jinja 页面装配。"""
from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from table_hold.adapters.db import init_db, store
from table_hold.adapters.model_api import OpenAICompatibleClient
from table_hold.app import service
from table_hold.app.assistant import generate_draft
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
TEMPLATES.env.globals["p"] = PRODUCT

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


def _render(request: Request, selected: str = "", error: str = "", status_code: int = 200, draft: dict[str, Any] | None = None):
    board = service.view(selected)
    values = (draft or {}).get("fields", {})
    return TEMPLATES.TemplateResponse(request, "index.html", {
        "b": board,
        "selected": selected,
        "error": error,
        "draft": draft,
        "values": values,
        "records": store.list(KIND, 8),
        "notice": (board.get("latest") or {}).get("result", {}).get("summary", ""),
    }, status_code=status_code)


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
        entries.append({
            "id": table_id,
            "seats": str(form.get(f"seats_{table_id}", "")),
            "zone": str(form.get(f"zone_{table_id}", "")),
            "chair": str(form.get(f"chair_{table_id}", "")) in {"on", "1", "true", "yes"},
        })
        combo = str(form.get(f"combo_{table_id}", "")).strip()
        if combo:
            groups.append(combo)
    try:
        service.act("configure", tables=entries, groups=groups)
    except BoardError as exc:
        return _render_tables(request, board, error=str(exc), status_code=400)
    return RedirectResponse("/app/tables?saved=1", status_code=303)


def _render_tables(request: Request, board: dict[str, Any], *, saved: bool = False, error: str = "",
                   status_code: int = 200):
    rows = []
    for table in board["tables"]:
        combo = table["combos"][0] if table.get("combos") else []
        rows.append({**table, "combo_value": "+".join(combo)})
    return TEMPLATES.TemplateResponse(request, "tables.html", {
        "p": PRODUCT,
        "b": board,
        "rows": rows,
        "saved": saved,
        "error": error,
    }, status_code=status_code)


@app.get("/app/records", response_class=HTMLResponse)
def record_list(request: Request):
    return TEMPLATES.TemplateResponse(request, "list.html", {
        "records": store.list(KIND, 40), "records_kind": "现场快照",
    })


@app.get("/app/records/{record_id}.md", response_class=PlainTextResponse)
def export_md(record_id: str):
    rec = store.get(record_id)
    if rec is None:
        return PlainTextResponse("记录不存在", status_code=404)
    return PlainTextResponse(_markdown(rec), media_type="text/markdown; charset=utf-8",
                             headers={"Content-Disposition": f'attachment; filename="{record_id}.md"'})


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
    return PlainTextResponse(content, media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": f'attachment; filename="{filename}"'})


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
    return TEMPLATES.TemplateResponse(request, "assistant.html", {"p": PRODUCT, "ai": settings_store.ai_view(), "text": "", "proposal": None, "draft_id": "", "error": ""})


@app.post("/app/assistant")
def assistant_run(request: Request, text: str = Form("")):
    ai = settings_store.ai_view()
    try:
        draft = _save_draft(text)
    except SettingsError as exc:
        return TEMPLATES.TemplateResponse(request, "assistant.html", {"p": PRODUCT, "ai": ai, "text": text, "proposal": None, "draft_id": "", "error": str(exc)})
    except ModelError as exc:
        return TEMPLATES.TemplateResponse(request, "assistant.html", {"p": PRODUCT, "ai": ai, "text": text, "proposal": None, "draft_id": "", "error": exc.message})
    return TEMPLATES.TemplateResponse(request, "assistant.html", {"p": PRODUCT, "ai": ai, "text": text, "proposal": draft, "draft_id": draft["draft_id"], "error": ""})


@app.get("/app/me", response_class=HTMLResponse)
def me(request: Request):
    return TEMPLATES.TemplateResponse(request, "me.html", {"settings": load_settings()})


@app.get("/app/settings")
def settings_page(request: Request):
    return TEMPLATES.TemplateResponse(request, "settings.html", {"p": PRODUCT, "settings": load_settings(), "ai": settings_store.ai_view()})


@app.post("/app/settings")
def save_profile(display_name: str = Form("本机用户"), unit: str = Form("件")):
    save_settings(display_name, unit)
    return RedirectResponse("/app/settings", status_code=303)


@app.get("/app/settings/ai")
def ai_settings_page(request: Request, saved: int = 0):
    return TEMPLATES.TemplateResponse(request, "settings_ai.html", {"p": PRODUCT, "ai": settings_store.ai_view(), "error": "", "saved": bool(saved)})


@app.post("/app/settings/ai")
def save_ai(base_url: str = Form(""), model: str = Form(""), api_key: str = Form("")):
    settings_store.save_ai(base_url, model, api_key)
    return RedirectResponse("/app/settings/ai?saved=1", status_code=303)


@app.post("/app/settings/ai/test")
def test_ai(request: Request):
    config = settings_store.ai_config()
    if config is None:
        return TEMPLATES.TemplateResponse(request, "settings_ai.html", {"p": PRODUCT, "ai": settings_store.ai_view(), "error": "先保存 Base URL、模型名和 Key，再测试", "saved": False})
    try:
        build_model_client(config).test_connection()
    except (ModelError, SettingsError) as exc:
        message = exc.message if isinstance(exc, ModelError) else str(exc)
        settings_store.mark_test(False, message)
        return TEMPLATES.TemplateResponse(request, "settings_ai.html", {"p": PRODUCT, "ai": settings_store.ai_view(), "error": message, "saved": False})
    settings_store.mark_test(True)
    return RedirectResponse("/app/settings/ai?saved=1", status_code=303)


@app.post("/app/settings/ai/delete-key")
def delete_ai_key():
    settings_store.delete_key()
    return RedirectResponse("/app/settings/ai?saved=1", status_code=303)


@app.get("/help", response_class=HTMLResponse)
def help_page(request: Request):
    return TEMPLATES.TemplateResponse(request, "help.html", {})
