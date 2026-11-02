"""诊断：对话框打开时，聊天区的滚动容器与「加载更早」按钮是否可达。"""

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

PROBE = """() => {
  const nodes = document.querySelectorAll('[data-chat-flow-kind]');
  const first = nodes[0] || null;
  let scroller = null;
  let el = first;
  while (el) {
    const style = getComputedStyle(el);
    if ((style.overflowY === 'auto' || style.overflowY === 'scroll') && el.scrollHeight > el.clientHeight + 4) { scroller = el; break; }
    el = el.parentElement;
  }
  const buttons = [...document.querySelectorAll('button')];
  return {
    flowNodes: nodes.length,
    scrollerTag: scroller ? scroller.tagName : null,
    scrollerClass: scroller ? String(scroller.className).slice(0, 90) : null,
    scrollTop: scroller ? Math.round(scroller.scrollTop) : null,
    scrollHeight: scroller ? scroller.scrollHeight : null,
    clientHeight: scroller ? scroller.clientHeight : null,
    loadEarlierCount: buttons.filter((b) => (b.textContent || '').includes('加载更早')).length,
    buttonTexts: buttons.map((b) => (b.textContent || '').trim()).filter((t) => t.length > 0 && t.length < 12).slice(0, 30),
  };
}"""

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    ctx.add_cookies([{"name": name, "value": value, "domain": "127.0.0.1", "path": "/"}])
    page = ctx.new_page()
    page.goto(BASE, wait_until="domcontentloaded")
    page.wait_for_selector("[contenteditable=true]", timeout=90000)
    page.wait_for_timeout(3000)
    page.wait_for_selector(f"[data-row-key='session:{TARGET}']", timeout=20000).click()
    page.wait_for_timeout(6000)

    print("=== before opening editor ===")
    print(page.evaluate(PROBE))

    buttons = [b for b in page.query_selector_all("button") if "编辑提问" in (b.inner_text() or "")]
    buttons[0].scroll_into_view_if_needed()
    buttons[0].hover()
    page.wait_for_timeout(300)
    buttons[0].click()
    page.wait_for_timeout(1500)

    print("=== editor open (nothing done yet) ===")
    print(page.evaluate(PROBE))

    print("=== after scrollTop=0 + scroll event ===")
    page.evaluate("""() => {
      const nodes = document.querySelectorAll('[data-chat-flow-kind]');
      let el = nodes[0] || null;
      let scroller = null;
      while (el) {
        const style = getComputedStyle(el);
        if ((style.overflowY === 'auto' || style.overflowY === 'scroll') && el.scrollHeight > el.clientHeight + 4) { scroller = el; break; }
        el = el.parentElement;
      }
      if (scroller) {
        scroller.scrollTop = 0;
        scroller.dispatchEvent(new Event('scroll', { bubbles: true }));
      }
      return scroller !== null;
    }""")
    page.wait_for_timeout(2500)
    print(page.evaluate(PROBE))
    browser.close()
