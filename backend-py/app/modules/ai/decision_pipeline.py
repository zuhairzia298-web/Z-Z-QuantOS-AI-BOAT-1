"""Institutional AI Decision Pipeline (5 agents + custom agents, asyncio.gather).

Triggered by a news event (``news:processed``) or by explicit request. Builds
context once, runs all agents in parallel via ``asyncio.gather`` (each agent
autonomously fetches its own data), computes the strict 80/20 consensus,
persists the decision, publishes ``AIDecisionMade`` to the Redis Streams bus
and feeds the auto-trade controller for the 90/70/<70 execution gates.
"""
import asyncio
import threading
import time
import uuid

from ...foundation.event_bus import event_bus
from ...foundation.logger import logger
from ...foundation.distributed_event_bus import distributed_event_bus
from ...persistence import decision_repository, custom_agent_repository
from ..news.engine import get_news
from ..marketdata.engine import generate_candles, get_quote, get_instrument
from .agents import (
    NewsAnalysisAgent,
    HistoricalPatternAgent,
    MacroAnalysisAgent,
    TechnicalExecutionAgent,
    RiskManagerAgent,
    CustomAgentRunner,
)
from .consensus_v2 import compute_consensus


class DecisionPipeline:
    def __init__(self):
        self._news_agent = NewsAnalysisAgent()
        self._historical_agent = HistoricalPatternAgent()
        self._macro_agent = MacroAnalysisAgent()
        self._technical_agent = TechnicalExecutionAgent()
        self._risk_agent = RiskManagerAgent()
        self._lock = asyncio.Lock()

    async def build_context(self, symbol="XAUUSD"):
        news = get_news({"limit": 10})
        quote = get_quote(symbol)
        return {
            "symbol": symbol,
            "news": news,
            "quote": quote,
            "newsCount": len(news),
            "timestamp": int(time.time() * 1000),
        }

    async def run_agents(self, context):
        """Run the 5 core agents + enabled custom agents in parallel."""
        agents = [
            self._news_agent.run(context),
            self._historical_agent.run(context),
            self._macro_agent.run(context),
            self._technical_agent.run(context),
            self._risk_agent.run(context),
        ]
        # Dynamically load enabled custom agents from the repository.
        try:
            custom_agents = await custom_agent_repository.enabled_agents()
            for ca in custom_agents:
                agents.append(CustomAgentRunner(ca).run(context))
        except Exception as exc:  # noqa: BLE001 - custom agents are optional
            logger.warn(f"Custom agent load failed: {exc}")
        results = await asyncio.gather(*agents, return_exceptions=True)
        return [r for r in results if not isinstance(r, Exception)]

    async def analyze(self, symbol="XAUUSD", context=None, persist=True):
        """Full decision cycle. Returns the decision dict (persisted + emitted)."""
        async with self._lock:
            ctx = context or await self.build_context(symbol)
            results = await self.run_agents(ctx)

            risk_result = next((r for r in results if r.agent_id == "risk"), None)
            consensus = compute_consensus(results, risk_result)
            news_result = next((r for r in results if r.agent_id == "news"), None)
            news_ids = (news_result.data.get("newsIds") if news_result else None) or []

            technical = next((r for r in results if r.agent_id == "technical"), None)
            tech_data = technical.data if technical else {}
            entry = tech_data.get("entry")
            stop_loss = tech_data.get("stopLoss")
            take_profit = tech_data.get("takeProfit")

            direction = consensus["direction"]
            decision = {
                "id": f"dec-{uuid.uuid4().hex[:12]}",
                "symbol": symbol,
                "direction": direction,
                "confidence": consensus["confidence"],
                "status": consensus["status"],
                "riskApproved": consensus["riskApproved"],
                "newsIds": news_ids,
                "weights": consensus["weights"],
                "agentScores": [r.to_dict() for r in results],
                "entry": float(entry) if entry is not None else None,
                "stopLoss": float(stop_loss) if stop_loss is not None else None,
                "takeProfit": float(take_profit) if take_profit is not None else None,
                "recommendation": {
                    "action": "hold" if consensus["status"] == "NO_TRADE" else "recommend",
                    "direction": direction,
                    "status": consensus["status"],
                },
                "xai": consensus["xai"],
                "timestamp": int(time.time() * 1000),
            }

            if persist:
                try:
                    await decision_repository.insert(decision)
                except Exception as exc:  # noqa: BLE001
                    logger.warn(f"Decision persist failed: {exc}")

            # Publish AIDecisionMade to the event bus (distributed bus relays to Redis Streams).
            event_bus.emit("ai:decision", {"decision": decision})
            event_bus.emit("AIDecisionMade", {"decision": decision, "event": "AIDecisionMade"})
            try:
                distributed_event_bus.publish("AIDecisionMade", {"decision": decision})
            except Exception as exc:  # noqa: BLE001
                logger.warn(f"Distributed AIDecisionMade publish failed: {exc}")

            # Feed the auto-trade controller (90/70 gates) without changing its API.
            try:
                from ..execution.auto_controller import auto_trade_controller

                verdict, reasons = auto_trade_controller.evaluate(decision, context=ctx)
                decision["tradeVerdict"] = verdict
                decision["tradeReasons"] = reasons
            except Exception as exc:  # noqa: BLE001
                logger.warn(f"Auto-trade evaluation failed: {exc}")
                decision["tradeVerdict"] = "no-trade"

            return decision


decision_pipeline = DecisionPipeline()


def init_decision_pipeline():
    # Trigger an autonomous decision when processed news arrives.
    def _on_news(event):
        def _run():
            try:
                asyncio.run(decision_pipeline.analyze(symbol="XAUUSD", context=None))
            except Exception as exc:  # noqa: BLE001 - the loop must never die
                logger.warn(f"News-triggered decision failed: {exc}")

        threading.Thread(target=_run, daemon=True).start()

    event_bus.on("news:processed", _on_news)
    logger.info("Decision pipeline initialized (news-triggered 5-agent analysis)")
    return decision_pipeline


async def analyze_symbol_pipeline(symbol="XAUUSD", context=None):
    return await decision_pipeline.analyze(symbol, context)
