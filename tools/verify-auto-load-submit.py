"""端到端验证：长会话靠前轮次编辑 → 自动加载历史 → 提交 → 新会话带上之前的全部对话。

用「保留原会话」提交，避免归档掉测试用的会话。
"""

import subprocess
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
NODE = r"D:\deepseekH\resources\runtime\primary-runtime\dependencies\node\bin\node.exe"
BASE = "http://127.0.0.1:58254/"
TARGET = "session-030379e3-b6b3-4188-bd9a-0bcab49fe4aa"

out = subprocess.run(
    [NODE, str(HERE / "auth-cookie.mjs"), "127.0.0.1:58254"], capture_output=True, text=True, check=True
).stdout.strip()
name, value = out.split("=", 1)
logs = []


def dialog_submit(page):
    dialog = page.query_selector("div[role=dialog]")
    if dialog is None:
        return None
    for button in dialog.query_selector_all("button"):
        if "丢弃后续并重发" in (button.inner_text() or ""):
            return button
    return None


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    ctx.add_cookies([{"name": name, "value": value, "domain": "127.0.0.1", "path": "/"}])
    page = ctx.new_page()
    page.on("console", lambda m: logs.append(m.text) if "dsh-edit-question" in (m.text or "") else None)
    page.goto(BASE, wait_until="domcontentloaded")
    page.wait_for_selector("[contenteditable=true]", timeout=90000)
    page.wait_for_timeout(3000)
    page.wait_for_selector(f"[data-row-key='session:{TARGET}']", timeout=20000).click()
    page.wait_for_timeout(6000)
    before_turns = len(page.query_selector_all("[data-chat-turn]"))
    print(f"original session turn nodes in DOM: {before_turns}")

    buttons = []
    for _ in range(20):
        buttons = [b for b in page.query_selector_all("button") if "编辑提问" in (b.inner_text() or "")]
        if buttons:
            break
        page.wait_for_timeout(1000)
    buttons[0].scroll_into_view_if_needed()
    buttons[0].hover()
    page.wait_for_timeout(300)
    buttons[0].click()
    print("editor opened; waiting for automatic history loading without touching anything...")

    ready = False
    for step in range(25):
        page.wait_for_timeout(2000)
        submit = dialog_submit(page)
        if submit is not None and not submit.is_disabled():
            ready = True
            print(f"  ready after ~{(step + 1) * 2}s")
            break
        note = page.query_selector("div[role=dialog] [role=alert], div[role=dialog] [role=status]")
        print(f"  t+{(step + 1) * 2}s waiting, note={(note.inner_text() or '')[:28] if note else ''}")
    if not ready:
        print("FAILED: submit never became enabled")
        browser.close()
        raise SystemExit(1)

    # 切到「保留原会话」，避免把测试会话归档掉。
    for element in page.query_selector_all("div[role=dialog] *"):
        if (element.inner_text() or "").strip() == "保留原会话":
            element.click()
            page.wait_for_timeout(500)
            print("switched to keep-original")
            break

    textarea = page.query_selector("div[role=dialog] textarea")
    textarea.fill("自动加载验证：只回复数字 9")
    page.wait_for_timeout(300)
    dialog_submit(page).click()
    print("submitted, waiting for the forked session...")

    for _ in range(40):
        page.wait_for_timeout(3000)
        if page.query_selector("div[role=dialog]") is None:
            break
    page.wait_for_timeout(6000)

    after_turns = len(page.query_selector_all("[data-chat-turn]"))
    body = page.inner_text("body")
    print(f"new session turn nodes in DOM: {after_turns}")
    print("title has (2):", "(2)" in body)
    print("=== auto load logs ===")
    for line in logs:
        if "auto load earlier" in line or "forked" in line:
            print("  ", line[:200])
    browser.close()
