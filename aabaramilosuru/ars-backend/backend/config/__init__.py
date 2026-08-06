"""
Config Package - Supabase database setup and app configuration
"""

import sys
import os
import importlib.util

# Load the root config.py (which is shadowed by this package)
_config_path = os.path.join(os.path.dirname(__file__), '..', 'config.py')
_spec = importlib.util.spec_from_file_location('_root_config', os.path.abspath(_config_path))
_root_config = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_root_config)

# Re-export config helpers from root config.py
get_config = _root_config.get_config
get_required_env = _root_config.get_required_env
AI_BASE_URL = getattr(_root_config, 'AI_BASE_URL', '')
AI_API_KEY = getattr(_root_config, 'AI_API_KEY', '')
AI_MODEL = getattr(_root_config, 'AI_MODEL', 'deepseek-v3.2')

from config.database import (
    init_db,
    supabase,
    supabase_service,
    User,
    Video,
    db_session,
)

__all__ = [
    "get_config",
    "get_required_env",
    "init_db",
    "supabase",
    "supabase_service",
    "User",
    "Video",
    "db_session",
]
