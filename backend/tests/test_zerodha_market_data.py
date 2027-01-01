from datetime import datetime

from app.services.zerodha_market_data import ZerodhaMarketData


class FakeKite:
    def instruments(self, exchange):
        assert exchange == "NSE"
        return [
            {"instrument_token": 123, "tradingsymbol": "RELIANCE", "name": "Reliance Industries",
             "segment": "NSE", "instrument_type": "EQ", "lot_size": 1},
            {"instrument_token": 456, "tradingsymbol": "RELIANCEFUT", "name": "Reliance",
             "segment": "NFO-FUT", "instrument_type": "FUT", "lot_size": 250},
        ]

    def historical_data(self, token, start, end, interval, continuous=False, oi=False):
        assert token == 123
        assert interval == "5minute"
        assert continuous is False and oi is False
        return [{
            "date": datetime(2026, 12, 1, 9, 15),
            "open": 100, "high": 105, "low": 99, "close": 103, "volume": 900,
        }]


def test_search_returns_nse_equity_and_resolves_token(monkeypatch):
    adapter = ZerodhaMarketData()
    monkeypatch.setattr(adapter, "_client", lambda access_token=None: FakeKite())

    results = adapter.search_instruments("reli")

    assert len(results) == 1
    assert results[0]["tradingsymbol"] == "RELIANCE"
    assert results[0]["instrument_token"] == 123


def test_historical_candles_are_normalized(monkeypatch):
    adapter = ZerodhaMarketData()
    monkeypatch.setattr(adapter, "_client", lambda access_token=None: FakeKite())

    candles = adapter.historical_candles(123, "2026-12-01 09:15:00", "2026-12-01 10:00:00", "5minute")

    assert candles[0]["open"] == 100.0
    assert candles[0]["close"] == 103.0
    assert candles[0]["volume"] == 900


def test_instrument_query_requires_two_characters():
    adapter = ZerodhaMarketData()

    assert adapter.search_instruments("R") == []
