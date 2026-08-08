"""Realtime collector registry + autonomous polling.

Sources are loaded dynamically from the persistence repository (admin-created
sources via ``/api/v1/news/sources``). Each source maps to a collector by its
``type``. ``poll_all_collectors`` runs one autonomous poll cycle: it fetches
from every enabled source, normalizes items, dedups against the recent window,
persists through the repository, and publishes each item to the ingest
pipeline (``news:ingest``) and to Redis Pub/Sub ``ws_news`` for the frontend
News Terminal.
"""
import time

from ....foundation.event_bus import event_bus
from ....foundation.logger import logger
from ....persistence import news_repository
from .rss import RssRealtimeCollector
from .telegram import TelegramRealtimeCollector
from .telegram_channel import TelegramChannelRealtimeCollector
from .x_twitter import XTwitterRealtimeCollector
from .web import WebRealtimeCollector
from .financial_api import FinancialApiRealtimeCollector

_COLLECTOR_TYPES = {
    "rss": RssRealtimeCollector,
    "telegram": TelegramRealtimeCollector,
    "telegram_channel": TelegramChannelRealtimeCollector,
    "twitter": XTwitterRealtimeCollector,
    "x_twitter": XTwitterRealtimeCollector,
    "web": WebRealtimeCollector,
    "web_blog": WebRealtimeCollector,
    "financial_api": FinancialApiRealtimeCollector,
}

realtime_collectors_registry = {}


def register_realtime_collector(collector):
    realtime_collectors_registry[collector.id] = collector
    return collector


def _build_collector(source):
    source_type = source.get("type") or "rss"
    cls = _COLLECTOR_TYPES.get(source_type)
    if cls is None:
        logger.warn(f"No realtime collector for source type '{source_type}' (source {source.get('id')})")
        return None
    config = dict(source.get("config") or {})
    config.setdefault("sourceName", source.get("name"))
    return cls(config)


def _publish_news(item):
    """Publish a processed news item to the frontend pipeline + Redis Pub/Sub."""
    event_bus.emit("news:ingest", {"payload": item})
    try:
        from ....foundation.redis_pubsub import redis_pubsub

        redis_pubsub.publish("ws_news", item)
    except Exception as exc:  # noqa: BLE001 - Redis is optional
        logger.warn(f"ws_news pub/sub publish failed: {exc}")


async def collect_from_sources(limit_per_source=10):
    """One autonomous polling cycle across all enabled repository sources."""
    sources = await news_repository.list_sources()
    collected = []
    errors = []
    for source in sources:
        if not source.get("enabled", True):
            continue
        collector = _build_collector(source)
        if collector is None:
            continue
        try:
            items = collector.collect({"limit": limit_per_source})
            for item in items:
                item["sourceId"] = source.get("id")
                collected.append(item)
        except Exception as exc:  # noqa: BLE001 - a failing source must not stop the cycle
            errors.append({"source": source.get("id"), "error": str(exc)})
            logger.warn(f"Poll failed for source {source.get('id')}: {exc}")
    return {"collected": len(collected), "items": collected, "errors": errors}


async def poll_all_collectors(limit_per_source=10):
    """Poll all sources, then persist + publish each real item."""
    result = await collect_from_sources(limit_per_source)
    persisted = 0
    for item in result["items"]:
        row = await news_repository.insert_item(item)
        if row:
            persisted += 1
        _publish_news(row or item)
        event_bus.emit("news:raw-collected", {"item": item})
    result["persisted"] = persisted
    result["cycleAt"] = int(time.time() * 1000)
    return result


def register_default_realtime_collectors():
    for cid, cls in _COLLECTOR_TYPES.items():
        if cid not in realtime_collectors_registry:
            register_realtime_collector(cls({}))


def init_realtime_news_collectors():
    register_default_realtime_collectors()
    logger.info(f"Realtime news collectors initialized: {list(realtime_collectors_registry)}")
    event_bus.emit("news:realtime-collectors-ready", {"collectors": list(realtime_collectors_registry)})
    return realtime_collectors_registry
