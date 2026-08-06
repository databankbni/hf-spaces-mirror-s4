import os
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):

    SUPABASE_URL: str = os.getenv("SUPABASE_URL", "")
    SUPABASE_KEY: str = os.getenv("SUPABASE_KEY", "")
    
    # Kite Connect
    KITE_API_KEY: str = os.getenv("KITE_API_KEY", "")
    KITE_API_SECRET: str = os.getenv("KITE_API_SECRET", "")
    KITE_ACCESS_TOKEN: str = os.getenv("KITE_ACCESS_TOKEN", "")

    # Engine Versions
    SIGNAL_ENGINE_VERSION: str = "1.0.0"
    STRATEGY_ENGINE_VERSION: str = "1.0.0"
    PRICING_ENGINE_VERSION: str = "1.0.0"
    BACKTEST_ENGINE_VERSION: str = "1.0.0"
    
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )

settings = Settings()




