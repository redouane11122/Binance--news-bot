import feedparser
import requests
import os
import random
from http.cookies import SimpleCookie
from urllib.parse import quote

BINANCE_COOKIE = os.getenv("BINANCE_COOKIE", "").strip().replace("\n", "").replace("\r", "").strip()
CSRF_NAMES = {"csrftoken", "csrftoken", "bnc_csrf", "csrf"}
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

def get_news():
    feeds = [
        "https://www.coindesk.com/arc/outboundfeeds/rss/",
        "https://cointelegraph.com/rss",
    ]
    for url in feeds:
        try:
            feed = feedparser.parse(url)
            if feed.entries:
                return random.choice(feed.entries[:5])
        except:
            continue
    return None

def translate_to_arabic(text):
    try:
        r = requests.get(
            f"https://api.mymemory.translated.net/get?q={text}&langpair=en|ar",
            timeout=10
        )
        return r.json()['responseData']['translatedText']
    except:
        return text

def post_to_binance(content):
    if not BINANCE_COOKIE or not BINANCE_COOKIE.strip():
        raise RuntimeError("COOKIE EXPIRED - NEED NEW COOKIE (BINANCE_COOKIE is missing)")

    cookie = SimpleCookie()
    try:
        cookie.load(BINANCE_COOKIE)
    except Exception:
        cookie = SimpleCookie()
    token = next((m.value for name, m in cookie.items()
                  if name.lower() in CSRF_NAMES or "csrf" in name.lower()), None)
    token = (token or "").strip().replace("\n", "").replace("\r", "").strip()

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT, "Cookie": BINANCE_COOKIE})
    if not token:
        try:
            page = session.get("https://www.binance.com/en/square/", timeout=20)
            # Some deployments refresh the anti-CSRF cookie or expose a token header.
            for name, value in page.cookies.items():
                if "csrf" in name.lower():
                    token = value
                    break
            if not token:
                token = next((v for k, v in page.headers.items() if "csrf" in k.lower()), None)
            token = (token or "").strip().replace("\n", "").replace("\r", "").strip()
        except requests.RequestException as exc:
            print(f"CSRF bootstrap failed: {exc}")

    if not token:
        raise RuntimeError("COOKIE EXPIRED - NEED NEW COOKIE (no CSRF token found; refresh BINANCE_COOKIE)")

    url = "https://www.binance.com/bapi/composite/v1/private/square/post/create"
    headers = {
        "User-Agent": USER_AGENT,
        "Cookie": BINANCE_COOKIE,
        "csrf-token": token,
        "Content-Type": "application/json"
    }
    payload = {
        "content": content,
        "postType": "TEXT"
    }
    r = session.post(url, headers=headers, json=payload, timeout=20)
    try:
        data = r.json()
    except ValueError:
        data = None
    if not r.ok or not isinstance(data, dict) or data.get("success") is False or data.get("code") not in (None, "000000", 0):
        raise RuntimeError(f"Binance post failed (HTTP {r.status_code}): {r.text}")
    result = data.get("data") or {}
    post_id = result.get("id") or result.get("postId") if isinstance(result, dict) else None
    post_link = result.get("url") or result.get("link") if isinstance(result, dict) else None
    post_link = post_link or (f"https://www.binance.com/en/square/post/{quote(str(post_id))}" if post_id else "(link unavailable in Binance response)")
    print(f"POSTED SUCCESSFULLY {post_link}")
    return True

def main():
    news = get_news()
    if not news:
        print("No news found")
        return

    title_en = news.title.strip()
    summary_en = news.get("summary", "")[:200].strip()
    link = news.link

    title_ar = translate_to_arabic(title_en)
    summary_ar = translate_to_arabic(summary_en)

    post = f"""🔥 BREAKING NEWS | خبر عاجل

🇺🇸 {title_en}
{summary_en}

🇲🇦 {title_ar}
{summary_ar}

🔗 المصدر | Source: {link}

#Bitcoin #Crypto #News #BinanceSquare #CryptoNews"""

    try:
        post_to_binance(post)
    except Exception as exc:
        print(f"{exc}")
        raise SystemExit(1)

if __name__ == "__main__":
    main()
