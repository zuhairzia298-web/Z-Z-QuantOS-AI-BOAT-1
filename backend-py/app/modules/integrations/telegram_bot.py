"""Real Telegram Bot API integration (additive Module 3.2).

Replaces the simulated Telegram adapter in ``integrations/service.py`` with a
real client that talks to the Telegram Bot API over HTTPS. Commands:

  - ``/status``      -> current trading mode, capital protection, AI status
  - ``/trades``      -> open positions + recent closed trades
  - ``/approve <id>``-> mark a pending suggested trade as approved (still goes
                       through the risk engine gate when actually executed)

The client degrades gracefully: when ``TELEGRAM_BOT_TOKEN`` is unset, all
sends are recorded to the ``integration_outbox`` collection as "pending"
(exactly like the existing simulated adapter) so the rest of the system keeps
working. Real network calls only happen when a token is configured.
"""
import time
import urllib.parse

import httpx

from ...foundation.event_bus import event_bus
from ...foundation.logger import logger
from ...foundation.json_store import db
from ...config import settings

API_BASE = "https://api.telegram.org/bot{token}/{method}"
DEFAULT_TIMEOUT_SECONDS = 10

BOT_COMMANDS = ("/status", "/trades", "/approve")


class TelegramBotError(Exception):
    """Raised when a real Telegram API call fails."""


