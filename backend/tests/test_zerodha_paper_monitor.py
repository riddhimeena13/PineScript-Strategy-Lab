import asyncio
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.services.zerodha_paper_monitor import (
    ZerodhaPaperMonitor,
    build_nse_equity_token_map,
    extract_broker_timestamp,
    is_newer_tick,
)


def test_token_map_contains_only_exact_nse_equity_instruments():
    instruments = [
        {
            "exchange": "NSE", "segment": "NSE", "instrument_type": "EQ",
            "tradingsymbol": "RELIANCE", "instrument_token": 738561,
        },
        {
            "exchange": "NFO", "segment": "NFO-FUT", "instrument_type": "FUT",
            "tradingsymbol": "RELIANCE", "instrument_token": 123456,
        },
        {
            "exchange": "NSE", "segment": "NSE", "instrument_type": "EQ",
            "tradingsymbol": "TCS", "instrument_token": 2953217,
        },
        {
            "exchange": "NSE", "segment": "NSE", "instrument_type": "BE",
            "tradingsymbol": "RELIANCEBE", "instrument_token": 999,
        },
    ]

    assert build_nse_equity_token_map(instruments) == {
        "RELIANCE": 738561,
        "TCS": 2953217,
    }


def test_token_map_normalizes_symbols_and_ignores_missing_tokens():
    instruments = [
        {
            "exchange": "NSE", "segment": "NSE", "instrument_type": "EQ",
            "tradingsymbol": " infy ", "instrument_token": "408065",
        },
        {
            "exchange": "NSE", "segment": "NSE", "instrument_type": "EQ",
            "tradingsymbol": "NO_TOKEN",
        },
    ]

    assert build_nse_equity_token_map(instruments) == {"INFY": 408065}

def test_exhausted_reconnect_marks_monitor_disconnected_and_can_be_cleared():
    class FakeTicker:
        closed = False

        def close(self):
            self.closed = True

    monitor = ZerodhaPaperMonitor()
    ticker = FakeTicker()
    monitor._ticker = ticker
    monitor._subscribed = {738561}

    monitor._on_no_reconnect(None)

    assert monitor.status()["state"] == "disconnected"
    monitor._close_ticker()
    assert ticker.closed is True
    assert monitor._ticker is None
    assert monitor.status()["subscribed_symbols"] == []

def test_accepts_first_tick():
    incoming = datetime.now(UTC)
    assert is_newer_tick(None, incoming) is True


def test_rejects_duplicate_timestamp():
    timestamp = datetime.now(UTC)
    assert is_newer_tick(timestamp, timestamp) is False


def test_rejects_out_of_order_timestamp():
    timestamp = datetime.now(UTC)
    assert is_newer_tick(timestamp, timestamp - timedelta(seconds=1)) is False


def test_accepts_newer_timestamp():
    timestamp = datetime.now(UTC)
    assert is_newer_tick(timestamp, timestamp + timedelta(seconds=1)) is True


def test_accepts_tick_without_broker_timestamp():
    assert is_newer_tick(datetime.now(UTC), None) is True



def test_extracts_exchange_timestamp_before_fallback_fields():
    exchange_time = datetime(2027, 1, 1, 10, 0, tzinfo=UTC)
    fallback_time = datetime(2027, 1, 1, 9, 59, tzinfo=UTC)

    assert extract_broker_timestamp({
        "exchange_timestamp": exchange_time,
        "timestamp": fallback_time,
    }) == exchange_time


def test_extracts_timestamp_string():
    timestamp = "2027-01-01T10:00:00+00:00"
    assert extract_broker_timestamp({"timestamp": timestamp}) == datetime.fromisoformat(timestamp)


def test_missing_or_invalid_broker_timestamp_returns_none():
    assert extract_broker_timestamp({"exchange_timestamp": None}) is None
    assert extract_broker_timestamp({"timestamp": "not-a-date"}) is None


