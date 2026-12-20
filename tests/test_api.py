from fastapi.testclient import TestClient

from price_alert.app import create_app
from price_alert.mock_source import MockPriceSource


def make_client(prices):
    src = MockPriceSource(prices)
    return TestClient(create_app(src)), src


def test_target_must_be_below_current_price():
    client, _ = make_client({"ear": 2499})
    r = client.post("/alerts", json={"user_id": "u1", "product_id": "ear", "target_price": 2600})
    assert r.status_code == 422


def test_unknown_product_is_404():
    client, _ = make_client({})
    r = client.post("/alerts", json={"user_id": "u1", "product_id": "x", "target_price": 10})
    assert r.status_code == 404


def test_end_to_end_drop_then_alert():
    client, src = make_client({"ear": 2499})
    alert_id = client.post("/alerts", json={"user_id": "u1", "product_id": "ear",
                                            "target_price": 2249}).json()["id"]
    assert client.post("/check").json()["sent"] == []
    src.set_price("ear", 2199)
    assert client.post("/check").json()["sent"] == [alert_id]
    assert client.post("/check").json()["sent"] == []   # no repeat


def test_pause_stops_alerts():
    client, src = make_client({"ear": 2499})
    client.post("/alerts", json={"user_id": "u1", "product_id": "ear", "target_price": 2249})
    client.post("/users/u1/pause")
    src.set_price("ear", 2000)
    assert client.post("/check").json()["sent"] == []


def test_daily_cap_resets_at_ist_midnight():
    from datetime import datetime
    from price_alert.app import IST
    now = {"t": datetime(2026, 12, 18, 23, 50, tzinfo=IST)}
    src = MockPriceSource({f"p{i}": 100 for i in range(4)})
    client = TestClient(create_app(src, clock=lambda: now["t"]))
    for i in range(4):
        client.post("/alerts", json={"user_id": "u1", "product_id": f"p{i}", "target_price": 90})
    for i in range(4):
        src.set_price(f"p{i}", 50)
    first = client.post("/check").json()
    assert len(first["sent"]) == 3 and len(first["deferred"]) == 1
    assert client.post("/check").json()["sent"] == []          # same day: capped
    now["t"] = datetime(2026, 12, 19, 0, 5, tzinfo=IST)
    assert len(client.post("/check").json()["sent"]) == 1      # new IST day: deferred one goes out
