"""诊断：查看页面 console 错误、会话列表与编辑按钮渲染情况。"""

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

errors = []
messages = []

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    ctx.add_cookies([{"name": name, "value": value, "domain": "127.0.0.1", "path": "/"}])
    page = ctx.new_page()
    page.on("console", lambda m: (errors if m.type in ("error", "warning") else messages).append(f"[{m.type}] {m.text}"))
    page.on("pageerror", lambda e: errors.append(f"[pageerror] {e}"))
    page.goto(BASE, wait_until="domcontentloaded")
    page.wait_for_selector("[contenteditable=true]", timeout=90000)
    page.wait_for_timeout(4000)

    rows = page.query_selector_all("[data-row-key^='session:']")
    keys = [r.get_attribute("data-row-key") for r in rows]
    print(f"session rows: {len(rows)}")
    print("target present:", f"session:{TARGET}" in keys)
    print("first 8 keys:", keys[:8])

    target = f"[data-row-key='session:{TARGET}']"
    if f"session:{TARGET}" in keys:
        page.wait_for_selector(target, timeout=15000).click()
        page.wait_for_timeout(7000)
        buttons = [b for b in page.query_selector_all("button") if "编辑提问" in (b.inner_text() or "")]
        print("edit buttons after open:", len(buttons))
        per_turn = page.query_selector_all("[data-chat-turn]")
        print("turn nodes:", len(per_turn))
    print("=== console errors/warnings ===")
    for line in errors[:20]:
        print("  ", line[:300])
    print("=== relevant messages ===")
    for line in messages:
        if "dsh-edit-question" in line or "editQuestion" in line:
            print("  ", line[:300])
    browser.close()
