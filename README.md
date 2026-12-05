# WattWise — Time-of-Day Tariff-Based Home Energy Management System

WattWise is a **locally hosted Home Energy Management System (HEMS) prototype** built with Python, Flask, SQLite, a browser dashboard, and an ESP8266-based relay controller.

The project has grown beyond a basic tariff display. It now combines tariff profiles, cost-aware appliance scheduling, schedule monitoring, device communication, manual overrides, and a compressed demo clock for quick demonstrations.

> **Hosting model:** WattWise runs on your own Windows laptop. This repository is a source-code backup and development repository; it is **not** a deployed public website and does not require a cloud backend.

## Current capabilities

### 1. Tariff profiles and time-of-day pricing
- Configurable utility/provider profiles are included for KSEB, Tata Power Mumbai, Adani Electricity Mumbai, TPDDL, BSES Rajdhani, and BESCOM.
- Profiles contain time bands, base energy-rate bands, source/order references, effective dates, and verification labels.
- The dashboard/API can return the active tariff schedule and the selected consumer profile.
- Tariff estimates represent the configured energy-charge model; they are not a complete electricity bill.

**Important:** Provider availability, tariff values, ToD eligibility, meter requirements, and effective dates depend on the consumer category and current regulator/utility orders. Verify the applicable official order and your own connection details before using any rate for a real-world decision. The prototype does not replace a utility bill or official tariff calculator.

### 2. Cost-aware appliance scheduling
- Create appliance schedules using appliance name, rated power, duration, and deadline.
- The scheduler evaluates available tariff windows in 15-minute slots and selects a low-estimated-cost feasible window.
- It can prevent overlapping schedules on the same relay channel while allowing different channels to be scheduled independently.
- Estimated energy use, planned cost, comparison cost, and estimated savings are returned for dashboard display.
- Planned, active, upcoming, and completed schedules are tracked.

### 3. Accelerated demonstration clock
- Demo mode runs at **60× speed**.
- One simulated hour passes in one real minute.
- A complete simulated 24-hour day takes 24 real minutes.
- The clock can be enabled, started, stopped, and reset for classroom/project demonstrations.
- Scheduling inputs are interpreted in demo-time units while demo mode is active.

### 4. Device and relay monitoring
- Device command polling and heartbeat endpoints support controller communication.
- The dashboard can display online/offline state, last-seen information, relay state, active appliances, and channel information.
- Manual override modes include automatic operation and force-off control.
- A simulator endpoint is available for software-side demonstrations without the physical controller.

### 5. Dashboard and local persistence
- Flask serves the browser dashboard and JSON API.
- SQLite stores tariff data, appliance/channel configuration, schedules, device state, tariff profile, and demo-clock state.
- The database is created automatically in `data/wattwise.db` when the application starts.

## Prototype hardware status

The current hardware work has been extended to **up to four relay channels**. The project is designed so additional relay channels/appliances can be added as the hardware setup is expanded.

**Testing status:** So far, the **bulb is the only load physically tried/tested**. The other relay channels are part of the expanded setup, but this README does not claim that other appliances or loads have been tested.

- Controller: ESP8266 NodeMCU
- Relay setup: up to four relay channels
- Tested load: bulb only
- Network/time: Wi-Fi with NTP-based time synchronization

The software's logical appliance list and the physical relay/load testing status are separate: a channel appearing in the dashboard does not by itself mean that a corresponding appliance has been physically connected and validated. The older ESP32 firmware from an earlier project version is intentionally not included because it does not match the current ESP8266 hardware. The final tested ESP8266 firmware will be added separately when it is ready.

## Technology stack

- Python 3
- Flask
- SQLite
- HTML, CSS, JavaScript (dashboard)
- ESP8266 NodeMCU firmware (hardware integration)

## Run locally on Windows

### Requirements
- Windows 10/11
- Python 3.11 or 3.12 recommended
- Git (to clone the repository)
- A modern browser

### Setup

Open Command Prompt in the cloned `WattWise` folder and run:

```cmd
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe run.py
```

Then open:

```text
http://127.0.0.1:5000
```

The server runs until you stop it with `Ctrl+C` in the Command Prompt window.

The application currently binds to `0.0.0.0` so a controller on the same trusted local network can reach it. Use it on a trusted network and keep the device token private; do not expose the development server directly to the internet.

## Local data and secrets

- SQLite data is stored in `data/wattwise.db`.
- The database, virtual environment, Python cache, local runtime files, and environment files are excluded from Git.
- Back up the database separately while the application is stopped.
- Device requests use the `X-Device-Token` header and compare it with `WATTWISE_DEVICE_TOKEN`.
- The source currently has a development fallback token. Set a private token through the environment and configure the controller with the same value before using the device API on a shared network.
- Never commit Wi-Fi credentials, private tokens, database files, or other personal runtime data.

## Main API routes

| Route | Purpose |
|---|---|
| `GET /` | Dashboard |
| `GET /api/status` | Dashboard state, tariff, device, schedules, and savings summary |
| `GET /api/tariffs` | Active tariff bands |
| `GET, POST /api/tariff-profile` | Read/update selected utility and monthly consumption profile |
| `POST /api/schedule` | Create an optimized appliance schedule |
| `DELETE /api/schedule/<id>` | Delete a schedule |
| `GET /api/device/command` | Authenticated controller command/state poll |
| `POST /api/device/heartbeat` | Authenticated device heartbeat |
| `POST /api/device/override` | Set automatic or force-off mode |
| `POST /api/demo/clock` | Control accelerated demo clock |
| `POST /api/demo/reset` | Reset demo schedules and runtime state |
| `POST /api/simulator/tick` | Simulate controller activity |

Device routes that require authentication expect the `X-Device-Token` header.

## Safety and project limitations

- Start with a low-voltage test load. Do not connect household mains wiring as a student DIY experiment; use qualified supervision and properly rated isolation/protection.
- Estimated kWh, cost, and savings are software calculations based on configured appliance power, schedule duration, and tariff data. They are not measured energy readings.
- The prototype does not include a certified smart meter, utility billing integration, or cloud hosting.
- Keep the Flask development server and device API on a trusted private network.

## Repository structure

```text
WattWise/
├── app.py
├── run.py
├── requirements.txt
├── templates/
│   └── index.html
├── data/
│   └── .gitkeep
├── docs/
│   └── PROJECT_SCOPE.md
├── README.md
└── README_LOCAL.md
```

See [README_LOCAL.md](README_LOCAL.md) for a concise setup reference and [docs/PROJECT_SCOPE.md](docs/PROJECT_SCOPE.md) for the project scope.
