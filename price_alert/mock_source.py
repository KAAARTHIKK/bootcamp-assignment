"""Stand-in for a real price feed. Scraping Amazon.in is against its terms of use."""


class MockPriceSource:
    def __init__(self, prices: dict[str, float] | None = None):
        self.prices = dict(prices or {})
        self.calls: list[set[str]] = []

    def set_price(self, product_id: str, price: float) -> None:
        self.prices[product_id] = price

    def get_prices(self, product_ids: set[str]) -> dict[str, float]:
        self.calls.append(set(product_ids))
        return {p: self.prices[p] for p in product_ids if p in self.prices}
