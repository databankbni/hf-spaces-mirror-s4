from kiteconnect import KiteConnect
from config import settings
import logging
import os
import json
import threading
import time

logger = logging.getLogger(__name__)

TOKEN_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "kite_session.json")

class KiteService:
    def __init__(self):
        self.kite = None
        self.api_key = settings.KITE_API_KEY
        self.api_secret = settings.KITE_API_SECRET
        self.instruments = {} # Cache for symbol -> token
        self._historical_lock = threading.Lock()
        self._last_historical_call = 0.0
        self._quote_lock = threading.Lock()
        self._last_quote_call = 0.0
        self._initialize()

    def _initialize(self):
        if not self.api_key:
            logger.warning("KITE_API_KEY not found in settings.")
            return

        self.kite = KiteConnect(api_key=self.api_key)
        
        # Try to load existing session
        access_token = self._load_access_token()
        if access_token:
            self.kite.set_access_token(access_token)
            logger.info("Kite session initialized with stored access token.")

    def get_login_url(self):
        if not self.kite:
            return None
        return self.kite.login_url()

    def generate_session(self, request_token):
        try:
            data = self.kite.generate_session(request_token, api_secret=self.api_secret)
            access_token = data["access_token"]
            self.kite.set_access_token(access_token)
            self._save_access_token(access_token)
            logger.info("Kite session generated successfully.")
            return data
        except Exception as e:
            logger.error(f"Error generating Kite session: {e}")
            return None

    def _save_access_token(self, token):
        try:
            with open(TOKEN_FILE, "w") as f:
                json.dump({"access_token": token}, f)
        except Exception as e:
            logger.error(f"Failed to save access token: {e}")

    def _load_access_token(self):
        # Priority: Env var > local file
        if settings.KITE_ACCESS_TOKEN:
            return settings.KITE_ACCESS_TOKEN
            
        if os.path.exists(TOKEN_FILE):
            try:
                with open(TOKEN_FILE, "r") as f:
                    data = json.load(f)
                    return data.get("access_token")
            except Exception as e:
                logger.error(f"Failed to load access token from file: {e}")
        return None

    def is_connected(self) -> bool:
        return self.kite is not None and getattr(self.kite, "access_token", None) is not None

    def get_instrument_token(self, trading_symbol, exchange="NSE"):
        if not self.instruments:
            self.load_instruments()
        
        key = f"{exchange}:{trading_symbol}"
        return self.instruments.get(key)

    def load_instruments(self):
        if not self.kite:
            return
            
        try:
            logger.info("Fetching instruments from Kite...")
            instruments = self.kite.instruments()
            self.instruments = {f"{ins['exchange']}:{ins['tradingsymbol']}": ins['instrument_token'] for ins in instruments}
            logger.info(f"Loaded {len(self.instruments)} instruments.")
        except Exception as e:
            logger.error(f"Failed to load instruments: {e}")

    def historical_data(self, *args, **kwargs):
        if not self.kite:
            return None
        with self._historical_lock:
            now = time.time()
            elapsed = now - self._last_historical_call
            delay = 0.35 - elapsed
            if delay > 0:
                time.sleep(delay)
            self._last_historical_call = time.time()
            return self.kite.historical_data(*args, **kwargs)

    def quote(self, *args, **kwargs):
        if not self.kite:
            return {}
        with self._quote_lock:
            now = time.time()
            elapsed = now - self._last_quote_call
            delay = 0.11 - elapsed
            if delay > 0:
                time.sleep(delay)
            self._last_quote_call = time.time()
            return self.kite.quote(*args, **kwargs)

# Singleton instance
kite_service = KiteService()
