"""Sends alerts after re-checking the price, so no alert goes out for a deal that has ended."""
from typing import Callable

from .checker import Alert, PriceSource


def send_alerts(alerts: list[Alert], source: PriceSource,
                send: Callable[[Alert, float], None]) -> list[Alert]:
    if not alerts:
        return []
    prices = source.get_prices({a.product_id for a in alerts})
    sent = []
    for alert in alerts:
        price = prices.get(alert.product_id)
        if price is None or price > alert.target_price:
            continue  # price moved back up between check and send; stay armed
        send(alert, price)
        alert.armed = False
        sent.append(alert)
    return sent
