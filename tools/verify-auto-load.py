"""验证：切点不可信时插件自动加载更早的历史，用户不需要手动点「加载更早」。

流程：打开 59 轮会话（只加载最后 3 轮）→ 点窗口内第一轮的「编辑提问」
→ 完全不操作，观察提示是否从「正在自动加载」过渡到消失、提交按钮是否恢复可用。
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

    buttons = []
    for _ in range(25):
        buttons = [b for b in page.query_selector_all("button") if "编辑提问" in (b.inner_text() or "")]
        if buttons:
            break
        page.wait_for_timeout(1000)
    if not buttons:
        print("no edit buttons found - session did not render")
        raise SystemExit(1)
    button = buttons[0]
    button.scroll_into_view_if_needed()
    button.hover()
    page.wait_for_timeout(400)
    button.click()
    print(f"editor opened ({len(buttons)} edit buttons in the loaded window), waiting without touching anything...")

    done = False
    for step in range(30):
        page.wait_for_timeout(3000)
        alert = page.query_selector("div[role=dialog] [role=alert]")
        status = page.query_selector("div[role=dialog] [role=status]")
        submit = dialog_submit(page)
        disabled = submit.is_disabled() if submit is not None else None
        note = alert if alert is not None else status
        text = (note.inner_text() or "")[:46] if note is not None else ""
        print(f"  t+{(step + 1) * 3:>2}s  loading={status is not None}  blocked={alert is not None}  submitDisabled={disabled}  note={text}")
        if alert is None and submit is not None and not submit.is_disabled():
            done = True
            break

    print("=== auto-load result:", "OK" if done else "FAILED")
    print("=== plugin logs ===")
    for line in logs:
        if "auto load earlier" in line or "cut probe" in line:
            print("  ", line[:210])
    page.keyboard.press("Escape")
    browser.close()
