"""MT5 adapter mirroring the Node mt5/adapter.js."""
import asyncio
import random
import time

import httpx

from ...foundation.event_bus import event_bus
from ...foundation.logger import logger
from ...foundation.json_store import db
from ...config import settings
from ..marketdata.engine import get_quote, INSTRUMENTS
from ..trading.engine import trading_engine
from ..portfolio.service import portfolio_service


def _mt5_config():
    providers = settings.providers or {}
    return providers.get("mt5", {}) if isinstance(providers, dict) else {}


class Mt5State:
    def __init__(self):
        self.connected = False
        self.account = None
        self.mode = "demo"
        self.latency = 0
        self.last_sync = None
        self.bridge = None

    def to_dict(self):
        return {
            "connected": self.connected,
            "account": self.account,
            "mode": self.mode,
            "latency": self.latency,
            "lastSync": self.last_sync,
            "bridge": self.bridge,
        }


mt5_state = Mt5State()


def _live_mode():
    cfg = _mt5_config()
    return bool(cfg.get("mode") == "live" and cfg.get("bridgeUrl"))


def _bridge_url():
    if not _live_mode():
        return None
    return _mt5_config()["bridgeUrl"].rstrip("/")


async def bridge_fetch(path, method="GET", body=None, timeout_ms=8000):
    url = f"{_bridge_url()}{path}"
    async with httpx.AsyncClient(timeout=timeout_ms / 1000) as client:
        res = await client.request(method, url, json=body, headers={"Content-Type": "application/json"})
        res.raise_for_status()
        return res.json()


def simulate_connection():
    mt5_state.connected = True
    mt5_state.latency = round(random.random() * 40 + 10)
    mt5_state.last_sync = int(time.time() * 1000)
    mt5_state.account = {
        "login": 51234567,
        "name": "ZZ_QuantOS AI BOAT",
        "broker": "ICMarkets-Demo",
        "server": "ICMarketsSC-Demo",
        "leverage": "1:500",
        "currency": "USD",
    }
    event_bus.emit("mt5:connected", {"state": mt5_state})
    logger.info("MT5 adapter connected (demo mode)")
    return mt5_state.to_dict()


async def connect_live():
    data = await bridge_fetch("/status")
    mt5_state.connected = bool(data.get("connected"))
    mt5_state.latency = data.get("latency") or 0
    mt5_state.last_sync = int(time.time() * 1000)
    mt5_state.account = data.get("account") or None
    if mt5_state.connected:
        event_bus.emit("mt5:connected", {"state": mt5_state})
        logger.info("MT5 adapter connected via live bridge")
    else:
        logger.warn("MT5 bridge reachable but terminal not connected")
    return mt5_state.to_dict()


def sync_state():
    portfolio = portfolio_service.get()
    if mt5_state.account:
        mt5_state.account = {
            **mt5_state.account,
            "balance": portfolio["balance"],
            "equity": portfolio["equity"],
            "margin": portfolio["marginUsed"],
            "marginFree": portfolio["marginFree"],
            "openPositions": portfolio["openPositions"],
        }
    mt5_state.last_sync = int(time.time() * 1000)
    return mt5_state.to_dict()


def init_mt5():
    if _live_mode():
        try:
            asyncio.create_task(_live_connect_guard())
        except RuntimeError:
            asyncio.run(_live_connect_guard())
    else:
        simulate_connection()
    logger.info("MT5 integration initialized")

    return {
        "connect": _connect,
        "disconnect": _disconnect,
        "getStatus": _get_status,
        "getOrders": _get_orders,
        "getPositions": _get_positions,
        "getHistory": _get_history,
        "placeOrder": _place_order,
        "closePosition": _close_position,
        "getSymbols": _get_symbols,
    }


async def _live_connect_guard():
    try:
        await connect_live()
    except Exception:
        mt5_state.connected = False
        mt5_state.account = None
        logger.warn("MT5 live bridge unreachable - run bridge/mt5_bridge.py on your MT5 terminal machine")


async def _connect():
    if _live_mode():
        try:
            await connect_live()
        except Exception:
            if mt5_state.connected:
                sync_state()
            else:
                simulate_connection()
    else:
        if mt5_state.connected:
            sync_state()
        else:
            simulate_connection()
    return mt5_state.to_dict()


async def _disconnect():
    if _live_mode():
        try:
            await bridge_fetch("/disconnect", method="POST")
        except Exception:
            pass
    mt5_state.connected = False
    event_bus.emit("mt5:disconnected", {})
    return mt5_state.to_dict()


async def _get_status():
    if _live_mode() and mt5_state.connected:
        try:
            return await connect_live()
        except Exception:
            mt5_state.connected = False
    sync_state()
    return mt5_state.to_dict()


async def _get_orders():
    if _live_mode():
        try:
            return await bridge_fetch("/orders")
        except Exception:
            return trading_engine.get_orders({"limit": 50})
    return trading_engine.get_orders({"limit": 50})


async def _get_positions():
    if _live_mode():
        try:
            return await bridge_fetch("/positions")
        except Exception:
            return db.collection("positions").find({"status": "open"})
    return db.collection("positions").find({"status": "open"})


async def _get_history():
    def _history():
        return sorted(db.collection("positions").find({"status": "closed"}), key=lambda p: p["closedAt"], reverse=True)[:100]
    if _live_mode():
        try:
            return await bridge_fetch("/history")
        except Exception:
            return _history()
    return _history()


async def _place_order(order):
    if _live_mode():
        try:
            return await bridge_fetch("/orders", method="POST", body=order)
        except Exception:
            return trading_engine.place_order({**order, "source": "mt5"})
    return trading_engine.place_order({**order, "source": "mt5"})


async def _close_position(position_id):
    if _live_mode():
        try:
            return await bridge_fetch(f"/positions/{position_id}/close", method="POST")
        except Exception:
            return trading_engine.close_position(position_id, "mt5-manual")
    return trading_engine.close_position(position_id, "mt5-manual")


def _get_symbols():
    return [
        {
            "symbol": i["symbol"],
            "name": i["name"],
            "bid": get_quote(i["symbol"])["bid"],
            "ask": get_quote(i["symbol"])["ask"],
            "spread": get_quote(i["symbol"])["spread"],
            "digits": i["digits"],
            "source": get_quote(i["symbol"])["source"],
        }
        for i in INSTRUMENTS
    ]
