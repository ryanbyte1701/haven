#!/usr/bin/env python3
"""Build Haven NUT (UPS monitoring on its own) from this repository, for Docker or for Home Assistant.

    python tools/nut/build.py --target docker --out ../haven-nut          # ryanbyte1701/haven-nut
    python tools/nut/build.py --target hacs --out ../haven-nut-hacs       # ryanbyte1701/haven-nut-hacs
    python tools/nut/build.py --target hacs --out DIR --with-workflows    # also (re)write .github/workflows
    python tools/nut/build.py --target docker --out DIR --check           # exit 1 if DIR is out of date
    python tools/nut/build.py --release-notes                             # newest tools/nut/CHANGELOG.md entry

What ships is in tools/nut/manifest.py. The Home Assistant build reuses Haven for Home Assistant's wrapper
(tools/hacs/integration) under its own domain, URLs, panel, storage keys and environment variable names, so the
two integrations can be installed side by side. The version (YYYY.M.D.N) only moves when the generated files
change. Stdlib only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent.parent
VERSION_PLACEHOLDER = "0.0.0-build"
MANAGED = {
    "docker": ("app", "tools", "Dockerfile", "docker-compose.yml", "requirements.txt", ".dockerignore", "README.md",
               "LICENSE", "CHANGELOG.md", "VERSION", "images"),
    "hacs": ("custom_components", "hacs.json", "README.md", "LICENSE", "CHANGELOG.md", "images"),
}


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def manifests(source: Path):
    """(Haven NUT's manifest, Haven for Home Assistant's build module, its manifest)."""
    hb = _load(source / "tools" / "hacs" / "build.py", "haven_hacs_build")
    return _load(source / "tools" / "nut" / "manifest.py", "haven_nut_manifest"), hb, hb.load_manifest(source)


def _files(root: Path):
    skip = {"__pycache__", ".pytest_cache", "node_modules"}
    for p in sorted(root.rglob("*")):
        if p.is_file() and not (set(p.relative_to(root).parts) & skip) and p.suffix not in (".pyc", ".pyo"):
            yield p


PRODUCT_PY = ('"""Written by tools/nut/build.py: this is Haven NUT (UPS monitoring only). See app/edition.py."""\n'
              'PRODUCT = "nut"\n')


def core_files(source: Path, m, skip_core: set[str]) -> dict[str, bytes]:
    """app/ as Haven NUT ships it: {path under app/: content}. Core default-allow, adapters default-deny."""
    app = source / "app"
    out: dict[str, bytes] = {}
    for p in sorted(app.glob("*.py")):
        if p.name not in skip_core:
            out[p.name] = p.read_bytes()
    for name in sorted(m.NUT_ADAPTERS):
        p = app / "adapters" / name
        if not p.exists():
            raise SystemExit(f"tools/nut/manifest.py lists app/adapters/{name} but it doesn't exist")
        out[f"adapters/{name}"] = p.read_bytes()
    for p in _files(app / "static"):
        out[f"static/{p.relative_to(app / 'static').as_posix()}"] = p.read_bytes()
    out["product.py"] = PRODUCT_PY.encode()
    return out


def nut_page(html: str, m) -> str:
    """index.html marked as Haven NUT (the first paint already shows only the UPS menus) and titled so."""
    html = re.sub(r"<html\b([^>]*)>", lambda x: f'<html{x.group(1)} data-product="nut">', html, count=1)
    return re.sub(r"<title>[^<]*</title>", f"<title>{m.NAME}</title>", html, count=1)


def requirement_lines(source: Path, names: list[str]) -> list[str]:
    found = {}
    for line in (source / "requirements.txt").read_text().splitlines():
        spec = line.split("#", 1)[0].strip()
        mm = re.match(r"^([A-Za-z0-9_.-]+)(\[[^\]]*\])?\s*(.*)$", spec)
        if mm and mm.group(1).lower() in names:
            found[mm.group(1).lower()] = mm.group(1) + (mm.group(2) or "") + mm.group(3).replace(" ", "")
    missing = [n for n in names if n not in found]
    if missing:
        raise SystemExit(f"requirements.txt has no line for {', '.join(missing)} (tools/nut/manifest.py)")
    return [found[n] for n in names]


def _template(path: Path, m, version: str = VERSION_PLACEHOLDER) -> str:
    text = path.read_text()
    for k, v in {"name": m.NAME, "source_repo": m.SOURCE_REPO, "docker_repo": m.DOCKER_REPO, "hacs_repo": m.HACS_REPO,
                 "image": m.IMAGE, "http_port": str(m.HTTP_PORT), "https_port": str(m.HTTPS_PORT),
                 "domain": m.DOMAIN, "panel_url": m.PANEL_URL_PATH, "data_folder": m.DATA_FOLDER,
                 "version": version}.items():
        text = text.replace("{{" + k + "}}", v)
    return text


def _common(files: dict[str, bytes], source: Path, folder: Path, m) -> None:
    files["README.md"] = _template(folder / "README.md", m).encode()
    files["CHANGELOG.md"] = (HERE / "CHANGELOG.md").read_bytes()
    for p in _files(HERE / "images"):
        files[f"images/{p.relative_to(HERE / 'images').as_posix()}"] = p.read_bytes()
    for lic in ("LICENSE", "LICENSE.md", "LICENSE.txt"):
        if (source / lic).exists():
            files["LICENSE"] = (source / lic).read_bytes()
            break


def render_docker(source: Path, with_workflows: bool = False) -> dict[str, bytes]:
    m, _hb, _hm = manifests(source)
    files: dict[str, bytes] = {}
    for rel, data in core_files(source, m, set(m.DOCKER_SKIP_CORE)).items():
        files[f"app/{rel}"] = data
    files["app/static/index.html"] = nut_page(files["app/static/index.html"].decode(), m).encode()
    files["requirements.txt"] = ("# Generated by ryanbyte1701/haven tools/nut/build.py (versions as Haven pins them).\n"
                                 + "\n".join(requirement_lines(source, m.DOCKER_REQUIREMENTS)) + "\n").encode()
    for name in ("Dockerfile", "docker-compose.yml", ".dockerignore"):
        files[name] = _template(HERE / "docker" / name, m).encode()
    files["VERSION"] = (VERSION_PLACEHOLDER + "\n").encode()
    files["tools/fake_upsd.py"] = (HERE / "fake_upsd.py").read_bytes()
    _common(files, source, HERE / "docker", m)
    if with_workflows:
        for p in _files(HERE / "docker" / ".github"):
            files[f".github/{p.relative_to(HERE / 'docker' / '.github').as_posix()}"] = _template(p, m).encode()
    return files


# ---- Home Assistant: Haven for Home Assistant's wrapper under Haven NUT's own names ----
_ENV = re.compile(r"""(["'])HAVEN_(?!NUT_)([A-Z][A-Z0-9_]*)(["'])""")


def namespace_env(text: str) -> str:
    """HAVEN_DATA -> HAVEN_NUT_DATA, ...: Haven NUT's core and wrapper read their own environment variables, so
    Haven for Home Assistant in the same Home Assistant process can't change where Haven NUT keeps its files."""
    return _ENV.sub(r"\1HAVEN_NUT_\2\3", text)


def hacs_names(text: str, m) -> str:
    """Haven for Home Assistant's URLs, panel, storage keys and names -> Haven NUT's."""
    for a, b in (("ryanbyte1701/haven-hacs", m.HACS_REPO), ("/api/haven", f"/api/{m.DOMAIN}"),
                 ("/haven_static", f"/{m.DOMAIN}_static"), ("/haven_panel", f"/{m.DOMAIN}_panel"),
                 ("haven-panel", f"{m.PANEL_URL_PATH}-panel"), ("__havenPanel", "__havenNutPanel"),
                 ('"haven:', f'"{m.DOMAIN}:'), ('location.replace("/haven")', f'location.replace("/{m.PANEL_URL_PATH}")'),
                 ("api:haven", f"api:{m.DOMAIN}"), ("<span>Haven</span>", f"<span>{m.NAME}</span>"),
                 ('title="Haven"', f'title="{m.NAME}"')):
        text = text.replace(a, b)
    return text


def hacs_const(text: str, m) -> str:
    values = {"PRODUCT": "nut", "DOMAIN": m.DOMAIN, "TITLE": m.NAME, "PANEL_URL_PATH": m.PANEL_URL_PATH,
              "PANEL_ELEMENT": f"{m.PANEL_URL_PATH}-panel", "PANEL_ICON": m.PANEL_ICON, "API_PREFIX": f"/api/{m.DOMAIN}",
              "WS_URL": f"/api/{m.DOMAIN}/websocket", "STATIC_URL": f"/{m.DOMAIN}_static",
              "PANEL_FILES_URL": f"/{m.DOMAIN}_panel", "DATA_FOLDER": m.DATA_FOLDER}
    for k, v in values.items():
        text, n = re.subn(rf'^{k} = "[^"]*"', f'{k} = "{v}"', text, count=1, flags=re.M)
        if not n:
            raise SystemExit(f"tools/hacs/integration/const.py has no {k} = \"...\" line")
    return text


TRANSLATIONS = {
    "config": {
        "step": {"user": {
            "title": "Haven NUT",
            "description": "Adds Haven NUT to the sidebar: UPS monitoring for any NUT server (a UniFi UPS, a NAS, a "
                           "Raspberry Pi running upsd). Add your UPS servers in Haven NUT → Settings. Its settings, "
                           "automations and history are kept in the haven_nut folder of your Home Assistant "
                           "configuration."}},
        "abort": {"single_instance_allowed": "Haven NUT is already set up. Open it from the sidebar."},
    }
}


def render_hacs(source: Path, with_workflows: bool = False) -> dict[str, bytes]:
    m, hb, hm = manifests(source)
    files: dict[str, bytes] = {}
    pkg = f"custom_components/{m.DOMAIN}"
    integ = source / "tools" / "hacs" / "integration"
    for p in _files(integ):
        rel = p.relative_to(integ).as_posix()
        if rel.startswith("brand/"):
            continue                                    # Haven NUT has its own icon
        data = p.read_bytes()
        if p.suffix in (".py", ".js", ".css", ".json"):
            text = hacs_names(data.decode(), m)
            if rel == "const.py":
                text = hacs_const(text, m)
            if p.suffix == ".py":
                text = namespace_env(text)
            data = text.encode()
        files[f"{pkg}/{rel}"] = data
    files[f"{pkg}/translations/en.json"] = (json.dumps(TRANSLATIONS, indent=2) + "\n").encode()
    for p in _files(HERE / "hacs" / "brand"):
        files[f"{pkg}/brand/{p.name}"] = p.read_bytes()
    for rel, data in core_files(source, m, set(hm.OG_ONLY_CORE)).items():
        files[f"{pkg}/core/{rel}"] = namespace_env(data.decode()).encode() if rel.endswith(".py") else data
    page = hacs_names(hb.dashboard_page(source), m)
    files[f"{pkg}/frontend/index.html"] = nut_page(page, m).encode()
    manifest = {
        "domain": m.DOMAIN, "name": m.NAME, "codeowners": m.CODEOWNERS, "config_flow": True,
        "dependencies": ["frontend", "http", "panel_custom"], "documentation": f"https://github.com/{m.HACS_REPO}",
        "integration_type": "service", "iot_class": "local_polling",
        "issue_tracker": f"https://github.com/{m.SOURCE_REPO}/issues",
        "requirements": requirement_lines(source, m.HACS_REQUIREMENTS), "single_config_entry": True,
        "version": VERSION_PLACEHOLDER,
    }
    files[f"{pkg}/manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    files["hacs.json"] = (json.dumps({"name": m.NAME, "homeassistant": hm.MIN_HOME_ASSISTANT, "render_readme": True},
                                     indent=2) + "\n").encode()
    _common(files, source, HERE / "hacs", m)
    if with_workflows:
        for p in _files(HERE / "hacs" / ".github"):
            files[f".github/{p.relative_to(HERE / 'hacs' / '.github').as_posix()}"] = _template(p, m).encode()
    return files


# ---- writing, versions ----
def _with_version(files: dict[str, bytes], version: str) -> dict[str, bytes]:
    ph = VERSION_PLACEHOLDER.encode()
    return {k: v.replace(ph, version.encode()) if ph in v else v for k, v in files.items()}


def existing(out: Path, target: str, extra: tuple[str, ...] = ()) -> dict[str, bytes]:
    files = {}
    for top in MANAGED[target] + extra:
        p = out / top
        if p.is_file():
            files[top] = p.read_bytes()
        elif p.is_dir():
            for f in _files(p):
                files[f.relative_to(out).as_posix()] = f.read_bytes()
    return files


def current_version(out: Path, target: str, domain: str) -> str | None:
    try:
        if target == "docker":
            return (out / "VERSION").read_text().strip() or None
        return json.loads((out / "custom_components" / domain / "manifest.json").read_text())["version"]
    except (OSError, ValueError, KeyError):
        return None


def next_version(previous: str | None, today: dt.date) -> str:
    day = f"{today.year}.{today.month}.{today.day}"
    if previous and previous.startswith(day + "."):
        try:
            return f"{day}.{int(previous.rsplit('.', 1)[1]) + 1}"
        except ValueError:
            pass
    return f"{day}.1"


def render(source: Path, target: str, with_workflows: bool = False) -> dict[str, bytes]:
    return (render_docker if target == "docker" else render_hacs)(source, with_workflows)


def build(source: Path, out: Path, target: str, *, version: str | None = None, with_workflows: bool = False,
          check: bool = False, today: dt.date | None = None) -> tuple[bool, str]:
    """Write the generated repository into `out`. Returns (changed, version)."""
    m, _hb, _hm = manifests(source)
    files = render(source, target, with_workflows)
    extra = (".github",) if with_workflows else ()
    before = existing(out, target, extra)
    prev = current_version(out, target, m.DOMAIN)

    def shipped(d):                       # what users install (workflows and the changelog aren't)
        return {k: v for k, v in d.items() if not k.startswith(".github/") and k != "CHANGELOG.md"}
    if version is None and prev and shipped(_with_version(files, prev)) == shipped(before):
        version = prev
    version = version or next_version(prev, today or dt.datetime.now(dt.timezone.utc).date())
    final = _with_version(files, version)
    if final == before:
        return False, version
    if check:
        return True, version
    for top in MANAGED[target] + extra:
        p = out / top
        if p.is_dir():
            shutil.rmtree(p)
        elif p.exists():
            p.unlink()
    for rel, data in sorted(final.items()):
        dest = out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    return True, version


def latest_notes() -> str:
    parts = (HERE / "CHANGELOG.md").read_text().split("\n## ")
    return ("## " + parts[1]).strip() if len(parts) > 1 else ""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--source", type=Path, default=SOURCE, help="the haven source checkout")
    ap.add_argument("--target", choices=("docker", "hacs"))
    ap.add_argument("--out", type=Path, help="the generated repository's checkout (or an empty folder)")
    ap.add_argument("--version", help="force this version (default: keep it, or the next YYYY.M.D.N on change)")
    ap.add_argument("--with-workflows", action="store_true", help="also write .github/workflows")
    ap.add_argument("--check", action="store_true", help="only report: exit 1 if --out is out of date")
    ap.add_argument("--release-notes", action="store_true", help="print the newest changelog entry and exit")
    a = ap.parse_args(argv)
    if a.release_notes:
        print(latest_notes())
        return 0
    if not a.target or a.out is None:
        ap.error("--target and --out are required")
    a.out.mkdir(parents=True, exist_ok=True)
    changed, version = build(a.source.resolve(), a.out.resolve(), a.target, version=a.version,
                             with_workflows=a.with_workflows, check=a.check)
    print(f"haven-nut ({a.target}) {version}: {'changed' if changed else 'up to date'}")
    return 1 if (a.check and changed) else 0


if __name__ == "__main__":
    sys.exit(main())
