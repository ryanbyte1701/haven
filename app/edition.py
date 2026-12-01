"""Which Haven this is: "og" (the Docker app, the default) or "hacs" (the Home Assistant integration).

The HACS edition (repository ryanbyte1701/haven-hacs, generated from this one by tools/hacs/build.py) runs
this same core inside Home Assistant. Its wrapper (custom_components/haven/__init__.py) sets HAVEN_EDITION=hacs
before it imports anything from the core; nothing else in the environment changes it. See docs/hacs.md.

In the HACS edition:
- devices come from Home Assistant itself (app/adapters/hass_local.py); Haven's brand integrations
  (YoLink, Hue, MQTT, ...) are not even shipped. Only a few that aren't brands ship too (HACS_ADAPTER_MODULES):
  the NUT client for UPSes, the Open-Meteo weather forecast and outdoor air quality;
- sign-in is Home Assistant's: HA admins are Haven admins, everyone else is a Regular user;
- the Settings page lists only what applies (no accounts, date & time, backups, high availability, demo);
- the Ecowitt push endpoint, /metrics and the high-availability API are not reachable.
"""
from __future__ import annotations

import os

EDITION = "hacs" if os.getenv("HAVEN_EDITION", "").strip().lower() == "hacs" else "og"
HACS = EDITION == "hacs"


def _product() -> str:
    """Which product: "haven" (everything) or "nut" (Haven NUT: UPS monitoring only). The NUT builds
    (tools/nut/build.py: ryanbyte1701/haven-nut and haven-nut-hacs) ship app/product.py, so the choice is part of
    the files and not of the process environment: Haven for Home Assistant and Haven NUT can run in the same Home
    Assistant. HAVEN_PRODUCT is only read when there is no product.py (tests, trying the NUT look from source)."""
    try:
        from .product import PRODUCT as p          # type: ignore[import-not-found]
    except ImportError:
        p = os.getenv("HAVEN_PRODUCT", "")
    return "nut" if str(p).strip().lower() == "nut" else "haven"


PRODUCT = _product()
NUT = PRODUCT == "nut"
# Haven NUT loads only the NUT client, and its Settings show only what UPS monitoring needs.
NUT_ADAPTER_MODULES = frozenset({"nut"})
NUT_CORE_SECTIONS = {"og": ("time", "history"), "hacs": ("history",)}

# Adapter modules (app/adapters/<name>.py) per edition. The HACS edition is default-deny: only these load
# (and tools/hacs/manifest.py HACS_ADAPTERS decides which files are shipped at all; keep the two in step).
# hass_local: Home Assistant's devices. nut, weather, airquality: Haven's own UPS monitoring (NUT protocol client),
# forecast (Open-Meteo) and outdoor air quality, for people who don't have those in Home Assistant.
HACS_ADAPTER_MODULES = frozenset({"hass_local", "nut", "weather", "airquality"})
# Modules that only work in the other edition: hass_local needs a running Home Assistant (`hass`).
OG_SKIP_ADAPTER_MODULES = frozenset({"hass_local"})

# Settings page sections that are not integrations but still apply in the HACS edition
# (Home page & menu and Appearance are drawn by the browser and always shown).
HACS_CORE_SECTIONS = ("history",)
# Fields hidden in the HACS edition: /metrics isn't served there.
HACS_HIDDEN_FIELDS = {"history": {"metrics_enabled", "metrics_token"}}

# API paths the HACS bridge never forwards (prefix match on whole path segments).
HACS_BLOCKED_PATHS = (
    "/api/auth",            # Haven's own sign-in: Home Assistant signs people in
    "/api/users",           # Haven's own accounts
    "/api/me/password",
    "/api/ha",              # high availability (two Docker Havens)
    "/api/ecowitt",         # Ecowitt push gateways
    "/api/settings/aqara", "/api/settings/ring", "/api/settings/hue",    # sign-ins of integrations not shipped
    "/api/aqara", "/api/ring",
    "/metrics",
    "/data",
    "/ecowitt",
)


def adapter_allowed(module: str) -> bool:
    """May app/adapters/<module>.py register itself in this edition?"""
    if NUT:
        return module in NUT_ADAPTER_MODULES
    if HACS:
        return module in HACS_ADAPTER_MODULES
    return module not in OG_SKIP_ADAPTER_MODULES


def trim_settings(schema: list[dict], adapters) -> None:
    """Keep only the Settings sections that apply (in place): the HACS edition drops what Home Assistant does,
    Haven NUT keeps only UPS monitoring, history (and the clock in Docker). No-op for Haven in Docker."""
    if NUT:
        keep = (set(adapters) & NUT_ADAPTER_MODULES) | set(NUT_CORE_SECTIONS[EDITION])
        schema[:] = sorted((s for s in schema if s["id"] in keep), key=lambda s: s["id"] != "nut")   # NUT first
        for s in schema:
            if s["id"] == "nut":
                s["label"] = "UPS / NUT servers"
            hidden = HACS_HIDDEN_FIELDS.get(s["id"]) if HACS else None
            if hidden:
                s["fields"] = [f for f in s["fields"] if f["key"] not in hidden]
        return
    if not HACS:
        return
    keep = set(adapters) | set(HACS_CORE_SECTIONS)
    schema[:] = sorted((s for s in schema if s["id"] in keep), key=lambda s: s["id"] != "hass")   # Home Assistant first
    for s in schema:
        hidden = HACS_HIDDEN_FIELDS.get(s["id"])
        if hidden:
            s["fields"] = [f for f in s["fields"] if f["key"] not in hidden]
        if s["id"] == "history":
            s["help"] = ("Keeps your sensor readings so charts can go back days, months or a year. SQLite "
                         "(recommended) is a single file, haven/history.db in Home Assistant's configuration folder, "
                         "so Home Assistant's backups include it. Memory keeps only the last 24 hours. Prometheus is "
                         "optional: choose it only if you run a Prometheus server.")


# Haven NUT in Docker: what it doesn't serve (no high availability, no Ecowitt, no other integrations' sign-ins).
NUT_BLOCKED_PATHS = ("/api/ha", "/api/ecowitt", "/ecowitt", "/api/settings/aqara", "/api/settings/ring",
                     "/api/settings/hue", "/api/aqara", "/api/ring")


def path_blocked(path: str) -> bool:
    """HACS bridge: is this Haven path one the HACS edition doesn't serve?"""
    return any(path == p or path.startswith(p + "/") for p in HACS_BLOCKED_PATHS)


def nut_blocked(path: str) -> bool:
    """Haven NUT in Docker: a path of a feature it doesn't have (answered 404)."""
    return NUT and any(path == p or path.startswith(p + "/") for p in NUT_BLOCKED_PATHS)