class TelegramBotClient:
    """Thin real client over the Telegram Bot API (sendMessage + getMe)."""

    id = "telegram"
    name = "Telegram (real Bot API)"

    def __init__(self, token=None, chat_id=None, timeout_seconds=DEFAULT_TIMEOUT_SECONDS):
        self.token = (token or _env("TELEGRAM_BOT_TOKEN")).strip()
        self.chat_id = chat_id or _env("TELEGRAM_CHAT_ID")
        self.timeout_seconds = timeout_seconds
        self.last_error = None

    def _url(self, method):
        return API_BASE.format(token=self.token, method=method)

    def _request(self, method, payload, timeout_seconds=None):
        if not self.token:
            return {"ok": False, "description": "TELEGRAM_BOT_TOKEN not configured", "error_code": 400}
        try:
            res = httpx.post(
                self._url(method),
                json=payload,
                timeout=timeout_seconds or self.timeout_seconds,
            )
            data = res.json()
        except Exception as err:  # noqa: BLE001 - network errors surface as structured failures
            self.last_error = str(err)
            raise TelegramBotError(f"telegram-api-error: {err}") from err
        if not data.get("ok"):
            self.last_error = data.get("description")
            raise TelegramBotError(f"telegram-api-rejected: {data.get('description')}")
        return data.get("result")

    # ------------------------------------------------------------------ #
    # Public surface
    # ------------------------------------------------------------------ #
    def self_test(self):
        """Verify the token by calling getMe against the real API."""
        if not self.token:
            return {"success": False, "detail": "TELEGRAM_BOT_TOKEN missing"}
        try:
            me = self._request("getMe", {}, timeout_seconds=6)
        except TelegramBotError as err:
            return {"success": False, "detail": str(err)}
        return {"success": True, "detail": f"connected as @{me.get('username')}"}

    def send_message(self, chat_id, text, silent=None):
        """Send a text message to a chat (real API call when token present)."""
        chat_id = chat_id or self.chat_id
        if not chat_id:
            return self._record("pending", "no chat_id configured")
        if not self.token:
            return self._record("pending", "no TELEGRAM_BOT_TOKEN configured")
        try:
            result = self._request("sendMessage", {
                "chat_id": chat_id,
                "text": text,
                "parse_mode": "HTML",
                "disable_notification": bool(silent),
            })
        except TelegramBotError:
            return self._record("failed", self.last_error)
        return self._record("sent", result)

    def _record(self, status, detail):
        return db.collection("integration_outbox").insert({
            "integrationId": "telegram",
            "kind": "message",
            "status": status,
            "direction": "outbound",
            "chatId": str(self.chat_id or ""),
            "detail": detail,
            "createdAt": int(time.time() * 1000),
        })

    # ------------------------------------------------------------------ #
    # Bot commands
    # ------------------------------------------------------------------ #
    def parse_command(self, text):
        """Parse an incoming message into {command, params}."""
        parts = str(text or "").strip().split()
        if not parts:
            return {"command": "unknown", "params": []}
        command = parts[0].lower()
        if command not in BOT_COMMANDS:
            return {"command": "unknown", "params": parts[1:]}
        return {"command": command, "params": parts[1:]}

    def handle_command(self, text, chat_id=None):
        """Execute a parsed command and return a human-readable reply."""
        parsed = self.parse_command(text)
        command = parsed["command"]
        params = parsed["params"]
        reply = {
            "/status": self._cmd_status,
            "/trades": self._cmd_trades,
            "/approve": self._cmd_approve,
        }.get(command, self._cmd_unknown)(params)
        return self.send_message(chat_id, reply)

    def _cmd_status(self, params):
        from ..execution.modes import trading_modes  # lazy import
        from ..risk.strict_risk_policy import strict_risk_policy
        from ..portfolio.service import portfolio_service

        mode = trading_modes.get_mode()
        cap = strict_risk_policy.status()
        portfolio = portfolio_service.get()
        return (
            "<b>QuantOS AI BOAT</b>\n"
            f"Trading mode: <code>{mode}</code>\n"
            f"Shield: <code>{cap['shield_level']}</code>\n"
            f"Emergency stop: <code>{cap['emergency_stop']}</code>\n"
            f"Equity: {portfolio.get('equity', 0)} | Daily loss: {portfolio.get('dailyLoss', 0)}\n"
            f"Open positions: {len(_open_positions())}"
        )

    def _cmd_trades(self, params):
        open_positions = _open_positions()
        if not open_positions:
            return "No open positions."
        lines = [f"{p['symbol']} {p['side']} vol={p['volume']} profit={p.get('profit', 0)}" for p in open_positions]
        return "<b>Open positions</b>\n" + "\n".join(lines)

    def _cmd_approve(self, params):
        """Approve a pending suggested trade by id.

        Approval marks the suggestion for execution, but the actual order still
        goes through the risk engine pre-trade gate — nothing here bypasses it.
        """
        if not params:
            return "Usage: /approve &lt;suggestedTradeId&gt;"
        suggestion_id = params[0]
        col = db.collection("suggested_trades")
        row = col.find_one({"id": suggestion_id})
        if not row:
            return f"No suggested trade with id <code>{suggestion_id}</code>."
        if row.get("approved"):
            return f"Suggestion <code>{suggestion_id}</code> already approved."
        col.update(suggestion_id, {"approved": True, "approvedBy": "telegram", "approvedAt": int(time.time() * 1000)})
        event_bus.emit("telegram:trade-approved", {"suggestionId": suggestion_id, "symbol": row.get("symbol")})
        return f"Approved suggestion <code>{suggestion_id}</code> ({row.get('symbol')}). Execution still gated by risk engine."

    def _cmd_unknown(self, params):
        return "Unknown command. Available: /status, /trades, /approve &lt;id&gt;"


def _env(key):
    import os
    return os.environ.get(key, "")


def _open_positions():
    from ..trading.engine import trading_engine  # lazy import
    return trading_engine.get_open_positions()


telegram_bot = TelegramBotClient()


def init_telegram_bot():
    token = _env("TELEGRAM_BOT_TOKEN")
    if token:
        telegram_bot.token = token.strip()
    chat_id = _env("TELEGRAM_CHAT_ID")
    if chat_id:
        telegram_bot.chat_id = chat_id
    logger.info(f"Telegram Bot integration initialized (token={'configured' if telegram_bot.token else 'missing'})")
    return telegram_bot
