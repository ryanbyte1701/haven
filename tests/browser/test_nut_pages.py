"""Browser test of Haven NUT's dashboard (tools/nut): a real server with HAVEN_PRODUCT=nut reading a pretend NUT
server (tools/nut/fake_upsd.py) with two UPSes, one on battery. Only the UPS page, Automations and Settings."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

import pytest

pytest.importorskip("playwright.sync_api")

from test_pages import ADMIN_TOKEN, ROOT, VIEWPORTS, _free_port, browser  # noqa: E402,F401


@pytest.fixture(scope="module")
def nut_server(tmp_path_factory):
    data = tmp_path_factory.mktemp("haven-nut-browser")
    ups_port = _free_port()
    (data / "config.yaml").write_text(f"nut:\n  enabled: true\n  poll_seconds: 2\n  servers:\n"
                                      f"    - {{host: 127.0.0.1, port: {ups_port}, room: Closet}}\nhistory:\n  backend: sqlite\n")
    env = {**os.environ, "HAVEN_DATA": str(data), "HAVEN_CONFIG": str(data / "config.yaml"), "PYTHONPATH": str(ROOT),
           "HAVEN_PRODUCT": "nut"}
    subprocess.run([sys.executable, "-c", "import sys; sys.path[:0]=[sys.argv[1], sys.argv[2]];"
                    "from pathlib import Path; from app import auth; from conftest import add_admin;"
                    "add_admin(auth.AuthStore(Path(sys.argv[3])))", str(ROOT), str(ROOT / "tests"), str(data)],
                   env=env, check=True)
    ups = subprocess.Popen([sys.executable, str(ROOT / "tools" / "nut" / "fake_upsd.py"), "--port", str(ups_port), "--outage"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    port = _free_port()
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
                            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    import socket
    for _ in range(100):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                break
        except OSError:
            time.sleep(0.1)
    time.sleep(3)                                       # the UPSes are read
    yield f"http://127.0.0.1:{port}"
    proc.terminate()
    ups.terminate()
    proc.wait(10)


@pytest.mark.parametrize("size", ["desktop", "phone"])
def test_haven_nut_dashboard(browser, nut_server, size):  # noqa: F811 - `browser` is the shared fixture
    ctx = browser.new_context(viewport={"width": VIEWPORTS[size][0], "height": VIEWPORTS[size][1]})
    ctx.add_init_script(f"localStorage.setItem('token', {json.dumps(ADMIN_TOKEN)}); localStorage.setItem('filter', 'lights');")
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(f"page error: {e}"))
    page.on("console", lambda m: m.type == "error" and "favicon" not in m.text and errors.append(f"console: {m.text}"))
    page.on("response", lambda r: r.status == 404 and errors.append(f"404: {r.url}"))
    try:
        page.goto(nut_server + "/", wait_until="networkidle")
        page.wait_for_selector(".ups-panel[data-id^='nut:']", timeout=15000)
        assert page.evaluate("view") == "power"                  # a saved page Haven NUT doesn't have: the UPS page
        assert page.evaluate("document.documentElement.dataset.product") == "nut"
        assert page.locator("#greeting").inner_text().strip() == "UPS"
        shown = page.evaluate("""() => [...document.querySelectorAll('#nav [data-f]')].filter(b => b.offsetParent).map(b => b.dataset.f)""")
        assert set(shown) <= {"power", "automations", "settings"} and "power" in shown, shown
        panels = page.locator(".ups-panel[data-id^='nut:']")
        assert panels.count() == 2
        assert "On battery" in panels.first.inner_text()          # the UPS on battery comes first
        page.evaluate("Haven.go('climate')")                       # other pages don't exist here
        assert page.evaluate("view") == "power"
        page.evaluate("Haven.go('settings')")
        page.wait_for_selector('[data-open-setting="nut"]')
        rows = page.evaluate("[...document.querySelectorAll('[data-open-setting]')].map(b => b.dataset.openSetting)")
        assert rows == ["nut", "appearance", "time", "history", "diagnostics", "users", "account"], rows
        page.click('[data-open-setting="nut"]')
        page.wait_for_timeout(400)
        assert "127.0.0.1" in page.evaluate("[...document.querySelectorAll('#rooms input')].map(i => i.value)")
        wide = page.evaluate("document.documentElement.scrollWidth - innerWidth")
        assert wide <= 2, wide
        assert not errors, errors
    finally:
        ctx.close()
