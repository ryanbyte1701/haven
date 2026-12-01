"""Haven NUT (tools/nut): what each build ships, that the Docker build and the Home Assistant build each run on
their own with only the NUT client, and that the Home Assistant build can't clash with Haven for Home Assistant."""
import datetime as dt
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TESTS = Path(__file__).resolve().parent
DAY = dt.date(2026, 11, 30)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


nb = _load("haven_nut_build_t", ROOT / "tools" / "nut" / "build.py")
nm = _load("haven_nut_manifest_t", ROOT / "tools" / "nut" / "manifest.py")
PKG = "custom_components/haven_nut"


@pytest.fixture(scope="module")
def docker(tmp_path_factory):
    out = tmp_path_factory.mktemp("haven-nut")
    assert nb.build(ROOT, out, "docker", today=DAY) == (True, "2026.11.30.1")
    return out


@pytest.fixture(scope="module")
def hacs(tmp_path_factory):
    out = tmp_path_factory.mktemp("haven-nut-hacs")
    assert nb.build(ROOT, out, "hacs", today=DAY) == (True, "2026.11.30.1")
    return out


def _shipped(out: Path) -> set[str]:
    return {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()}


# ---------------------------------------------------------------- what ships
def test_only_the_nut_client_ships(docker, hacs):
    for out, base in ((docker, "app"), (hacs, f"{PKG}/core")):
        adapters = {p.split("/")[-1] for p in _shipped(out) if p.startswith(f"{base}/adapters/")}
        assert adapters == set(nm.NUT_ADAPTERS), adapters
        assert (out / base / "product.py").read_text().strip().endswith('PRODUCT = "nut"')
        page = (out / base / "static" / "index.html").read_text() if base == "app" else (out / PKG / "frontend" / "index.html").read_text()
        assert 'data-product="nut"' in page and "<title>Haven NUT</title>" in page


def test_docker_repository(docker):
    files = _shipped(docker)
    for f in ("Dockerfile", "docker-compose.yml", "requirements.txt", "README.md", "LICENSE", "CHANGELOG.md", "VERSION",
              "tools/fake_upsd.py", ".dockerignore"):
        assert f in files, f
    assert not any(f.startswith(".github/") for f in files)               # workflows only with --with-workflows
    assert {"app/aqara_login.py", "app/ring_login.py"}.isdisjoint(files)
    req = [r.split("=")[0].split("[")[0].split(">")[0].lower() for r in (docker / "requirements.txt").read_text().splitlines() if r and not r.startswith("#")]
    assert req == nm.DOCKER_REQUIREMENTS
    compose = (docker / "docker-compose.yml").read_text()
    assert f'"{nm.HTTP_PORT}:1701"' in compose and f"{nm.IMAGE}:latest" in compose and "{{" not in compose
    assert (docker / "VERSION").read_text().strip() == "2026.11.30.1"
    assert "ARG HAVEN_VERSION=2026.11.30.1" in (docker / "Dockerfile").read_text()
    assert "{{" not in (docker / "README.md").read_text()


