from __future__ import annotations

import re
import time
from typing import Any

from app.core.config import get_settings


class ZerodhaNotConfiguredError(RuntimeError):
    pass


class ZerodhaMarketData:
    """Read-only Kite Connect adapter. No order APIs are exposed."""

    def __init__(self) -> None:
        self._instruments: dict[str, tuple[float, list[dict[str, Any]]]] = {}

    def _client(self, access_token: str | None = None):
        settings = get_settings()
        token = access_token or settings.zerodha_access_token
        if not settings.zerodha_api_key or not token:
            raise ZerodhaNotConfiguredError(
                "Configure Zerodha API credentials and connect a valid Kite session."
            )
        from kiteconnect import KiteConnect

        client = KiteConnect(api_key=settings.zerodha_api_key)
        client.set_access_token(token)
        return client

    def search_instruments(
        self,
        query: str,
        exchange: str = "NSE",
        access_token: str | None = None,
    ) -> list[dict[str, Any]]:
        needle = query.strip().upper()
        if len(needle) < 2:
            return []

        exchange = exchange.upper()
        if exchange not in {"NSE"}:
            raise ValueError("Only NSE cash-equity instruments are enabled.")
        cached = self._instruments.get(exchange)
        if cached is None or cached[0] <= time.monotonic():
            instruments = self._client(access_token).instruments(exchange=exchange)
            self._instruments[exchange] = (time.monotonic() + 3600, instruments)
        else:
            instruments = cached[1]

        matches = [
            item for item in instruments
            if item.get("segment") == "NSE"
            and item.get("instrument_type") == "EQ"
            and (
                needle in item.get("tradingsymbol", "").upper()
                or needle in item.get("name", "").upper()
            )
        ]
        return [
            {
                "instrument_token": int(item["instrument_token"]),
                "tradingsymbol": item["tradingsymbol"],
                "name": item.get("name") or item["tradingsymbol"],
                "exchange": "NSE",
                "lot_size": int(item.get("lot_size") or 1),
            }
            for item in matches[:20]
        ]

    def quote(
        self,
        tradingsymbol: str,
        exchange: str = "NSE",
        access_token: str | None = None,
    ) -> dict[str, Any]:
        """Return one read-only quote snapshot for a selected cash-equity symbol."""
        symbol = tradingsymbol.strip().upper()
        exchange = exchange.strip().upper()
        if exchange != "NSE":
            raise ValueError("Only NSE cash-equity quotes are enabled.")
        if not re.fullmatch(r"[A-Z0-9&_-]{1,30}", symbol):
            raise ValueError("Invalid NSE trading symbol.")
        key = f"{exchange}:{symbol}"
        result = self._client(access_token).quote([key])
        quote = result.get(key)
        if not quote:
            raise ValueError("No quote was returned for the selected NSE symbol.")
        ohlc = quote.get("ohlc") or {}
        last_trade_time = quote.get("last_trade_time")
        return {
            "exchange": exchange,
            "tradingsymbol": symbol,
            "instrument_token": int(quote.get("instrument_token") or 0),
            "last_price": float(quote["last_price"]),
            "volume": int(quote.get("volume") or 0),
            "last_trade_time": (
                last_trade_time.isoformat()
                if hasattr(last_trade_time, "isoformat")
                else last_trade_time
            ),
            "ohlc": {
                field: float(ohlc[field])
                for field in ("open", "high", "low", "close")
                if ohlc.get(field) is not None
            },
        }

    def historical_candles(
        self,
        instrument_token: int,
        from_date: str,
        to_date: str,
        interval: str,
        access_token: str | None = None,
    ) -> list[dict[str, Any]]:
        if interval not in {
            "minute", "3minute", "5minute", "10minute",
            "15minute", "30minute", "60minute", "day",
        }:
            raise ValueError("Unsupported candle interval.")
        rows = self._client(access_token).historical_data(
            instrument_token, from_date, to_date, interval, continuous=False, oi=False
        )
        return [
            {
                "timestamp": row["date"].isoformat(),
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "close": float(row["close"]),
                "volume": int(row.get("volume") or 0),
            }
            for row in rows
        ]


zerodha_market_data = ZerodhaMarketData()
