from app.services.zerodha_paper_monitor import build_nse_equity_token_map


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
    from app.services.zerodha_paper_monitor import ZerodhaPaperMonitor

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

from datetime import UTC, datetime, timedelta

from app.services.zerodha_paper_monitor import is_newer_tick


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
