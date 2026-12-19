import feedparser
import requests
import os
import random

BINANCE_COOKIE = os.getenv("BINANCE_COOKIE")
CSRF_TOKEN = os.getenv("BINANCE_CSRF")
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
    url = "https://www.binance.com/bapi/composite/v1/private/square/post/create"
    headers = {
        "User-Agent": USER_AGENT,
        "Cookie": BINANCE_COOKIE,
        "csrf-token": CSRF_TOKEN,
        "Content-Type": "application/json"
    }
    payload = {
        "content": content,
        "postType": "TEXT"
    }
    r = requests.post(url, headers=headers, json=payload, timeout=20)
    print("Status:", r.status_code)
    print(r.text[:500])
    return r.status_code == 200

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

    success = post_to_binance(post)
    print("Posted!" if success else "Failed!")

if __name__ == "__main__":
    main()