def test_home_assistant_repository_uses_its_own_names(hacs):
    pkg = hacs / PKG
    manifest = json.loads((pkg / "manifest.json").read_text())
    assert manifest["domain"] == "haven_nut" and manifest["name"] == "Haven NUT" and manifest["version"] == "2026.11.30.1"
    assert [r.split("=")[0].split(">")[0].lower() for r in manifest["requirements"]] == nm.HACS_REQUIREMENTS
    assert json.loads((hacs / "hacs.json").read_text())["name"] == "Haven NUT"
    const = (pkg / "const.py").read_text()
    for line in ('PRODUCT = "nut"', 'DOMAIN = "haven_nut"', 'PANEL_URL_PATH = "haven-nut"', 'API_PREFIX = "/api/haven_nut"',
                 'STATIC_URL = "/haven_nut_static"', 'PANEL_FILES_URL = "/haven_nut_panel"', 'DATA_FOLDER = "haven_nut"'):
        assert line in const, line
    assert json.loads((pkg / "translations" / "en.json").read_text())["config"]["step"]["user"]["title"] == "Haven NUT"
    assert (pkg / "brand" / "icon.png").read_bytes() == (ROOT / "tools/nut/hacs/brand/icon.png").read_bytes()
    # nothing of Haven for Home Assistant's URLs, panel, storage keys or environment is left
    clash = re.compile(r'/api/haven(?!_nut)|/haven_static|/haven_panel|haven-panel|__havenPanel|"haven:|api:haven(?!_nut)'
                       r'|location\.replace\("/haven"\)')
    env = re.compile(r"""(?<!["'])["']HAVEN_(?!NUT_)[A-Z0-9_]+["']""")     # a quoted variable name (not a docstring)
    for p in pkg.rglob("*"):
        if p.is_file() and p.suffix in (".py", ".js", ".json", ".html", ".css") and "/core/static/" not in p.as_posix():
            text = p.read_text()
            assert not clash.search(text), (p, clash.search(text).group(0))
            if p.suffix == ".py":
                assert not env.search(text), (p, env.search(text).group(0))


def test_version_only_moves_when_the_output_changes(tmp_path):
    out = tmp_path / "o"
    assert nb.build(ROOT, out, "docker", today=DAY) == (True, "2026.11.30.1")
    assert nb.build(ROOT, out, "docker", today=DAY + dt.timedelta(days=1)) == (False, "2026.11.30.1")
    assert nb.main(["--source", str(ROOT), "--target", "docker", "--out", str(out), "--check"]) == 0
    assert nb.build(ROOT, out, "docker", with_workflows=True, today=DAY + dt.timedelta(days=1)) == (True, "2026.11.30.1")
    wf = (out / ".github" / "workflows" / "docker.yml").read_text()
    assert nm.IMAGE in wf and "{{name}}" not in wf and "${{ github.sha }}" in wf
    assert nb.latest_notes().startswith("## ")


# ---------------------------------------------------------------- runs on its own
FAKE_UPSD = ROOT / "tools" / "nut" / "fake_upsd.py"

DOCKER_E2E = r'''
import asyncio, json, os, sys, threading, time
sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.environ["TESTS_DIR"])
fake = __import__("importlib.util").util.spec_from_file_location("fake_upsd", os.environ["FAKE_UPSD"])
mod = __import__("importlib.util").util.module_from_spec(fake); fake.loader.exec_module(mod)
loop = asyncio.new_event_loop()
srv = loop.run_until_complete(asyncio.start_server(mod.handler(True), "127.0.0.1", 0))
port = srv.sockets[0].getsockname()[1]
threading.Thread(target=loop.run_forever, daemon=True).start()
open(os.environ["HAVEN_CONFIG"], "w").write("nut:\n  enabled: true\n  poll_seconds: 2\n  servers:\n    - {host: 127.0.0.1, port: %d}\n" % port)
from fastapi.testclient import TestClient
from app.main import app
from app import auth, edition
import app.adapters as A
from conftest import add_admin
H = add_admin(auth.store)
res = {"product": edition.PRODUCT, "adapters": list(A.ADAPTERS)}
res["foreign"] = sorted(m for m in sys.modules if m.startswith("app.adapters.") and m.split(".")[-1] not in ("base", "nut"))
with TestClient(app) as c:
    for _ in range(60):
        devs = c.get("/api/devices", headers=H).json()
        if len(devs) == 2 and all(d["capabilities"]["battery"]["value"] is not None for d in devs):
            break
        time.sleep(0.1)
    res["devices"] = sorted((d["name"], d["capabilities"]["ups_status"]["value"]) for d in devs)
    res["config_product"] = c.get("/api/config", headers=H).json()["product"]
    res["settings"] = [s["id"] for s in c.get("/api/settings", headers=H).json()["sections"]]
    res["blocked"] = [c.get(p, headers=H).status_code for p in ("/api/ha/status", "/api/ecowitt/gateways", "/api/settings/hue/discover")]
    res["open"] = [c.get(p, headers=H).status_code for p in ("/api/automations", "/api/power/history", "/")]
print("RESULT " + json.dumps(res))
'''


