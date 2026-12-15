"""Database initialization script for PAPERWISE."""
from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings
from app.core.logging import logger
from app.database import init_db


def main() -> None:
    settings = get_settings()
    settings.ensure_directories()
    init_db()
    logger.info("Database schema initialized successfully at %s", settings.DATABASE_URL)


if __name__ == "__main__":
    main()
