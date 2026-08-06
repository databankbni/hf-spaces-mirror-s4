"""
Environment Variable Validator for ARS Nepal Backend

Validates that all required environment variables are set at startup.
Fails fast with clear error messages if any required variables are missing.
"""

import os
import sys


# Required environment variables grouped by service
REQUIRED_VARS = {
    "Core Application": [
        "SECRET_KEY",
        "JWT_SECRET_KEY",
    ],
    "Database (Supabase)": [
        "SUPABASE_URL",
        "SUPABASE_KEY",
        "SUPABASE_SERVICE_KEY",
    ],
    "Storage (Cloudflare R2)": [
        "R2_ACCOUNT_ID",
        "R2_ACCESS_KEY",
        "R2_SECRET_KEY",
        "R2_ENDPOINT",
        "R2_PUBLIC_URL",
    ],
}

# Optional variables (logged as warnings if missing)
OPTIONAL_VARS = {
    "Storage (Cloudflare R2)": [
        "R2_BUCKET_NAME",
        "R2_REGION",
        "R2_CDN_URL",
    ],
    "AI Services": [
        "AI_BASE_URL",
        "AI_API_KEY",
        "AI_MODEL",
    ],
    "Redis": [
        "REDIS_URL",
    ],
    "Hugging Face": [
        "HUGGINGFACE_API_KEY",
        "HUGGINGFACE_USERNAME",
    ],
    "Server": [
        "HOST",
        "PORT",
        "FLASK_ENV",
        "LOG_LEVEL",
        "CORS_ORIGINS",
    ],
}


def validate_environment():
    """
    Validate that all required environment variables are set.
    Exits with error code 1 if any required variables are missing.
    """
    missing = []

    for group, vars_list in REQUIRED_VARS.items():
        for var in vars_list:
            if not os.environ.get(var):
                missing.append((group, var))

    if missing:
        print("\n" + "=" * 60)
        print("ERROR: Missing required environment variables")
        print("=" * 60)

        current_group = None
        for group, var in missing:
            if group != current_group:
                print(f"\n  [{group}]")
                current_group = group
            print(f"    - {var}")

        print("\n" + "-" * 60)
        print("See .env.example for required configuration.")
        print("Copy .env.example to .env and fill in the values.")
        print("=" * 60 + "\n")
        sys.exit(1)

    # Warn about missing optional variables
    missing_optional = []
    for group, vars_list in OPTIONAL_VARS.items():
        for var in vars_list:
            if not os.environ.get(var):
                missing_optional.append((group, var))

    if missing_optional:
        print("\nWARNING: Optional environment variables not set:")
        current_group = None
        for group, var in missing_optional:
            if group != current_group:
                print(f"  [{group}]")
                current_group = group
            print(f"    - {var}")
        print("  Some features may be disabled.\n")