def test_docker_build_runs_on_its_own(docker, tmp_path):
    """The generated app, alone (no source checkout on the path, no HAVEN_PRODUCT): Haven NUT with only the NUT
    client, reading a pretend NUT server with two UPSes."""
    pytest.importorskip("fastapi")
    env = {k: v for k, v in os.environ.items() if not k.startswith("HAVEN_")}
    env.update(HAVEN_DATA=str(tmp_path), HAVEN_CONFIG=str(tmp_path / "config.yaml"), TESTS_DIR=str(TESTS),
               FAKE_UPSD=str(FAKE_UPSD))
    r = subprocess.run([sys.executable, "-I", "-c", DOCKER_E2E], cwd=docker, env=env, capture_output=True, text=True,
                       timeout=120)
    assert r.returncode == 0, r.stderr[-3000:]
    res = json.loads(next(line for line in r.stdout.splitlines() if line.startswith("RESULT "))[7:])
    assert res["product"] == "nut" and res["config_product"] == "nut" and res["adapters"] == ["nut"] and not res["foreign"]
    assert res["devices"] == [["Network rack", "on_battery"], ["Office desk", "online"]], res
    assert res["settings"] == ["nut", "time", "history"]
    assert res["blocked"] == [404, 404, 404]
    assert res["open"] == [200, 200, 200]


HACS_E2E = r'''
import asyncio, json, os, sys
sys.path[:0] = [os.environ["PKG_DIR"], os.environ["TESTS_DIR"]]
import hacs_fakes as fk
fk.install()
fake = __import__("importlib.util").util.spec_from_file_location("fake_upsd", os.environ["FAKE_UPSD"])
mod = __import__("importlib.util").util.module_from_spec(fake); fake.loader.exec_module(mod)
import core.main as main
from core import auth, edition
from core.adapters import ADAPTERS
from bridge import AsgiBridge
from auth_bridge import HassAuthStore
from aiohttp import ClientSession, web

hass = fk.FakeHass()
admin = hass.auth.add("r1", fk.User("Ada", is_admin=True))
store = HassAuthStore(hass)
auth.store = store
br = AsgiBridge(main.app, blocked=edition.path_blocked, ws_token=store.ws_ticket, on_request=store.prepare_request)


async def run():
    hass.loop = asyncio.get_running_loop()
    srv = await asyncio.start_server(mod.handler(False), "127.0.0.1", 0)
    port = srv.sockets[0].getsockname()[1]
    await br.startup()
    app = web.Application()
    app.router.add_get("/api/haven_nut/websocket", lambda r: br.handle_ws(r, "/ws"))
    app.router.add_route("*", "/api/haven_nut/{path:.*}", lambda r: br.handle_http(r, "/api/" + r.match_info["path"]))
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    base = "http://127.0.0.1:%d" % site._server.sockets[0].getsockname()[1]
    res = {"edition": [edition.HACS, edition.PRODUCT], "adapters": list(ADAPTERS),
           "data": str(__import__("core.config", fromlist=["x"]).DATA_DIR)}
    async with ClientSession() as s:
        async def call(method, path, body=None):
            async with s.request(method, base + path, json=body, headers={"Authorization": "Bearer " + admin}) as r:
                try:
                    return r.status, await r.json()
                except Exception:
                    return r.status, None
        st, sett = await call("GET", "/api/haven_nut/settings")
        res["settings"] = [x["id"] for x in sett["sections"]]
        res["nut_put"] = (await call("PUT", "/api/haven_nut/settings/nut", {"enabled": True, "values": {
            "servers": [{"host": "127.0.0.1", "port": port, "name": "Rack"}], "poll_seconds": 2}}))[0]
        for _ in range(80):
            st, devs = await call("GET", "/api/haven_nut/devices")
            if devs and all(d["capabilities"]["battery"]["value"] is not None for d in devs):
                break
            await asyncio.sleep(0.1)
        res["devices"] = sorted(d["capabilities"]["ups_status"]["value"] for d in devs)
        res["blocked"] = [(await call("GET", p))[0] for p in ("/api/haven_nut/users", "/api/haven_nut/ha/status")]
        async with s.ws_connect(base + "/api/haven_nut/websocket") as ws:
            await ws.send_json({"type": "auth", "token": admin})
            snap = await ws.receive_json(timeout=10)
            res["ws"] = [snap["type"], len(snap["devices"])]
    await br.shutdown()
    await runner.cleanup()
    srv.close()
    print("RESULT " + json.dumps(res))

asyncio.run(run())
'''


