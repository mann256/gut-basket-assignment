# Part C — Local order-support dashboard

A local FastAPI + SQLite support tool. It uses the recovered fictional assignment rows and deterministic synthetic extensions. It has no external service dependency and does not send replies.

## Setup and run

From the repository root with Python 3.12:

```powershell
.venv\Scripts\python.exe -m part_c_order_tracking.generate_data
.venv\Scripts\python.exe -m uvicorn part_c_order_tracking.app:app --reload
```

Open `http://127.0.0.1:8000`. On startup, the app creates `data/orders.sqlite3` and imports the CSV files if they have not already been imported. Regenerating the CSVs does not overwrite rows already present in the database; remove the local SQLite database if you deliberately want a fresh import.

Run Part C tests:

```powershell
.venv\Scripts\python.exe -m pytest part_c_order_tracking/tests/ -v -p no:cacheprovider
```

For all repository tests, run `.venv\Scripts\python.exe -m pytest tests/ part_c_order_tracking/tests/ -v -p no:cacheprovider`.

## Dataset generation

`generate_data.py` preserves the four supplied order rows and two ticket rows, then uses Python's `random.Random` with fixed seed `7312026` to generate 996 fictional orders and 94 fictional tickets (1,000 orders and 96 tickets total, including seeds). Re-run the generator to reproduce the same CSV data. `record_source` marks original rows `assignment_seed` and generated rows `synthetic`. Generated customers use non-dialable identifiers such as `TEST-CUST-0001`; no realistic phone numbers are generated. Original assignment phone strings remain unchanged in their original seed rows and are searchable as the corresponding customer IDs. Some customers intentionally have multiple orders and multiple open tickets; several generated shipped orders are deliberately old to exercise the delay alert.

The source CSVs are `data/orders.csv` and `data/tickets.csv`. The stock-market CSV in `data/` is unrelated and is never read by this application.

## SQLite schema

- `customers(customer_id PRIMARY KEY, customer_name, pincode, record_source)`
- `orders(order_id PRIMARY KEY, customer_id REFERENCES customers, customer_phone, customer_name, created_at, status, courier, awb, pincode, items, total, record_source)`
- `tickets(ticket_id PRIMARY KEY, customer_id REFERENCES customers, customer_phone, created_at, channel, message, status, record_source)`

Foreign keys are enabled. Search fields have indexes on customer ID, order ID, AWB, and seed phone. Tickets have a composite `(customer_id, status)` index; shipment alerts have `(status, created_at)`. SQL parameters are bound rather than interpolated. Because the seed rows provide no separate shipped timestamp, `created_at` is treated as the shipment date for shipped-status delay checks.

## Dashboard use

Choose customer ID, order ID, or AWB and search. Assignment seed customers can be found using their supplied customer ID values; generated test customers use identifiers such as `TEST-CUST-0001`, not phone numbers. An order/AWB match expands to the customer's complete order history, newest first. Select an order to view customer and ticket history. Alert panels show shipped orders older than seven days and customers with more than one open ticket. Open tickets display a suggested response based on the customer's latest order; the textarea is editable and clearly marked as a draft. There is no send operation.

The API exposes `GET /`, `/api/search?query=...&by=customer_id|order_id|awb`, `/api/orders/{order_id}`, `/api/alerts`, and `/api/tickets`.

## Scaling to 100,000 orders

The same indexed SQLite lookup design can hold 100,000 rows comfortably for a local support tool. Keep phone, order ID, AWB, and `(status, created_at)` indexes, use parameterized equality predicates, and add pagination rather than returning unbounded phone histories. For larger alert scans, use a suitable composite index and inspect `EXPLAIN QUERY PLAN`; avoid loading the full orders table into Python. SQLite remains a single-node database, so concurrent write volume or multi-user deployment would eventually justify a server database.
