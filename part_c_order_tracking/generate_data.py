"""Generate reproducible order and ticket CSV data with non-dialable test IDs."""

from __future__ import annotations

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any


DATA_DIR = Path(__file__).resolve().parent / "data"
ORDERS_PATH = DATA_DIR / "orders.csv"
TICKETS_PATH = DATA_DIR / "tickets.csv"
SEED = 731_2026
ORDER_FIELDS = ["order_id", "customer_phone", "customer_id", "customer_name", "created_at", "status", "courier", "awb", "pincode", "items", "total", "record_source"]
TICKET_FIELDS = ["ticket_id", "customer_phone", "customer_id", "created_at", "channel", "message", "status", "record_source"]

# Original assignment fields and values are retained; customer_id and
# record_source are additive metadata columns.
SEED_ORDERS = [
    {"order_id": "DB10231", "customer_phone": "9876500011", "customer_id": "9876500011", "customer_name": "Asha R", "created_at": "2026-11-20T10:12:00", "status": "shipped", "courier": "Delhivery", "awb": "DL883201", "pincode": "560034", "items": "Cold Brew 6-pack x1", "total": "540", "record_source": "assignment_seed"},
    {"order_id": "DB10232", "customer_phone": "9876500022", "customer_id": "9876500022", "customer_name": "Rohit K", "created_at": "2026-11-21T14:40:00", "status": "delivered", "courier": "BlueDart", "awb": "BD772110", "pincode": "400050", "items": "Beans 250g x2", "total": "798", "record_source": "assignment_seed"},
    {"order_id": "DB10233", "customer_phone": "9876500011", "customer_id": "9876500011", "customer_name": "Asha R", "created_at": "2026-11-25T09:05:00", "status": "packed", "courier": "", "awb": "", "pincode": "560034", "items": "Instant Coffee x3", "total": "747", "record_source": "assignment_seed"},
    {"order_id": "DB10234", "customer_phone": "9876500033", "customer_id": "9876500033", "customer_name": "Meera S", "created_at": "2026-11-18T18:22:00", "status": "returned", "courier": "Delhivery", "awb": "DL883355", "pincode": "110017", "items": "Cold Brew 6-pack x1", "total": "540", "record_source": "assignment_seed"},
]
SEED_TICKETS = [
    {"ticket_id": "T501", "customer_phone": "9876500011", "customer_id": "9876500011", "created_at": "2026-11-26T11:00:00", "channel": "whatsapp", "message": "where is my order??", "status": "open", "record_source": "assignment_seed"},
    {"ticket_id": "T502", "customer_phone": "9876500033", "customer_id": "9876500033", "created_at": "2026-11-26T12:30:00", "channel": "email", "message": "I never got my coffee, refund please", "status": "open", "record_source": "assignment_seed"},
]
NAMES = ["Aarav M", "Anaya P", "Ishaan D", "Diya S", "Kabir N", "Myra G", "Arjun V", "Sara J", "Vivaan B", "Tara C", "Reyansh L", "Aditi W"]
PIN_CODES = ["560034", "400050", "110017", "700091", "411001", "600042", "302017", "500081", "682030", "201301"]
ITEMS = [("Cold Brew 6-pack", 540), ("Beans 250g", 399), ("Instant Coffee", 249), ("Brew Starter Kit", 899), ("Cold Brew 2-pack", 220)]
COURIERS = ["Delhivery", "BlueDart", "DTDC", "India Post"]
CHANNELS = ["email", "whatsapp", "phone"]
MESSAGES = ["Please share an update on my order", "I need help with my delivery", "Can you check my recent order?", "Thanks, this is resolved", "The package arrived safely"]


def generate_data(orders_path: Path = ORDERS_PATH, tickets_path: Path = TICKETS_PATH, *, seed: int = SEED) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Write 1,000 total orders and 96 total tickets, including assignment seeds."""
    rng = random.Random(seed)
    orders = [dict(row) for row in SEED_ORDERS]
    customers: list[tuple[str, str, str, str]] = []
    for row in SEED_ORDERS:
        item = (row["customer_id"], row["customer_phone"], row["customer_name"], row["pincode"])
        if not any(existing[0] == item[0] for existing in customers):
            customers.append(item)
    for index in range(1, 81):
        customer_id = f"TEST-CUST-{index:04d}"
        customers.append((customer_id, "", rng.choice(NAMES), rng.choice(PIN_CODES)))

    statuses = ["packed", "shipped", "delivered", "returned"]
    base = datetime(2026, 8, 1, 9, 0)
    for number in range(10235, 11231):
        customer_id, customer_phone, name, pin = rng.choice(customers[3:])
        item, price = rng.choice(ITEMS)
        quantity = rng.randint(1, 3)
        created = base + timedelta(days=rng.randrange(0, 135), minutes=rng.randrange(0, 600))
        status = rng.choices(statuses, weights=[25, 24, 43, 8])[0]
        if number in range(10240, 10248):
            status, created = "shipped", datetime(2026, 11, 1 + number % 10, 10, 0)
        courier = rng.choice(COURIERS) if status != "packed" else ""
        awb = f"{courier[:2].upper()}{number:08d}" if status != "packed" else ""
        orders.append({"order_id": f"DB{number}", "customer_phone": customer_phone, "customer_id": customer_id, "customer_name": name, "created_at": created.isoformat(timespec="seconds"), "status": status, "courier": courier, "awb": awb, "pincode": pin, "items": f"{item} x{quantity}", "total": str(price * quantity), "record_source": "synthetic"})

    tickets = [dict(row) for row in SEED_TICKETS]
    # Guarantee multiple open tickets for two synthetic customers.
    for customer_id, customer_phone, _, _ in customers[3:5]:
        for _ in range(2):
            idx = len(tickets) + 501
            tickets.append({"ticket_id": f"T{idx}", "customer_phone": customer_phone, "customer_id": customer_id, "created_at": (datetime(2026, 12, 1) + timedelta(days=len(tickets))).isoformat(timespec="seconds"), "channel": rng.choice(CHANNELS), "message": rng.choice(MESSAGES[:3]), "status": "open", "record_source": "synthetic"})
    for n in range(1, 91):
        customer_id, customer_phone, _, _ = rng.choice(customers[3:])
        tickets.append({"ticket_id": f"T{600+n}", "customer_phone": customer_phone, "customer_id": customer_id, "created_at": (datetime(2026, 9, 1) + timedelta(days=n)).isoformat(timespec="seconds"), "channel": rng.choice(CHANNELS), "message": rng.choice(MESSAGES), "status": "closed" if n % 3 == 0 else "open", "record_source": "synthetic"})
    orders_path.parent.mkdir(parents=True, exist_ok=True)
    tickets_path.parent.mkdir(parents=True, exist_ok=True)
    _write_csv(orders_path, ORDER_FIELDS, orders)
    _write_csv(tickets_path, TICKET_FIELDS, tickets)
    return orders, tickets


def _write_csv(path: Path, fields: list[str], rows: list[dict[str, Any]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    orders, tickets = generate_data()
    print(f"Generated {len(orders)} orders and {len(tickets)} tickets (assignment seeds included)")
