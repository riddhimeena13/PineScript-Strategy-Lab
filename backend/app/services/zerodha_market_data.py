from __future__ import annotations

import re
import time
from datetime import date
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

    def _exchange_instruments(
        self, exchange: str, access_token: str | None
    ) -> list[dict[str, Any]]:
        cached = self._instruments.get(exchange)
        if cached is None or cached[0] <= time.monotonic():
            instruments = self._client(access_token).instruments(exchange=exchange)
            self._instruments[exchange] = (time.monotonic() + 3600, instruments)
            return instruments
        return cached[1]

    def search_instruments(
        self,
        query: str,
        exchange: str = "NSE",
        access_token: str | None = None,
    ) -> list[dict[str, Any]]:
        needle = query.strip().upper()
        normalized = re.sub(r"[^A-Z0-9]", "", needle)
        if len(normalized) < 2:
            return []

        exchange = exchange.strip().upper()
        if exchange not in {"NSE", "BSE", "NFO", "BFO", "MCX", "ALL"}:
            raise ValueError("Supported exchanges are NSE, BSE, NFO, BFO, MCX and ALL.")

        exchanges = ("NSE", "BSE", "NFO", "BFO", "MCX") if exchange == "ALL" else (exchange,)
        aliases = {
            "NIFTY50": ("NIFTY 50", "NIFTY"),
            "BANKNIFTY": ("NIFTY BANK", "BANK NIFTY", "BANKNIFTY"),
            "NIFTYBANK": ("NIFTY BANK", "BANK NIFTY", "BANKNIFTY"),
            "SENSEX": ("SENSEX",),
        }
        alias_terms = tuple(
            re.sub(r"[^A-Z0-9]", "", alias) for alias in aliases.get(normalized, ())
        )
        matches: list[dict[str, Any]] = []
        today = date.today()
        for market in exchanges:
            for item in self._exchange_instruments(market, access_token):
                segment = str(item.get("segment") or "").upper()
                instrument_type = str(item.get("instrument_type") or "").upper()
                is_index = segment == "INDICES" or instrument_type == "INDEX"
                expiry = item.get("expiry")
                if market in {"NSE", "BSE"}:
                    supported = is_index or (segment == market and instrument_type == "EQ")
                elif market in {"NFO", "BFO"}:
                    supported = segment.startswith(market) and instrument_type == "FUT"
                    if expiry and hasattr(expiry, "date"):
                        supported = supported and expiry.date() >= today
                    elif isinstance(expiry, date):
                        supported = supported and expiry >= today
                else:
                    supported = segment.startswith("MCX") and instrument_type == "FUT"
                    if expiry and hasattr(expiry, "date"):
                        supported = supported and expiry.date() >= today
                    elif isinstance(expiry, date):
                        supported = supported and expiry >= today

                symbol = str(item.get("tradingsymbol") or "")
                name = str(item.get("name") or "")
                symbol_key = re.sub(r"[^A-Z0-9]", "", symbol.upper())
                name_key = re.sub(r"[^A-Z0-9]", "", name.upper())
                matched = (
                    normalized in symbol_key
                    or normalized in name_key
                    or any(term in symbol_key or term in name_key for term in alias_terms)
                )
                if supported and matched:
                    expiry = item.get("expiry")
                    matches.append({
                        "instrument_token": int(item["instrument_token"]),
                        "tradingsymbol": symbol,
                        "name": name or symbol,
                        "exchange": market,
                        "lot_size": int(item.get("lot_size") or 1),
                        "expiry": expiry.isoformat() if hasattr(expiry, "isoformat") else None,
                        "instrument_type": "INDEX" if is_index else instrument_type,
                    })

        matches.sort(key=lambda item: (
            item["tradingsymbol"].upper() != needle,
            item["instrument_type"] != "INDEX" if normalized in {"NIFTY50", "BANKNIFTY", "NIFTYBANK", "SENSEX"} else False,
            item["exchange"] not in {"NFO", "BFO"} if normalized in {"NIFTY50", "BANKNIFTY", "NIFTYBANK", "SENSEX"} else False,
            item["exchange"] != "MCX" if normalized in {"GOLD", "SILVER", "CRUDEOIL", "NATURALGAS"} else False,
            item["expiry"] or "9999-12-31",
            item["tradingsymbol"],
        ))
        return matches[:30]

    def quote(
        self,
        tradingsymbol: str,
        exchange: str = "NSE",
        access_token: str | None = None,
    ) -> dict[str, Any]:
        """Return one read-only quote snapshot for a selected instrument."""
        symbol = tradingsymbol.strip().upper()
        exchange = exchange.strip().upper()
        if exchange not in {"NSE", "BSE", "NFO", "BFO", "MCX"}:
            raise ValueError("Only NSE, BSE, NFO, BFO and MCX quotes are enabled.")
        if not re.fullmatch(r"[A-Z0-9& _-]{1,30}", symbol):
            raise ValueError(f"Invalid {exchange} trading symbol.")
        key = f"{exchange}:{symbol}"
        result = self._client(access_token).quote([key])
        quote = result.get(key)
        if not quote:
            raise ValueError(f"No quote was returned for the selected {exchange} symbol.")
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