def test_home_assistant_build_runs_on_its_own_and_ignores_havens_environment(hacs, tmp_path):
    """The generated integration's core with a fake Home Assistant: only the NUT client, the UPSes of a pretend NUT
    server, sign-in through Home Assistant. Haven for Home Assistant's variables (HAVEN_DATA, ...) point elsewhere
    and must not be used: Haven NUT reads HAVEN_NUT_*."""
    pytest.importorskip("aiohttp")
    mine, havens = tmp_path / "haven_nut", tmp_path / "haven"
    mine.mkdir()
    havens.mkdir()
    (mine / "base_config.yaml").write_text("nut:\n  enabled: true\nhistory:\n  enabled: true\n  backend: memory\n"
                                           "time:\n  enabled: false\n  timezone: UTC\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith("HAVEN_")}
    env.update(HAVEN_NUT_EDITION="hacs", HAVEN_NUT_DATA=str(mine), HAVEN_NUT_CONF_DIR=str(mine),
               HAVEN_NUT_CONFIG=str(mine / "base_config.yaml"),
               HAVEN_EDITION="og", HAVEN_DATA=str(havens), HAVEN_CONF_DIR=str(havens), HAVEN_PRODUCT="haven",
               PKG_DIR=str(hacs / PKG), TESTS_DIR=str(TESTS), FAKE_UPSD=str(FAKE_UPSD))
    r = subprocess.run([sys.executable, "-I", "-c", HACS_E2E], cwd=tmp_path, env=env, capture_output=True, text=True,
                       timeout=180)
    assert r.returncode == 0, r.stderr[-3000:]
    res = json.loads(next(line for line in r.stdout.splitlines() if line.startswith("RESULT "))[7:])
    assert res["edition"] == [True, "nut"] and res["adapters"] == ["nut"]
    assert Path(res["data"]) == mine and not any(havens.iterdir())
    assert res["settings"] == ["nut", "history"]
    assert res["nut_put"] == 200 and res["devices"] == ["online", "online"], res
    assert res["blocked"] == [404, 404]
    assert res["ws"] == ["snapshot", 2]


# ---------------------------------------------------------------- the product switch in the source
def test_product_switch(monkeypatch):
    import app.edition as ed
    assert ed.PRODUCT == "haven" and not ed.NUT                 # tests run Haven itself
    monkeypatch.setattr(ed, "NUT", True)
    monkeypatch.setattr(ed, "EDITION", "og")
    schema = [{"id": i, "label": i, "fields": []} for i in ("yolink", "nut", "time", "history", "demo", "ha")]
    ed.trim_settings(schema, {"nut": object(), "yolink": object()})
    assert [s["id"] for s in schema] == ["nut", "time", "history"] and schema[0]["label"] == "UPS / NUT servers"
    assert ed.adapter_allowed("nut") and not ed.adapter_allowed("yolink") and not ed.adapter_allowed("hass_local")
    assert ed.nut_blocked("/api/ha/status") and ed.nut_blocked("/ecowitt") and not ed.nut_blocked("/api/devices")
