"""用本机 Edge 截取 Table Hold v0.1.5 复核页，并记录 DOM 检查结果。"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from playwright.sync_api import Page, sync_playwright


def _png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()[:24]
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


def _overflow(page: Page) -> dict[str, Any]:
    return page.evaluate("""() => {
      const d = document.documentElement;
      const b = document.body;
      return {scrollWidth: d.scrollWidth, clientWidth: d.clientWidth,
              bodyScrollWidth: b.scrollWidth, innerWidth: window.innerWidth};
    }""")


def _shot(page: Page, path: Path, checks: list[dict[str, Any]], name: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(path), full_page=True)
    width, height = _png_size(path)
    overflow = _overflow(page)
    checks.append({
        "name": f"{name} 无横向溢出",
        "ok": overflow["scrollWidth"] <= overflow["clientWidth"] + 1
        and overflow["bodyScrollWidth"] <= overflow["clientWidth"] + 1,
        "detail": overflow,
    })
    checks.append({"name": f"{name} 截图已生成", "ok": path.exists() and path.stat().st_size > 1000,
                   "detail": {"path": str(path), "width": width, "height": height, "bytes": path.stat().st_size}})


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--shots", default="assets/shots")
    parser.add_argument("--evidence", default="assets/evidence/table-hold-v0.1.5-review-ui.json")
    parser.add_argument("--markdown", default="assets/evidence/table-hold-v0.1.5-review.md")
    args = parser.parse_args()
    base = args.base.rstrip("/")
    shots = Path(args.shots)
    checks: list[dict[str, Any]] = []
    screenshot_paths: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 900}, device_scale_factor=1)
        page = context.new_page()

        page.goto(f"{base}/app", wait_until="networkidle")
        link = page.locator("a.review-start")
        checks.append({"name": "工作台有 AI 复核入口", "ok": link.count() == 1, "detail": "a.review-start"})
        href = link.get_attribute("href") or ""
        board_id = href.split("record=", 1)[-1] if "record=" in href else ""
        checks.append({"name": "复核入口带源快照", "ok": board_id.startswith("board-") or len(board_id) >= 8,
                       "detail": board_id})
        shot = shots / "table-hold-v0.1.5-board-1280.png"
        _shot(page, shot, checks, "工作台 1280")
        screenshot_paths.append(str(shot))

        page.goto(f"{base}{href}", wait_until="networkidle")
        checks.append({"name": "确认页含会发送", "ok": page.get_by_text("会发送", exact=True).count() >= 1,
                       "detail": page.url})
        checks.append({"name": "确认页含不会发送", "ok": page.get_by_text("不会发送", exact=True).count() >= 1,
                       "detail": page.url})
        checks.append({"name": "确认页不含客组姓名", "ok": "两位女士" not in page.locator("body").inner_text(),
                       "detail": "name excluded"})
        shot = shots / "table-hold-v0.1.5-consent-1280.png"
        _shot(page, shot, checks, "确认页 1280")
        screenshot_paths.append(str(shot))

        page.check('input[name="confirm_send"]')
        page.get_by_role("button", name="开始复核").click()
        page.wait_for_load_state("networkidle")
        review_url = page.url
        actual_review_id = review_url.split("?")[0].rstrip("/").rsplit("/", 1)[-1]
        checks.append({"name": "已生成新的复核记录", "ok": actual_review_id.startswith("review-"),
                       "detail": actual_review_id})
        checks.append({"name": "复核页 5 步轨迹", "ok": page.locator(".trace-table tbody tr").count() == 5,
                       "detail": f"rows={page.locator('.trace-table tbody tr').count()}"})
        checks.append({"name": "复核页高风险判断", "ok": page.locator(".review-chip.high").count() == 1,
                       "detail": page.locator(".review-chip.high").inner_text() if page.locator(".review-chip.high").count() else ""})
        checks.append({"name": "复核页含不可直接安排",
                       "ok": "不可直接安排" in page.locator(".review-verdict").inner_text(),
                       "detail": page.locator(".review-verdict").inner_text()[:200]})
        checks.append({"name": "复核页含 P2", "ok": "P2" in page.locator("body").inner_text(), "detail": "P2"})
        checks.append({"name": "复核页有可编辑正文",
                       "ok": page.locator('textarea[name="memo_body"]').count() == 1,
                       "detail": "textarea[name=memo_body]"})
        shot = shots / "table-hold-v0.1.5-review-1280.png"
        _shot(page, shot, checks, "复核页 1280")
        screenshot_paths.append(str(shot))

        page.fill('input[name="memo_title"]', "交接版候位复核单")
        body = page.input_value('textarea[name="memo_body"]')
        page.fill('textarea[name="memo_body"]', body + "\n\n交接备注：P2 儿童椅桌清台后重新叫号。")
        with page.expect_response(lambda r: r.url.endswith("/memo") and r.request.method == "POST") as info:
            page.get_by_role("button", name="保存复核单").click()
        checks.append({"name": "首次保存返回 303", "ok": info.value.status == 303, "detail": info.value.status})
        page.wait_for_load_state("networkidle")
        checks.append({"name": "保存后提示", "ok": "复核单已保存" in page.locator("body").inner_text(),
                       "detail": page.url})
        checks.append({"name": "保存后标题保留",
                       "ok": page.input_value('input[name="memo_title"]') == "交接版候位复核单",
                       "detail": page.input_value('input[name="memo_title"]')})
        shot = shots / "table-hold-v0.1.5-review-saved-1280.png"
        _shot(page, shot, checks, "保存后 1280")
        screenshot_paths.append(str(shot))

        old_revision = page.input_value('input[name="expected_revision"]')
        bump = context.request.post(
            f"{base}/app/reviews/{actual_review_id}/memo",
            form={"memo_title": "后台并发更新",
                  "memo_body": "## 当前桌图\n后台更新。\n\n## 需要先处理\n保持现场。\n\n"
                               "## 交接给下一班\n按快照交接。\n\n## 边界\n只读复核。",
                  "expected_revision": old_revision},
            max_redirects=0,
        )
        checks.append({"name": "后台更新返回 303", "ok": bump.status == 303, "detail": bump.status})
        page.fill('input[name="memo_title"]', "旧页面这次编辑不能丢")
        with page.expect_response(lambda r: r.url.endswith("/memo") and r.request.method == "POST") as info:
            page.get_by_role("button", name="保存复核单").click()
        checks.append({"name": "旧页面保存返回 409", "ok": info.value.status == 409, "detail": info.value.status})
        page.wait_for_load_state("networkidle")
        checks.append({"name": "409 保留旧页面标题",
                       "ok": page.input_value('input[name="memo_title"]') == "旧页面这次编辑不能丢",
                       "detail": page.input_value('input[name="memo_title"]')})
        checks.append({"name": "409 回填当前 revision", "ok": page.locator("text=revision 3").count() >= 1,
                       "detail": page.input_value('input[name="expected_revision"]')})
        shot = shots / "table-hold-v0.1.5-review-conflict-409-1280.png"
        _shot(page, shot, checks, "409 冲突 1280")
        screenshot_paths.append(str(shot))

        page.fill('input[name="memo_title"]', "冲突恢复后的复核单")
        page.fill('textarea[name="memo_body"]',
                  "## 当前桌图\n4 张空桌，1 组候位无法安排。\n\n"
                  "## 需要先处理\nP2 等儿童椅桌；清台后人工确认。\n\n"
                  "## 交接给下一班\n交接现场快照和候位顺序；入座仍需店员确认。\n\n"
                  "## 边界\n只验证桌图规则，不验证真实现场。")
        with page.expect_response(lambda r: r.url.endswith("/memo") and r.request.method == "POST") as info:
            page.get_by_role("button", name="保存复核单").click()
        checks.append({"name": "恢复后保存返回 303", "ok": info.value.status == 303, "detail": info.value.status})
        page.wait_for_load_state("networkidle")
        checks.append({"name": "恢复后标题保留",
                       "ok": page.input_value('input[name="memo_title"]') == "冲突恢复后的复核单",
                       "detail": page.input_value('input[name="memo_title"]')})
        shot = shots / "table-hold-v0.1.5-review-recovered-1280.png"
        _shot(page, shot, checks, "恢复后 1280")
        screenshot_paths.append(str(shot))

        export_url = f"{base}/app/reviews/{actual_review_id}/export.md"
        markdown = page.request.get(export_url)
        text = markdown.text()
        markdown_path = Path(args.markdown)
        markdown_path.parent.mkdir(parents=True, exist_ok=True)
        markdown_path.write_text(text, encoding="utf-8", newline="")
        digest = hashlib.sha256(markdown_path.read_bytes()).hexdigest()
        checks.append({"name": "Markdown 含四段", "ok": "## 当前桌图" in text and "## 边界" in text
                       and "工具轨迹" in text, "detail": digest})
        checks.append({"name": "Markdown 不含客组姓名", "ok": "两位女士" not in text, "detail": "name excluded"})
        context.close()

        mobile = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
        mpage = mobile.new_page()
        mpage.goto(review_url, wait_until="networkidle")
        checks.append({"name": "手机 390 可见高风险", "ok": mpage.locator(".review-chip.high").count() == 1,
                       "detail": "high"})
        checks.append({"name": "手机 390 可见正文",
                       "ok": mpage.locator('textarea[name="memo_body"]').count() == 1, "detail": "textarea"})
        shot = shots / "table-hold-v0.1.5-review-390.png"
        _shot(mpage, shot, checks, "复核页 390")
        screenshot_paths.append(str(shot))
        mobile.close()
        browser.close()

    payload = {
        "version": "0.1.5",
        "base": base,
        "review_id": locals().get("actual_review_id", ""),
        "board_id": locals().get("board_id", ""),
        "review_url": locals().get("review_url", ""),
        "checks": checks,
        "all_true": all(item["ok"] for item in checks),
        "screenshots": screenshot_paths,
        "markdown": {"path": str(Path(args.markdown)), "sha256": hashlib.sha256(
            Path(args.markdown).read_bytes()).hexdigest(), "bytes": Path(args.markdown).stat().st_size},
    }
    evidence = Path(args.evidence)
    evidence.parent.mkdir(parents=True, exist_ok=True)
    evidence.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"all_true": payload["all_true"], "checks": len(checks),
                      "review_id": payload["review_id"], "evidence": str(evidence)},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
