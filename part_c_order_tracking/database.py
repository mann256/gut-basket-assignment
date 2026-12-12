"""SQLite schema, CSV import, search, ticket, and alert operations."""

from __future__ import annotations

import csv
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from part_c_order_tracking.generate_data import ORDERS_PATH, TICKETS_PATH, generate_data


PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = PROJECT_DIR / "data" / "orders.sqlite3"


def connect(db_path: Path | str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    connection = sqlite3.connect(str(db_path), timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database(db_path: Path | str = DEFAULT_DB_PATH, *, orders_csv: Path = ORDERS_PATH, tickets_csv: Path = TICKETS_PATH) -> None:
    """Create tables and indexes; generate deterministic CSVs if absent; import rows."""
    if not orders_csv.exists() or not tickets_csv.exists():
        generate_data(orders_csv, tickets_csv)
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    # The earlier local schema used phone numbers as customer primary keys.
    # Rebuild that generated sample database from CSV when migrating to IDs.
    if Path(db_path).exists():
        with connect(db_path) as old_db:
            table = old_db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='customers'").fetchone()
            columns = {row["name"] for row in old_db.execute("PRAGMA table_info(customers)").fetchall()} if table else set()
        if table and "customer_id" not in columns:
            with connect(db_path) as old_db:
                old_db.execute("PRAGMA foreign_keys = OFF")
                old_db.executescript("DROP TABLE IF EXISTS tickets; DROP TABLE IF EXISTS orders; DROP TABLE IF EXISTS customers;")
    with connect(db_path) as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS customers (
                customer_id TEXT PRIMARY KEY,
                customer_name TEXT NOT NULL,
                pincode TEXT NOT NULL,
                record_source TEXT NOT NULL CHECK(record_source IN ('assignment_seed','synthetic'))
            );
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL REFERENCES customers(customer_id),
                customer_phone TEXT,
                customer_name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('packed','shipped','delivered','returned')),
                courier TEXT NOT NULL DEFAULT '',
                awb TEXT UNIQUE,
                pincode TEXT NOT NULL,
                items TEXT NOT NULL,
                total INTEGER NOT NULL CHECK(total >= 0),
                record_source TEXT NOT NULL CHECK(record_source IN ('assignment_seed','synthetic'))
            );
            CREATE TABLE IF NOT EXISTS tickets (
                ticket_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL REFERENCES customers(customer_id),
                customer_phone TEXT,
                created_at TEXT NOT NULL,
                channel TEXT NOT NULL,
                message TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('open','closed')),
                record_source TEXT NOT NULL CHECK(record_source IN ('assignment_seed','synthetic'))
            );
            CREATE INDEX IF NOT EXISTS idx_orders_customer_id ON orders(customer_id);
            CREATE INDEX IF NOT EXISTS idx_orders_phone ON orders(customer_phone);
            CREATE INDEX IF NOT EXISTS idx_orders_order_id ON orders(order_id);
            CREATE INDEX IF NOT EXISTS idx_orders_awb ON orders(awb);
            CREATE INDEX IF NOT EXISTS idx_orders_status_created ON orders(status, created_at);
            CREATE INDEX IF NOT EXISTS idx_tickets_customer_status ON tickets(customer_id, status);
            CREATE INDEX IF NOT EXISTS idx_tickets_phone_status ON tickets(customer_phone, status);
            """
        )
        with orders_csv.open(newline="", encoding="utf-8") as stream:
            for row in csv.DictReader(stream):
                customer_id = row.get("customer_id") or row["customer_phone"]
                db.execute("INSERT OR IGNORE INTO customers(customer_id,customer_name,pincode,record_source) VALUES(?,?,?,?)", (customer_id, row["customer_name"], row["pincode"], row["record_source"]))
                db.execute(
                    """INSERT OR IGNORE INTO orders(order_id,customer_id,customer_phone,customer_name,created_at,status,courier,awb,pincode,items,total,record_source)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (row["order_id"], customer_id, row.get("customer_phone") or None, row["customer_name"], row["created_at"], row["status"], row["courier"] or "", row["awb"] or None, row["pincode"], row["items"], row["total"], row["record_source"]),
                )
        with tickets_csv.open(newline="", encoding="utf-8") as stream:
            for row in csv.DictReader(stream):
                customer_id = row.get("customer_id") or row["customer_phone"]
                db.execute("INSERT OR IGNORE INTO customers(customer_id,customer_name,pincode,record_source) VALUES(?,?,?,?)", (customer_id, customer_id, "", row["record_source"]))
                db.execute(
                    "INSERT OR IGNORE INTO tickets(ticket_id,customer_id,customer_phone,created_at,channel,message,status,record_source) VALUES(?,?,?,?,?,?,?,?)",
                    (row["ticket_id"], customer_id, row.get("customer_phone") or None, row["created_at"], row["channel"], row["message"], row["status"], row["record_source"]),
                )


