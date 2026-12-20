"""Small FastAPI wrapper so the checker can be driven over HTTP. In-memory store for the prototype."""
from datetime import datetime, timedelta, timezone
from typing import Callable

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .checker import Alert, run_check
from .mock_source import MockPriceSource
from .notifier import send_alerts

IST = timezone(timedelta(hours=5, minutes=30))


def ist_now() -> datetime:
    return datetime.now(IST)


class AlertIn(BaseModel):
    user_id: str
    product_id: str
    target_price: float = Field(gt=0)


def create_app(source: MockPriceSource | None = None,
               clock: Callable[[], datetime] = ist_now) -> FastAPI:
    app = FastAPI(title="Wish List price-drop alerts")
    app.state.source = source or MockPriceSource()
    app.state.alerts: dict[int, Alert] = {}
    # Cap counts are kept per IST calendar day, so they reset at midnight India time.
    app.state.sent_by_day: dict[str, dict[str, int]] = {}
    app.state.outbox: list[dict] = []

    @app.post("/alerts", status_code=201)
    def create_alert(body: AlertIn):
        current = app.state.source.get_prices({body.product_id}).get(body.product_id)
        if current is None:
            raise HTTPException(404, "unknown product")
        if body.target_price >= current:
            raise HTTPException(422, "target must be below today's price")
        alert_id = len(app.state.alerts) + 1
        app.state.alerts[alert_id] = Alert(alert_id, body.user_id, body.product_id, body.target_price)
        return {"id": alert_id}

    @app.delete("/alerts/{alert_id}", status_code=204)
    def delete_alert(alert_id: int):
        if app.state.alerts.pop(alert_id, None) is None:
            raise HTTPException(404, "no such alert")

    @app.post("/users/{user_id}/pause")
    def pause(user_id: str, paused: bool = True):
        for a in app.state.alerts.values():
            if a.user_id == user_id:
                a.paused = paused
        return {"user_id": user_id, "paused": paused}

    @app.post("/check")
    def check():
        day = clock().astimezone(IST).date().isoformat()
        sent_today = app.state.sent_by_day.setdefault(day, {})
        result = run_check(app.state.alerts.values(), app.state.source, sent_today)

        def record(alert: Alert, price: float):
            sent_today[alert.user_id] = sent_today.get(alert.user_id, 0) + 1
            app.state.outbox.append({"alert_id": alert.id, "user_id": alert.user_id, "price": price})

        sent = send_alerts(result.to_send, app.state.source, record)
        return {"sent": [a.id for a in sent], "deferred": [a.id for a in result.deferred]}

    return app


app = create_app()
