from typing import Dict, Any, Optional
import logging
from database import supabase_client

logger = logging.getLogger(__name__)

class FeatureStore:
    def __init__(self):
        self.supabase = supabase_client

    def get_features(self, symbol: str, date_str: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves cached features from the database for a symbol and date.
        """
        if not self.supabase:
            return None
        
        try:
            res = self.supabase.table("feature_store")\
                .select("features")\
                .eq("symbol", symbol)\
                .eq("date", date_str)\
                .execute()
            if res.data:
                return res.data[0].get("features")
        except Exception as e:
            logger.error(f"Error reading from feature store for {symbol} on {date_str}: {e}")
        
        return None

    def save_features(self, symbol: str, date_str: str, features: Dict[str, Any]) -> bool:
        """
        Saves calculated features to the feature store cache database.
        """
        if not self.supabase:
            return False

        try:
            self.supabase.table("feature_store").upsert({
                "symbol": symbol,
                "date": date_str,
                "features": features
            }, on_conflict="symbol,date").execute()
            return True
        except Exception as e:
            logger.error(f"Error saving to feature store for {symbol} on {date_str}: {e}")
            return False

# Singleton instance
feature_store = FeatureStore()
