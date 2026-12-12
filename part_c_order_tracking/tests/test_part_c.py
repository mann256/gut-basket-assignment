import csv
import re
import sqlite3
from datetime import date

from fastapi.testclient import TestClient

from part_c_order_tracking import database
from part_c_order_tracking.app import create_app
from part_c_order_tracking.generate_data import SEED_ORDERS, SEED_TICKETS, generate_data


ORIGINAL_ORDER_FIELDS = ("order_id", "customer_phone", "customer_name", "created_at", "status", "courier", "awb", "pincode", "items", "total")
ORIGINAL_TICKET_FIELDS = ("ticket_id", "customer_phone", "created_at", "channel", "message", "status")


def build_db(tmp_path):
    orders_csv, tickets_csv = tmp_path / "orders.csv", tmp_path / "tickets.csv"
    orders, tickets = generate_data(orders_csv, tickets_csv)
    db_path = tmp_path / "test.sqlite3"
    database.initialize_database(db_path, orders_csv=orders_csv, tickets_csv=tickets_csv)
    return db_path, orders_csv, tickets_csv, orders, tickets


def test_seed_rows_are_preserved_and_dataset_sizes_are_exact(tmp_path):
    db_path, orders_path, tickets_path, orders, tickets = build_db(tmp_path)
    assert len(orders) == 1000  # Four seed rows plus 996 synthetic orders.
    assert len(tickets) == 96  # Two seed rows plus 94 synthetic tickets.
    with orders_path.open(newline="", encoding="utf-8") as stream:
        order_rows = list(csv.DictReader(stream))
    with tickets_path.open(newline="", encoding="utf-8") as stream:
        ticket_rows = list(csv.DictReader(stream))
    for actual, expected in zip(order_rows[:4], SEED_ORDERS, strict=True):
        assert {field: actual[field] for field in ORIGINAL_ORDER_FIELDS} == {field: expected[field] for field in ORIGINAL_ORDER_FIELDS}
    for actual, expected in zip(ticket_rows[:2], SEED_TICKETS, strict=True):
        assert {field: actual[field] for field in ORIGINAL_TICKET_FIELDS} == {field: expected[field] for field in ORIGINAL_TICKET_FIELDS}
    assert all(row["record_source"] == "synthetic" for row in orders[4:])
    assert all(not row["customer_phone"] for row in orders[4:])
    with database.connect(db_path) as db:
        assert db.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 1000
        assert db.execute("SELECT COUNT(*) FROM tickets").fetchone()[0] == 96


def test_generated_identifiers_are_nondialable_and_repeat(tmp_path):
    _, _, _, orders, tickets = build_db(tmp_path)
    generated_ids = {row["customer_id"] for row in orders[4:]}
    assert generated_ids
    assert all(customer_id.startswith("TEST-CUST-") for customer_id in generated_ids)
    assert all(re.fullmatch(r"[6-9]\d{9}", customer_id) is None for customer_id in generated_ids)
    assert all(not any(char.isdigit() for char in customer_id) or "-" in customer_id for customer_id in generated_ids)
    assert all(not row["customer_phone"] for row in orders[4:])
    assert all(not row["customer_phone"] for row in tickets[2:])
    assert any(sum(order["customer_id"] == customer_id for order in orders) > 1 for customer_id in generated_ids)
    assert all(ticket["customer_id"] for ticket in tickets)


def test_generation_is_reproducible(tmp_path):
    first_orders, first_tickets = tmp_path / "first" / "orders.csv", tmp_path / "first" / "tickets.csv"
    second_orders, second_tickets = tmp_path / "second" / "orders.csv", tmp_path / "second" / "tickets.csv"
    generate_data(first_orders, first_tickets)
    generate_data(second_orders, second_tickets)
    assert first_orders.read_bytes() == second_orders.read_bytes()
    assert first_tickets.read_bytes() == second_tickets.read_bytes()


def test_legacy_phone_keyed_database_is_rebuilt_from_source_csv(tmp_path):
    db_path, *_ = build_db(tmp_path)
    legacy_path = tmp_path / "legacy.sqlite3"
    with sqlite3.connect(legacy_path) as db:
        db.executescript("CREATE TABLE customers(customer_phone TEXT PRIMARY KEY,customer_name TEXT,pincode TEXT); CREATE TABLE orders(order_id TEXT PRIMARY KEY,customer_phone TEXT); CREATE TABLE tickets(ticket_id TEXT PRIMARY KEY,customer_phone TEXT);")
    _, orders_csv, tickets_csv, _, _ = build_db(tmp_path / "fresh")
    database.initialize_database(legacy_path, orders_csv=orders_csv, tickets_csv=tickets_csv)
    with database.connect(legacy_path) as db:
        columns = {row["name"] for row in db.execute("PRAGMA table_info(customers)")}
        assert "customer_id" in columns
        assert db.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 1000
    assert db_path.exists()


def test_generated_ids_and_awbs_are_unique(tmp_path):
    _, _, _, orders, _ = build_db(tmp_path)
    ids = [order["order_id"] for order in orders]
    awbs = [order["awb"] for order in orders if order["awb"]]
    assert len(ids) == len(set(ids)) == 1000
    assert len(awbs) == len(set(awbs))


