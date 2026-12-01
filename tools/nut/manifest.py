"""What Haven NUT ships. Read by tools/nut/build.py; checked by tests/test_nut_build.py.

Haven NUT is Haven's UPS monitoring on its own: the NUT client (app/adapters/nut.py), the UPS page, history,
Automations (alerts when the power goes out), Appearance, Diagnostics and sign-in. It is built from this
repository into two repositories, like the Home Assistant edition:

    ryanbyte1701/haven-nut        Docker: the image ghcr.io/ryanbyte1701/haven-nut
    ryanbyte1701/haven-nut-hacs   Home Assistant (HACS): the integration "haven_nut", next to Haven's own

The core (app/*.py, app/static/**) is the same code as Haven; what makes it Haven NUT is app/product.py
(PRODUCT = "nut", written by the build), read by app/edition.py. Integrations are DEFAULT-DENY: only NUT_ADAPTERS.
"""

# app/adapters/*.py shipped: the registry, the base class and the NUT client. Nothing else, ever.
NUT_ADAPTERS = {
    "__init__.py": "the adapter registry (product-aware, app/edition.py)",
    "base.py": "the Adapter base class",
    "nut.py": "UPS monitoring (pure-Python NUT protocol client)",
}

# app/*.py the Docker build leaves out (default-allow for everything else). The Home Assistant build uses
# tools/hacs/manifest.py OG_ONLY_CORE instead, like Haven for Home Assistant.
DOCKER_SKIP_CORE = {
    "aqara_login.py": "sign-in helper of the Aqara integration (not shipped)",
    "ring_login.py": "sign-in helper of the Ring integration (not shipped)",
}

# Python packages for the Docker image (copied with their version specifiers from requirements.txt).
# The Home Assistant build installs only HACS_REQUIREMENTS (Home Assistant brings the rest).
DOCKER_REQUIREMENTS = ["fastapi", "starlette", "uvicorn", "httpx", "pyyaml", "python-multipart", "cryptography"]
HACS_REQUIREMENTS = ["fastapi", "starlette", "httpx"]

NAME = "Haven NUT"
SOURCE_REPO = "ryanbyte1701/haven"
DOCKER_REPO = "ryanbyte1701/haven-nut"
HACS_REPO = "ryanbyte1701/haven-nut-hacs"
IMAGE = "ghcr.io/ryanbyte1701/haven-nut"
CODEOWNERS = ["@ryanbyte1701"]

# Home Assistant integration: its own domain, URLs, panel and data folder, so it runs next to Haven for Home
# Assistant without either one seeing the other's files, settings or environment.
DOMAIN = "haven_nut"
PANEL_URL_PATH = "haven-nut"
DATA_FOLDER = "haven_nut"
PANEL_ICON = "mdi:battery-charging-high"

# Ports in Docker: the container uses Haven's (1701 HTTP, 1702 HTTPS); docker-compose.yml publishes them as
# 3501 and 3502, so Haven NUT and Haven can run on the same NAS.
HTTP_PORT, HTTPS_PORT = 3501, 3502
