"""All runtime configuration for the web app, read once from environment variables."""
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _default_dist() -> Path:
    # Docker image: /app/frontend/dist.  Local checkout: <repo>/frontend/dist.
    for cand in (BACKEND_DIR / "frontend" / "dist", BACKEND_DIR.parent / "frontend" / "dist"):
        if cand.exists():
            return cand
    return BACKEND_DIR.parent / "frontend" / "dist"


@dataclass(frozen=True)
class Settings:
    environment: str = "development"            # "production" disables /docs and enables HSTS
    database_url: str = ""                      # default: SQLite file inside data_dir
    data_dir: Path = BACKEND_DIR / "app_data"
    frontend_dist: Path = field(default_factory=_default_dist)
    cors_origins: tuple[str, ...] = ("http://localhost:5173", "http://127.0.0.1:5173")
    max_upload_bytes: int = 10 * 1024 * 1024
    max_bills_per_owner: int = 25
    retention_days: int = 30                    # bills (and images) older than this are deleted; 0 = keep forever
    rate_limit_per_minute: int = 8              # expensive calls (upload, ask) per visitor
    daily_analysis_cap: int = 300               # hard ceiling on uploads/day across all visitors (cost control)
    job_workers: int = 2                        # concurrent bill analyses in this process
    stale_job_minutes: int = 10                 # a "processing" bill older than this is marked failed
    enable_docs: bool = False
    demo_mode: bool = False                     # no model needed: health reports ready, sample bills answer from stats
    cookie_name: str = "bd_session"

    @property
    def db_url(self) -> str:
        return self.database_url or f"sqlite:///{self.data_dir / 'billdecoder.db'}"

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()  # a local .env fills in anything not already set in the real environment
        env = os.getenv("APP_ENV", "development").strip().lower()
        origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
        return cls(
            environment=env,
            database_url=os.getenv("DATABASE_URL", "").strip(),
            data_dir=Path(os.getenv("APP_DATA_DIR", str(BACKEND_DIR / "app_data"))),
            frontend_dist=Path(os.getenv("FRONTEND_DIST", str(_default_dist()))),
            cors_origins=tuple(o.strip() for o in origins.split(",") if o.strip()),
            max_upload_bytes=int(float(os.getenv("MAX_UPLOAD_MB", "10")) * 1024 * 1024),
            max_bills_per_owner=int(os.getenv("MAX_BILLS_PER_VISITOR", "25")),
            retention_days=int(os.getenv("RETENTION_DAYS", "30")),
            rate_limit_per_minute=int(os.getenv("RATE_LIMIT_PER_MINUTE", "8")),
            daily_analysis_cap=int(os.getenv("DAILY_ANALYSIS_CAP", "300")),
            job_workers=int(os.getenv("JOB_WORKERS", "2")),
            stale_job_minutes=int(os.getenv("STALE_JOB_MINUTES", "10")),
            enable_docs=_bool("ENABLE_DOCS", env != "production"),
            demo_mode=_bool("DEMO_MODE", False),
        )
