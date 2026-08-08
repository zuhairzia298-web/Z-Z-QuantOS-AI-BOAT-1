"""Real web collector for financial news sites.

Fetches configured article URLs and extracts the headline + lede from the
``<title>`` and meta description tags. This handles official statement pages
(Fed, ECB, BIS...) and press-release landing pages that are not RSS feeds.
"""
import re
import time
import urllib.request

from ....foundation.logger import logger

TIMEOUT_SECONDS = 15
_USER_AGENT = "Mozilla/5.0 (compatible; ZZ_QuantOS_AI_BOAT/1.0; +news collector)"


class WebRealtimeCollector:
    id = "web"
    name = "Web Pages (live)"
    collector_type = "web"

    def __init__(self, config=None):
        self.config = config or {}

    def collect(self, params=None):
        urls = self.config.get("urls") or self.config.get("pages") or []
        items = []
        for url in urls:
            try:
                item = self._fetch_page(url)
                if item:
                    items.append(item)
            except Exception as exc:  # noqa: BLE001 - non-fatal
                logger.warn(f"Web fetch failed for {url}: {exc}")
        return items

    def _fetch_page(self, url):
        req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
        resp = urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS)
        try:
            html = resp.read().decode("utf-8", errors="replace")
        finally:
            resp.close()
        title = _extract_title(html) or url
        summary = _extract_meta(html, "description") or title
        return {
            "source": self.config.get("sourceName") or url,
            "title": title.strip()[:400],
            "summary": summary.strip()[:2000],
            "url": url,
            "category": self.config.get("category", "macro"),
            "impact": self.config.get("impact", 0.5),
            "collector": self.id,
            "collectorType": self.collector_type,
            "time": int(time.time() * 1000),
            "raw": True,
        }


def _extract_title(html):
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.DOTALL | re.IGNORECASE)
    if m:
        return _clean(m.group(1))
    return ""


def _extract_meta(html, name):
    m = re.search(rf'<meta[^>]+name=["\']{name}["\'][^>]+content=["\'](.*?)["\']', html, re.DOTALL | re.IGNORECASE)
    if not m:
        m = re.search(rf'<meta[^>]+content=["\'](.*?)["\'][^>]+name=["\']{name}["\']', html, re.DOTALL | re.IGNORECASE)
    return _clean(m.group(1)) if m else ""


def _clean(text):
    text = re.sub(r"<[^>]+>", "", text)
    return text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&#39;", "'").replace("&quot;", '"').strip()


def register(config=None):
    return WebRealtimeCollector(config or {})
