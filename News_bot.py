import re
import sys
from email.utils import parsedate_to_datetime
from html import unescape

import feedparser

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
        print("PUBLIC NEWS DRAFT READY (not published; Square posting requires authentication)")
        print(post)
    except Exception as exc:
        print(f"News fetch failed: {exc}", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
