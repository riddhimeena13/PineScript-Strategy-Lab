from __future__ import annotations

import asyncio
import logging
import threading
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.paper_trading import PaperPosition
from app.services.paper_trading import mark_symbol
from app.services.zerodha_auth import get_active_access_token

logger = logging.getLogger(__name__)


def is_newer_tick(
    previous: datetime | None,
    incoming: datetime | None,
) -> bool:
    """Return whether a broker timestamp is strictly newer than the previous one.

    Missing broker timestamps are accepted as unverified arrival-order ticks.
    """
    if incoming is None:
        return True
    if incoming.tzinfo is None:
        incoming = incoming.replace(tzinfo=UTC)
    if previous is None:
        return True
    if previous.tzinfo is None:
        previous = previous.replace(tzinfo=UTC)
    return incoming > previous


def extract_broker_timestamp(tick: dict[str, Any]) -> datetime | None:
    """Read the best available broker timestamp from a KiteTicker tick."""
    for field in ("exchange_timestamp", "timestamp", "last_trade_time"):
        value = tick.get(field)
        if isinstance(value, datetime):
            return value
        if isinstance(value, str):
            try:
                return datetime.fromisoformat(value.replace("Z", "+00:00"))
            except ValueError:
                continue
    return None


def build_nse_equity_token_map(instruments: list[dict[str, Any]]) -> dict[str, int]:
    """Build an exact trading-symbol map for NSE cash-equity instruments only."""
    result: dict[str, int] = {}
    for item in instruments:
        symbol = str(item.get("tradingsymbol") or "").strip().upper()
        if (
            symbol
            and item.get("segment") == "NSE"
            and item.get("exchange") == "NSE"
            and item.get("instrument_type") == "EQ"
            and item.get("instrument_token") is not None
        ):
            result[symbol] = int(item["instrument_token"])
    return result


