"""
CLI / Cron Job Script: Refresh Precomputed Theme 4 Roll-Up Summaries.

Usage:
  python backend/scripts/refresh_rollups.py
"""
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.dirname(SCRIPT_DIR)
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.core.database import SessionLocal  # noqa: E402
from app.services.rollup_service import refresh_all_rollup_summaries  # noqa: E402


def main() -> None:
    db = SessionLocal()
    try:
        result = refresh_all_rollup_summaries(db)
        print("Roll-up refresh complete:", result)
    finally:
        db.close()


if __name__ == "__main__":
    main()
