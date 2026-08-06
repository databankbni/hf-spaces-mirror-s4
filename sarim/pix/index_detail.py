import requests
from bs4 import BeautifulSoup
from datetime import datetime
import re
from models import TickerData,Ticker,get_market_status



class PSXIndicesScraper:
    BASE_URL = "https://dps.psx.com.pk"

    def __init__(self):
        self.headers = {
            "User-Agent": "Mozilla/5.0"
        }
        self.soup = None

    # ---------------------------
    # Fetch Page
    # ---------------------------
    def fetch(self):
        response = requests.get(self.BASE_URL, headers=self.headers)
        response.raise_for_status()
        self.soup = BeautifulSoup(response.text, "lxml")

    # ---------------------------
    # Helpers
    # ---------------------------
    @staticmethod
    def to_float(value):
        if not value:
            return 0.0

        value = str(value).replace(",", "")
        match = re.search(r"-?\d+(?:\.\d+)?", value)
        return float(match.group()) if match else 0.0

    @staticmethod
    def clean_text(value):
        return value.strip() if value else ""

    # ---------------------------
    # Parse All Indices
    # ---------------------------
    def parse_indices(self):
        indices = []

        panels = self.soup.select("#indicesTabs .tabs__panel.marketIndices__details")

        for panel in panels:
            name = panel.get("data-name")
            close = panel.get("data-close")
            date = panel.get("data-date")

            index_data = {
                "name": name,
                "close": self.to_float(close),
                "timestamp": date,
                "price": 0.0,
                "change": 0.0,
                "change_percent": 0.0,
                "high": 0.0,
                "low": 0.0,
                "volume": 0,
                "previous_close": 0.0,
                "year_1_change": 0.0,
                "ytd_change": 0.0,
                "day_range": "",
                "week_52_range": "",
            }

            # Current Price + Change
            price_block = panel.select_one(".marketIndices__price")
            if price_block:
                full_text = price_block.get_text(" ", strip=True)

                index_data["price"] = self.to_float(full_text)

                change_match = re.search(r"(-?\d+(?:\.\d+)?)\s*\(([-+]?\d+(?:\.\d+)?)%", full_text)
                if change_match:
                    index_data["change"] = float(change_match.group(1))
                    index_data["change_percent"] = float(change_match.group(2))

            # Stats blocks
            stats_items = panel.select(".stats_item")

            for item in stats_items:
                label_el = item.select_one(".stats_label")
                value_el = item.select_one(".stats_value")

                if not label_el or not value_el:
                    continue

                label = label_el.get_text(strip=True).lower()
                value = value_el.get_text(" ", strip=True)

                if label == "high":
                    index_data["high"] = self.to_float(value)

                elif label == "low":
                    index_data["low"] = self.to_float(value)

                elif label == "volume":
                    index_data["volume"] = int(self.to_float(value))

                elif label == "previous close":
                    index_data["previous_close"] = self.to_float(value)

                elif "1-year change" in label:
                    index_data["year_1_change"] = self.to_float(value)

                elif "ytd change" in label:
                    index_data["ytd_change"] = self.to_float(value)

                elif "day range" in label:
                    index_data["day_range"] = self.clean_text(value)

                elif "52-week range" in label:
                    index_data["week_52_range"] = self.clean_text(value)

            indices.append(index_data)

        return indices

    # ---------------------------
    # Public Method
    # ---------------------------
    def scrape(self):
        self.fetch()
        return self.parse_indices()


def parse_timestamp(ts: str) -> int:
    if not ts:
        return int(datetime.utcnow().timestamp())

    try:
        return int(datetime.strptime(ts, "%Y-%m-%d %H:%M:%S").timestamp())
    except Exception:
        return int(datetime.utcnow().timestamp())


def index_to_ticker(index: dict) -> Ticker:
    ts = parse_timestamp(index.get("timestamp"))

    return Ticker(
        success=True,
        timestamp=ts,
        data=TickerData(
            market=index.get("name", ""),
            st = get_market_status(),
            symbol=index.get("name", ""),

            price=index.get("price", 0.0) or 0.0,
            change=index.get("change", 0.0) or 0.0,
            changePercent=index.get("change_percent", 0.0) or 0.0,

            volume=index.get("volume", 0) or 0,
            trades=0,
            value=0.0,

            open=0.0,
            high=index.get("high", 0.0) or 0.0,
            low=index.get("low", 0.0) or 0.0,

            bid=0.0,
            ask=0.0,

            circuit_breaker="",
            day_range=index.get("day_range", "") or "",
            week_range_52=index.get("week_52_range", "") or "",

            bidVol=0,
            askVol=0,

            timestamp=ts,

            ldcp=index.get("previous_close", 0.0) or 0.0,
            var=0.0,
            haircut=0.0,

            price_earning=0.0,
            year_1_change=index.get("year_1_change", 0.0) or 0.0,
            ytd_change=index.get("ytd_change", 0.0) or 0.0,

            # stockCount=0,
            # sectorName="",
            market_cap= 0.0,
            shares=0.0,
            free_float=0.0,
            free_float_share=0.0,
            business_description="",
            p_e_ratio=0.0,
            dividend=[]
        )
    )

def convert_indices_to_tickers(indices: list[dict]) -> list[Ticker]:
    return [index_to_ticker(index) for index in indices]

# ---------------------------
# Example Usage
# ---------------------------
if __name__ == "__main__":
    scraper = PSXIndicesScraper()
    indices_raw = scraper.scrape()

    ticker_list = convert_indices_to_tickers(indices_raw)

    # If you want JSON serializable output
    result = [ticker.model_dump() for ticker in ticker_list]

    print(result)