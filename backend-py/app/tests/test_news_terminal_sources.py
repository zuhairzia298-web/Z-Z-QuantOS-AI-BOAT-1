"""Tests for the News Terminal finalization modules (additive).

Covers:
  - Module 1: official Telegram Bot API channel collector + ``telegram_channel``
    source type registration.
  - Module 2: X/Twitter and web-blog realtime collectors remain wired into the
    shared ``poll_all_collectors`` persist + publish pipeline.
  - Module 3: WhatsApp manual-forward ingestion (non-1/2 text) triggers the
    unified ingest pipeline and persists to the same NewsItem store.

No real network: collectors are fed canned responses via mocks.
"""
import asyncio
import json
import os
import sys
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

os.environ.setdefault("DATA_DIR", "/tmp/quantos_ai_test_news_terminal")
os.environ["POSTGRES_ENABLED"] = "false"
os.environ["DATABASE_URL"] = ""
os.environ.pop("TELEGRAM_BOT_TOKEN", None)

from app.modules.news.realtime.registry import (  # noqa: E402
    _COLLECTOR_TYPES,
    _build_collector,
    collect_from_sources,
    poll_all_collectors,
)
from app.modules.news.realtime.telegram_channel import (  # noqa: E402
    TelegramChannelRealtimeCollector,
    _OFFSETS,
    _normalize_channel,
)
from app.modules.news.whatsapp_manual import (  # noqa: E402
    AUTO_REPLY,
    SOURCE_TYPE,
    ingest_whatsapp_manual,
)
from app.persistence import news_repository  # noqa: E402


def _telegram_updates_payload():
    return {
        "ok": True,
        "result": [
            {
                "update_id": 101,
                "channel_post": {
                    "message_id": 42,
                    "chat": {"id": -1001234567890, "username": "goldalerts", "title": "Gold Alerts", "type": "channel"},
                    "date": 1700000000,
                    "text": "Gold surges past $2400 on Fed cut bets",
                },
            },
            {
                "update_id": 102,
                "message": {
                    "message_id": 7,
                    "chat": {"id": 999, "username": "privatechat", "type": "private"},
                    "date": 1700000001,
                    "text": "ignored",
                },
            },
        ],
    }


class _FakeTelegramResponse:
    status_code = 200

    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload

    def raise_for_status(self):
        pass


# --------------------------------------------------------------------------- #
# Module 1: Telegram Bot API channel collector
# --------------------------------------------------------------------------- #
def test_telegram_channel_type_registered_in_registry():
    assert "telegram_channel" in _COLLECTOR_TYPES
    assert _COLLECTOR_TYPES["telegram_channel"] is TelegramChannelRealtimeCollector
    collector = _build_collector({"type": "telegram_channel", "name": "Gold", "config": {}})
    assert isinstance(collector, TelegramChannelRealtimeCollector)


def test_telegram_channel_normalizes_links_and_usernames():
    assert _normalize_channel("@goldalerts") == "goldalerts"
    assert _normalize_channel("https://t.me/goldalerts") == "goldalerts"
    assert _normalize_channel("t.me/goldalerts?x=1") == "goldalerts"


def test_telegram_channel_requires_token():
    collector = TelegramChannelRealtimeCollector({"channels": ["@goldalerts"]})
    assert collector.collect({}) == []


def test_telegram_channel_parses_bot_api_updates():
    _OFFSETS.clear()
    payload = _telegram_updates_payload()
    with mock.patch("httpx.Client.get", return_value=_FakeTelegramResponse(payload)):
        items = TelegramChannelRealtimeCollector({"botToken": "123:abc", "channels": ["@goldalerts"]}).collect({})
    assert len(items) == 1
    assert items[0]["title"] == "Gold surges past $2400 on Fed cut bets"
    assert items[0]["source"] == "@goldalerts"
    assert items[0]["url"] == "https://t.me/goldalerts/42"
    assert items[0]["sourceType"] == "telegram_channel"
    assert items[0]["time"] == 1700000000 * 1000
    assert _OFFSETS.get("123:abc") == 103


