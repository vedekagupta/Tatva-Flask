"""Environment-based configuration for the Tatva application."""
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
INSTANCE_DIR = PROJECT_ROOT / "instance"


class Config:
    SECRET_KEY = os.environ.get("TATVA_SECRET_KEY")
    DATABASE = os.environ.get("TATVA_DATABASE", str(INSTANCE_DIR / "tatva.sqlite3"))

    # Transitional read-only paths for the pre-platform databases. They remain
    # separate until the explicit data migration has been validated.
    LEGACY_HERITAGE_DATABASE = os.environ.get(
        "TATVA_LEGACY_HERITAGE_DATABASE",
        str(PROJECT_ROOT / "database" / "sanskrit_heritage.db"),
    )
    LEGACY_DYNASTY_DATABASE = os.environ.get(
        "TATVA_LEGACY_DYNASTY_DATABASE",
        str(PROJECT_ROOT / "database" / "sanskrit_dynasty.db"),
    )
    LEGACY_RESEARCH_DATABASE = os.environ.get(
        "TATVA_LEGACY_RESEARCH_DATABASE",
        str(PROJECT_ROOT / "tatva_research.db"),
    )

    AUTH_DATABASE = os.environ.get("TATVA_AUTH_DATABASE", DATABASE)
    AUTH_COOKIE_NAME = "tatva_session"
    SESSION_COOKIE_NAME = "tatva_csrf"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024
