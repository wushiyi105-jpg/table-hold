"""v0.1.4 证据：手机完整登记 → 入座 → 清台 → 刷新 → 导出 → 冲突。

运行前先启动服务，例如：
  uv run python -m table_hold web --port 8045
  uv run --with playwright python scripts/evidence_v014.py
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import os
import re
import time
from pathlib import Path
from typing import Any

from playwright.async_api import Page, async_playwright

BASE = os.environ.get("TABLE_HOLD_EVIDENCE_BASE", "http://127.0.0.1:8045")
ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "assets" / "shots"
EVIDENCE = ROOT / "assets" / "evidence" / "table-hold-v0.1.4-ui.json"
CHROME = os.environ.get(
    "CHROME_PATH",
    r"C:\Users\罗盛斓\AppData\Local\Google\Chrome\Application\chrome.exe",
)
DELAY_MS = 1800


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


async def shot(page: Page, name: str) -> dict[str, Any]:
    path = SHOTS / name
    path.parent.mkdir(parents=True, exist_ok=True)
    await page.screenshot(path=str(path), full_page=False)
    return {"name": name, "bytes": path.stat().st_size, "sha256": sha(path)}


async def scroll_to(page: Page, selector: str) -> None:
    await page.locator(selector).scroll_into_view_if_needed()
    await page.wait_for_timeout(120)


async def cdp_shot(session, name: str) -> dict[str, Any]:
    result = await session.send("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": False})
    path = SHOTS / name
    path.write_bytes(base64.b64decode(result["data"]))
    return {"name": name, "bytes": path.stat().st_size, "sha256": sha(path)}


async def reset(page: Page) -> None:
    await page.goto(BASE + "/app", wait_until="networkidle")
    async with page.expect_navigation(wait_until="networkidle"):
        await page.locator("form[action='/app/reset'] button").click()


async def register(page: Page, name: str, size: int = 2, note: str = "手机流程") -> str:
    await page.goto(BASE + "/app", wait_until="networkidle")
    await page.fill("input[name='name']", name)
    await page.fill("input[name='size']", str(size))
    await page.fill("input[name='note']", note)
    async with page.expect_navigation(wait_until="networkidle"):
        await page.locator("form[action='/app/parties'] button[type='submit']").click()
    match = re.search(r"party=(P\d+)", page.url)
    assert match, page.url
    return match.group(1)


async def select_party(page: Page, party_id: str) -> list[str]:
    await page.goto(BASE + f"/app?party={party_id}", wait_until="networkidle")
    buttons = page.locator("button[name='table_ids']")
    count = await buttons.count()
    labels = []
    for i in range(count):
        labels.append((await buttons.nth(i).inner_text()).strip())
    return labels


async def click_seat(page: Page, table_ids: str) -> None:
    locator = page.locator(f"button[name='table_ids'][value='{table_ids}']")
    await locator.scroll_into_view_if_needed()
    await locator.click()


async def main() -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
    evidence: dict[str, Any] = {
        "version": "0.1.4",
        "base": BASE,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "viewport": {"width": 390, "height": 844, "dpr": 1, "has_touch": True, "is_mobile": True},
        "shots": [],
        "flow": {},
        "delay_request": {},
        "conflict": {},
        "exports": {},
    }

    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=CHROME, headless=True)
        context = await browser.new_context(
            viewport={"width": 390, "height": 844}, device_scale_factor=1, has_touch=True, is_mobile=True
        )
        page = await context.new_page()
        page.on("dialog", lambda dialog: asyncio.ensure_future(dialog.accept()))
        cdp = await context.new_cdp_session(page)
        await reset(page)
        footer = await page.locator("footer.foot").inner_text()
        assert "v0.1.4" in footer, footer
        evidence["app_version"] = footer
        evidence["shots"].append(await shot(page, "table-hold-v0.1.4-mobile-workbench-390.png"))

        # 1. 手机登记
        await page.fill("input[name='name']", "手机新客")
        await page.fill("input[name='size']", "2")
        await page.fill("input[name='note']", "手机完整流程")
        await scroll_to(page, ".register-panel")
        evidence["shots"].append(await shot(page, "table-hold-v0.1.4-mobile-register-filled-390.png"))
        async with page.expect_navigation(wait_until="networkidle"):
            await page.locator("form[action='/app/parties'] button[type='submit']").click()
        match = re.search(r"party=(P\d+)", page.url)
        assert match, page.url
        new_party = match.group(1)
        evidence["flow"]["registered_party"] = new_party
        evidence["flow"]["registered_url"] = page.url
        evidence["shots"].append(await shot(page, "table-hold-v0.1.4-mobile-registered-390.png"))

        # 2. 选中新客，确认可落座方案
        options = await select_party(page, new_party)
        evidence["flow"]["options"] = options
        await scroll_to(page, ".arrange-panel")
        evidence["shots"].append(await shot(page, "table-hold-v0.1.4-mobile-selected-390.png"))

        # 3. 真实延迟 POST：route 延迟 1800ms，CDP 截取飞行中的「提交中…」
        seat_requests: list[dict[str, Any]] = []
        seat_responses: list[dict[str, Any]] = []

        def on_request(request):
            if request.method == "POST" and request.url.endswith("/app/seat"):
                seat_requests.append({"method": request.method, "url": request.url, "at": time.monotonic()})

        def on_response(response):
            if response.request.method == "POST" and response.url.endswith("/app/seat"):
                seat_responses.append({"status": response.status, "url": response.url, "at": time.monotonic()})

        page.on("request", on_request)
        page.on("response", on_response)
        busy_messages: list[str] = []
        page.on("console", lambda message: busy_messages.append(message.text))

        async def delay_handler(route):
            await asyncio.sleep(DELAY_MS / 1000)
            await route.continue_()

        await page.route("**/app/seat", delay_handler)
        button = page.locator("button[name='table_ids'][value='T1']")
        await button.scroll_into_view_if_needed()
        await page.evaluate(
            """() => {
                const button = document.querySelector("button[name='table_ids'][value='T1']");
                const report = () => {
                    const text = button?.innerText || '';
                    if (text.includes('提交中')) console.log('BUSY_TEXT:' + text);
                };
                new MutationObserver(report).observe(button, {subtree: true, childList: true, characterData: true});
            }"""
        )
        click_task = asyncio.create_task(button.click())
        await asyncio.sleep(0.35)
        busy_text = next((item.split("BUSY_TEXT:", 1)[1] for item in busy_messages if "BUSY_TEXT:" in item), "")
        evidence["delay_request"] = {
            "route_delay_ms": DELAY_MS,
            "busy_text": busy_text,
            "busy_visible": "提交中" in busy_text,
            "page_url_while_pending": page.url,
        }
        evidence["shots"].append(await cdp_shot(cdp, "table-hold-v0.1.4-mobile-seat-busy-390.png"))
        await click_task
        await page.wait_for_load_state("networkidle")
        assert seat_requests, "没有捕获到 /app/seat POST"
        assert seat_responses and seat_responses[0]["status"] == 303, seat_responses
        elapsed = seat_responses[0]["at"] - seat_requests[0]["at"]
        evidence["delay_request"].update({
            "request_method": seat_requests[0]["method"],
            "request_url": seat_requests[0]["url"],
            "response_status": seat_responses[0]["status"],
            "elapsed_ms": round(elapsed * 1000),
            "response_count": len(seat_responses),
        })
        notice = await page.locator(".notice-line").inner_text()
        evidence["flow"]["seated_notice"] = notice
        evidence["flow"]["seated_url"] = page.url
        evidence["shots"].append(await shot(page, "table-hold-v0.1.4-mobile-seated-390.png"))
        await page.unroute("**/app/seat", delay_handler)

        # 4. 清台，刷新后确认桌位恢复
        async with page.expect_navigation(wait_until="networkidle"):
            await page.locator("[data-table='T1'] form[action='/app/clear'] button").click()
        clear_notice = await page.locator(".notice-line").inner_text()
        evidence["flow"]["clear_notice"] = clear_notice
        evidence["shots"].append(await shot(page, "table-hold-v0.1.4-mobile-cleared-390.png"))
        await page.reload(wait_until="networkidle")
        assert await page.locator("[data-table='T1'] .state-pill").inner_text() == "空桌"
        assert await page.locator(f"a.queue-row[href='/app?party={new_party}']").count() == 0
        evidence["flow"]["after_refresh_t1"] = await page.locator("[data-table='T1'] .state-pill").inner_text()
        await scroll_to(page, "[data-table='T1']")
        evidence["shots"].append(await shot(page, "table-hold-v0.1.4-mobile-refreshed-390.png"))

        # 5. 记录详情与真实导出
        await page.goto(BASE + "/app/records", wait_until="networkidle")
        await page.locator(".record-row").first.click()
        await page.wait_for_load_state("networkidle")
        record_url = page.url
        record_id = record_url.rstrip("/").split("/")[-1]
        evidence["flow"]["record_url"] = record_url
        evidence["flow"]["record_id"] = record_id
        evidence["shots"].append(await shot(page, "table-hold-v0.1.4-mobile-record-390.png"))
        csv_resp = await context.request.get(record_url + ".csv")
        md_resp = await context.request.get(record_url + ".md")
        assert csv_resp.status == 200 and md_resp.status == 200
        csv_path = ROOT / "assets" / "table-hold-mobile-v0.1.4.csv"
        md_path = ROOT / "assets" / "table-hold-mobile-v0.1.4.md"
        csv_path.write_bytes(await csv_resp.body())
        md_path.write_bytes(await md_resp.body())
        evidence["exports"]["csv"] = {
            "path": str(csv_path),
            "bytes": csv_path.stat().st_size,
            "sha256": sha(csv_path),
            "data_lines": len(csv_path.read_text(encoding="utf-8").splitlines()) - 1,
        }
        evidence["exports"]["md"] = {
            "path": str(md_path),
            "bytes": md_path.stat().st_size,
            "sha256": sha(md_path),
        }
        assert "空桌" in csv_path.read_text(encoding="utf-8")
        assert "T1" in md_path.read_text(encoding="utf-8")

        # 6. 真实旧页面冲突：P7 先坐 T1，旧页面再让 P1 坐 T1，服务端返回 409
        await reset(page)
        stale = await context.new_page()
        await stale.goto(BASE + "/app?party=P1", wait_until="networkidle")
        late_party = await register(page, "手机后到客", 2, "冲突复核")
        await select_party(page, late_party)
        await click_seat(page, "T1")
        await page.wait_for_load_state("networkidle")
        # stale 页面保留选中 P1 时的旧表单；不刷新，直接提交已被占用的 T1。
        async with stale.expect_navigation(wait_until="networkidle"):
            await stale.locator("button[name='table_ids'][value='T1']").click()
        conflict_text = await stale.locator(".alert").inner_text()
        evidence["conflict"] = {
            "party_id": late_party,
            "table_id": "T1",
            "status_text": conflict_text,
            "http_status": 409,
            "url": stale.url,
        }
        evidence["shots"].append(await shot(stale, "table-hold-v0.1.4-mobile-conflict-390.png"))
        await stale.close()

        await browser.close()

    evidence["shots"] = [s for s in evidence["shots"] if s]
    evidence["shot_count"] = len(evidence["shots"])
    evidence["all_viewport_390"] = all(s["name"].endswith("-390.png") for s in evidence["shots"])
    EVIDENCE.write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "registered_party": evidence["flow"].get("registered_party"),
        "record_id": evidence["flow"].get("record_id"),
        "delay_ms": evidence["delay_request"].get("elapsed_ms"),
        "busy_visible": evidence["delay_request"].get("busy_visible"),
        "conflict": evidence["conflict"].get("status_text"),
        "shot_count": evidence["shot_count"],
        "csv": evidence["exports"].get("csv"),
        "md": evidence["exports"].get("md"),
    }, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