def test_telegram_channel_advances_offset_no_duplicates():
    _OFFSETS.clear()
    payload = _telegram_updates_payload()
    collector = TelegramChannelRealtimeCollector({"botToken": "123:abc", "channels": ["@goldalerts"]})
    with mock.patch("httpx.Client.get", return_value=_FakeTelegramResponse(payload)):
        first = collector.collect({})
    assert len(first) == 1
    with mock.patch("httpx.Client.get", return_value=_FakeTelegramResponse(payload)):
        second = collector.collect({})
    assert second == []


def test_telegram_channel_skips_non_channel_messages():
    _OFFSETS.clear()
    payload = {"ok": True, "result": [{"update_id": 5, "message": {"chat": {"type": "private"}}}]}
    with mock.patch("httpx.Client.get", return_value=_FakeTelegramResponse(payload)):
        items = TelegramChannelRealtimeCollector({"botToken": "t", "channels": ["@goldalerts"]}).collect({})
    assert items == []


# --------------------------------------------------------------------------- #
# Module 2: X/Twitter + web-blog wired into the shared pipeline
# --------------------------------------------------------------------------- #
def test_twitter_and_web_blog_types_mapped_in_registry():
    assert _COLLECTOR_TYPES.get("x_twitter") is not None
    assert _COLLECTOR_TYPES.get("twitter") is _COLLECTOR_TYPES.get("x_twitter")
    assert _COLLECTOR_TYPES.get("web_blog") is _COLLECTOR_TYPES.get("web")
    twitter_collector = _build_collector({"type": "x_twitter", "name": "X", "config": {}})
    assert twitter_collector is not None
    assert twitter_collector.id == "twitter"
    blog_collector = _build_collector({"type": "web_blog", "name": "Blog", "config": {}})
    assert blog_collector is not None


def test_poll_all_collectors_persists_and_publishes():
    source = {
        "id": "test-x-feed",
        "name": "X Feed",
        "type": "x_twitter",
        "config": {"handles": ["@reuters"], "bearerToken": "test-token"},
        "enabled": True,
    }
    item = {
        "source": "X@reuters",
        "title": "Fed signals rate cut",
        "summary": "Powell hints at easing",
        "url": "https://x.com/reuters/status/1",
        "category": "social",
        "impact": 0.3,
        "collector": "twitter",
        "collectorType": "twitter",
        "time": int(__import__("time").time() * 1000),
        "raw": True,
    }
    with mock.patch("app.modules.news.realtime.registry.news_repository.list_sources", return_value=[source]):
        with mock.patch("app.modules.news.realtime.x_twitter.XTwitterRealtimeCollector.collect", return_value=[item]):
            with mock.patch("app.foundation.redis_pubsub.redis_pubsub.publish") as publish_mock:
                result = asyncio.run(poll_all_collectors(limit_per_source=5))
    assert result["collected"] == 1
    assert result["persisted"] == 1
    assert publish_mock.called
    assert publish_mock.call_args[0][0] == "ws_news"
    saved = asyncio.run(news_repository.list_items(limit=5))
    assert any(i["title"] == "Fed signals rate cut" for i in saved)


# --------------------------------------------------------------------------- #
# Module 3: WhatsApp manual-forward ingestion
# --------------------------------------------------------------------------- #
def test_whatsapp_manual_ingest_persists_and_publishes():
    with mock.patch("app.modules.news.whatsapp_manual.redis_pubsub.publish") as publish_mock:
        item = ingest_whatsapp_manual("+15551234567", "BREAKING: Oil prices crash 5%")
    assert item is not None
    assert (item.get("raw") or {}).get("sourceType") == SOURCE_TYPE
    assert publish_mock.called
    assert publish_mock.call_args[0][0] == "ws_news"
    saved = asyncio.run(news_repository.list_items(limit=10))
    assert any(i["source"] == "WhatsApp +15551234567" for i in saved)
    assert any(i["raw"].get("sourceType") == SOURCE_TYPE for i in saved)


def test_whatsapp_manual_ingest_ignores_empty():
    assert ingest_whatsapp_manual("+15551234567", "   ") is None


def test_whatsapp_manual_auto_reply_text():
    assert AUTO_REPLY == "News received. AI is analyzing..."
