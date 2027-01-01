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
