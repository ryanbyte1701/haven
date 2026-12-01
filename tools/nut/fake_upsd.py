#!/usr/bin/env python3
"""A pretend NUT server (upsd) with two UPSes, for trying Haven NUT without a UPS and for its tests and screenshots.

    python tools/nut/fake_upsd.py                 # listens on 127.0.0.1:3493
    python tools/nut/fake_upsd.py --port 3494 --outage

Then add the server in Haven NUT → Settings → UPS / NUT servers (host 127.0.0.1, port 3493). It answers the read
commands Haven uses (LIST UPS, LIST VAR, USERNAME, PASSWORD, LOGOUT); the readings drift a little every few
seconds. --outage puts the rack UPS on battery, slowly draining. Stdlib only.
"""
from __future__ import annotations

import argparse
import asyncio
import math
import time

START = time.time()


def ups_vars(outage: bool) -> dict[str, dict[str, str]]:
    t = time.time() - START
    wobble = math.sin(t / 20)
    rack_load = 31 + 4 * wobble
    rack = {
        "device.mfr": "Ubiquiti", "device.model": "UPS Tower", "device.serial": "F4E2C6A1B9D0", "device.type": "ups",
        "ups.mfr": "Ubiquiti", "ups.model": "UPS Tower", "ups.firmware": "1.4.12", "ups.beeper.status": "enabled",
        "ups.load": f"{rack_load:.0f}", "ups.realpower.nominal": "1350", "ups.power.nominal": "1500",
        "ups.test.result": "Done and passed", "ups.timer.shutdown": "-1", "ups.delay.shutdown": "20",
        "battery.type": "PbAc", "battery.voltage.nominal": "48", "battery.charge.low": "20",
        "input.voltage.nominal": "120", "input.frequency": "60.0", "output.frequency": "60.0",
        "driver.name": "usbhid-ups", "driver.version": "2.8.2",
    }
    if outage:
        drained = min(80.0, t / 6)
        rack.update({"ups.status": "OB DISCHRG", "battery.charge": f"{max(15, 97 - drained):.0f}",
                     "battery.runtime": f"{max(300, 2580 - t * 9):.0f}", "battery.voltage": f"{51.2 - drained / 20:.1f}",
                     "input.voltage": "0.0", "output.voltage": "120.0"})
    else:
        rack.update({"ups.status": "OL", "battery.charge": "100", "battery.runtime": f"{2580 - 120 * wobble:.0f}",
                     "battery.voltage": "54.6", "input.voltage": f"{121.4 + wobble:.1f}", "output.voltage": "120.0"})
    office = {
        "device.mfr": "American Power Conversion", "device.model": "Back-UPS ES 600M1", "device.type": "ups",
        "ups.mfr": "American Power Conversion", "ups.model": "Back-UPS ES 600M1", "ups.firmware": "928.a8 .D",
        "ups.status": "OL CHRG", "ups.load": f"{12 + 2 * math.cos(t / 15):.0f}", "ups.realpower.nominal": "330",
        "battery.charge": f"{min(100, 86 + t / 30):.0f}", "battery.runtime": "2940", "battery.voltage": "13.4",
        "battery.type": "PbAc", "battery.mfr.date": "2024/03/18", "input.voltage": f"{120.8 + wobble:.1f}",
        "input.sensitivity": "medium", "input.transfer.high": "144", "input.transfer.low": "88",
        "driver.name": "usbhid-ups", "driver.version": "2.8.2",
    }
    return {"rack": rack, "office": office}


DESCRIPTIONS = {"rack": "Network rack", "office": "Office desk"}


def handler(outage: bool):
    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            while line := await reader.readline():
                cmd = line.decode(errors="replace").strip()
                parts = cmd.split()
                if cmd == "LIST UPS":
                    body = "".join(f'UPS {n} "{d}"\n' for n, d in DESCRIPTIONS.items())
                    writer.write(f"BEGIN LIST UPS\n{body}END LIST UPS\n".encode())
                elif len(parts) == 3 and parts[:2] == ["LIST", "VAR"] and parts[2] in DESCRIPTIONS:
                    name = parts[2]
                    body = "".join(f'VAR {name} {k} "{v}"\n' for k, v in sorted(ups_vars(outage)[name].items()))
                    writer.write(f"BEGIN LIST VAR {name}\n{body}END LIST VAR {name}\n".encode())
                elif parts[:1] in (["USERNAME"], ["PASSWORD"]):
                    writer.write(b"OK\n")
                elif cmd == "LOGOUT":
                    writer.write(b"OK Goodbye\n")
                    await writer.drain()
                    break
                else:
                    writer.write(b"ERR UNKNOWN-COMMAND\n")
                await writer.drain()
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            writer.close()
    return handle


async def serve(host: str, port: int, outage: bool) -> None:
    srv = await asyncio.start_server(handler(outage), host, port)
    print(f"fake upsd on {host}:{srv.sockets[0].getsockname()[1]} (UPSes: {', '.join(DESCRIPTIONS)})", flush=True)
    async with srv:
        await srv.serve_forever()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=3493)
    ap.add_argument("--outage", action="store_true", help="the rack UPS is on battery")
    a = ap.parse_args()
    try:
        asyncio.run(serve(a.host, a.port, a.outage))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
