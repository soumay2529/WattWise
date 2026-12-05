# WattWise — Local Home Energy Management System

WattWise is a locally hosted Flask-based Home Energy Management System prototype. It demonstrates time-of-day tariffs, appliance scheduling, relay control, device heartbeat monitoring, and an accelerated demo clock.

> **Local-hosting only:** Flask, the dashboard, and SQLite run on the user's own Windows laptop. This repository does not deploy a public website or cloud service.

## Quick start (Windows)

1. Clone or download this repository.
2. Open the project folder.
3. Double-click `INSTALL_WATTWISE.bat` once.
4. Double-click `START_WATTWISE.bat`.
5. Open `http://127.0.0.1:5000` if it does not open automatically.
6. Double-click `STOP_WATTWISE.bat` to stop the local server.

Python 3.11 or 3.12 is recommended. The installer creates a local `.venv`, installs requirements, and initializes the SQLite database.

## Local data

The database is created at `data/wattwise.db`. It is intentionally excluded from Git because it can contain local schedules and prototype state. Back it up separately while the app is stopped.

## Device connection

The device API uses the `X-Device-Token` header and checks it against `WATTWISE_DEVICE_TOKEN`. The current development fallback is `change-this-device-token`; set a private environment value for shared-network use and configure the device with the same value. Never commit Wi-Fi credentials or real tokens.

The current physical prototype is ESP8266 NodeMCU + one-channel relay + LED indicator/load using Wi-Fi/NTP. The ESP32/RTC firmware found in an earlier project archive is not included because it does not match that hardware. Add the verified ESP8266 sketch when its tested source is ready.

## Important notes

- The sample ₹4 / ₹6 / ₹10 tariff bands are demonstration assumptions, not verified utility rates.
- Test relay logic with a low-voltage load first. Mains wiring requires qualified supervision.
- This repository is for local operation only; no cloud deployment configuration is included.

See `docs/PROJECT_SCOPE.md` for scope and `README_LOCAL.md` for full local setup details.
