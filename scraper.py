import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

def get_price(url):
    try:
        response = requests.get(url, headers=HEADERS, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        
        # Default test selector (books.toscrape.com sathi)
        price_el = soup.find("p", class_="price_color")
        if price_el:
            price_text = price_el.text
            clean_price = float("".join(c for c in price_text if c.isdigit() or c == "."))
            return clean_price
        return None
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return None