def test_search_by_seed_and_synthetic_customer_id_order_id_and_awb(tmp_path):
    db_path, _, _, orders, _ = build_db(tmp_path)
    seed_history = database.search_orders("9876500011", "customer_id", db_path)
    assert len(seed_history) >= 2
    assert seed_history == sorted(seed_history, key=lambda row: (row["created_at"], row["order_id"]), reverse=True)
    generated_id = next(row["customer_id"] for row in orders[4:])
    generated_history = database.search_orders(generated_id, "customer_id", db_path)
    assert generated_history
    by_id = database.search_orders("DB10231", "order_id", db_path)
    assert len(by_id) == len(seed_history)
    by_awb = database.search_orders("DL883201", "awb", db_path)
    assert len(by_awb) == len(seed_history)


def test_status_replies_cover_all_statuses_and_are_drafts():
    for status in ("packed", "shipped", "delivered", "returned"):
        text = database._suggested_reply(status, "Asha R")
        assert "Asha" in text
        assert "refund has been" not in text.lower()
        assert "reshipped" not in text.lower()


def test_open_ticket_reply_uses_latest_order_and_is_editable_draft(tmp_path):
    db_path, _, _, _, _ = build_db(tmp_path)
    tickets = database.list_open_tickets(db_path)
    seed_ticket = next(ticket for ticket in tickets if ticket["ticket_id"] == "T501")
    history = database.search_orders("9876500011", "customer_id", db_path)
    assert seed_ticket["latest_order"]["order_id"] == history[0]["order_id"]
    assert seed_ticket["reply_is_draft"] is True
    assert seed_ticket["latest_order"]["status"] in seed_ticket["suggested_reply"]


def test_delayed_shipment_alert_date_boundary(tmp_path):
    db_path, *_ = build_db(tmp_path)
    today = date(2026, 12, 12)
    with database.connect(db_path) as db:
        db.execute("INSERT INTO customers VALUES(?,?,?,?)", ("TEST-CUST-9000", "Test Customer", "560034", "synthetic"))
        db.execute("INSERT INTO orders(order_id,customer_id,customer_phone,customer_name,created_at,status,courier,awb,pincode,items,total,record_source) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", ("DBBOUNDARY", "TEST-CUST-9000", None, "Test Customer", "2026-12-05T00:00:00", "shipped", "DTDC", "AWBBOUNDARY", "560034", "Beans 250g x1", 399, "synthetic"))
        db.execute("INSERT INTO orders(order_id,customer_id,customer_phone,customer_name,created_at,status,courier,awb,pincode,items,total,record_source) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", ("DBOLD", "TEST-CUST-9000", None, "Test Customer", "2026-12-04T23:59:59", "shipped", "DTDC", "AWBOLD", "560034", "Beans 250g x1", 399, "synthetic"))
        db.execute("INSERT INTO orders(order_id,customer_id,customer_phone,customer_name,created_at,status,courier,awb,pincode,items,total,record_source) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", ("DBDONE", "TEST-CUST-9000", None, "Test Customer", "2026-12-01T00:00:00", "delivered", "DTDC", "AWBDONE", "560034", "Beans 250g x1", 399, "synthetic"))
    alerts = database.get_alerts(db_path, today=today)
    delayed_ids = {row["order_id"] for row in alerts["delayed_shipments"]}
    assert "DBBOUNDARY" not in delayed_ids
    assert "DBOLD" in delayed_ids
    assert "DBDONE" not in delayed_ids


def test_multiple_open_ticket_alert(tmp_path):
    db_path, *_ = build_db(tmp_path)
    alerts = database.get_alerts(db_path, today=date(2026, 12, 12))
    customer_ids = {item["customer_id"] for item in alerts["multiple_open_tickets"]}
    assert "TEST-CUST-0001" in customer_ids
    assert "TEST-CUST-0002" in customer_ids


def test_search_validation(tmp_path):
    db_path, *_ = build_db(tmp_path)
    for query, by in (("", "customer_id"), ("abc", "email")):
        try:
            database.search_orders(query, by, db_path)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid search should raise ValueError")


def test_api_routes_and_errors(tmp_path):
    db_path, *_ = build_db(tmp_path)
    client = TestClient(create_app(db_path))
    with client:
        assert client.get("/").status_code == 200
        found_seed = client.get("/api/search", params={"query": "9876500011", "by": "customer_id"})
        assert found_seed.status_code == 200 and len(found_seed.json()["orders"]) >= 2
        assert found_seed.json()["customer"]["customer_id"] == "9876500011"
        assert client.get("/api/search", params={"query": "TEST-CUST-0001", "by": "customer_id"}).status_code == 200
        assert client.get("/api/search", params={"query": "DL883201", "by": "awb"}).status_code == 200
        assert client.get("/api/search", params={"query": "DB10231", "by": "order_id"}).status_code == 200
        assert client.get("/api/search", params={"query": "", "by": "customer_id"}).status_code == 422
        assert client.get("/api/search", params={"query": "x", "by": "phone"}).status_code == 422
        assert client.get("/api/orders/DB10231").status_code == 200
        assert client.get("/api/orders/missing").status_code == 404
        assert client.get("/api/alerts").status_code == 200
        tickets = client.get("/api/tickets")
        assert tickets.status_code == 200
        assert tickets.json()["reply_mode"] == "editable_draft_only"
        assert all(ticket["reply_is_draft"] for ticket in tickets.json()["tickets"])
