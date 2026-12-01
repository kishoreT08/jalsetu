import os
import sys

# Add backend/ directory to Python path so `app.*` and `seed_data` resolve cleanly on Vercel
BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.main import app  # noqa: E402, F401
