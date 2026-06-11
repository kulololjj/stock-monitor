"""SQLite database for stock alerts."""
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "alerts.db"


def _get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create tables if not exist."""
    conn = _get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            stock_code TEXT NOT NULL,
            stock_name TEXT NOT NULL,
            condition_type TEXT NOT NULL,
            threshold REAL NOT NULL,
            email TEXT NOT NULL,
            active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_triggered TIMESTAMP
        )
    """)
    conn.commit()


def add_alert(stock_code: str, stock_name: str, condition_type: str,
              threshold: float, email: str) -> int:
    """Add a new price alert. Returns alert_id."""
    conn = _get_db()
    cur = conn.execute(
        "INSERT INTO alerts (stock_code, stock_name, condition_type, threshold, email) "
        "VALUES (?, ?, ?, ?, ?)",
        (stock_code, stock_name, condition_type, threshold, email),
    )
    conn.commit()
    return cur.lastrowid


def get_active_alerts() -> list[dict]:
    """Get all active alerts."""
    conn = _get_db()
    rows = conn.execute(
        "SELECT * FROM alerts WHERE active = 1 ORDER BY created_at DESC"
    ).fetchall()
    return [dict(r) for r in rows]


def get_alerts_by_stock(stock_code: str) -> list[dict]:
    """Get active alerts for a specific stock."""
    conn = _get_db()
    rows = conn.execute(
        "SELECT * FROM alerts WHERE stock_code = ? AND active = 1",
        (stock_code,),
    ).fetchall()
    return [dict(r) for r in rows]


def mark_triggered(alert_id: int):
    """Update last_triggered timestamp."""
    conn = _get_db()
    conn.execute(
        "UPDATE alerts SET last_triggered = ? WHERE id = ?",
        (datetime.now().isoformat(), alert_id),
    )
    conn.commit()


def deactivate_alert(alert_id: int):
    """Deactivate an alert."""
    conn = _get_db()
    conn.execute("UPDATE alerts SET active = 0 WHERE id = ?", (alert_id,))
    conn.commit()


def delete_alert(alert_id: int):
    """Delete an alert."""
    conn = _get_db()
    conn.execute("DELETE FROM alerts WHERE id = ?", (alert_id,))
    conn.commit()


def get_all_alerts() -> list[dict]:
    """Get all alerts (including inactive)."""
    conn = _get_db()
    rows = conn.execute(
        "SELECT * FROM alerts ORDER BY created_at DESC"
    ).fetchall()
    return [dict(r) for r in rows]


# init on import
init_db()
