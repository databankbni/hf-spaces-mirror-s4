"""
Container-relative paths for the rate-intelligence API.

Works wherever this file is placed as long as ./models/ and ./data/
subdirectories exist at the same level (true in Docker /app).
"""

from __future__ import annotations

from pathlib import Path

_BASE = Path(__file__).resolve().parent

MODEL_DIR = _BASE
PROJECT_ROOT = _BASE
DATA_DIR = _BASE / "data"
ARTIFACTS_DIR = _BASE / "models"
LANE_DIR = DATA_DIR / "lane"
INCOMING_DIR = DATA_DIR / "incoming"
SNAPSHOTS_DIR = DATA_DIR / "snapshots"
WORKING_DIR = _BASE / "working_files"
SECRETS_DIR = _BASE / "secrets"

PRICING_INDEX = DATA_DIR / "pricing_index.json"
PRICING_MASTER = DATA_DIR / "pricing_dataset_master.xlsx"
CALIBRATION_HISTORY = DATA_DIR / "calibration_history.csv"
PIPELINE_LOG = DATA_DIR / "pipeline_log.json"
FETCH_STATE = DATA_DIR / "fetch_state.json"
OBSERVATIONS = DATA_DIR / "observations.parquet"
MARKET_INDEX_HISTORY = LANE_DIR / "market_index_history.parquet"
LANE_MILES_CACHE = DATA_DIR / "lane_miles_cache.parquet"
DIESEL_HISTORY = DATA_DIR / "diesel_history.csv"
SAFERCAR = DATA_DIR / "Safercar_data.csv"
VPIC_SPECS = DATA_DIR / "vehicle_specs_vpic.csv"
RUCA = DATA_DIR / "RUCA-codes-2020-zipcode.csv"
ZIP_CACHE = DATA_DIR / "zipcodes_npm_cache.json"
ZIP_METRO_EXTENDED = DATA_DIR / "zip_to_metro_extended.csv"
TYPE_MISSING = DATA_DIR / "type_missing.xlsx"
EIA_KEY = DATA_DIR / "EIA_dev_key.txt"

CLEAN_ACTUALS = LANE_DIR / "clean_actuals.parquet"
POSTED_LIQUIDITY = LANE_DIR / "posted_liquidity.parquet"
ZIP_TO_METRO = LANE_DIR / "zip_to_metro.csv"
MARKET_INDEX = LANE_DIR / "market_index.csv"
METRO_NODES = LANE_DIR / "metro_nodes.csv"

PRICE_MODEL = ARTIFACTS_DIR / "price_model.joblib"
PRICE_MODEL_META = ARTIFACTS_DIR / "price_model.meta.json"
PRICE_FLOOR = ARTIFACTS_DIR / "price_floor.joblib"
CH_CORRECTION = ARTIFACTS_DIR / "ch_correction.joblib"
MODEL_ARCHIVE_DIR = ARTIFACTS_DIR / "archive"
