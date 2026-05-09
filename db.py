"""
db.py — Nexus Oracle-MMS persistence layer.
All tribal knowledge and incident logs are stored in a local SQLite database
so data survives browser refreshes and server restarts.
"""
import sqlite3
import json
import datetime
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "nexus_oracle.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create tables if they don't exist yet."""
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS tribal_knowledge (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                tip       TEXT    NOT NULL,
                machine   TEXT    DEFAULT 'General',
                source    TEXT    DEFAULT 'Worker',
                timestamp TEXT    NOT NULL
            );

            CREATE TABLE IF NOT EXISTS incident_log (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                scan_type       TEXT    NOT NULL,
                machine         TEXT    DEFAULT 'Unknown',
                urgency         TEXT    NOT NULL,
                diagnosis       TEXT    NOT NULL,
                line_status     TEXT    NOT NULL,
                repair_steps    TEXT    NOT NULL,
                energy_waste    TEXT    DEFAULT 'N/A',
                co2_prevented   TEXT    DEFAULT 'N/A',
                leakage_avoided TEXT    DEFAULT 'N/A',
                health_deviation TEXT   DEFAULT 'N/A',
                forex_savings   INTEGER DEFAULT 0,
                limp_mode       INTEGER DEFAULT 0,
                logged_at       TEXT    NOT NULL
            );
        """)


# ── Tribal Knowledge ──────────────────────────────────────────────────────────

def save_tribal_tip(tip: str, machine: str = "General", source: str = "Worker"):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO tribal_knowledge (tip, machine, source, timestamp) VALUES (?, ?, ?, ?)",
            (tip, machine, source, ts),
        )
    return ts


def get_all_tribal_tips() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM tribal_knowledge ORDER BY timestamp DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def delete_tribal_tip(tip_id: int):
    with get_connection() as conn:
        conn.execute("DELETE FROM tribal_knowledge WHERE id = ?", (tip_id,))


# ── Incident Log ──────────────────────────────────────────────────────────────

def save_incident(scan_type: str, machine: str, diagnosis_result: dict, forex_savings: int = 0, limp_mode: bool = False):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    steps_json = json.dumps(diagnosis_result.get("steps", []))
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO incident_log
               (scan_type, machine, urgency, diagnosis, line_status, repair_steps,
                energy_waste, co2_prevented, leakage_avoided, health_deviation,
                forex_savings, limp_mode, logged_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                scan_type,
                machine,
                diagnosis_result.get("urgency", "Medium"),
                diagnosis_result.get("diagnosis", ""),
                diagnosis_result.get("line_status", "CONTINUE RUNNING"),
                steps_json,
                diagnosis_result.get("energy_waste", "N/A"),
                diagnosis_result.get("co2_prevented", "N/A"),
                diagnosis_result.get("leakage_avoided", "N/A"),
                diagnosis_result.get("health_deviation", "N/A"),
                forex_savings,
                int(limp_mode),
                ts,
            ),
        )
        return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


def update_incident_forex(incident_id: int, forex_savings: int, limp_mode: bool):
    with get_connection() as conn:
        conn.execute(
            "UPDATE incident_log SET forex_savings = ?, limp_mode = ? WHERE id = ?",
            (forex_savings, int(limp_mode), incident_id)
        )


def get_all_incidents(limit: int = 50) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM incident_log ORDER BY logged_at DESC LIMIT ?", (limit,)
        ).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        d["steps"] = json.loads(d.get("repair_steps", "[]"))
        result.append(d)
    return result


# ── Aggregate Stats ───────────────────────────────────────────────────────────

def get_stats() -> dict:
    with get_connection() as conn:
        total = conn.execute("SELECT COUNT(*) FROM incident_log").fetchone()[0]
        critical = conn.execute(
            "SELECT COUNT(*) FROM incident_log WHERE urgency IN ('Critical','High')"
        ).fetchone()[0]
        forex_total = conn.execute(
            "SELECT COALESCE(SUM(forex_savings), 0) FROM incident_log"
        ).fetchone()[0]
        limp_active = conn.execute(
            "SELECT COUNT(*) FROM incident_log WHERE limp_mode = 1"
        ).fetchone()[0]
        tk_count = conn.execute("SELECT COUNT(*) FROM tribal_knowledge").fetchone()[0]

    return {
        "total_diagnoses": total,
        "critical_count": critical,
        "forex_savings": forex_total,
        "limp_mode_deployments": limp_active,
        "tribal_knowledge_count": tk_count,
    }


# ── Demo Data Seeder ──────────────────────────────────────────────────────────

DEMO_TIPS = [
    ("Boiler Unit 2 always shows a pressure spike at startup — wait 90 seconds before alarm.", "Boiler Unit 2", "Veteran Worker"),
    ("Compressor A bearing runs 5°C hotter than spec. Normal for this unit. Replace only if >15°C over.", "Compressor A", "Senior Tech"),
    ("Lathe #3 vibrates heavily below 800 RPM. Do NOT reduce speed — always run at 1200+ RPM.", "Lathe #3", "Floor Supervisor"),
    ("Hydraulic Press #1 seal leaks slightly after 4 hours of continuous use. Schedule 10-min cool-down.", "Hydraulic Press #1", "Veteran Worker"),
    ("Conveyor Belt B tension needs manual adjustment every Monday morning after weekend idle.", "Conveyor Belt B", "Senior Tech"),
]

DEMO_INCIDENTS = [
    ("Visual", "Compressor A", {"urgency": "High", "diagnosis": "Bearing wear detected on main shaft — visible scoring on housing.", "line_status": "CONTINUE RUNNING", "steps": ["Apply emergency grease", "Schedule replacement within 48h", "Monitor temperature every 30 min"], "energy_waste": "12-18%", "co2_prevented": "8.4 kg/day", "leakage_avoided": "Oil Leak Avoided", "health_deviation": "N/A"}, 0, False),
    ("Acoustic", "Boiler Unit 2", {"urgency": "Medium", "diagnosis": "Minor pressure fluctuation detected — within acceptable range based on Tribal Knowledge.", "line_status": "CONTINUE RUNNING", "steps": ["Monitor for 2 hours", "Log pressure readings every 15 min"], "energy_waste": "5-8%", "co2_prevented": "3.1 kg/day", "leakage_avoided": "None", "health_deviation": "7%"}, 0, False),
    ("Visual", "Lathe #3", {"urgency": "Critical", "diagnosis": "Spindle misalignment — risk of catastrophic failure and workpiece ejection.", "line_status": "STOP LINE", "steps": ["Halt operations immediately", "Lock out / tag out machine", "Call maintenance team", "Realign spindle to spec"], "energy_waste": "25-30%", "co2_prevented": "18.2 kg/day", "leakage_avoided": "Coolant Leak Avoided", "health_deviation": "N/A"}, 32000, True),
    ("Acoustic", "Hydraulic Press #1", {"urgency": "Low", "diagnosis": "Normal operating sound. Slight resonance in hydraulic lines — no action required.", "line_status": "CONTINUE RUNNING", "steps": ["Continue normal operation", "Schedule routine check next week"], "energy_waste": "2-3%", "co2_prevented": "1.2 kg/day", "leakage_avoided": "None", "health_deviation": "3%"}, 0, False),
    ("Visual", "Conveyor Belt B", {"urgency": "High", "diagnosis": "Belt tension below threshold — edge fraying detected. Risk of belt snap within 12 hours.", "line_status": "CONTINUE RUNNING", "steps": ["Adjust tension to 450N", "Inspect edge fraying", "Replace belt within 24h"], "energy_waste": "8-12%", "co2_prevented": "5.6 kg/day", "leakage_avoided": "None", "health_deviation": "N/A"}, 18000, False),
]


def seed_demo_data():
    """Populate the database with realistic demo data if it's empty."""
    stats = get_stats()
    if stats["total_diagnoses"] > 0:
        return  # Already has data, don't seed again

    for tip, machine, source in DEMO_TIPS:
        save_tribal_tip(tip, machine, source)

    for scan_type, machine, result, forex, limp in DEMO_INCIDENTS:
        save_incident(scan_type, machine, result, forex, limp)
