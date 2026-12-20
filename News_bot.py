import os
import re
import sys
from email.utils import parsedate_to_datetime
from html import unescape
from http.cookies import SimpleCookie
from urllib.parse import quote

import feedparser
import requests

BINANCE_URL = "https://www.binance.com/bapi/composite/v1/private/square/post/create"
SQUARE_URL = "https://www.binance.com/en/square/"
FEEDS = (
    "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "https://cointelegraph.com/rss",
)
USER_AGENT = "Mozilla/5.0 (compatible; BinanceNewsBot/1.0)"


def ascii_header(value):
    """Remove unsafe/non-ASCII characters so HTTP header values are ASCII-only."""
    if value is None:
        return ""
    return str(value).strip().replace("\n", "").replace("\r", "").encode("ascii", "ignore").decode("ascii").strip()


def load_cookie():
    return ascii_header(os.getenv("BINANCE_COOKIE", ""))


def get_news():
    candidates = []
    for feed_url in FEEDS:
        parsed = feedparser.parse(feed_url)
        candidates.extend(parsed.entries[:10])
    if not candidates:
        raise RuntimeError("No crypto news found in configured RSS feeds")
    def published_at(entry):
        try:
            return parsedate_to_datetime(entry.published).timestamp()
        except:
            return 0

    candidates.sort(key=published_at, reverse=True)
    return candidates[0]


def clean_text(value):
    return re.sub(r"<[^>]+>", " ", unescape(str(value or ""))).strip()


def translate_to_arabic(text):
    response = requests.get(
        "https://api.mymemory.translated.net/get",
        params={"q": text, "langpair": "en|ar"},
        timeout=20,
    )
    response.raise_for_status()
    translated = response.json().get("responseData", {}).get("translatedText")
    return clean_text(translated) if translated else text


def extract_token_from_page(session):
    response = session.get(SQUARE_URL, timeout=20)
    body = response.text or ""
    lowered_body = body.lower()
    login_page = any(marker in lowered_body for marker in ("/login", "log in to your account", "sign in"))
    if response.status_code in (401, 403) or login_page:
        raise RuntimeError(f"COOKIE EXPIRED: Square page returned HTTP {response.status_code} or a login page")
    response.raise_for_status()

    for name, value in response.cookies.items():
        if "csrf" in name.lower():
            return ascii_header(value)

    for name, value in response.headers.items():
        if name.lower() == "set-cookie":
            parsed = SimpleCookie()
            try:
                parsed.load(value)
            except Exception:
                continue
            for cookie_name, morsel in parsed.items():
                if "csrf" in cookie_name.lower():
                    return ascii_header(morsel.value)

    patterns = (
        r"(?i)[\"'](?:csrfToken|csrftoken|csrf|_csrf|BNC_CSRF)[\"']\s*[:=]\s*[\"']([^\"']+)[\"']",
        r"(?i)(?:csrfToken|csrftoken|_csrf|BNC_CSRF)=([^&\"'\s<]+)",
    )
    for pattern in patterns:
        match = re.search(pattern, body)
        if match:
            return ascii_header(unescape(match.group(1)))
    return ""


def post_to_binance(content):
    cookie = load_cookie()
    if not cookie:
        raise RuntimeError("COOKIE EXPIRED: BINANCE_COOKIE is missing")
    token = ""
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT, "Cookie": cookie})
    try:
        token = extract_token_from_page(session)
    except requests.RequestException as exc:
        raise RuntimeError(f"Binance Square bootstrap failed: {exc}") from exc
    if not token:
        raise RuntimeError("Binance Square response did not expose a CSRF token")

    response = session.post(
        BINANCE_URL,
        headers={"User-Agent": USER_AGENT, "Cookie": cookie, "csrf-token": token, "Content-Type": "application/json"},
        json={"content": content, "postType": "TEXT"},
        timeout=30,
    )
    try:
        data = response.json()
    except ValueError:
        data = None
    success = response.ok and isinstance(data, dict) and data.get("success") is not False and data.get("code") in (None, "000000", 0)
    if not success:
        detail = response.text or repr(data)
        if response.status_code in (401, 403) or (isinstance(data, dict) and str(data.get("code", "")).lower() in {"-1022", "unauthorized", "forbidden"}):
            raise RuntimeError(f"COOKIE EXPIRED: Binance returned HTTP {response.status_code}: {detail}")
        raise RuntimeError(f"Binance error HTTP {response.status_code}: {detail}")

    result = data.get("data") or {}
    link = result.get("url") or result.get("link") if isinstance(result, dict) else ""
    post_id = (result.get("id") or result.get("postId")) if isinstance(result, dict) else None
    if not link and post_id:
        link = f"https://www.binance.com/en/square/post/{quote(str(post_id))}"
    print(f"POSTED SUCCESSFULLY + {link or 'link unavailable in Binance response'}")


def main():
    try:
        news = get_news()
        title_en = clean_text(news.get("title", ""))
        summary_en = clean_text(news.get("summary", ""))[:400]
        source = news.get("link", "")
        title_ar = translate_to_arabic(title_en)
        summary_ar = translate_to_arabic(summary_en) if summary_en else ""
        post = (
            f"🔥 BREAKING NEWS | خبر عاجل\n\n"
            f"🇺🇸 {title_en}\n{summary_en}\n\n"
            f"🇲🇦 {title_ar}\n{summary_ar}\n\n"
            f"🔗 المصدر | Source: {source}\n\n"
            "#Bitcoin #Crypto #News #BinanceSquare #CryptoNews"
        )
        post_to_binance(post)
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()

