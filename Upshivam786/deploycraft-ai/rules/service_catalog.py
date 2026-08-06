"""
rules/service_catalog.py
----------------------------
Catalog mapping user-facing infrastructure choices (as selected in the
UI) to concrete deployment specs: container images, ports, environment
variables, healthchecks. This is the single source of truth Docker
Compose and Kubernetes generation both read from, so a given InfraConfig
produces mutually consistent artifacts across formats — no duplicated
"which image for which database" logic scattered across generator
modules.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from utils.config import InfraConfig


@dataclass(frozen=True)
class HealthCheck:
    test: str
    interval: str = "10s"
    timeout: str = "5s"
    retries: int = 5


@dataclass(frozen=True)
class ComposeService:
    """One `services:` entry in docker-compose.yml."""

    name: str
    build_local: bool = False  # True only for the app service (build: .)
    image: str = ""
    ports: list[str] = field(default_factory=list)  # "host:container"
    environment: dict[str, str] = field(default_factory=dict)
    volumes: list[str] = field(default_factory=list)  # "volume_name:/path/in/container"
    depends_on: list[str] = field(default_factory=list)
    healthcheck: HealthCheck | None = None


@dataclass(frozen=True)
class ComposeSpec:
    services: list[ComposeService]
    named_volumes: list[str]
    vector_db_is_managed: bool = False  # e.g. Pinecone — no local container


# ---------------------------------------------------------------------------
# Catalog: user-facing choice -> concrete container spec.
# Local dev/compose equivalents are used for managed cloud databases (e.g.
# "Cloud SQL (PostgreSQL)" -> a plain postgres image), since docker-compose
# targets local/dev environments, not the cloud services themselves.
# ---------------------------------------------------------------------------

_CACHE_CATALOG: dict[str, ComposeService] = {
    "Redis": ComposeService(
        name="redis", image="redis:7-alpine", ports=["6379:6379"],
        volumes=["redis_data:/data"],
        healthcheck=HealthCheck(test="redis-cli ping"),
    ),
    "Memcached": ComposeService(
        name="memcached", image="memcached:1.6-alpine", ports=["11211:11211"],
    ),
}

_POSTGRES_LIKE_ENV = {"POSTGRES_USER": "app", "POSTGRES_PASSWORD": "changeme", "POSTGRES_DB": "app"}
_POSTGRES_HEALTHCHECK = HealthCheck(test="pg_isready -U app")

_DATABASE_CATALOG: dict[str, ComposeService] = {
    "Cloud SQL (PostgreSQL)": ComposeService(
        name="postgres", image="postgres:16-alpine", ports=["5432:5432"],
        environment=_POSTGRES_LIKE_ENV, volumes=["postgres_data:/var/lib/postgresql/data"],
        healthcheck=_POSTGRES_HEALTHCHECK,
    ),
    "RDS PostgreSQL": ComposeService(
        name="postgres", image="postgres:16-alpine", ports=["5432:5432"],
        environment=_POSTGRES_LIKE_ENV, volumes=["postgres_data:/var/lib/postgresql/data"],
        healthcheck=_POSTGRES_HEALTHCHECK,
    ),
    "Azure Database for PostgreSQL": ComposeService(
        name="postgres", image="postgres:16-alpine", ports=["5432:5432"],
        environment=_POSTGRES_LIKE_ENV, volumes=["postgres_data:/var/lib/postgresql/data"],
        healthcheck=_POSTGRES_HEALTHCHECK,
    ),
    "MySQL": ComposeService(
        name="mysql", image="mysql:8", ports=["3306:3306"],
        environment={"MYSQL_ROOT_PASSWORD": "changeme", "MYSQL_DATABASE": "app"},
        volumes=["mysql_data:/var/lib/mysql"],
        healthcheck=HealthCheck(test="mysqladmin ping -h localhost"),
    ),
}

_VECTOR_DB_CATALOG: dict[str, ComposeService] = {
    "Qdrant": ComposeService(
        name="qdrant", image="qdrant/qdrant:latest", ports=["6333:6333"],
        volumes=["qdrant_data:/qdrant/storage"],
    ),
    "Weaviate": ComposeService(
        name="weaviate", image="semitechnologies/weaviate:latest", ports=["8080:8080"],
        environment={"QUERY_DEFAULTS_LIMIT": "25", "AUTHENTICATION_ANONYMOUS_ACCESS_ENABLED": "true"},
        volumes=["weaviate_data:/var/lib/weaviate"],
    ),
    "pgvector": ComposeService(
        name="pgvector", image="pgvector/pgvector:pg16", ports=["5433:5432"],
        environment=_POSTGRES_LIKE_ENV, volumes=["pgvector_data:/var/lib/postgresql/data"],
        healthcheck=_POSTGRES_HEALTHCHECK,
    ),
    # "Pinecone" intentionally absent: it's a managed cloud service with no
    # local container equivalent. Handled via `vector_db_is_managed` below.
}

_APP_PORT_BY_FRAMEWORK: dict[str, int] = {
    "FastAPI": 8000, "Flask": 5000, "Django": 8000,
    "Node.js/Express": 3000, "Go (Gin)": 8080, "Other": 8000,
}


def build_compose_spec(config: InfraConfig) -> ComposeSpec:
    """
    Translate an InfraConfig into a full ComposeSpec: every active data
    service (cache/database/vector DB) plus the app service itself, wired
    together with environment variables that point the app at its
    dependencies by their Compose service name (Docker's default network
    resolves service names as hostnames).
    """
    services: list[ComposeService] = []
    app_depends_on: list[str] = []
    app_env: dict[str, str] = {}

    cache_svc = _CACHE_CATALOG.get(config.cache)
    if cache_svc:
        services.append(cache_svc)
        app_depends_on.append(cache_svc.name)
        app_env["CACHE_URL"] = (
            f"redis://{cache_svc.name}:6379" if config.cache == "Redis" else f"{cache_svc.name}:11211"
        )

    db_svc = _DATABASE_CATALOG.get(config.database)
    if db_svc:
        services.append(db_svc)
        app_depends_on.append(db_svc.name)
        if config.database == "MySQL":
            app_env["DATABASE_URL"] = f"mysql://root:changeme@{db_svc.name}:3306/app"
        else:
            app_env["DATABASE_URL"] = f"postgresql://app:changeme@{db_svc.name}:5432/app"

    vector_svc = _VECTOR_DB_CATALOG.get(config.vector_db)
    vector_db_is_managed = config.vector_db == "Pinecone"
    if vector_svc:
        services.append(vector_svc)
        app_depends_on.append(vector_svc.name)
        internal_port = vector_svc.ports[0].split(":")[1]
        app_env["VECTOR_DB_URL"] = f"http://{vector_svc.name}:{internal_port}"
    elif vector_db_is_managed:
        app_env["PINECONE_API_KEY"] = "changeme  # managed service — no local container"

    app_port = _APP_PORT_BY_FRAMEWORK.get(config.app_framework, 8000)
    app_service = ComposeService(
        name="app",
        build_local=True,
        ports=[f"{app_port}:{app_port}"],
        environment={"PORT": str(app_port), **app_env},
        depends_on=app_depends_on,
    )
    services.insert(0, app_service)

    named_volumes: list[str] = []
    for svc in services:
        for vol in svc.volumes:
            vol_name = vol.split(":", 1)[0]
            if vol_name not in named_volumes:
                named_volumes.append(vol_name)

    return ComposeSpec(services=services, named_volumes=named_volumes, vector_db_is_managed=vector_db_is_managed)
