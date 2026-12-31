"""One local, short-lived, operator-controlled browser. No saved user profiles."""

import os
import sys
import queue
import re
import threading
import time
from concurrent.futures import Future, TimeoutError
from urllib.parse import urlsplit
import sources

# Only structural labels. Never serialize the DOM, cookies, input values or table rows.
SNAPSHOT = """() => {
 const visible = el => el.getClientRects().length && getComputedStyle(el).visibility === 'visible';
 if ([...document.querySelectorAll('input[type=password],input[autocomplete=one-time-code],input[autocomplete=current-password]')].some(visible)) return {login:true};
 const rows=[];
 for(const node of document.querySelectorAll('h1,h2,h3,button,nav a,th,label,[role=button],[role=alert]')){
   if(!visible(node)||node.closest('tbody, [contenteditable], [data-private], [aria-hidden=true]'))continue;
   const text=[...node.childNodes].filter(n=>n.nodeType===3).map(n=>n.textContent).join(' ').trim().replace(/\\s+/g,' ').slice(0,120);
   if(text)rows.push(node.tagName+' '+text);
   if(rows.length>=150)break;
 }
 return {rows, origin:location.origin,path:location.pathname, ready:document.readyState,
 width:innerWidth,contentWidth:document.documentElement.scrollWidth,
 buttons:document.querySelectorAll('button').length,
 images:document.images.length,imagesWithoutAlt:document.querySelectorAll('img:not([alt])').length,
 fields:document.querySelectorAll('input:not([type=hidden]),select,textarea').length};
}"""


def capture(page, origin):
    url = urlsplit(page.url)
    if (url.scheme, url.hostname, url.port or 443) != (
        "https",
        origin,
        443,
    ) or sources.login_path(url.path):
        return {"waiting": True}
    result = page.evaluate(SNAPSHOT)
    if (
        result.get("login")
        or result["origin"] != "https://" + origin
        or sources.login_path(result["path"])
        or result["ready"] != "complete"
    ):
        return {"waiting": True}
    rows = result.pop("rows")
    result.pop("path")
    result.pop("origin")
    if not rows:
        return {"empty": True}
    lines = [f"{k}: {v}" for k, v in result.items()]
    lines.extend(dict.fromkeys(rows))
    text = sources.redact(re.sub(r"\d{5,}", "[number]", "\n".join(lines)))
    return {
        "docs": [dict(path=origin + " / rendered view", text=text, partial=True)],
        "eligible": 1,
        "revision": "",
    }


def check_views(page, host):
    initial = page.url
    desktop = capture(page, host)
    if "docs" not in desktop:
        return desktop
    original = page.viewport_size
    if not original:
        return desktop
    try:
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_timeout(600)
        mobile = capture(page, host)
        if page.url != initial or "waiting" in mobile:
            return {"waiting": True}
        doc = desktop["docs"][0]
        additional = (
            mobile["docs"][0]["text"]
            if "docs" in mobile
            else "No visible labels sampled"
        )
        doc["text"] = (
            "Desktop viewport\n"
            + doc["text"]
            + "\nNarrow viewport (390px)\n"
            + additional
        )
        return desktop
    finally:
        page.set_viewport_size(original)


def launch(engine):
    browser_env = {k: v for k, v in os.environ.items()
                   if k.upper() not in {"OPENAI_API_KEY", "XR_SIGNUP_KEY"}}
    options = dict(headless=False, chromium_sandbox=True, env=browser_env)
    if sys.platform == "win32":
        # Playwright launches a clean temporary profile even with installed channels.
        for channel in ("msedge", "chrome"):
            try:
                return engine.chromium.launch(channel=channel, **options)
            except Exception:
                continue
    return engine.chromium.launch(**options)


class Window:
    def __init__(self, owner, url):
        self.owner = owner
        self.url = url
        self.commands = queue.Queue(maxsize=2)
        self.stop = threading.Event()
        self.started = Future()
        self.thread = threading.Thread(target=self.worker, daemon=True)

    def worker(self):
        try:
            from playwright.sync_api import sync_playwright

            u, host, _ = sources.public_target(self.url)
            if u.query or u.fragment:
                raise ValueError()
            with sync_playwright() as engine:
                browser = launch(engine)
                try:
                    context = browser.new_context(
                        accept_downloads=False, viewport={"width": 1366, "height": 850}
                    )
                    page = context.new_page()
                    page.goto(self.url, wait_until="commit", timeout=20000)
                    self.started.set_result({"opened": True})
                    end = time.monotonic() + 600
                    while (
                        time.monotonic() < end
                        and not self.stop.is_set()
                        and not page.is_closed()
                    ):
                        try:
                            reply = self.commands.get(timeout=0.25)
                        except queue.Empty:
                            page.wait_for_timeout(50)
                            continue
                        try:
                            reply.set_result(check_views(page, host))
                        except Exception:
                            reply.set_result({"waiting": True})
                finally:
                    browser.close()
        except Exception:
            if not self.started.done():
                self.started.set_result({"unavailable": True})
        finally:
            self.stop.set()


lock = threading.Lock()
window = None


def command(owner, action, url=""):
    global window
    with lock:
        if action == "open":
            if window and window.thread.is_alive():
                return {"occupied": True}
            window = Window(owner, url)
            window.thread.start()
            reply = window.started
        elif not window or window.owner != owner or window.stop.is_set():
            return {"expired": True}
        elif action == "close":
            window.stop.set()
            return {"closed": True}
        else:
            reply = Future()
            try:
                window.commands.put_nowait(reply)
            except queue.Full:
                return {"waiting": True}
        current = window
    try:
        return reply.result(timeout=35 if action == "open" else 6)
    except TimeoutError:
        current.stop.set()
        return {"expired": True}
