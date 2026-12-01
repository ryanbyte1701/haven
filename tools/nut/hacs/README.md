# {{name}} for Home Assistant

UPS monitoring for **NUT** (Network UPS Tools) servers, in Home Assistant's sidebar. Point it at a UniFi UPS, at the
NUT server on your Synology or QNAP, or at a Raspberry Pi running `upsd`, and see every UPS on one page: whether it's
on mains or on battery, how much charge and runtime it has, its load and power draw, and how all of that changed
over the last hours, days or year.

![{{name}}](images/ups-desktop.png)

> **Generated** from [{{source_repo}}](https://github.com/{{source_repo}}) (`tools/nut`): this is Haven's UPS
> monitoring on its own. Report problems and suggest changes there. There is also a
> [Docker version](https://github.com/{{docker_repo}}).

## What it shows

- **Every UPS on every NUT server.** Add as many servers as you have. A server that serves several UPSes shows all
  of them, or just the one you name.
- **Status at a glance:** online, on battery, battery low, off. A UPS on battery or low moves to the top and turns
  amber or red. Charging, *replace battery* and overload flags are shown when the UPS reports them.
- **Charge gauge with runtime**, plus load, power (W), input and output voltage and battery voltage.
- **History:** charge and load charts for 4 hours to a year, and a **power use** chart with each UPS's share,
  average, peak and energy (kWh), kept in `haven_nut/history.db` in your configuration folder (so Home Assistant's
  backups include it).
- **Every NUT variable** the UPS reports, in a table under each UPS.
- **Alerts:** Automations can react when a UPS goes on battery, gets low or comes back: a notification in the
  dashboard and a webhook (a Home Assistant webhook automation, ntfy, Pushover, Discord…).
- **Read-only.** It never sends a command to a UPS.
- Signs you in with Home Assistant: Home Assistant admins can change its settings, everyone else can look.

It talks to the NUT server directly, so it doesn't need Home Assistant's own NUT integration (and doesn't change
it: you can keep both). It is separate from **Haven for Home Assistant** too: both can be installed at once.

## Install

1. HACS → ⋮ → **Custom repositories** → `https://github.com/{{hacs_repo}}`, type **Integration**.
2. Find **{{name}}** in HACS, **Download**, and restart Home Assistant.
3. **Settings → Devices & services → Add integration → {{name}}**. It appears in the sidebar.
4. In {{name}}: **Settings → UPS / NUT servers → Add UPS**: the server's address, port 3493, and the user name and
   password if the server needs them.

### Where your UPS's NUT server is

| UPS | Turn on its NUT server |
|---|---|
| UniFi UPS Tower / UPS-2U | UniFi Network → the UPS → Settings → **NUT Server** (give the UPS a fixed IP) |
| Any UPS on USB to a Synology | DSM → Control Panel → Hardware & Power → UPS → **Enable network UPS server**, and allow Home Assistant's IP. User `monuser`, password `secret`, UPS name `ups` |
| Any UPS on USB to a QNAP | Control Panel → System → Power → UPS → **Network UPS master**, and allow the IP. UPS name `qnapups` |
| Home Assistant's NUT add-on, a Pi, Linux | its address and port 3493 (the add-on: `a0d7b954-nut`, with the user you set in the add-on) |

## License

MIT, like Haven.
