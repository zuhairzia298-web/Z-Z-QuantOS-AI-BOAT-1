"""Connections Manager (additive).

Central place to store and load external integration credentials (Telegram,
WhatsApp, MT5) through the ``integration_settings`` repository. Tokens are
Fernet-encrypted at rest. Configs are cached for 60 seconds (in-memory, the same
layer used for Redis-backed caching) and applied dynamically to the real
``WhatsAppAlertClient`` / ``TelegramBotClient`` singletons so they no longer rely
solely on .env files.
"""
import asyncio
import time

from ...foundation.cache import cache
from ...foundation.logger import logger
from ...persistence.connections_repository import connections_repository
from ...persistence.repository import run_sync
from .telegram_bot import telegram_bot
from .whatsapp_client import whatsapp_alert_client

CONFIG_TTL_MS = 60 * 1000

PROVIDERS = [
    {"provider": "whatsapp", "name": "WhatsApp", "type": "notification"},
    {"provider": "telegram", "name": "Telegram", "type": "notification"},
    {"provider": "mt5", "name": "MetaTrader 5", "type": "broker"},
]

_MASKED = "***"


class ConnectionsManager:
    """Read/write connection settings and push them into the live clients."""

    def __init__(self, repo=None):
        self.repo = repo or connections_repository
        self._cache_keys = set()

    # ------------------------------------------------------------------ #
    # Cache helpers (60s TTL)
    # ------------------------------------------------------------------ #
    def _key(self, provider):
        return f"connections:config:{provider}"

    def _get_cached(self, provider):
        return cache.get(self._key(provider))

    def _cache(self, provider, config):
        cache.set(self._key(provider), config, CONFIG_TTL_MS)
        self._cache_keys.add(self._key(provider))

    def _invalidate(self, provider=None):
        if provider:
            cache.del_key(self._key(provider))
            return
        for key in list(self._cache_keys):
            cache.del_key(key)
        self._cache_keys.clear()

    # ------------------------------------------------------------------ #
    # Config load (DB first, env fallback), 60s cached
    # ------------------------------------------------------------------ #
    def _env_config(self, provider):
        import os

        if provider == "whatsapp":
            return {
                "api_token": os.environ.get("WHATSAPP_TOKEN", ""),
                "phone_number_id": os.environ.get("WHATSAPP_PHONE_NUMBER_ID", ""),
                "admin_number": os.environ.get("WHATSAPP_ADMIN_NUMBER", ""),
                "webhook_secret": os.environ.get("WHATSAPP_WEBHOOK_SECRET", ""),
                "is_active": bool(os.environ.get("WHATSAPP_TOKEN")),
            }
        if provider == "telegram":
            return {
                "api_token": os.environ.get("TELEGRAM_BOT_TOKEN", ""),
                "chat_id": os.environ.get("TELEGRAM_CHAT_ID", ""),
                "is_active": bool(os.environ.get("TELEGRAM_BOT_TOKEN")),
            }
        if provider == "mt5":
            from ..mt5.adapter import mt5_state

            state = mt5_state.to_dict()
            return {
                "api_token": "",
                "host": state.get("host"),
                "port": state.get("port"),
                "is_active": bool(state.get("connected")),
            }
        return {"is_active": False}

    def get_config(self, provider):
        """Return the decrypted config dict for a provider (60s cached).

        Safe to call from both sync and async contexts: when a running event
        loop is detected (async emitters), it falls back to the 60s cache or the
        environment config instead of attempting a nested ``asyncio.run``.
        """
        key = self._key(provider)
        cached = self._get_cached(provider)
        if cached is not None:
            return cached
        row = None
        try:
            asyncio.get_running_loop()
            in_loop = True
        except RuntimeError:
            in_loop = False
        if not in_loop:
            try:
                row = run_sync(self.repo.get(provider))
            except Exception as err:  # noqa: BLE001 - fall back to env on any store error
                logger.warn(f"connections load failed for {provider}", {"error": str(err)})
                row = None
        config = self._mask_secrets(row) if row else self._env_config(provider)
        self._cache(provider, config)
        return config

    def _mask_secrets(self, row):
        config = dict(row)
        if config.get("api_token"):
            config["api_token"] = _MASKED
        if config.get("webhook_secret"):
            config["webhook_secret"] = _MASKED
        config.setdefault("is_active", False)
        return config

    # ------------------------------------------------------------------ #
    # Save + apply to live clients
    # ------------------------------------------------------------------ #
    def save(self, provider, fields):
        """Persist (Fernet-encrypted) settings and push them into the client."""
        fields = dict(fields or {})
        for secret in ("api_token", "webhook_secret"):
            if fields.get(secret) == _MASKED:
                fields.pop(secret, None)
        saved = run_sync(self.repo.upsert(provider, fields))
        self._invalidate(provider)
        self._apply_to_client(provider, fields)
        logger.info(f"connections saved for provider {provider}")
        return self.get_config(provider)

    def _apply_to_client(self, provider, fields):
        fields = fields or {}
        if provider == "whatsapp":
            whatsapp_alert_client.apply_config(fields)
        elif provider == "telegram":
            if fields.get("api_token"):
                telegram_bot.token = str(fields["api_token"]).strip()
            if fields.get("chat_id"):
                telegram_bot.chat_id = str(fields["chat_id"]).strip()

    def apply_all_to_clients(self):
        """Load every provider from the store and push into the live clients."""
        for provider in ("whatsapp", "telegram"):
            config = self.get_config(provider)
            plain = {}
            if provider == "whatsapp":
                plain = self._decrypted_whatsapp()
            elif provider == "telegram":
                plain = self._decrypted_telegram()
            if plain:
                self._apply_to_client(provider, plain)
        logger.info("connections applied to live clients")

    def _decrypted_whatsapp(self):
        try:
            row = run_sync(self.repo.get("whatsapp"))
        except Exception:  # noqa: BLE001
            row = None
        return row or {}

    def _decrypted_telegram(self):
        try:
            row = run_sync(self.repo.get("telegram"))
        except Exception:  # noqa: BLE001
            row = None
        return row or {}

    # ------------------------------------------------------------------ #
    # Public status / test
    # ------------------------------------------------------------------ #
    def list_statuses(self):
        return [
            {
                "provider": p["provider"],
                "name": p["name"],
                "type": p["type"],
                "isActive": bool((self.get_config(p["provider"]) or {}).get("is_active")),
                "configured": bool((self.get_config(p["provider"]) or {}).get("api_token")),
                "updatedAt": (self.get_config(p["provider"]) or {}).get("updatedAt"),
            }
            for p in PROVIDERS
        ]

    def test(self, provider):
        if provider == "whatsapp":
            return whatsapp_alert_client.self_test()
        if provider == "telegram":
            return telegram_bot.self_test()
        if provider == "mt5":
            from ..mt5.adapter import mt5_state

            state = mt5_state.to_dict()
            return {"success": bool(state.get("connected")), "detail": "connected" if state.get("connected") else "not connected", "state": state}
        return {"success": False, "detail": f"unknown provider {provider}"}


connections_manager = ConnectionsManager()


def init_connections_manager():
    connections_manager.apply_all_to_clients()
    logger.info("Connections manager initialized")
    return connections_manager