class ZerodhaPaperMonitor:
    """Read-only KiteTicker consumer that marks and exits virtual paper positions."""

    def __init__(self, poll_seconds: float = 10.0) -> None:
        self.poll_seconds = poll_seconds
        self._task: asyncio.Task | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._ticker: Any | None = None
        self._ticker_access_token: str | None = None
        self._ticker_lock = threading.RLock()
        self._token_to_symbol: dict[int, str] = {}
        self._symbol_to_token: dict[str, int] = {}
        self._subscribed: set[int] = set()
        self._state = "stopped"
        self._last_tick_at: str | None = None
        # These are mutated only on the asyncio event-loop thread.
        self._last_broker_timestamp_by_token: dict[int, datetime] = {}
        self._tick_locks_by_token: dict[int, asyncio.Lock] = {}
        self._last_error: str | None = None
        self._last_error_at: str | None = None

    async def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._loop = asyncio.get_running_loop()
        self._state = "waiting_for_positions"
        self._task = asyncio.create_task(self._supervise(), name="zerodha-paper-monitor")

    async def stop(self) -> None:
        task, self._task = self._task, None
        if task:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        self._close_ticker()
        self._state = "stopped"

    def status(self) -> dict[str, Any]:
        with self._ticker_lock:
            return {
                "state": self._state,
                "connected": self._state == "connected",
                "subscribed_symbols": sorted(
                    self._token_to_symbol[token]
                    for token in self._subscribed
                    if token in self._token_to_symbol
                ),
                "last_tick_at": self._last_tick_at,
                "last_error": self._last_error,
                "last_error_at": self._last_error_at,
                "mode": "paper_only",
            }

    async def _supervise(self) -> None:
        while True:
            try:
                async with SessionLocal() as session:
                    rows = await session.scalars(
                        select(PaperPosition.symbol).where(PaperPosition.status == "open").distinct()
                    )
                    symbols = {str(symbol).upper() for symbol in rows.all()}

                    if not symbols:
                        self._close_ticker()
                        self._state = "waiting_for_positions"
                        self._last_error = None
                    else:
                        token = await get_active_access_token(session)
                        if not token:
                            self._close_ticker()
                            self._state = "waiting_for_zerodha_login"
                            self._last_error = "Connect Zerodha to start live paper monitoring."
                        else:
                            # Rebuild the socket when the active session token changes or
                            # the previous socket exhausts its reconnect attempts.
                            if self._ticker is not None and (
                                self._state == "disconnected"
                                or self._ticker_access_token != token
                            ):
                                self._close_ticker()
                            if self._ticker is None:
                                await self._connect(token)
                            if self._ticker is not None and self._state == "connected":
                                await self._sync_subscriptions(symbols, token)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.exception("Zerodha paper monitor supervisor error")
                self._record_error(str(exc))
            await asyncio.sleep(self.poll_seconds)

    async def _connect(self, access_token: str) -> None:
        settings = get_settings()
        if not settings.zerodha_api_key:
            self._record_error("ZERODHA_API_KEY is not configured.")
            return
        self._state = "connecting"
        try:
            from kiteconnect import KiteTicker

            instruments = await asyncio.to_thread(
                self._load_nse_instruments, access_token
            )
            token_map = build_nse_equity_token_map(instruments)
            if not token_map:
                raise RuntimeError("Zerodha returned no NSE equity instruments.")

            ticker = KiteTicker(
                settings.zerodha_api_key,
                access_token,
                reconnect=True,
                reconnect_max_tries=50,
                reconnect_max_delay=60,
            )
            ticker.on_connect = self._on_connect
            ticker.on_ticks = self._on_ticks
            ticker.on_close = self._on_close
            ticker.on_error = self._on_error
            ticker.on_reconnect = self._on_reconnect
            ticker.on_noreconnect = self._on_no_reconnect
            with self._ticker_lock:
                self._token_to_symbol = {v: k for k, v in token_map.items()}
                self._symbol_to_token = token_map
                self._ticker = ticker
                self._ticker_access_token = access_token
                self._subscribed.clear()
            await asyncio.to_thread(ticker.connect, threaded=True)
        except Exception as exc:  # noqa: BLE001
            self._close_ticker()
            self._record_error(f"Unable to start Zerodha WebSocket: {exc}")

    @staticmethod
    def _load_nse_instruments(access_token: str) -> list[dict[str, Any]]:
        from app.services.zerodha_market_data import zerodha_market_data

        return zerodha_market_data._client(access_token).instruments("NSE")

    async def _sync_subscriptions(self, symbols: set[str], access_token: str) -> None:
        # The instrument master is refreshed by the broker at login/reconnect. Resolve only
        # exact NSE cash-equity symbols; never subscribe to a fuzzy search result.
        missing = symbols.difference(self._symbol_to_token)
        if missing:
            try:
                instruments = await asyncio.to_thread(self._load_nse_instruments, access_token)
                token_map = build_nse_equity_token_map(instruments)
                with self._ticker_lock:
                    self._symbol_to_token.update(token_map)
                    self._token_to_symbol.update({v: k for k, v in token_map.items()})
            except Exception as exc:  # noqa: BLE001
                self._record_error(f"Unable to refresh NSE instrument master: {exc}")
                return

        wanted = {self._symbol_to_token[s] for s in symbols if s in self._symbol_to_token}
        unknown = sorted(missing.difference(self._symbol_to_token))
        if unknown:
            self._record_error("No NSE equity instrument token found for: " + ", ".join(unknown))
        with self._ticker_lock:
            ticker = self._ticker
            current = set(self._subscribed)
        if ticker is None:
            return
        add = wanted.difference(current)
        remove = current.difference(wanted)
        try:
            if remove:
                await asyncio.to_thread(ticker.unsubscribe, list(remove))
            if add:
                await asyncio.to_thread(ticker.subscribe, list(add))
                await asyncio.to_thread(ticker.set_mode, ticker.MODE_LTP, list(add))
            with self._ticker_lock:
                self._subscribed = wanted
                if not unknown:
                    self._last_error = None
        except Exception as exc:  # noqa: BLE001
            self._record_error(f"WebSocket subscription update failed: {exc}")

    def _on_connect(self, ws: Any, response: Any) -> None:
        self._state = "connected"
        self._last_error = None
        logger.info("Zerodha WebSocket connected for paper monitoring")

    def _on_ticks(self, ws: Any, ticks: list[dict[str, Any]]) -> None:
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        for tick in ticks:
            try:
                token = int(tick["instrument_token"])
                price = Decimal(str(tick["last_price"]))
                broker_timestamp = extract_broker_timestamp(tick)
            except (KeyError, TypeError, ValueError):
                continue
            loop.call_soon_threadsafe(
                lambda t=token, p=price, ts=broker_timestamp:
                    self._schedule_tick(t, p, ts)
            )

    def _schedule_tick(
        self,
        instrument_token: int,
        price: Decimal,
        broker_timestamp: datetime | None,
    ) -> None:
        """Validate timestamps on the event loop before scheduling database work."""
        if price <= 0:
            return
        if broker_timestamp is not None:
            previous = self._last_broker_timestamp_by_token.get(instrument_token)
            if not is_newer_tick(previous, broker_timestamp):
                logger.debug(
                    "Ignoring duplicate/out-of-order tick for token %s at %s",
                    instrument_token,
                    broker_timestamp,
                )
                return
            normalized = broker_timestamp
            if normalized.tzinfo is None:
                normalized = normalized.replace(tzinfo=UTC)
        asyncio.create_task(
            self._apply_tick(instrument_token, price, broker_timestamp)
        )

    async def _apply_tick(
        self,
        instrument_token: int,
        price: Decimal,
        broker_timestamp: datetime | None = None,
    ) -> None:
        symbol = self._token_to_symbol.get(instrument_token)
        if not symbol or price <= 0:
            return
        lock = self._tick_locks_by_token.setdefault(instrument_token, asyncio.Lock())
        async with lock:
            if broker_timestamp is not None:
                previous = self._last_broker_timestamp_by_token.get(instrument_token)
                if not is_newer_tick(previous, broker_timestamp):
                    logger.debug(
                        "Ignoring duplicate/out-of-order tick for token %s at %s",
                        instrument_token,
                        broker_timestamp,
                    )
                    return
            try:
                async with SessionLocal() as session:
                    changed = await mark_symbol(session, symbol, price)
                # Commit the timestamp only after DB processing succeeds. A failed tick
                # can therefore be retried if the broker delivers it again.
                if broker_timestamp is not None:
                    normalized = broker_timestamp
                    if normalized.tzinfo is None:
                        normalized = normalized.replace(tzinfo=UTC)
                    self._last_broker_timestamp_by_token[instrument_token] = normalized
                self._last_tick_at = datetime.now(UTC).isoformat()
                for position in changed:
                    if position.status == "closed":
                        logger.info(
                            "Paper position %s auto-closed: %s at %s",
                            position.id,
                            position.exit_reason,
                            position.exit_price,
                        )
            except Exception as exc:
                logger.exception("Failed to apply Zerodha tick to paper position")
                self._record_error(f"Tick processing failed for {symbol}: {exc}")

    def _on_close(self, ws: Any, code: Any, reason: Any) -> None:
        self._state = "reconnecting"
        logger.warning("Zerodha WebSocket closed (%s): %s", code, reason)

    def _on_error(self, ws: Any, code: Any, reason: Any) -> None:
        self._record_error(f"Zerodha WebSocket error ({code}): {reason}")

    def _on_reconnect(self, ws: Any, attempts: Any) -> None:
        self._state = "reconnecting"
        logger.warning("Zerodha WebSocket reconnect attempt %s", attempts)

    def _on_no_reconnect(self, ws: Any) -> None:
        self._state = "disconnected"
        self._record_error("Zerodha WebSocket exhausted its reconnect attempts.")

    def _record_error(self, message: str) -> None:
        self._last_error = message[:500]
        self._last_error_at = datetime.now(UTC).isoformat()
        logger.warning("Paper monitor: %s", message)

    def _close_ticker(self) -> None:
        with self._ticker_lock:
            ticker, self._ticker = self._ticker, None
            self._ticker_access_token = None
            self._subscribed.clear()
            self._last_broker_timestamp_by_token.clear()
        if ticker is not None:
            try:
                ticker.close()
            except Exception:
                logger.exception("Error while closing Zerodha WebSocket")


zerodha_paper_monitor = ZerodhaPaperMonitor()
