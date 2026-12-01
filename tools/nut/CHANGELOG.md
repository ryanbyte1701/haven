# Changelog

Changes to Haven NUT (Docker and Home Assistant). Generated from
[ryanbyte1701/haven](https://github.com/ryanbyte1701/haven/blob/main/tools/nut/CHANGELOG.md), where Haven NUT is built.

## 2026-11-30

First release: Haven's UPS monitoring on its own.
- Every UPS on any number of NUT servers (UniFi UPS, Synology, QNAP, a Raspberry Pi running upsd…).
- A panel per UPS: status, charge gauge with runtime, load, power, input/output and battery voltage, charging,
  replace-battery and overload flags, charge and load history, and every NUT variable the UPS reports.
- Power use across all UPSes (now, average, peak, energy) for 4 hours to a year.
- Automations for alerts when the power goes out or comes back (dashboard notifications, webhooks).
- History in SQLite (or Prometheus), Appearance (themes, colours, card and chart styles), Diagnostics.
- Docker: accounts and roles, HTTPS, ports 3501/3502 so it can run next to Haven.
- Home Assistant: its own sidebar panel and Home Assistant sign-in; it can be installed next to Haven for Home
  Assistant and next to Home Assistant's own NUT integration.