def test_schedule_tick_rejects_duplicate_and_out_of_order_ticks(monkeypatch):
    monitor = ZerodhaPaperMonitor()
    monitor._token_to_symbol = {738561: "RELIANCE"}
    accepted_prices = []

    class FakeSessionContext:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

    async def fake_mark_symbol(session, symbol, price):
        accepted_prices.append(price)
        return []

    monkeypatch.setattr(
        "app.services.zerodha_paper_monitor.SessionLocal",
        lambda: FakeSessionContext(),
    )
    monkeypatch.setattr(
        "app.services.zerodha_paper_monitor.mark_symbol",
        fake_mark_symbol,
    )

    async def exercise():
        first = datetime(2027, 1, 1, 10, 0, tzinfo=UTC)
        monitor._schedule_tick(738561, Decimal(100), first)
        monitor._schedule_tick(738561, Decimal(101), first)
        monitor._schedule_tick(738561, Decimal(99), first - timedelta(seconds=1))
        monitor._schedule_tick(738561, Decimal(102), first + timedelta(seconds=1))
        await asyncio.sleep(0.05)

    asyncio.run(exercise())
    assert accepted_prices == [Decimal(100), Decimal(102)]


def test_simulated_websocket_filters_ticks_independently(monkeypatch):
    monitor = ZerodhaPaperMonitor()
    monitor._token_to_symbol = {738561: "RELIANCE", 2953217: "TCS"}
    accepted = []

    class FakeSessionContext:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

    async def fake_mark_symbol(session, symbol, price):
        await asyncio.sleep(0.01)
        accepted.append((symbol, price))
        return []

    monkeypatch.setattr(
        "app.services.zerodha_paper_monitor.SessionLocal",
        lambda: FakeSessionContext(),
    )
    monkeypatch.setattr(
        "app.services.zerodha_paper_monitor.mark_symbol",
        fake_mark_symbol,
    )

    async def exercise():
        monitor._loop = asyncio.get_running_loop()
        t1 = datetime(2027, 1, 1, 10, 0, tzinfo=UTC)
        t2 = datetime(2027, 1, 1, 10, 0, 1, tzinfo=UTC)
        ticks = [
            {"instrument_token": 738561, "last_price": 100, "exchange_timestamp": t1},
            {"instrument_token": 738561, "last_price": 101, "exchange_timestamp": t1},
            {"instrument_token": 738561, "last_price": 99, "exchange_timestamp": t1 - timedelta(seconds=1)},
            {"instrument_token": 738561, "last_price": 102, "exchange_timestamp": t2},
            {"instrument_token": 2953217, "last_price": 200, "exchange_timestamp": t1},
        ]
        await asyncio.to_thread(monitor._on_ticks, None, ticks)
        await asyncio.sleep(0.1)

    asyncio.run(exercise())
    # Different symbols are processed independently, so their completion order
    # is intentionally not guaranteed.
    assert set(accepted) == {
        ("RELIANCE", Decimal(100)),
        ("RELIANCE", Decimal(102)),
        ("TCS", Decimal(200)),
    }
    assert len(accepted) == 3


def test_failed_tick_does_not_commit_broker_timestamp(monkeypatch):
    monitor = ZerodhaPaperMonitor()
    monitor._token_to_symbol = {738561: "RELIANCE"}
    timestamp = datetime(2027, 1, 1, 10, 0, tzinfo=UTC)
    attempts = 0

    class FakeSessionContext:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

    def fake_session_local():
        return FakeSessionContext()

    async def fake_mark_symbol(session, symbol, price):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise RuntimeError("temporary database failure")
        return []

    monkeypatch.setattr("app.services.zerodha_paper_monitor.SessionLocal", fake_session_local)
    monkeypatch.setattr("app.services.zerodha_paper_monitor.mark_symbol", fake_mark_symbol)

    async def exercise():
        await monitor._apply_tick(738561, Decimal(100), timestamp)
        assert 738561 not in monitor._last_broker_timestamp_by_token
        await monitor._apply_tick(738561, Decimal(100), timestamp)

    asyncio.run(exercise())

    assert attempts == 2
    assert monitor._last_broker_timestamp_by_token[738561] == timestamp
