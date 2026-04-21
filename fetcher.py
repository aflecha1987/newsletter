"""
Recopila noticias desde RSS + NewsAPI, las filtra y las traduce con Claude.
Usa xml.etree.ElementTree (stdlib) para parsear RSS/Atom, sin dependencias externas.
"""
import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from config import RSS_FEEDS, CHINA_KEYWORDS, DISCARD_KEYWORDS, ARTICLES_PER_DAY, NEWSAPI_KEY
from database import save_article
from translator import enrich_article
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "dc":   "http://purl.org/dc/elements/1.1/",
    "content": "http://purl.org/rss/1.0/modules/content/",
}


def _text(el, *paths) -> str:
    """Tries multiple tag paths, returns first non-empty text."""
    for path in paths:
        node = el.find(path)
        if node is not None and node.text:
            return node.text.strip()
    return ""


def _strip_html(text: str) -> str:
    import re
    return re.sub(r"<[^>]+>", " ", text).strip()[:1000]


def _is_relevant(text: str) -> bool:
    text_lower = text.lower()
    if any(kw in text_lower for kw in DISCARD_KEYWORDS):
        return False
    return any(kw in text_lower for kw in CHINA_KEYWORDS)


def _parse_rss_feed(content: bytes, source: str) -> list[dict]:
    articles = []
    try:
        root = ET.fromstring(content)
    except ET.ParseError as e:
        log.warning("XML parse error for %s: %s", source, e)
        return articles

    # RSS 2.0
    for item in root.findall(".//item")[:20]:
        title = _text(item, "title")
        link  = _text(item, "link")
        desc  = _strip_html(_text(item, "description", "dc:description"))
        pub   = _text(item, "pubDate", "dc:date")
        if not title or not link:
            continue
        if not _is_relevant(title + " " + desc):
            continue
        articles.append({
            "title": title, "url": link, "source": source,
            "published_at": pub, "summary": desc,
        })

    # Atom
    for entry in root.findall("atom:entry", NS)[:20]:
        title = _text(entry, "atom:title")
        link_el = entry.find("atom:link[@rel='alternate']", NS) or entry.find("atom:link", NS)
        link = (link_el.get("href") if link_el is not None else "") or ""
        summary = _strip_html(_text(entry, "atom:summary", "atom:content"))
        pub = _text(entry, "atom:published", "atom:updated")
        if not title or not link:
            continue
        if not _is_relevant(title + " " + summary):
            continue
        articles.append({
            "title": title, "url": link, "source": source,
            "published_at": pub, "summary": summary,
        })

    return articles


def fetch_rss() -> list[dict]:
    candidates = []
    headers = {"User-Agent": "Mozilla/5.0 (compatible; ChinaNewsletterBot/1.0)"}
    for feed_cfg in RSS_FEEDS:
        try:
            r = requests.get(feed_cfg["url"], headers=headers, timeout=15)
            r.raise_for_status()
            items = _parse_rss_feed(r.content, feed_cfg["source"])
            candidates.extend(items)
            log.info("RSS %s: %d candidatas", feed_cfg["source"], len(items))
        except Exception as e:
            log.warning("Error fetching %s: %s", feed_cfg["url"], e)
    return candidates


def fetch_newsapi() -> list[dict]:
    if not NEWSAPI_KEY:
        return []
    params = {
        "q": "china science OR technology OR innovation OR discovery",
        "language": "en",
        "sortBy": "publishedAt",
        "pageSize": 20,
        "apiKey": NEWSAPI_KEY,
    }
    try:
        r = requests.get("https://newsapi.org/v2/everything", params=params, timeout=10)
        r.raise_for_status()
        articles = []
        for a in r.json().get("articles", []):
            title = a.get("title", "")
            desc  = _strip_html(a.get("description", "") or "")
            if not _is_relevant(title + " " + desc):
                continue
            articles.append({
                "title": title, "url": a.get("url", ""),
                "source": a.get("source", {}).get("name", "NewsAPI"),
                "published_at": a.get("publishedAt", ""), "summary": desc,
            })
        return articles
    except Exception as e:
        log.warning("NewsAPI error: %s", e)
        return []


def run_fetch():
    log.info("Iniciando captura de noticias…")
    raw = fetch_rss() + fetch_newsapi()

    seen, unique = set(), []
    for a in raw:
        if a["url"] and a["url"] not in seen:
            seen.add(a["url"])
            unique.append(a)

    log.info("Candidatas únicas tras filtro: %d", len(unique))

    saved = 0
    for article in unique:
        if saved >= ARTICLES_PER_DAY * 3:
            break
        enriched = enrich_article(article)
        if enriched and save_article(enriched):
            saved += 1
            log.info("Guardada: %s", enriched.get("title_es") or enriched["title"])

    log.info("Captura completada. Artículos nuevos: %d", saved)
    return saved


if __name__ == "__main__":
    run_fetch()
