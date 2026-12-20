# Wish List price-drop alerts (bolt)

The price checker unit from the design doc: one price read per watched product per cycle,
alert once per drop, re-check at send time, max 3 alerts per user per day.

```
pip install fastapi httpx pytest
pytest -q                                   # run tests
uvicorn price_alert.app:app --reload        # try the API
```

Prices come from `MockPriceSource`. A real feed only has to implement `get_prices(product_ids)`.
