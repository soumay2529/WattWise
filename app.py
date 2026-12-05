import os
import sqlite3
from datetime import datetime, timedelta
from flask import Flask, jsonify, request, render_template

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(ROOT, "data")
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.environ.get("WATTWISE_DB_PATH", os.path.join(DATA_DIR, "wattwise.db"))
DEVICE_TOKEN = os.environ.get("WATTWISE_DEVICE_TOKEN", "change-this-device-token")
app = Flask(__name__)
app.config["JSON_SORT_KEYS"] = False

DEMO_SPEED = 60.0
DEMO_TOTAL_SIM_MINUTES = 24 * 60  # 1440 sim minutes = 24 real minutes at 60x

# Multi-City / Multi-Supplier SERC ToD Tariff Catalog
UTILITY_PROVIDERS = {
    "KSEB": {
        "supplier_code": "KSEB",
        "city": "Kerala (Kochi / TVM)",
        "state": "Kerala",
        "provider": "Kerala State Electricity Board Limited (KSEB)",
        "short_provider": "KSEB Limited — Kerala",
        "consumer_category": "LT-I Domestic (>250 units/month)",
        "verification_status": "VERIFIED",
        "effective_from": "2024-12-05",
        "effective_to": "2027-03-31",
        "order_title": "KSERC Order OP No. 18/2023 dated 05 Dec 2024 & Clarification 03 Jan 2025",
        "order_url": "https://dev.erckerala.org/api/storage/orders/DHbrNDrCvxmdGffDdSjHklbBvcbgp7RRxXEdQPSl.pdf",
        "secondary_title": "KSERC Clarification No. 427/D(T)/2023/KSERC",
        "secondary_url": "https://dev.erckerala.org/api/storage/other_documents/xPKx44zIN4J8LAKZU4K3thdr5JggllumEo6xJoGU.pdf",
        "eligibility_note": "Domestic ToD applies above 250 units/month (single-phase & three-phase) with a ToD-compatible meter.",
        "rate_basis": "KSERC-approved percentage of the ruling domestic energy charge; energy-charge component only.",
        "bands": [
            (251, 300, 6.75, "251–300 units"),
            (301, 350, 7.60, "301–350 units"),
            (351, 400, 7.95, "351–400 units"),
            (401, 500, 8.25, "401–500 units"),
            (501, 5000, 8.20, "Above 500 units"),
        ],
        "tod_slots": [
            ("DAYTIME · 10% REBATE", "06:00", "18:00", "mult", 0.90, -10),
            ("EVENING PEAK · 25% SURCHARGE", "18:00", "22:00", "mult", 1.25, 25),
            ("NIGHT · NORMAL RATE", "22:00", "06:00", "mult", 1.00, 0),
        ],
    },
    "MUMBAI_TATA": {
        "supplier_code": "MUMBAI_TATA",
        "city": "Mumbai",
        "state": "Maharashtra",
        "provider": "The Tata Power Company Ltd. (TPC-D Mumbai)",
        "short_provider": "Tata Power-D — Mumbai",
        "consumer_category": "LT Residential / Smart-Meter ToD Scenario",
        "verification_status": "SERC_ORDER",
        "effective_from": "2025-04-01",
        "effective_to": "2027-03-31",
        "order_title": "MERC MYT Order Case No. 210 of 2024 (5th Control Period)",
        "order_url": "https://www.tatapower.com/regulatory/licence-area-mumbai/regulatory-filings/distribution-business-schedule-of-electricity-tariff/Final-MYT-Order-TPC-D-Case-No.-210-of-2024.pdf",
        "secondary_title": "MERC 5th MYT Control Period ToD Schedule",
        "secondary_url": "https://www.tatapower.com/",
        "eligibility_note": "MERC 5th MYT Order defines Solar Hours (09:00–17:00) rebate & Evening Peak (17:00–24:00) +20% surcharge; residential smart-meter ToD rollout applies per MERC conditions.",
        "rate_basis": "MERC-approved Mumbai residential slab energy charge with 5th MYT ToD slot adjustments (excludes FAC, wheeling & taxes).",
        "bands": [
            (0, 300, 5.25, "101–300 units"),
            (301, 350, 7.15, "301–350 units"),
            (351, 400, 7.15, "351–400 units"),
            (401, 500, 7.15, "401–500 units"),
            (501, 5000, 8.25, "Above 500 units"),
        ],
        "tod_slots": [
            ("NIGHT · NORMAL RATE", "00:00", "06:00", "mult", 1.00, 0),
            ("MORNING · NORMAL RATE", "06:00", "09:00", "mult", 1.00, 0),
            ("SOLAR HOURS · 15% REBATE", "09:00", "17:00", "mult", 0.85, -15),
            ("EVENING PEAK · 20% SURCHARGE", "17:00", "24:00", "mult", 1.20, 20),
        ],
    },
    "MUMBAI_ADANI": {
        "supplier_code": "MUMBAI_ADANI",
        "city": "Mumbai",
        "state": "Maharashtra",
        "provider": "Adani Electricity Mumbai Limited (AEML-D)",
        "short_provider": "Adani Electricity — Mumbai",
        "consumer_category": "LT-I Residential / Smart-Meter ToD Scenario",
        "verification_status": "SERC_ORDER",
        "effective_from": "2025-04-01",
        "effective_to": "2027-03-31",
        "order_title": "MERC MYT Order Case No. 211 of 2024 (AEML-D FY 2025–27)",
        "order_url": "https://www.adanielectricity.com/tariff",
        "secondary_title": "Adani Electricity Mumbai Tariff Schedule",
        "secondary_url": "https://www.adanielectricity.com/tariff",
        "eligibility_note": "MERC ToD slots apply compulsorily to >20 kW LT/HT categories and optionally/via smart meters for residential consumers.",
        "rate_basis": "MERC-approved AEML-D residential energy rate with MERC ToD slot multipliers (excludes FAC & electricity duty).",
        "bands": [
            (0, 300, 5.55, "101–300 units"),
            (301, 350, 7.45, "301–350 units"),
            (351, 400, 7.45, "351–400 units"),
            (401, 500, 7.45, "401–500 units"),
            (501, 5000, 8.55, "Above 500 units"),
        ],
        "tod_slots": [
            ("NIGHT · NORMAL RATE", "00:00", "06:00", "mult", 1.00, 0),
            ("MORNING · NORMAL RATE", "06:00", "09:00", "mult", 1.00, 0),
            ("SOLAR HOURS · 15% REBATE", "09:00", "17:00", "mult", 0.85, -15),
            ("EVENING PEAK · 20% SURCHARGE", "17:00", "24:00", "mult", 1.20, 20),
        ],
    },
    "DELHI_TPDDL": {
        "supplier_code": "DELHI_TPDDL",
        "city": "New Delhi",
        "state": "Delhi",
        "provider": "Tata Power Delhi Distribution Ltd. (TPDDL)",
        "short_provider": "Tata Power-DDL — Delhi",
        "consumer_category": "Domestic (3-Phase Optional / >10 kW ToD)",
        "verification_status": "SERC_ORDER",
        "effective_from": "2024-04-01",
        "effective_to": "2027-03-31",
        "order_title": "DERC Tariff Schedule & ToD Regulations (TPDDL)",
        "order_url": "https://www.derc.gov.in/",
        "secondary_title": "TPDDL Official Tariff Schedule",
        "secondary_url": "https://www.tatapower-ddl.com/",
        "eligibility_note": "In Delhi (DERC), ToD is mandatory for non-domestic >10 kW/kVA and optional for 3-phase domestic smart-meter connections (±20% ToD differential).",
        "rate_basis": "DERC domestic energy slab rate with ±20% ToD peak/off-peak adjustment (excludes PPAC, fixed charges & subsidy).",
        "bands": [
            (0, 300, 4.50, "201–400 units"),
            (301, 350, 4.50, "201–400 units"),
            (351, 400, 4.50, "201–400 units"),
            (401, 500, 6.50, "401–800 units"),
            (501, 5000, 7.00, "Above 800 units"),
        ],
        "tod_slots": [
            ("OFF-PEAK · 20% REBATE", "03:00", "09:00", "mult", 0.80, -20),
            ("MORNING · NORMAL RATE", "09:00", "14:00", "mult", 1.00, 0),
            ("AFTERNOON PEAK · 20% SURCHARGE", "14:00", "17:00", "mult", 1.20, 20),
            ("EVENING · NORMAL RATE", "17:00", "22:00", "mult", 1.00, 0),
            ("NIGHT PEAK · 20% SURCHARGE", "22:00", "03:00", "mult", 1.20, 20),
        ],
    },
    "DELHI_BRPL": {
        "supplier_code": "DELHI_BRPL",
        "city": "New Delhi",
        "state": "Delhi",
        "provider": "BSES Rajdhani Power Limited (BRPL)",
        "short_provider": "BSES Rajdhani — Delhi",
        "consumer_category": "Domestic (3-Phase Optional / >10 kW ToD)",
        "verification_status": "SERC_ORDER",
        "effective_from": "2024-04-01",
        "effective_to": "2027-03-31",
        "order_title": "DERC Tariff Schedule & ToD Regulations (BRPL)",
        "order_url": "https://www.derc.gov.in/",
        "secondary_title": "BSES Rajdhani Tariff Schedule",
        "secondary_url": "https://www.bsesdelhi.com/web/brpl",
        "eligibility_note": "In Delhi (DERC), ToD is mandatory for non-domestic >10 kW/kVA and optional for 3-phase domestic smart-meter connections (±20% ToD differential).",
        "rate_basis": "DERC domestic energy slab rate with ±20% ToD peak/off-peak adjustment (excludes PPAC, fixed charges & subsidy).",
        "bands": [
            (0, 300, 4.50, "201–400 units"),
            (301, 350, 4.50, "201–400 units"),
            (351, 400, 4.50, "201–400 units"),
            (401, 500, 6.50, "401–800 units"),
            (501, 5000, 7.00, "Above 800 units"),
        ],
        "tod_slots": [
            ("OFF-PEAK · 20% REBATE", "03:00", "09:00", "mult", 0.80, -20),
            ("MORNING · NORMAL RATE", "09:00", "14:00", "mult", 1.00, 0),
            ("AFTERNOON PEAK · 20% SURCHARGE", "14:00", "17:00", "mult", 1.20, 20),
            ("EVENING · NORMAL RATE", "17:00", "22:00", "mult", 1.00, 0),
            ("NIGHT PEAK · 20% SURCHARGE", "22:00", "03:00", "mult", 1.20, 20),
        ],
    },
    "BLR_BESCOM": {
        "supplier_code": "BLR_BESCOM",
        "city": "Bengaluru",
        "state": "Karnataka",
        "provider": "Bangalore Electricity Supply Company (BESCOM)",
        "short_provider": "BESCOM — Bengaluru",
        "consumer_category": "LT-2 Domestic (Smart-Meter ToD Pilot)",
        "verification_status": "SERC_ORDER",
        "effective_from": "2024-04-01",
        "effective_to": "2027-03-31",
        "order_title": "KERC Tariff Order (BESCOM ToD Structure)",
        "order_url": "https://bescom.karnataka.gov.in/",
        "secondary_title": "KERC Official Tariff Orders",
        "secondary_url": "https://kerc.karnataka.gov.in/",
        "eligibility_note": "KERC enforces ToD slots for HT/LT-5 consumers and smart-meter ToD pilots (+₹1.00/kWh peak surcharge; -₹1.00/kWh night off-peak rebate).",
        "rate_basis": "KERC BESCOM LT-2 domestic energy charge (₹5.80/kWh base) with KERC fixed paise/unit ToD adjustments.",
        "bands": [
            (0, 300, 5.80, "Up to 300 units"),
            (301, 350, 5.80, "301–350 units"),
            (351, 400, 5.80, "351–400 units"),
            (401, 500, 5.80, "401–500 units"),
            (501, 5000, 5.80, "Above 500 units"),
        ],
        "tod_slots": [
            ("NIGHT OFF-PEAK · -₹1.00/kWh", "22:00", "06:00", "add", -1.00, -17),
            ("MORNING PEAK · +₹1.00/kWh", "06:00", "10:00", "add", 1.00, 17),
            ("DAYTIME · NORMAL RATE", "10:00", "18:00", "add", 0.00, 0),
            ("EVENING PEAK · +₹1.00/kWh", "18:00", "22:00", "add", 1.00, 17),
        ],
    },
}

