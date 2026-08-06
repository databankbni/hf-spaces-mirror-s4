import requests
from bs4 import BeautifulSoup
from datetime import datetime
from pydantic import BaseModel
from models import KeyPerson, TickerData,Ticker,get_market_status,Dividend
import re
import httpx
from typing import Dict, List, Optional

PERIOD_MAP = {
        "IQ": "First Quarter",
        "HYR": "Half Year",
        "IIIQ": "Third Quarter",
        "YR": "Full Year",
    }

ROMAN_MAP = {
        "i": "First",
        "ii": "Second",
        "iii": "Third",
        "iv": "Fourth",
        "v": "Fifth",
        "F":"Final"
    }

DIVIDEND_TYPE = {
        "D": "Dividend",
        "B": "Bonus",
        "R": "Rights",
    }

class PSXScraper:
    
    BASE_URL = "https://dps.psx.com.pk/company/{}"

    def __init__(self, symbol):
        self.symbol = symbol.upper()
        self.url = self.BASE_URL.format(self.symbol)
        self.headers = {
            "User-Agent": "Mozilla/5.0"
        }
        self.soup = None
        self.data = {}

    # ---------------------------
    # Fetch Page
    # ---------------------------
    def fetch(self):
        response = requests.get(self.url, headers=self.headers)
        response.raise_for_status()
        self.soup = BeautifulSoup(response.text, "lxml")

    # ---------------------------
    # Parse Top Price Section
    # ---------------------------
    def parse_quote_summary(self):
        quote = self.soup.select_one(".quote__price")
        if not quote:
            return

        price = quote.select_one(".quote__close")
        change = quote.select_one(".change__value")
        change_pct = quote.select_one(".change__percent")

        if price:
            self.data["price"] = price.get_text(strip=True)

        if change:
            self.data["change"] = change.get_text(strip=True)

        if change_pct:
            self.data["change_percent"] = change_pct.get_text(strip=True)

    # ---------------------------
    # Parse REG Panel Stats
    # ---------------------------
    def parse_reg_panel(self):
        reg_panel = self.soup.select_one(
            'div.tabs__panel[data-name="REG"]'
        )

        if not reg_panel:
            return

        rows = reg_panel.select(".stats_item")

        for row in rows:
            label_el = row.select_one(".stats_label")
            value_el = row.select_one(".stats_value")

            if not label_el or not value_el:
                continue

            key = normalize_key(label_el.get_text(strip=True))

            value = value_el.get_text(" ", strip=True)

            self.data[key] = value



    def parse_equity_profile(self):
        equity = self.soup.select_one("#equity")

        if not equity:
            return

        rows = equity.select(".stats_item")

        free_float_count_seen = False

        for row in rows:
            label_el = row.select_one(".stats_label")
            value_el = row.select_one(".stats_value")

            if not label_el or not value_el:
                continue

            label = label_el.get_text(" ", strip=True)
            value = value_el.get_text(" ", strip=True)

            key = normalize_key(label)

            # Handle duplicate Free Float labels
            if key == "free_float":
                if "%" in value:
                    key = "free_float_percent"
                elif not free_float_count_seen:
                    key = "free_float_shares"
                    free_float_count_seen = True

            self.data[key] = value


    def parse_company_profile(self):
        profile = self.soup.select_one(".company__profile")

        if not profile:
            return

        # Business Description
        description = profile.select_one(
            ".profile__item--decription p"
        )

        if description:
            self.data["business_description"] = description.get_text(
                " ",
                strip=True
            )

        # Key People
        people_section = profile.select_one(
            ".profile__item--people"
        )

        if people_section:
            people = []

            for row in people_section.select("table.tbl tr"):
                cols = row.select("td")

                if len(cols) < 2:
                    continue

                name = cols[0].get_text(" ", strip=True)
                designation = cols[1].get_text(" ", strip=True)

                people.append({
                    "name": name,
                    "designation": designation
                })

            self.data["key_people"] = people


  

    


    def parse_payouts(self):
        url = "https://dps.psx.com.pk/company/payouts"

        headers = {
            "User-Agent": "Mozilla/5.0",
            "X-Requested-With": "XMLHttpRequest",
            "Referer": self.url,
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        }

        response = requests.post(
            url,
            headers=headers,
            data={"symbol": self.symbol},
            timeout=30,
        )
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "lxml")

        table = soup.select_one("table.tbl")
        if table is None:
            self.data["dividends"] = []
            return

        dividends = []

        for row in table.select("tbody tr"):
            cols = [td.get_text(" ", strip=True) for td in row.find_all("td")]

            if len(cols) != 4:
                continue

            # -----------------------------
            # Announcement Date
            # -----------------------------
            announcement = datetime.strptime(
                cols[0],
                "%B %d, %Y %I:%M %p"
            ).isoformat()

            # -----------------------------
            # Financial Results
            # Example: 31/03/2026(IIIQ)
            # -----------------------------
            period_end = None
            period = None

            m = re.match(r"(\d{2}/\d{2}/\d{4})\((.*?)\)", cols[1])

            if m:
                period_end = datetime.strptime(
                    m.group(1),
                    "%d/%m/%Y"
                ).date().isoformat()

                period = PERIOD_MAP.get(m.group(2), m.group(2))

            # -----------------------------
            # Details
            # Example:
            # 80%(iii) (D)
            # 100%(F) (D)
            # -----------------------------
            percentage = None
            installment = None
            dividend_type = None

            m = re.search(
                r"([\d.]+)%(?:\((.*?)\))?\s*\((.*?)\)",
                cols[2]
            )

            if m:
                percentage = float(m.group(1))

                installment = m.group(2)
                if installment:
                    installment = ROMAN_MAP.get(
                        installment.lower(),
                        installment
                    )

                dividend_type = DIVIDEND_TYPE.get(
                    m.group(3),
                    m.group(3)
                )

            # -----------------------------
            # Book Closure
            # -----------------------------
            start = None
            end = None

            if cols[3] != "-":
                parts = re.split(r"\s*-\s*", cols[3], maxsplit=1)

                if len(parts) == 2:
                    start = datetime.strptime(
                        parts[0],
                        "%d/%m/%Y"
                    ).date().isoformat()

                    end = datetime.strptime(
                        parts[1],
                        "%d/%m/%Y"
                    ).date().isoformat()

            dividends.append({
                "announcement_date": announcement,
                "period_end": period_end,
                "period": period,
                "percentage": percentage,
                "installment": installment,
                "type": dividend_type,
                "book_closure_start": start,
                "book_closure_end": end,
            })

        self.data["dividends"] = dividends
        print(dividends)

    # ---------------------------
    # Public Method
    # ---------------------------
    def scrape(self):
        self.fetch()
        test = self.soup.select_one("#payouts")
        print("PAYOUTS DIV FOUND:", test is not None)
        print("PAYOUTS HTML:", test)
        self.parse_quote_summary()
        self.parse_reg_panel()
        self.parse_equity_profile()
        self.parse_company_profile()
        self.parse_payouts()
        return self.data



