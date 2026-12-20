"""Price checker: the one unit built for the bolt.

Reads each watched product's price once per cycle, decides which alerts
fire, and applies the per-user daily cap. Sending happens in notifier.py.
"""
from dataclasses import dataclass, field
from typing import Iterable, Protocol

DAILY_CAP = 3


class PriceSource(Protocol):
    def get_prices(self, product_ids: set[str]) -> dict[str, float]:
        """Return current price per product. Missing products are left out."""
        ...


@dataclass
class Alert:
    id: int
    user_id: str
    product_id: str
    target_price: float
    armed: bool = True    # False after it fires, until the price goes back above target
    paused: bool = False


@dataclass
class CheckResult:
    to_send: list[Alert] = field(default_factory=list)
    deferred: list[Alert] = field(default_factory=list)   # over the daily cap
    rearmed: list[Alert] = field(default_factory=list)


def run_check(alerts: Iterable[Alert], source: PriceSource,
              sent_today: dict[str, int]) -> CheckResult:
    alerts = [a for a in alerts if not a.paused]
    # One read per distinct product, however many people watch it.
    prices = source.get_prices({a.product_id for a in alerts})

    result = CheckResult()
    used = dict(sent_today)
    # Lowest alert id first, so the cap is applied in a stable order.
    for alert in sorted(alerts, key=lambda a: a.id):
        price = prices.get(alert.product_id)
        if price is None:
            continue  # source had no price: skip, never guess
        if price > alert.target_price:
            if not alert.armed:
                alert.armed = True
                result.rearmed.append(alert)
            continue
        if not alert.armed:
            continue  # already alerted for this drop
        if used.get(alert.user_id, 0) >= DAILY_CAP:
            result.deferred.append(alert)
            continue
        used[alert.user_id] = used.get(alert.user_id, 0) + 1
        result.to_send.append(alert)
    return result
