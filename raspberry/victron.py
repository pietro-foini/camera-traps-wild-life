import asyncio
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from bleak import BleakScanner
from dotenv import load_dotenv
from victron_ble.devices import detect_device_type

load_dotenv(Path(__file__).parent / ".env")

SITE = os.environ["SITE"]
VICTRON_MAC = os.environ["VICTRON_MAC"].replace(":", "").upper()
VICTRON_KEY = os.environ["VICTRON_KEY"]
VICTRON_API_URL = os.environ["VICTRON_API_URL"]
VICTRON_SENSE_MAC = os.environ["VICTRON_SENSE_MAC"].replace(":", "").upper()
VICTRON_SENSE_KEY = os.environ["VICTRON_SENSE_KEY"]

SCAN_TIMEOUT_SEC = 15.0
HTTP_TIMEOUT_SEC = 15.0
VICTRON_MANUFACTURER_ID = 0x02E1


def send_to_server(reading: dict[str, Any]) -> None:
    """Sends a single reading directly to FastAPI; drops it if offline."""
    req = urllib.request.Request(
        VICTRON_API_URL,
        data=json.dumps(reading).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_SEC) as resp:
            print(f"Sent to server successfully (HTTP {resp.status}).")
    except (urllib.error.URLError, TimeoutError) as e:
        print(f"Connection failed, reading skipped: {e}")


async def read_victron_once() -> dict[str, Any] | None:
    done = asyncio.Event()
    result: dict[str, Any] = {}

    def callback(device: Any, adv_data: Any) -> None:
        addr = device.address.replace(":", "").upper()
        if addr not in (VICTRON_MAC, VICTRON_SENSE_MAC):
            return

        raw = adv_data.manufacturer_data.get(VICTRON_MANUFACTURER_ID)
        if not raw or not raw.startswith(b"\x10"):
            return

        parser_cls = detect_device_type(raw)
        if not parser_cls:
            return

        try:
            if addr == VICTRON_MAC and "state" not in result:
                parsed = parser_cls(VICTRON_KEY).parse(raw)
                cs = parsed.get_charge_state()
                result.update(
                    {
                        "site": SITE,
                        "state": getattr(cs, "name", str(cs)),
                        "battery_v": parsed.get_battery_voltage(),
                        "battery_a": parsed.get_battery_charging_current(),
                        "solar_w": parsed.get_solar_power(),
                        "yield_wh": parsed.get_yield_today(),
                        "load_a": parsed.get_external_device_load(),
                        "recorded_at": datetime.now(timezone.utc).isoformat(),
                    }
                )
            elif addr == VICTRON_SENSE_MAC and "battery_temp_c" not in result:
                parsed = parser_cls(VICTRON_SENSE_KEY).parse(raw)
                result["battery_temp_c"] = parsed.get_temperature()
        except Exception as e:
            print(f"Error decoding Victron BLE packet: {e}")

        if "state" in result and "battery_temp_c" in result:
            done.set()

    scanner = BleakScanner(detection_callback=callback)
    await scanner.start()
    try:
        await asyncio.wait_for(done.wait(), timeout=SCAN_TIMEOUT_SEC)
    except asyncio.TimeoutError:
        pass
    finally:
        await scanner.stop()

    return result if "state" in result else None


def main() -> None:
    print(f"Reading Victron status for site '{SITE}'...")
    data = asyncio.run(read_victron_once())

    if not data:
        print(f"No BLE signal received within {SCAN_TIMEOUT_SEC}s.")
        sys.exit(1)

    print(f"Timestamp : {data['recorded_at']}")
    print(f"State     : {data['state']}")
    print(f"Battery   : {data['battery_v']} V ({data['battery_a']} A)")
    print(f"Solar     : {data['solar_w']} W (Today: {data['yield_wh']} Wh)")
    print(f"Load      : {data['load_a']} A")
    print(f"Battery T : {data.get('battery_temp_c')} °C")

    send_to_server(data)


if __name__ == "__main__":
    main()
