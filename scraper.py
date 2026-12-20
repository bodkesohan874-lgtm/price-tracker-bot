import os
import re
import requests
from bs4 import BeautifulSoup

SCRAPER_API_KEY = os.getenv("SCRAPER_API_KEY")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-IN,en;q=0.9",
}

def _clean_price(text: str):
    if not text:
        return None
    cleaned = re.sub(r"[^\d.]", "", text.replace(",", ""))
    try:
        return float(cleaned)
    except ValueError:
        return None

def get_price(url: str):
    try:
        # Amazon ani Flipkart sathi ScraperAPI vapra (block avoid karnyasathi)
        if ("amazon." in url or "amzn." in url or "flipkart.com" in url) and SCRAPER_API_KEY:
            payload = {"api_key": SCRAPER_API_KEY, "url": url, "country_code": "in"}
            resp = requests.get("https://api.scraperapi.com/", params=payload, timeout=60)
        else:
            resp = requests.get(url, headers=HEADERS, timeout=15)

        print(f"DEBUG: URL={url} | Status={resp.status_code} | Length={len(resp.text)}", flush=True)
        if resp.status_code != 200:
            return None

        soup = BeautifulSoup(resp.text, "html.parser")

        # 1. Amazon.in / Amazon
        if "amazon." in url or "amzn." in url:
            selectors = [
                "span.a-price-whole",
                "#priceblock_ourprice",
                "#priceblock_dealprice",
                ".a-price .a-offscreen",
            ]
            for sel in selectors:
                el = soup.select_one(sel)
                if el:
                    price = _clean_price(el.get_text())
                    if price:
                        return price

        # 2. Flipkart
        elif "flipkart.com" in url:
            selectors = [
                "div.Nx9bqj.CxhGGd",
                "div._30jeq3._16Jk6d",
                "div.Nx9bqj",
            ]
            for sel in selectors:
                el = soup.select_one(sel)
                if el:
                    price = _clean_price(el.get_text())
                    if price:
                        return price

        # 3. books.toscrape.com (Testing)
        elif "books.toscrape.com" in url:
            el = soup.select_one("p.price_color")
            if el:
                return _clean_price(el.get_text())

        title = soup.title.string.strip() if soup.title and soup.title.string else "No title"
        print(f"DEBUG: Price selector not found! Page title: {title}", flush=True)
        return None

    except Exception as e:
        print(f"Scraper error for {url}: {e}", flush=True)
        return None