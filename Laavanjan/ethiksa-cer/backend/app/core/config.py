"""Application-wide configuration loaded from environment variables."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Database
    database_url: str = "postgresql://ethiksa:ethiksa@postgres:5432/ethiksa"

    # Redis / Celery broker (primary)
    redis_url: str = "redis://redis:6379/0"

    # Redis fallback — used automatically if primary is unreachable or over limit
    redis_fallback_url: str = ""

    # S3 / MinIO
    s3_endpoint_url: str = "http://minio:9000"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_bucket: str = "ethiksa-cer"

    # GitHub token for cloning private repos (optional — public repos work without it)
    github_token: str = ""

    # GitHub token with issues:write scope — used to open/close scan result issues
    github_issues_token: str = ""

    # Public URL of the frontend app — used in GitHub issue links (e.g. https://your-space.hf.space)
    app_url: str = ""

    # Anthropic (used by S9, primary LLM)
    anthropic_api_key: str = ""

    # Ollama Cloud (used by S9 as first fallback)
    ollama_api_key: str = ""

    # Google Gemini (used by S9 as last resort fallback)
    gemini_api_key: str = ""

    # Registry
    registry_path: str = "/registry/controls_v2.json"
    registry_version: str = "v2"
    etype_map_path: str = "/registry/etype_coverage_map.json"

    # CORS — comma-separated string (e.g. "http://localhost:3000,https://app.vercel.app")
    cors_origins: str = "http://localhost:3000"

    # API key authentication — if unset, all requests are allowed
    api_key: str | None = None

    # Admin panel secret — if unset, all admin endpoints return 403
    admin_secret: str = ""

    # Authentication. Optional bootstrap credentials create the first admin.
    auth_session_days: int = 7
    bootstrap_admin_email: str = ""
    bootstrap_admin_password: str = ""
    bootstrap_admin_name: str = "Administrator"

    # LLM file router (s5_router) — when true, an LLM picks the candidate file
    # set per control before plugins run. The plugin still does deterministic
    # content matching on the narrowed manifest; the LLM never judges outcome.
    # Default off so existing behaviour is unchanged.
    use_llm_file_router: bool = False
    # Max files the router may pick per control. Caps prompt size and the
    # number of files plugins must scan.
    llm_router_max_files: int = 10

    # Human-in-the-loop: a control whose LLM confidence is below this threshold
    # is flagged `pending_review` so a person makes the final call (§ HITL).
    hitl_confidence_threshold: float = 0.6

    @property
    def cors_origins_list(self) -> list[str]:
        v = self.cors_origins.strip()
        if v.startswith("["):
            import json
            return json.loads(v)
        return [o.strip() for o in v.split(",") if o.strip()]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()