def normalize_key(label: str) -> str:
    """
    Convert labels like:
    'P/E Ratio (TTM) **'
    '1-Year Change * ^'
    '52-WEEK RANGE ^'
    into clean snake_case keys.
    """
    label = label.lower()
    label = re.sub(r'[^a-z0-9]+', '_', label)
    label = label.strip('_')
    return label

def to_float(value) -> float:
    if not value:
        return 0.0

    value = str(value)

    # Extract first valid float/number (with optional minus sign)
    match = re.search(r"-?\d+(?:\.\d+)?", value.replace(",", ""))

    if not match:
        return 0.0

    return float(match.group())


def to_int(value: str) -> int:
    if not value:
        return 0
    return int(value.replace(",", "").strip())


def clean_range(value: str) -> str:
    return value.strip()




def map_to_ticker_data(raw: dict, symbol: str) -> TickerData:
    key_people_list = [
    KeyPerson(
        position=item["designation"],
        person=item["name"]
        )
        for item in raw.get("key_people", [])
    ]

    dividends = [
        Dividend(**item)
        for item in raw.get("dividends", [])
        ]

    

    return TickerData(
        market="REG",
        st = get_market_status(),
        symbol=symbol,

        price=to_float(raw.get("price")),
        change=to_float(raw.get("change")),
        changePercent=to_float(raw.get("change_percent")),

        volume=to_int(raw.get("volume")),
        trades=to_int(raw.get("total_trades", 0)),
        value=0.0,  # DPS page does not provide traded value directly

        open=to_float(raw.get("open")),
        high=to_float(raw.get("high")),
        low=to_float(raw.get("low")),

        bid=to_float(raw.get("bid_price")),
        ask=to_float(raw.get("ask_price")),

        circuit_breaker=clean_range(raw.get("circuit_breaker", "")),
        day_range=clean_range(raw.get("day_range", "")),
        week_range_52=clean_range(raw.get("52_week_range", "")),

        bidVol=to_int(raw.get("bid_volume")),
        askVol=to_int(raw.get("ask_volume")),

        timestamp=int(datetime.utcnow().timestamp()),

        ldcp=to_float(raw.get("ldcp")),
        var=to_float(raw.get("var")),
        haircut=to_float(raw.get("haircut")),

        price_earning=to_float(raw.get("p_e_ratio_ttm")),
        year_1_change=to_float(raw.get("1_year_change")),
        ytd_change=to_float(raw.get("ytd_change")),
        
        market_cap= to_float(raw.get("market_cap_000_s")),
        shares=to_float(raw.get("shares")),
        free_float=to_float(raw.get("free_float_shares")),
        free_float_share=to_float(raw.get("free_float_percent")),
        key_people=key_people_list,
        business_description= raw.get("business_description"),
        p_e_ratio = to_float(raw.get("P/E Ratio (TTM) **")),
        dividend=dividends
        )

def build_ticker(raw_data: dict, symbol: str) -> Ticker:
    ticker_data = map_to_ticker_data(raw_data, symbol)

    return Ticker(
        success=True,
        data=ticker_data,
        timestamp=int(datetime.utcnow().timestamp())
    )
# ---------------------------
# Example Usage
# ---------------------------
if __name__ == "__main__":
    scraper = PSXScraper("NATF")
    result = scraper.scrape()

    ticker = build_ticker(result, "NATF")
    print(ticker.model_dump())
