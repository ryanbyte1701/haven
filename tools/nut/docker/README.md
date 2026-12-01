# {{name}}

UPS monitoring for **NUT** (Network UPS Tools) servers, in Docker. Point it at a UniFi UPS, at the NUT server on
your Synology or QNAP, or at a Raspberry Pi running `upsd`, and see every UPS on one page: whether it's on mains or
on battery, how much charge and runtime it has, its load and power draw, and how all of that changed over the last
hours, days or year.

![{{name}}](images/ups-desktop.png)

> **Generated** from [{{source_repo}}](https://github.com/{{source_repo}}) (`tools/nut`): this is Haven's UPS
> monitoring on its own. Report problems and suggest changes there. There is also a
> [Home Assistant version]( https://github.com/{{hacs_repo}}).

## What it shows

- **Every UPS on every NUT server.** Add as many servers as you have. A server that serves several UPSes (a NAS
  with two UPSes on USB, a Pi) shows all of them, or just the one you name.
- **Status at a glance:** online, on battery, battery low, off. A UPS on battery or low moves to the top and turns
  amber or red. Charging, *replace battery* and overload flags are shown when the UPS reports them.
- **Charge gauge with runtime**, plus load, power (W), input and output voltage and battery voltage.
- **History:** charge and load charts for 4 hours, 24 hours, 7 days, 30 days or a year, and a **power use** chart
  with each UPS's share, average, peak and energy (kWh). Kept in a small SQLite file (or Prometheus).
- **Every NUT variable** the UPS reports (model, serial, firmware, battery date, transfer voltages, self-test
  result, …) in a table under each UPS.
- **Alerts:** Automations can react when a UPS goes on battery, gets low or comes back: show a notification in the
  dashboard and call a webhook (ntfy, Pushover, Discord, a Home Assistant webhook…).
- **Read-only.** It never sends a command to a UPS: no shutdowns, no beeper changes, no tests.
- Light and dark themes, phone and desktop layouts, accounts with roles (and a view-only mode), HTTPS, an
  anonymous diagnostics file for troubleshooting.

| Phone | Settings |
|---|---|
| ![Phone](images/ups-phone.png) | ![Settings](images/settings.png) |

## Install

1. Make a folder (Synology: e.g. `docker/haven-nut` in File Station) and put
   [docker-compose.yml](docker-compose.yml) in it.
2. `docker compose up -d`, or in Synology **Container Manager → Project → Create**, pick the folder and use the
   file as it is.
3. Open **http://YOUR-NAS:{{http_port}}** and sign in with **admin / haven-admin**. It asks you to choose your own
   password right away.
4. **Settings → UPS / NUT servers → Add UPS**: the server's address, port 3493, and the user name and password if
   the server needs them.

The image is `{{image}}:latest` (Intel/AMD and ARM64). Ports {{http_port}} (HTTP) and {{https_port}} (HTTPS,
self-signed) are published so it can run next to Haven (1701/1702) on the same NAS; change the left-hand numbers in
`docker-compose.yml` if you want others.

### Where your UPS's NUT server is

| UPS | Turn on its NUT server |
|---|---|
| UniFi UPS Tower / UPS-2U | UniFi Network → the UPS → Settings → **NUT Server** (give the UPS a fixed IP) |
| Any UPS on USB to a Synology | DSM → Control Panel → Hardware & Power → UPS → **Enable network UPS server**, and allow the IP of the machine running Haven NUT. User `monuser`, password `secret`, UPS name `ups` |
| Any UPS on USB to a QNAP | Control Panel → System → Power → UPS → **Network UPS master**, and allow the IP. UPS name `qnapups` |
| Raspberry Pi / Linux | the `nut` package (`upsd` listening on the LAN: `LISTEN 0.0.0.0 3493` in upsd.conf) |

## Try it without a UPS

`python tools/fake_upsd.py` starts a pretend NUT server with two UPSes on port 3493 (add `--outage` to put one on
battery). Add `127.0.0.1` (or the machine's address) as a server in Settings.

## Your data

Settings, accounts and automations are in `./config`; history, sign-in sessions and the HTTPS certificate in
`./data`. Nothing leaves your network: it talks only to your NUT servers (and, for the clock, an NTP server you can
change in Settings → Date & time).

## License

MIT, like Haven.