DEFAULT_SUPPLIER = "KSEB"
DEFAULT_CHANNELS = [
    ("bulb", "Bulb", "D5", 100.0),
    ("fan", "Fan", "D6", 75.0),
    ("ac", "AC", "D7", 1500.0),
    ("washer", "Washing Machine", "D1", 1000.0),
]


def db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS tariffs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            provider TEXT NOT NULL,
            category TEXT NOT NULL,
            period_name TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            rate_per_kwh REAL NOT NULL CHECK(rate_per_kwh >= 0),
            source_label TEXT NOT NULL,
            verification_status TEXT NOT NULL DEFAULT 'DEMO',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS relay_channels (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            channel_key TEXT NOT NULL UNIQUE,
            label TEXT NOT NULL,
            pin_name TEXT NOT NULL DEFAULT 'D5',
            rated_power_w REAL NOT NULL DEFAULT 100,
            relay_on INTEGER NOT NULL DEFAULT 0,
            manual_mode TEXT NOT NULL DEFAULT 'AUTO',
            last_message TEXT NOT NULL DEFAULT 'Idle',
            enabled INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS appliances (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            rated_power_w REAL NOT NULL DEFAULT 100,
            enabled INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS schedules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            appliance_id INTEGER NOT NULL,
            channel_id INTEGER,
            start_at TEXT NOT NULL,
            end_at TEXT NOT NULL,
            estimated_kwh REAL NOT NULL,
            estimated_cost REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'PLANNED',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(appliance_id) REFERENCES appliances(id),
            FOREIGN KEY(channel_id) REFERENCES relay_channels(id)
        );
        CREATE TABLE IF NOT EXISTS device_state (
            id INTEGER PRIMARY KEY CHECK(id=1),
            online INTEGER NOT NULL DEFAULT 0,
            relay_on INTEGER NOT NULL DEFAULT 0,
            manual_mode TEXT NOT NULL DEFAULT 'AUTO',
            last_seen TEXT,
            last_message TEXT
        );
        CREATE TABLE IF NOT EXISTS tariff_profile (
            id INTEGER PRIMARY KEY CHECK(id=1),
            monthly_consumption_units INTEGER NOT NULL DEFAULT 275,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS demo_clock (
            id INTEGER PRIMARY KEY CHECK(id=1),
            enabled INTEGER NOT NULL DEFAULT 0,
            running INTEGER NOT NULL DEFAULT 0,
            started_real_at TEXT,
            frozen_sim_minutes REAL NOT NULL DEFAULT 0.0
        );
        INSERT OR IGNORE INTO device_state(id, online, relay_on) VALUES(1,0,0);
        INSERT OR IGNORE INTO tariff_profile(id, monthly_consumption_units) VALUES(1,275);
        INSERT OR IGNORE INTO demo_clock(id, enabled, running, started_real_at, frozen_sim_minutes)
            VALUES(1, 0, 0, NULL, 0.0);
        """)

        device_cols = {row[1] for row in c.execute("PRAGMA table_info(device_state)").fetchall()}
        if "manual_mode" not in device_cols:
            c.execute("ALTER TABLE device_state ADD COLUMN manual_mode TEXT NOT NULL DEFAULT 'AUTO'")

        sched_cols = {row[1] for row in c.execute("PRAGMA table_info(schedules)").fetchall()}
        if "channel_id" not in sched_cols:
            c.execute("ALTER TABLE schedules ADD COLUMN channel_id INTEGER")

        cols = {row[1] for row in c.execute("PRAGMA table_info(tariff_profile)").fetchall()}
        if "city" not in cols:
            c.execute("ALTER TABLE tariff_profile ADD COLUMN city TEXT NOT NULL DEFAULT 'Kerala (Kochi / TVM)'")
        if "supplier_code" not in cols:
            c.execute("ALTER TABLE tariff_profile ADD COLUMN supplier_code TEXT NOT NULL DEFAULT 'KSEB'")

        c.execute(
            "INSERT OR IGNORE INTO tariff_profile(id, city, supplier_code, monthly_consumption_units) VALUES(1, 'Kerala (Kochi / TVM)', 'KSEB', 275)"
        )
        c.execute("UPDATE tariff_profile SET city='Kerala (Kochi / TVM)' WHERE id=1 AND (city IS NULL OR city='')")
        c.execute("UPDATE tariff_profile SET supplier_code='KSEB' WHERE id=1 AND (supplier_code IS NULL OR supplier_code='')")

        for ch_key, label, pin, power_w in DEFAULT_CHANNELS:
            c.execute(
                "INSERT OR IGNORE INTO relay_channels(channel_key, label, pin_name, rated_power_w) VALUES(?,?,?,?)",
                (ch_key, label, pin, power_w)
            )
            c.execute("INSERT OR IGNORE INTO appliances(name, rated_power_w) VALUES(?,?)", (label, power_w))

        bulb_ch = c.execute("SELECT id FROM relay_channels WHERE channel_key='bulb'").fetchone()
        if bulb_ch:
            c.execute("UPDATE schedules SET channel_id=? WHERE channel_id IS NULL", (bulb_ch["id"],))


def _demo_anchor_date(real_now):
    return real_now.replace(hour=0, minute=0, second=0, microsecond=0)


def get_demo_clock_info(conn, real_now=None):
    if real_now is None:
        real_now = datetime.now()
    row = conn.execute(
        "SELECT enabled, running, started_real_at, frozen_sim_minutes FROM demo_clock WHERE id=1"
    ).fetchone()
    enabled = bool(row["enabled"]) if row else False
    running = bool(row["running"]) if row else False
    started_at = row["started_real_at"] if row else None
    frozen_mins = float(row["frozen_sim_minutes"] or 0.0) if row else 0.0

    elapsed_sim_minutes = frozen_mins
    completed = False
    if enabled and running and started_at:
        try:
            start_dt = datetime.fromisoformat(started_at)
            elapsed_real_sec = max(0.0, (real_now - start_dt).total_seconds())
            elapsed_sim_minutes = min(
                float(DEMO_TOTAL_SIM_MINUTES),
                frozen_mins + (elapsed_real_sec * DEMO_SPEED) / 60.0
            )
            if elapsed_sim_minutes >= DEMO_TOTAL_SIM_MINUTES:
                elapsed_sim_minutes = float(DEMO_TOTAL_SIM_MINUTES)
                running = False
                completed = True
                conn.execute(
                    "UPDATE demo_clock SET running=0, frozen_sim_minutes=? WHERE id=1",
                    (elapsed_sim_minutes,)
                )
        except ValueError:
            elapsed_sim_minutes = frozen_mins

    if enabled:
        clamped_mins = min(float(DEMO_TOTAL_SIM_MINUTES - 0.001), max(0.0, elapsed_sim_minutes))
        sim_dt = _demo_anchor_date(real_now) + timedelta(minutes=clamped_mins)
        sim_hhmm = "24:00" if elapsed_sim_minutes >= DEMO_TOTAL_SIM_MINUTES else sim_dt.strftime("%H:%M")
        effective_now = sim_dt
    else:
        sim_hhmm = real_now.strftime("%H:%M")
        effective_now = real_now

    progress_pct = round(min(100.0, (elapsed_sim_minutes / DEMO_TOTAL_SIM_MINUTES) * 100.0), 1)
    return {
        "enabled": enabled,
        "running": running,
        "completed": completed,
        "speed_multiplier": DEMO_SPEED if enabled else 1.0,
        "elapsed_sim_minutes": round(elapsed_sim_minutes, 2),
        "total_sim_minutes": DEMO_TOTAL_SIM_MINUTES,
        "progress_pct": progress_pct,
        "sim_hhmm": sim_hhmm,
        "effective_now": effective_now,
        "real_now": real_now,
    }


def get_profile_row(conn):
    row = conn.execute("SELECT city, supplier_code, monthly_consumption_units FROM tariff_profile WHERE id=1").fetchone()
    if not row:
        return DEFAULT_SUPPLIER, 275
    code = row["supplier_code"] if row["supplier_code"] in UTILITY_PROVIDERS else DEFAULT_SUPPLIER
    units = int(row["monthly_consumption_units"] or 275)
    return code, units


def get_base_rate(supplier_code, monthly_units):
    cfg = UTILITY_PROVIDERS[supplier_code]
    for low, high, rate, label in cfg["bands"]:
        if low <= monthly_units <= high:
            return rate, label
    raise ValueError(f"Monthly consumption {monthly_units} is outside the configured bands for {cfg['provider']}.")


def get_tariff_profile(conn):
    code, monthly_units = get_profile_row(conn)
    cfg = UTILITY_PROVIDERS[code]
    try:
        base_rate, band_label = get_base_rate(code, monthly_units)
    except ValueError:
        monthly_units = 275
        base_rate, band_label = get_base_rate(code, monthly_units)

    return {
        "city": cfg["city"],
        "state": cfg["state"],
        "supplier_code": cfg["supplier_code"],
        "provider": cfg["provider"],
        "short_provider": cfg["short_provider"],
        "consumer_category": cfg["consumer_category"],
        "monthly_consumption_units": monthly_units,
        "consumption_band": band_label,
        "base_energy_rate_per_kwh": base_rate,
        "effective_from": cfg["effective_from"],
        "effective_to": cfg["effective_to"],
        "order_title": cfg["order_title"],
        "order_url": cfg["order_url"],
        "secondary_title": cfg["secondary_title"],
        "secondary_url": cfg["secondary_url"],
        "verification_status": cfg["verification_status"],
        "eligibility_note": cfg["eligibility_note"],
        "profile_note": "Planning scenario: selected city, supplier & consumption band determine the SERC ToD energy charge. Excludes fixed charges, duties, PPAC/FAC & taxes."
    }


def get_active_tariffs(conn):
    profile = get_tariff_profile(conn)
    cfg = UTILITY_PROVIDERS[profile["supplier_code"]]
    base = profile["base_energy_rate_per_kwh"]
    common = {
        "city": cfg["city"],
        "supplier_code": cfg["supplier_code"],
        "provider": cfg["short_provider"],
        "category": cfg["consumer_category"],
        "source_label": cfg["order_title"],
        "source_title": cfg["order_title"],
        "source_url": cfg["order_url"],
        "verification_status": cfg["verification_status"],
        "effective_from": cfg["effective_from"],
        "effective_to": cfg["effective_to"],
        "monthly_consumption_units": profile["monthly_consumption_units"],
        "consumption_band": profile["consumption_band"],
        "base_rate_per_kwh": base,
        "rate_basis": cfg["rate_basis"],
    }
    rows = []
    for name, start, end, mode, val, adjustment in cfg["tod_slots"]:
        rate = (base * val) if mode == "mult" else max(0.0, base + val)
        row = dict(common)
        row.update({
            "period_name": name,
            "start_time": start,
            "end_time": end,
            "rate_per_kwh": round(rate, 4),
            "tod_adjustment_percent": adjustment,
        })
        rows.append(row)
    return rows


def tariff_at(dt, conn=None):
    own = conn is None
    c = db() if own else conn
    try:
        t = dt.strftime("%H:%M")
        for row in get_active_tariffs(c):
            s, e = row["start_time"], row["end_time"]
            match = (s <= t < e) if s < e else (t >= s or t < e)
            if match:
                return row
        return None
    finally:
        if own:
            c.close()


def enrich_schedule_row(row_obj, tariffs, now_dt, demo_enabled=False):
    item = dict(row_obj)
    power_w = float(item.get("rated_power_w") or 100.0)
    try:
        s_dt = datetime.fromisoformat(item["start_at"])
        e_dt = datetime.fromisoformat(item["end_at"])
        dur_minutes = max(0.0, (e_dt - s_dt).total_seconds() / 60.0)
        dur_hours = dur_minutes / 60.0
    except Exception:
        dur_minutes = 60.0
        dur_hours = 1.0

    kwh = float(item.get("estimated_kwh") or (power_w / 1000.0 * dur_hours))
    chosen_cost = float(item.get("estimated_cost") or 0.0)

    rates = [float(r["rate_per_kwh"]) for r in tariffs if r.get("rate_per_kwh") is not None]
    max_rate = max(rates) if rates else 0.0
    min_rate = min(rates) if rates else 0.0
    peak_cost = kwh * max_rate
    baseline_cost = max(peak_cost, chosen_cost)
    savings = max(0.0, round(baseline_cost - chosen_cost, 2))

    item["rated_power_w"] = power_w
    item["duration_minutes"] = round(dur_minutes, 1)
    item["duration_hours"] = round(dur_minutes, 1) if demo_enabled else round(dur_hours, 2)
    item["peak_estimated_cost"] = round(baseline_cost, 2)
    item["estimated_savings"] = savings
    item["min_slot_rate"] = round(min_rate, 4)
    item["max_slot_rate"] = round(max_rate, 4)
    return item


def windows_overlap(start_a, end_a, start_b, end_b):
    return start_a < end_b and start_b < end_a


def resolve_channel(conn, name, channel_id=None):
    if channel_id is not None and str(channel_id).strip() != "":
        try:
            row = conn.execute(
                "SELECT * FROM relay_channels WHERE id=? AND enabled=1",
                (int(channel_id),)
            ).fetchone()
            if row:
                return dict(row)
        except (TypeError, ValueError):
            pass

    n = (name or "").lower()
    for key, kw_list in [
        ("fan", ["fan", "cooler"]),
        ("ac", ["ac", "air cond"]),
        ("washer", ["wash", "machine", "laundry"]),
        ("bulb", ["bulb", "light", "lamp"]),
    ]:
        if any(k in n for k in kw_list):
            row = conn.execute(
                "SELECT * FROM relay_channels WHERE channel_key=? AND enabled=1",
                (key,)
            ).fetchone()
            if row:
                return dict(row)

    first = conn.execute("SELECT * FROM relay_channels WHERE enabled=1 ORDER BY id LIMIT 1").fetchone()
    return dict(first) if first else None


def compute_channel_states(conn, eff_now, is_online):
    channels = [dict(r) for r in conn.execute(
        "SELECT * FROM relay_channels WHERE enabled=1 ORDER BY id"
    ).fetchall()]
    now_key = eff_now.isoformat(timespec="minutes")
    active_rows = conn.execute(
        """SELECT s.*, a.name AS appliance, a.rated_power_w
           FROM schedules s JOIN appliances a ON a.id=s.appliance_id
           WHERE s.status='PLANNED' AND s.start_at<=? AND s.end_at>?
           ORDER BY s.start_at""",
        (now_key, now_key)
    ).fetchall()

    active_by_ch = {}
    for ar in active_rows:
        cid = ar["channel_id"]
        if cid is not None and cid not in active_by_ch:
            active_by_ch[cid] = dict(ar)

    channel_map = {}
    any_relay_on = False
    active_labels = []

    for ch in channels:
        cid = ch["id"]
        ckey = ch["channel_key"]
        mmode = ch.get("manual_mode") or "AUTO"
        act = active_by_ch.get(cid)

        if mmode == "FORCE_OFF":
            r_on = False
            app_name = None
            msg = f"{ch['label']} ({ch['pin_name']}): FORCE OFF"
        elif act:
            r_on = True
            app_name = act["appliance"]
            msg = f"{ch['label']} ({ch['pin_name']}): Active ({app_name})"
        else:
            r_on = False
            app_name = None
            msg = f"{ch['label']} ({ch['pin_name']}): Idle"

        if is_online and r_on:
            any_relay_on = True
            active_labels.append(app_name or ch["label"])

        channel_map[ckey] = {
            "id": cid,
            "channel_key": ckey,
            "label": ch["label"],
            "pin_name": ch["pin_name"],
            "rated_power_w": ch["rated_power_w"],
            "relay_on": bool(r_on if is_online else False),
            "scheduled_relay_on": bool(r_on),
            "manual_mode": mmode,
            "appliance": app_name if is_online else None,
            "message": msg if is_online else f"{ch['label']} ({ch['pin_name']}): Offline",
        }

    return channel_map, any_relay_on, active_labels


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/health")
def health():
    with db() as c:
        c.execute("SELECT 1").fetchone()
    return jsonify(ok=True, database="connected")


@app.get("/api/providers")
def list_providers():
    cities = {}
    for code, cfg in UTILITY_PROVIDERS.items():
        cities.setdefault(cfg["city"], []).append({
            "supplier_code": code,
            "provider": cfg["provider"],
            "short_provider": cfg["short_provider"],
            "consumer_category": cfg["consumer_category"],
            "verification_status": cfg["verification_status"],
            "eligibility_note": cfg["eligibility_note"],
        })
    return jsonify(cities=cities)


@app.get("/api/channels")
def list_channels():
    real_now = datetime.now()
    with db() as c:
        demo = get_demo_clock_info(c, real_now)
        eff_now = demo["effective_now"]
        device = dict(c.execute("SELECT * FROM device_state WHERE id=1").fetchone())
        last_seen = device.get("last_seen")
        is_online = False
        if last_seen:
            try:
                age = (real_now - datetime.fromisoformat(last_seen)).total_seconds()
                is_online = 0 <= age <= 15
            except (ValueError, TypeError):
                is_online = False
        ch_map, _, _ = compute_channel_states(c, eff_now, is_online)
        return jsonify(channels=list(ch_map.values()))


@app.post("/api/channels")
def update_channel():
    data = request.get_json(silent=True) or {}
    ch_key = str(data.get("channel_key") or "").strip().lower()
    label = str(data.get("label") or "").strip()
    pin_name = str(data.get("pin_name") or "D5").strip().upper()
    try:
        power_w = float(data.get("rated_power_w", 100))
        if not (1 <= power_w <= 5000):
            raise ValueError()
    except (TypeError, ValueError):
        return jsonify(error="Power rating must be between 1W and 5000W."), 400

    if not ch_key:
        ch_key = "".join(ch if ch.isalnum() else "_" for ch in label.lower()).strip("_") or "ch_custom"
    if not label:
        label = ch_key.upper()
    if not pin_name:
        pin_name = "D5"

    with db() as c:
        existing = c.execute("SELECT id FROM relay_channels WHERE channel_key=?", (ch_key,)).fetchone()
        if existing:
            c.execute(
                "UPDATE relay_channels SET label=?, pin_name=?, rated_power_w=?, enabled=1 WHERE channel_key=?",
                (label, pin_name, power_w, ch_key)
            )
        else:
            c.execute(
                "INSERT INTO relay_channels(channel_key, label, pin_name, rated_power_w) VALUES(?,?,?,?)",
                (ch_key, label, pin_name, power_w)
            )
        c.execute("INSERT OR IGNORE INTO appliances(name, rated_power_w) VALUES(?,?)", (label, power_w))
    return jsonify(ok=True, channel_key=ch_key, label=label, pin_name=pin_name, rated_power_w=power_w)


@app.post("/api/demo/clock")
def demo_clock_control():
    data = request.get_json(silent=True) or {}
    action = str(data.get("action", "")).strip().lower()
    real_now = datetime.now()

    with db() as c:
        cur = get_demo_clock_info(c, real_now)
        if action == "enable":
            if not cur["enabled"]:
                c.execute(
                    "UPDATE demo_clock SET enabled=1, running=0, started_real_at=NULL, frozen_sim_minutes=0.0 WHERE id=1"
                )
        elif action == "disable":
            c.execute(
                "UPDATE demo_clock SET enabled=0, running=0, started_real_at=NULL, frozen_sim_minutes=0.0 WHERE id=1"
            )
        elif action == "start":
            c.execute(
                "UPDATE demo_clock SET enabled=1, running=1, started_real_at=?, frozen_sim_minutes=0.0 WHERE id=1",
                (real_now.isoformat(timespec="seconds"),)
            )
        elif action == "stop":
            frozen = cur["elapsed_sim_minutes"] if cur["enabled"] else 0.0
            c.execute(
                "UPDATE demo_clock SET running=0, started_real_at=NULL, frozen_sim_minutes=? WHERE id=1",
                (frozen,)
            )
        else:
            return jsonify(error="Invalid action. Use enable, disable, start, or stop."), 400

        updated = get_demo_clock_info(c, datetime.now())
        eff_now = updated["effective_now"]
        return jsonify(
            ok=True,
            demo_clock={k: v for k, v in updated.items() if k not in ("effective_now", "real_now")},
            now=eff_now.isoformat(timespec="seconds")
        )


@app.get("/api/status")
def status():
    real_now = datetime.now()
    with db() as c:
        demo = get_demo_clock_info(c, real_now)
        now = demo["effective_now"]
        is_demo = demo["enabled"]

        tariff = tariff_at(now, c)
        tariffs = get_active_tariffs(c)
        profile = get_tariff_profile(c)
        device = dict(c.execute("SELECT * FROM device_state WHERE id=1").fetchone())
        last_seen = device.get("last_seen")
        is_online = False
        if last_seen:
            try:
                age = (real_now - datetime.fromisoformat(last_seen)).total_seconds()
                is_online = 0 <= age <= 15
            except (ValueError, TypeError):
                is_online = False

        ch_map, any_relay_on, active_labels = compute_channel_states(c, now, is_online)
        device["online"] = int(is_online)
        device["relay_on"] = int(any_relay_on if is_online else 0)
        device["active_appliances"] = active_labels
        device["channels"] = ch_map

        now_key = now.isoformat(timespec="minutes")
        c.execute("UPDATE schedules SET status='COMPLETED' WHERE status='PLANNED' AND end_at<=?", (now_key,))
        schedule_select = (
            "SELECT s.*, a.name appliance, a.rated_power_w, rc.label channel_label, rc.pin_name channel_pin "
            "FROM schedules s "
            "JOIN appliances a ON a.id=s.appliance_id "
            "LEFT JOIN relay_channels rc ON rc.id=s.channel_id"
        )
        active = [enrich_schedule_row(x, tariffs, now, is_demo) for x in c.execute(
            schedule_select + " WHERE s.status='PLANNED' AND s.start_at<=? AND s.end_at>? ORDER BY s.start_at",
            (now_key, now_key)
        ).fetchall()]
        upcoming_raw = c.execute(
            schedule_select + " WHERE s.status='PLANNED' AND s.start_at>? ORDER BY s.start_at LIMIT 1",
            (now_key,)
        ).fetchone()
        upcoming = enrich_schedule_row(upcoming_raw, tariffs, now, is_demo) if upcoming_raw else None
        planned_all = [enrich_schedule_row(x, tariffs, now, is_demo) for x in c.execute(
            schedule_select + " WHERE s.status='PLANNED' ORDER BY s.start_at"
        ).fetchall()]
        history = [enrich_schedule_row(x, tariffs, now, is_demo) for x in c.execute(
            schedule_select + " WHERE s.status='COMPLETED' ORDER BY s.end_at DESC LIMIT 10"
        ).fetchall()]

        total_planned_cost = round(sum(x["estimated_cost"] for x in planned_all), 2)
        total_peak_cost = round(sum(x["peak_estimated_cost"] for x in planned_all), 2)
        total_savings = round(max(0.0, total_peak_cost - total_planned_cost), 2)

        return jsonify(
            now=now.isoformat(timespec="seconds"),
            real_now=real_now.isoformat(timespec="seconds"),
            demo_clock={k: v for k, v in demo.items() if k not in ("effective_now", "real_now")},
            tariff=tariff,
            tariffs=tariffs,
            tariff_profile=profile,
            device=device,
            channels=list(ch_map.values()),
            active_schedules=active,
            upcoming_schedule=upcoming,
            planned_schedules=planned_all,
            schedule_history=history,
            next_schedule=upcoming,
            savings_summary={
                "planned_count": len(planned_all),
                "total_planned_kwh": round(sum(x["estimated_kwh"] for x in planned_all), 3),
                "total_estimated_cost": total_planned_cost,
                "total_peak_cost": total_peak_cost,
                "total_estimated_savings": total_savings,
            }
        )


@app.get("/api/tariffs")
def get_tariffs():
    with db() as c:
        return jsonify(get_active_tariffs(c))


@app.route("/api/tariff-profile", methods=["GET", "POST"])
def tariff_profile():
    if request.method == "GET":
        with db() as c:
            return jsonify(get_tariff_profile(c))
    data = request.get_json(silent=True) or {}
    with db() as c:
        current_code, current_units = get_profile_row(c)
        supplier_code = str(data.get("supplier_code") or current_code).strip()
        if supplier_code not in UTILITY_PROVIDERS:
            return jsonify(error="Unsupported electricity supplier selected."), 400
        try:
            monthly_units = int(data.get("monthly_consumption_units", current_units))
            get_base_rate(supplier_code, monthly_units)
        except (TypeError, ValueError) as exc:
            return jsonify(error=str(exc) or "Invalid monthly consumption units."), 400

        city = UTILITY_PROVIDERS[supplier_code]["city"]
        c.execute(
            "UPDATE tariff_profile SET city=?, supplier_code=?, monthly_consumption_units=?, updated_at=CURRENT_TIMESTAMP WHERE id=1",
            (city, supplier_code, monthly_units)
        )
        return jsonify(ok=True, profile=get_tariff_profile(c), tariffs=get_active_tariffs(c))


@app.post("/api/schedule")
def create_schedule():
    data = request.get_json(silent=True) or {}
    real_now = datetime.now()
    with db() as c:
        demo = get_demo_clock_info(c, real_now)
        is_demo = demo["enabled"]
        eff_now = demo["effective_now"]

        try:
            name = str(data.get("appliance", "Bulb")).strip()
            raw_duration = float(data.get("duration_hours", 1))
            raw_deadline = float(data.get("deadline_hours", 12))
            power_w = float(data.get("power_w", 100))
            prevent_overlap = bool(data.get("prevent_overlap", True))
            channel_id = data.get("channel_id")

            # In Demo Mode (60x): 1 demo minute = 1 tariff hour (60 sim minutes)
            # In Real Time Mode: inputs are in hours
            if is_demo:
                sim_duration_mins = raw_duration * 60.0
                sim_deadline_mins = raw_deadline * 60.0
                if not name or len(name) > 60 or not (
                    1 <= raw_duration <= 24 and raw_duration <= raw_deadline <= 24 and 1 <= power_w <= 5000
                ):
                    raise ValueError()
                step = 15
                slots_needed = max(1, int(round(sim_duration_mins / step)))
                effective_duration_hours = (slots_needed * step) / 60.0
                latest = eff_now + timedelta(minutes=sim_deadline_mins)
            else:
                if not name or len(name) > 60 or not (
                    0.25 <= raw_duration <= 12 and raw_duration <= raw_deadline <= 48 and 1 <= power_w <= 5000
                ):
                    raise ValueError()
                step = 15
                slots_needed = max(1, int(round(raw_duration * 60 / step)))
                effective_duration_hours = (slots_needed * step) / 60.0
                latest = eff_now + timedelta(hours=raw_deadline)
        except (TypeError, ValueError):
            return jsonify(error="Invalid appliance name, duration, deadline or power rating."), 400

        ch = resolve_channel(c, name, channel_id)
        resolved_ch_id = ch["id"] if ch else None

        now = eff_now.replace(second=0, microsecond=0)
        tariffs = get_active_tariffs(c)

        # Only check overlaps on the SAME channel (different channels can run simultaneously!)
        existing_planned = []
        if prevent_overlap and resolved_ch_id is not None:
            for row in c.execute(
                "SELECT start_at, end_at FROM schedules WHERE status='PLANNED' AND channel_id=?",
                (resolved_ch_id,)
            ).fetchall():
                try:
                    existing_planned.append((
                        datetime.fromisoformat(row["start_at"]),
                        datetime.fromisoformat(row["end_at"]),
                    ))
                except ValueError:
                    pass

        candidates = []
        cursor = now
        while cursor + timedelta(minutes=slots_needed * step) <= latest:
            cand_end = cursor + timedelta(minutes=slots_needed * step)
            if prevent_overlap and any(windows_overlap(cursor, cand_end, s_dt, e_dt) for s_dt, e_dt in existing_planned):
                cursor += timedelta(minutes=step)
                continue

            total = 0.0
            peak_penalty = 0.0
            for i in range(slots_needed):
                slot_time = cursor + timedelta(minutes=i * step)
                t = slot_time.strftime("%H:%M")
                match = None
                for r in tariffs:
                    s, e = r["start_time"], r["end_time"]
                    if (s <= t < e) if s < e else (t >= s or t < e):
                        match = r
                        break
                if match is None:
                    total = None
                    break
                total += (power_w / 1000) * (step / 60) * float(match["rate_per_kwh"])
                if float(match.get("tod_adjustment_percent") or 0) > 0:
                    peak_penalty += 1.0
            if total is not None:
                candidates.append((total, peak_penalty, cursor))
            cursor += timedelta(minutes=step)

        if not candidates:
            err_msg = (
                "No non-overlapping tariff window found on this channel before the deadline."
                if prevent_overlap
                else "No valid tariff window found before the deadline."
            )
            return jsonify(error=err_msg), 409

        cost, _, start = min(candidates, key=lambda x: (round(x[0], 6), x[1], x[2]))
        max_cost, _, _ = max(candidates, key=lambda x: (round(x[0], 6), -x[1], -x[2].timestamp()))
        end = start + timedelta(minutes=slots_needed * step)
        c.execute("INSERT OR IGNORE INTO appliances(name,rated_power_w) VALUES(?,?)", (name, power_w))
        aid = c.execute("SELECT id FROM appliances WHERE name=?", (name,)).fetchone()["id"]
        kwh = power_w / 1000 * effective_duration_hours
        cur = c.execute(
            "INSERT INTO schedules(appliance_id,channel_id,start_at,end_at,estimated_kwh,estimated_cost) VALUES(?,?,?,?,?,?)",
            (aid, resolved_ch_id, start.isoformat(timespec="minutes"), end.isoformat(timespec="minutes"), kwh, cost)
        )
        profile = get_tariff_profile(c)
        savings = round(max(0.0, max_cost - cost), 2)
        return jsonify(
            id=cur.lastrowid,
            appliance=name,
            channel_id=resolved_ch_id,
            channel_label=ch["label"] if ch else None,
            channel_pin=ch["pin_name"] if ch else None,
            demo_mode=is_demo,
            start_at=start.isoformat(timespec="minutes"),
            end_at=end.isoformat(timespec="minutes"),
            estimated_kwh=round(kwh, 3),
            estimated_cost=round(cost, 2),
            peak_estimated_cost=round(max_cost, 2),
            estimated_savings=savings,
            overlap_avoided=prevent_overlap,
            status="PLANNED",
            tariff_provider=profile["short_provider"],
            tariff_verification_status=profile["verification_status"],
            tariff_profile_band=profile["consumption_band"],
            estimate_note=f"Estimated energy charge using {profile['short_provider']} ToD rate; excludes fixed charges, duties, taxes and other bill adjustments."
        )


@app.delete("/api/schedule/<int:schedule_id>")
def delete_schedule(schedule_id):
    with db() as c:
        cur = c.execute("DELETE FROM schedules WHERE id=?", (schedule_id,))
        if cur.rowcount == 0:
            return jsonify(error="Schedule not found."), 404
    return jsonify(ok=True, deleted_id=schedule_id)


def authorized():
    return request.headers.get("X-Device-Token", "") == DEVICE_TOKEN


@app.get("/api/device/command")
def device_command():
    if not authorized():
        return jsonify(error="Unauthorized device"), 401
    real_now = datetime.now()
    with db() as c:
        demo = get_demo_clock_info(c, real_now)
        eff_now = demo["effective_now"]
        ch_map, any_relay_on, active_labels = compute_channel_states(c, eff_now, True)
        dev_state = c.execute("SELECT manual_mode FROM device_state WHERE id=1").fetchone()
        global_mode = dev_state["manual_mode"] if dev_state else "AUTO"

        primary_app = active_labels[0] if active_labels else None
        msg = f"Active: {', '.join(active_labels)}" if active_labels else "Idle"
        c.execute(
            "UPDATE device_state SET online=1,relay_on=?,last_seen=?,last_message=? WHERE id=1",
            (int(any_relay_on), real_now.isoformat(timespec="seconds"), msg[:100])
        )
        return jsonify(
            relay_on=any_relay_on,
            appliance=primary_app,
            active_appliances=active_labels,
            channels=ch_map,
            manual_mode=global_mode,
            demo_mode=demo["enabled"],
            sim_time=demo["sim_hhmm"],
            server_time=eff_now.isoformat(timespec="seconds"),
            real_time=real_now.isoformat(timespec="seconds")
        )


@app.post("/api/device/heartbeat")
def device_heartbeat():
    if not authorized():
        return jsonify(error="Unauthorized device"), 401
    data = request.get_json(silent=True) or {}
    real_now = datetime.now()
    now_str = real_now.isoformat(timespec="seconds")
    with db() as c:
        demo = get_demo_clock_info(c, real_now)
        ch_map, any_relay_on, active_labels = compute_channel_states(c, demo["effective_now"], True)
        relay_flag = int(bool(data.get("relay_on", any_relay_on)))
        msg = str(data.get("message") or (f"Active: {', '.join(active_labels)}" if active_labels else "Heartbeat"))[:100]
        c.execute(
            "UPDATE device_state SET online=1,last_seen=?,relay_on=?,last_message=? WHERE id=1",
            (now_str, relay_flag, msg)
        )
    return jsonify(ok=True)


@app.post("/api/device/override")
def device_override():
    data = request.get_json(silent=True) or {}
    mode = str(data.get("mode", "")).strip().upper()
    if mode not in {"AUTO", "FORCE_OFF"}:
        return jsonify(error="Mode must be AUTO or FORCE_OFF."), 400

    ch_target = data.get("channel_key") or data.get("channel_id") or "ALL"
    real_now = datetime.now().isoformat(timespec="seconds")

    with db() as c:
        if str(ch_target).upper() == "ALL":
            message = "Manual override: ALL FORCE OFF" if mode == "FORCE_OFF" else "Automatic schedule control resumed (ALL)"
            c.execute("UPDATE relay_channels SET manual_mode=?", (mode,))
            c.execute(
                "UPDATE device_state SET manual_mode=?, relay_on=CASE WHEN ?='FORCE_OFF' THEN 0 ELSE relay_on END, last_message=? WHERE id=1",
                (mode, mode, message)
            )
        else:
            row = None
            try:
                row = c.execute("SELECT * FROM relay_channels WHERE id=?", (int(ch_target),)).fetchone()
            except (TypeError, ValueError):
                row = c.execute("SELECT * FROM relay_channels WHERE channel_key=?", (str(ch_target).lower(),)).fetchone()
            if not row:
                return jsonify(error="Relay channel not found."), 404
            message = f"{row['label']} ({row['pin_name']}): {'FORCE OFF' if mode == 'FORCE_OFF' else 'AUTO'}"
            c.execute("UPDATE relay_channels SET manual_mode=?, last_message=? WHERE id=?", (mode, message, row["id"]))
            c.execute("UPDATE device_state SET last_message=? WHERE id=1", (message[:100],))

    return jsonify(ok=True, channel=ch_target, manual_mode=mode, message=message, server_time=real_now)


@app.post("/api/simulator/tick")
def simulator_tick():
    data = request.get_json(silent=True) or {}
    mode = str(data.get("mode", "auto")).strip().lower()
    real_now = datetime.now()
    with db() as c:
        demo = get_demo_clock_info(c, real_now)
        eff_now = demo["effective_now"]
        ch_map, sched_any_on, active_labels = compute_channel_states(c, eff_now, True)

        if mode == "force_on":
            relay = True
            msg = f"Virtual ESP8266 (Manual ON · {', '.join(active_labels) if active_labels else 'All Channels'})"
            app_name = active_labels[0] if active_labels else "Virtual Load"
        elif mode == "force_off":
            relay = False
            msg = "Virtual ESP8266 (Manual OFF)"
            app_name = None
        else:
            relay = sched_any_on
            msg = f"Virtual ESP8266 · Active: {', '.join(active_labels)}" if active_labels else "Virtual ESP8266 · Idle (No active slot)"
            app_name = active_labels[0] if active_labels else None

        c.execute(
            "UPDATE device_state SET online=1, relay_on=?, last_seen=?, last_message=? WHERE id=1",
            (int(relay), real_now.isoformat(timespec="seconds"), msg[:100])
        )
        return jsonify(
            ok=True,
            mode=mode,
            relay_on=relay,
            appliance=app_name,
            active_appliances=active_labels,
            channels=ch_map,
            server_time=eff_now.isoformat(timespec="seconds")
        )


@app.post("/api/demo/reset")
def reset_demo():
    with db() as c:
        c.execute("DELETE FROM schedules")
        c.execute("UPDATE relay_channels SET manual_mode='AUTO', relay_on=0")
        c.execute("UPDATE device_state SET online=0,relay_on=0,manual_mode='AUTO',last_message='Demo reset' WHERE id=1")
        c.execute("UPDATE demo_clock SET running=0,started_real_at=NULL,frozen_sim_minutes=0 WHERE id=1")
    return jsonify(ok=True)


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)