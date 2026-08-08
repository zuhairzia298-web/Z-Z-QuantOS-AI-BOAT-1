"""Portfolio service mirroring the Node portfolio/service.js."""
import time
from datetime import datetime, timezone

from ...foundation.event_bus import event_bus
from ...foundation.logger import logger
from ...foundation.json_store import db
from ..marketdata.engine import get_quote, get_instrument  # noqa: F401
from ..risk.engine import risk_engine

START_BALANCE = 100000


class PortfolioService:
    def __init__(self):
        self.col = db.collection("portfolio")
        if self.col.count() == 0:
            self.col.insert({"balance": START_BALANCE, "currency": "USD", "broker": "MT5-Demo", "createdAt": int(time.time() * 1000)})

    def get(self):
        account = self.col.find_one({})
        positions = db.collection("positions").find({"status": "open"})
        closed = db.collection("positions").find({"status": "closed"})
        equity = account["balance"] + sum(p.get("profit", 0) for p in positions)
        exposure = sum(p["entryPrice"] * p["volume"] for p in positions)
        total_trades = len(closed) + len(positions)
        wins = sum(1 for p in closed if p.get("profit", 0) > 0)
        now = datetime.now(timezone.utc)
        today_start = int(datetime(now.year, now.month, now.day, tzinfo=timezone.utc).timestamp() * 1000)
        today_closed = [p for p in closed if p.get("closedAt", 0) >= today_start]
        daily_loss = sum(p["profit"] for p in today_closed if p["profit"] < 0)
        daily_pnl = sum(p["profit"] for p in today_closed)
        unrealized = sum(p.get("profit", 0) for p in positions)
        margin_used = exposure * 0.01

        portfolio = {
            **account,
            "equity": round(equity * 100) / 100,
            "exposure": round(exposure * 100) / 100,
            "openPositions": len(positions),
            "totalTrades": total_trades,
            "winRate": round((wins / total_trades) * 1000) / 10 if total_trades else 0,
            "dailyPnL": round(daily_pnl * 100) / 100,
            "dailyLoss": round(daily_loss * 100) / 100,
            "unrealizedPnL": round(unrealized * 100) / 100,
            "marginUsed": round(margin_used * 100) / 100,
            "marginFree": round((equity - margin_used) * 100) / 100,
            "capitalProtection": risk_engine.capital_protection({"equity": equity, "dailyLoss": daily_loss, "exposure": exposure, "openPositions": len(positions)}),
        }
        return portfolio

    def equity_curve(self):
        positions = db.collection("positions").find({"status": "closed"})
        curve = []
        bal = START_BALANCE
        curve.append({"t": int(time.time() * 1000) - 30 * 86400000, "value": bal})
        for p in sorted(positions, key=lambda x: x["closedAt"]):
            bal += p["profit"]
            curve.append({"t": p["closedAt"], "value": round(bal * 100) / 100, "pnl": round(p["profit"] * 100) / 100})
        return curve

    def daily_summary(self, days=30):
        positions = db.collection("positions").find({"status": "closed"})
        mapping = {}
        for p in positions:
            day = datetime.fromtimestamp(p["closedAt"] / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
            if day not in mapping:
                mapping[day] = {"pnl": 0, "trades": 0, "wins": 0}
            mapping[day]["pnl"] += p["profit"]
            mapping[day]["trades"] += 1
            if p["profit"] > 0:
                mapping[day]["wins"] += 1
        items = list(mapping.items())[-days:]
        return [
            {"date": date, "pnl": round(d["pnl"] * 100) / 100, "trades": d["trades"], "winRate": round((d["wins"] / d["trades"]) * 100) / 100 if d["trades"] else 0}
            for date, d in items
        ]


portfolio_service = PortfolioService()


def init_portfolio():
    logger.info("Portfolio management initialized")
    return portfolio_service
