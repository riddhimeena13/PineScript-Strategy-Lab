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


    def quote(self, instruments):
        assert instruments == ["NSE:RELIANCE"]
        return {
            "NSE:RELIANCE": {
                "instrument_token": 123,
                "last_price": 2500.5,
                "volume": 1200,
                "last_trade_time": datetime(2026, 12, 1, 10, 0),
                "ohlc": {"open": 2480, "high": 2510, "low": 2470, "close": 2495},
            }
        }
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



def test_quote_returns_normalized_read_only_snapshot(monkeypatch):
    adapter = ZerodhaMarketData()
    monkeypatch.setattr(adapter, "_client", lambda access_token=None: FakeKite())

    quote = adapter.quote("reliance")

    assert quote["tradingsymbol"] == "RELIANCE"
    assert quote["last_price"] == 2500.5
    assert quote["ohlc"]["high"] == 2510.0
    assert quote["volume"] == 1200
    assert quote["last_trade_time"] == "2026-12-01T10:00:00"


def test_quote_rejects_unsupported_exchange_and_invalid_symbol(monkeypatch):
    adapter = ZerodhaMarketData()
    monkeypatch.setattr(adapter, "_client", lambda access_token=None: FakeKite())

    import pytest

    with pytest.raises(ValueError, match="Only NSE"):
        adapter.quote("RELIANCE", exchange="CDS")
    with pytest.raises(ValueError, match="Invalid NSE"):
        adapter.quote("RELIANCE/../../")



def test_search_all_includes_active_mcx_gold_futures(monkeypatch):
    from datetime import date

    class MultiExchangeKite:
        def instruments(self, exchange):
            if exchange == "NSE":
                return [{
                    "instrument_token": 777,
                    "tradingsymbol": "GOLDSTAR",
                    "name": "Goldstar Power",
                    "segment": "NSE",
                    "instrument_type": "EQ",
                    "lot_size": 1,
                }]
            if exchange == "MCX":
                return [{
                    "instrument_token": 888,
                    "tradingsymbol": "GOLD27FEBFUT",
                    "name": "GOLD",
                    "segment": "MCX-FUT",
                    "instrument_type": "FUT",
                    "lot_size": 100,
                    "expiry": date(2027, 2, 5),
                }]
            if exchange in {"NFO", "BFO"}:
                return []
            assert exchange == "BSE"
            return [{
                "instrument_token": 999,
                "tradingsymbol": "SENSEX",
                "name": "SENSEX",
                "segment": "INDICES",
                "instrument_type": "",
                "lot_size": 1,
            }]

    adapter = ZerodhaMarketData()
    monkeypatch.setattr(adapter, "_client", lambda access_token=None: MultiExchangeKite())

    results = adapter.search_instruments("GOLD", exchange="ALL")

    assert any(item["exchange"] == "MCX" for item in results)
    assert next(item for item in results if item["exchange"] == "MCX")["instrument_token"] == 888
    assert next(item for item in results if item["exchange"] == "MCX")["instrument_type"] == "FUT"


def test_search_all_finds_nse_and_bse_indices_with_common_aliases(monkeypatch):
    class IndexKite:
        def instruments(self, exchange):
            if exchange == "NSE":
                return [
                    {"instrument_token": 501, "tradingsymbol": "NIFTY 50", "name": "NIFTY 50",
                     "segment": "INDICES", "instrument_type": "", "lot_size": 1},
                    {"instrument_token": 502, "tradingsymbol": "NIFTY BANK", "name": "NIFTY BANK",
                     "segment": "INDICES", "instrument_type": "", "lot_size": 1},
                    {"instrument_token": 503, "tradingsymbol": "RELIANCE", "name": "Reliance Industries",
                     "segment": "NSE", "instrument_type": "EQ", "lot_size": 1},
                ]
            if exchange == "BSE":
                return [{
                    "instrument_token": 504, "tradingsymbol": "SENSEX", "name": "SENSEX",
                    "segment": "INDICES", "instrument_type": "", "lot_size": 1,
                }]
            return []

    adapter = ZerodhaMarketData()
    monkeypatch.setattr(adapter, "_client", lambda access_token=None: IndexKite())

    nifty = adapter.search_instruments("NIFTY 50", exchange="ALL")
    bank_nifty = adapter.search_instruments("BANK NIFTY", exchange="ALL")
    sensex = adapter.search_instruments("SENSEX", exchange="ALL")

    assert any(item["tradingsymbol"] == "NIFTY 50" and item["instrument_type"] == "INDEX" for item in nifty)
    assert any(item["tradingsymbol"] == "NIFTY BANK" and item["exchange"] == "NSE" for item in bank_nifty)
    assert any(item["tradingsymbol"] == "SENSEX" and item["exchange"] == "BSE" for item in sensex)


def test_search_all_includes_active_nfo_and_bfo_index_futures(monkeypatch):
    from datetime import date

    class DerivativesKite:
        def instruments(self, exchange):
            if exchange == "NFO":
                return [{
                    "instrument_token": 701,
                    "tradingsymbol": "NIFTY27JANFUT",
                    "name": "NIFTY",
                    "segment": "NFO-FUT",
                    "instrument_type": "FUT",
                    "lot_size": 65,
                    "expiry": date(2027, 1, 28),
                }, {
                    "instrument_token": 702,
                    "tradingsymbol": "BANKNIFTY27JANFUT",
                    "name": "NIFTY BANK",
                    "segment": "NFO-FUT",
                    "instrument_type": "FUT",
                    "lot_size": 30,
                    "expiry": date(2027, 1, 28),
                }]
            if exchange == "BFO":
                return [{
                    "instrument_token": 703,
                    "tradingsymbol": "SENSEX27JANFUT",
                    "name": "SENSEX",
                    "segment": "BFO-FUT",
                    "instrument_type": "FUT",
                    "lot_size": 20,
                    "expiry": date(2027, 1, 28),
                }]
            return []

    adapter = ZerodhaMarketData()
    monkeypatch.setattr(adapter, "_client", lambda access_token=None: DerivativesKite())

    nifty = adapter.search_instruments("NIFTY 50", exchange="ALL")
    bank_nifty = adapter.search_instruments("BANK NIFTY", exchange="ALL")
    sensex = adapter.search_instruments("SENSEX", exchange="ALL")

    assert any(item["tradingsymbol"] == "NIFTY27JANFUT" and item["lot_size"] == 65 for item in nifty)
    assert any(item["tradingsymbol"] == "BANKNIFTY27JANFUT" and item["lot_size"] == 30 for item in bank_nifty)
    assert any(item["tradingsymbol"] == "SENSEX27JANFUT" and item["exchange"] == "BFO" for item in sensex)


def test_quote_supports_nfo_futures(monkeypatch):
    class FuturesQuoteKite:
        def quote(self, instruments):
            assert instruments == ["NFO:NIFTY27JANFUT"]
            return {
                "NFO:NIFTY27JANFUT": {
                    "instrument_token": 701,
                    "last_price": 25000,
                    "volume": 1000,
                    "ohlc": {"open": 24900, "high": 25100, "low": 24850, "close": 24950},
                }
            }

    adapter = ZerodhaMarketData()
    monkeypatch.setattr(adapter, "_client", lambda access_token=None: FuturesQuoteKite())
    quote = adapter.quote("NIFTY27JANFUT", exchange="NFO")

    assert quote["exchange"] == "NFO"
    assert quote["instrument_token"] == 701
    assert quote["last_price"] == 25000.0
