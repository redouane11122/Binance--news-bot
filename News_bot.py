import re
import os
import sys
from email.utils import parsedate_to_datetime
from html import unescape

import feedparser
import requests

SQUARE_KEY = os.getenv("SQUARE_KEY") or os.getenv("BINANCE_SQUARE_KEY")
SQUARE_POST_URL = "https://www.binance.com/bapi/composite/v1/public/pgc/openApi/content/add"

FEEDS = (
    "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "https://cointelegraph.com/rss",
)


def clean_text(value):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", unescape(str(value or "")))).strip()


def published_at(entry):
    try:
        return parsedate_to_datetime(entry.get("published", "")).timestamp()
    except (TypeError, ValueError, OverflowError):
        return 0


def get_news():
    candidates = []
    errors = []
    for url in FEEDS:
        result = feedparser.parse(url)
        if result.entries:
            candidates.extend(result.entries[:10])
        elif getattr(result, "bozo", False):
            errors.append(f"{url}: {result.get('bozo_exception', 'feed parse failed')}")
    if not candidates:
        raise RuntimeError("No crypto news found. " + "; ".join(errors))
    return max(candidates, key=published_at)


def main():
    try:
        news = get_news()
        title = clean_text(news.get("title"))
        summary = clean_text(news.get("summary"))[:500]
        source = news.get("link", "")
        post = (
            f"🔥 BREAKING NEWS | خبر عاجل\n\n"
            f"🇺🇸 {title}\n{summary}\n\n"
            f"🇲🇦 {title}\n{summary}\n\n"
            f"🔗 المصدر | Source: {source}\n\n"
            "#Bitcoin #Crypto #News #BinanceSquare #CryptoNews"
        )
        post_to_square(post)
    except Exception as exc:
        print(f"News fetch failed: {exc}", file=sys.stderr)
        raise SystemExit(1)


def post_to_square(content):
    if not SQUARE_KEY:
        raise RuntimeError("SQUARE_KEY secret is missing")
    response = requests.post(
        SQUARE_POST_URL,
        headers={
            "X-Square-OpenAPI-Key": SQUARE_KEY.strip(),
            "Content-Type": "application/json",
            "clienttype": "binanceSkill",
        },
        json={"contentType": 1, "bodyTextOnly": content},
        timeout=30,
    )
    body = response.text
    try:
        result = response.json()
    except ValueError:
        raise RuntimeError(f"Binance Square response HTTP {response.status_code}: {body}")
    if not response.ok or str(result.get("code")) not in {"000000", "0"}:
        raise RuntimeError(f"Binance Square error HTTP {response.status_code}: {body}")
    data = result.get("data") or {}
    post_id = data.get("id") or data.get("postId") if isinstance(data, dict) else None
    link = data.get("url") or data.get("link") if isinstance(data, dict) else None
    if not link and post_id:
        link = f"https://www.binance.com/en/square/post/{post_id}"
    print(f"POSTED SUCCESSFULLY + {link or 'Binance Square accepted the post; link unavailable'}")


if __name__ == "__main__":
    main()