def search_orders(query: str, search_by: str, db_path: Path | str = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    """Search requested identifier; return all orders for the matched customer newest first."""
    column = {"customer_id": "customer_id", "order_id": "order_id", "awb": "awb"}.get(search_by)
    if not column:
        raise ValueError("search_by must be customer_id, order_id, or awb")
    value = query.strip()
    if not value:
        raise ValueError("query must not be empty")
    with connect(db_path) as db:
        if search_by == "customer_id":
            rows = db.execute("SELECT * FROM orders WHERE customer_id = ? ORDER BY created_at DESC, order_id DESC", (value,)).fetchall()
        else:
            matched = db.execute(f"SELECT customer_id FROM orders WHERE {column} = ?", (value,)).fetchone()
            rows = db.execute("SELECT * FROM orders WHERE customer_id = ? ORDER BY created_at DESC, order_id DESC", (matched[0],)).fetchall() if matched else []
    return [dict(row) for row in rows]


def get_order_detail(order_id: str, db_path: Path | str = DEFAULT_DB_PATH) -> dict[str, Any] | None:
    with connect(db_path) as db:
        order = db.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
        if not order:
            return None
        tickets = db.execute("SELECT * FROM tickets WHERE customer_id = ? ORDER BY created_at DESC", (order["customer_id"],)).fetchall()
    return {"order": dict(order), "tickets": [dict(ticket) for ticket in tickets]}


def _suggested_reply(status: str, customer_name: str) -> str:
    first_name = customer_name.split()[0] if customer_name else "there"
    templates = {
        "packed": f"Hi {first_name}, your order is packed and preparing for dispatch. We will share tracking details when available.",
        "shipped": f"Hi {first_name}, your order has shipped. You can use the tracking details shown here to follow its progress.",
        "delivered": f"Hi {first_name}, our records show this order was delivered. Please let us know if you need help locating it.",
        "returned": f"Hi {first_name}, our records show this order was returned. Please contact support to discuss the available next steps.",
    }
    return templates[status]


def list_open_tickets(db_path: Path | str = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    with connect(db_path) as db:
        tickets = db.execute("SELECT * FROM tickets WHERE status = 'open' ORDER BY created_at DESC").fetchall()
        result = []
        for ticket in tickets:
            order = db.execute("SELECT * FROM orders WHERE customer_id = ? ORDER BY created_at DESC, order_id DESC LIMIT 1", (ticket["customer_id"],)).fetchone()
            item = dict(ticket)
            item["latest_order"] = dict(order) if order else None
            item["suggested_reply"] = _suggested_reply(order["status"], order["customer_name"]) if order else "Thanks for contacting Daily Brew. Please share your order ID so we can assist."
            item["reply_is_draft"] = True
            result.append(item)
    return result


def get_alerts(db_path: Path | str = DEFAULT_DB_PATH, *, today: date | None = None) -> dict[str, Any]:
    current_day = today or date.today()
    cutoff = datetime.combine(current_day - timedelta(days=7), datetime.min.time()).isoformat(timespec="seconds")
    with connect(db_path) as db:
        delayed = db.execute("SELECT * FROM orders WHERE status = 'shipped' AND created_at < ? ORDER BY created_at ASC", (cutoff,)).fetchall()
        multi = db.execute(
            """SELECT customer_id, COUNT(*) AS open_ticket_count FROM tickets
               WHERE status = 'open' GROUP BY customer_id HAVING COUNT(*) > 1
               ORDER BY open_ticket_count DESC, customer_id"""
        ).fetchall()
    return {"delayed_shipments": [dict(row) for row in delayed], "multiple_open_tickets": [dict(row) for row in multi]}
