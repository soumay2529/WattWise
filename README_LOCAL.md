# Local setup reference

## Requirements

- Windows 10/11
- Python 3.11 or 3.12 recommended
- A modern browser
- Optional ESP8266 NodeMCU hardware on the same Wi-Fi/LAN

## Quick start

1. Clone or download the repository.
2. Double-click `INSTALL_WATTWISE.bat` once. It creates `.venv`, installs dependencies and initializes SQLite.
3. Double-click `START_WATTWISE.bat`.
4. Open `http://127.0.0.1:5000`.
5. Double-click `STOP_WATTWISE.bat` to stop the server.

## Manual start

```powershell
py -3 -m venv .venv
.venv\\Scripts\\python.exe -m pip install -r requirements.txt
.venv\\Scripts\\python.exe -c "from app import init_db; init_db()"
.venv\\Scripts\\python.exe run.py
```

## Local database

SQLite is created at `data/wattwise.db`. It is excluded from Git so schedules and runtime state stay local. Back it up separately while WattWise is stopped.

## Device API

The controller sends `X-Device-Token`, matched against `WATTWISE_DEVICE_TOKEN`. The current source includes a development fallback token; set a private environment value for shared-network use and set the same value in device firmware. Never commit Wi-Fi credentials or real tokens.

## Safety

Test relay control with a low-voltage load first. Do not work on exposed 230V mains wiring. Use qualified supervision for mains-connected loads.
