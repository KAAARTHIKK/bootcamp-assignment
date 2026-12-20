from price_alert.checker import DAILY_CAP, Alert, run_check
from price_alert.mock_source import MockPriceSource
from price_alert.notifier import send_alerts


def test_fires_at_or_below_target():
    src = MockPriceSource({"ear": 2299})
    a = Alert(1, "u1", "ear", 2300)
    assert run_check([a], src, {}).to_send == [a]


def test_does_not_fire_above_target():
    src = MockPriceSource({"ear": 2499})
    assert run_check([Alert(1, "u1", "ear", 2300)], src, {}).to_send == []


def test_one_price_read_per_product_however_many_watchers():
    src = MockPriceSource({"phone": 15000})
    alerts = [Alert(i, f"u{i}", "phone", 14000) for i in range(500)]
    run_check(alerts, src, {})
    assert src.calls == [{"phone"}]


def test_no_repeat_alert_until_price_goes_back_up():
    src = MockPriceSource({"ear": 2000})
    a = Alert(1, "u1", "ear", 2300)
    send_alerts(run_check([a], src, {}).to_send, src, lambda *_: None)
    assert run_check([a], src, {}).to_send == []      # still low: quiet
    src.set_price("ear", 2500)
    assert run_check([a], src, {}).rearmed == [a]     # back above target
    src.set_price("ear", 2100)
    assert run_check([a], src, {}).to_send == [a]     # new drop fires


def test_daily_cap_defers_extra_alerts():
    src = MockPriceSource({f"p{i}": 10 for i in range(5)})
    alerts = [Alert(i, "u1", f"p{i}", 50) for i in range(5)]
    result = run_check(alerts, src, {})
    assert len(result.to_send) == DAILY_CAP
    assert len(result.deferred) == 5 - DAILY_CAP


def test_cap_counts_alerts_already_sent_today():
    src = MockPriceSource({"p": 10})
    result = run_check([Alert(1, "u1", "p", 50)], src, {"u1": DAILY_CAP})
    assert result.to_send == [] and len(result.deferred) == 1


def test_paused_alerts_never_fire():
    src = MockPriceSource({"p": 10})
    assert run_check([Alert(1, "u1", "p", 50, paused=True)], src, {}).to_send == []


def test_missing_price_is_skipped_not_guessed():
    src = MockPriceSource({})
    assert run_check([Alert(1, "u1", "gone", 50)], src, {}).to_send == []


def test_recheck_at_send_drops_ended_deal_and_keeps_alert_armed():
    src = MockPriceSource({"ear": 2000})
    a = Alert(1, "u1", "ear", 2300)
    to_send = run_check([a], src, {}).to_send
    src.set_price("ear", 2499)                        # deal ended before send
    sent = send_alerts(to_send, src, lambda *_: None)
    assert sent == [] and a.armed is True
