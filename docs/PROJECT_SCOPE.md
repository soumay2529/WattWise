# WattWise project scope

## Repository target

This repository is for the local-hosted prototype. Flask runs on the laptop, SQLite stores data on the laptop, and the browser dashboard is opened over localhost. A physical ESP8266 controller can communicate over the same local network when configured with the laptop's LAN address.

## Explicitly out of scope

- Public website or public dashboard
- Render, Railway, Vercel, or other cloud hosting configuration
- Cloud database or remote persistence
- Public internet access to the device API

## Hardware documentation status

The current physical prototype is ESP8266 NodeMCU + one-channel relay + LED indicator/load, using Wi-Fi/NTP. The ESP32/RTC sketch found in the supplied archive does not match that hardware and must not be presented as compatible firmware. Add the verified ESP8266 sketch once its tested source is available.
