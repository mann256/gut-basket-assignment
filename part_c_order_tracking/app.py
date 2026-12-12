"""Local FastAPI application for internal customer order support."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from part_c_order_tracking import database


APP_DIR = Path(__file__).resolve().parent


def create_app(db_path: Path | str = database.DEFAULT_DB_PATH) -> FastAPI:
    app = FastAPI(title="Gut Basket Order Support", version="1.0.0")
    app.state.db_path = db_path
    app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")

    @app.on_event("startup")
    def initialize() -> None:
        database.initialize_database(app.state.db_path)

    @app.get("/", response_class=HTMLResponse)
    def dashboard() -> HTMLResponse:
        return HTMLResponse((APP_DIR / "templates" / "index.html").read_text(encoding="utf-8"))

    @app.get("/api/search")
    def search(query: str = Query(..., min_length=1), by: str = Query("customer_id")) -> dict:
        if by not in {"customer_id", "order_id", "awb"}:
            raise HTTPException(status_code=422, detail="by must be customer_id, order_id, or awb")
        try:
            orders = database.search_orders(query, by, app.state.db_path)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if not orders:
            return {"query": query, "searched_by": by, "customer": None, "orders": []}
        return {"query": query, "searched_by": by, "customer": {"name": orders[0]["customer_name"], "customer_id": orders[0]["customer_id"]}, "orders": orders}

    @app.get("/api/orders/{order_id}")
    def order_detail(order_id: str) -> dict:
        result = database.get_order_detail(order_id, app.state.db_path)
        if result is None:
            raise HTTPException(status_code=404, detail="Order not found")
        return result

    @app.get("/api/alerts")
    def alerts() -> dict:
        return database.get_alerts(app.state.db_path)

    @app.get("/api/tickets")
    def tickets() -> dict:
        return {"tickets": database.list_open_tickets(app.state.db_path), "reply_mode": "editable_draft_only"}

    return app


app = create_app()
