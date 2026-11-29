"""Empties the server logs: the old ones contain secrets.

Applied by main/src/shared/migrate.py. Added 2026-11-29.
"""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOGS = (ROOT / "output.log", ROOT / "main" / "src" / "output.log")


def run(cursor):
    for log_path in LOGS:
        if log_path.exists():
            os.truncate(log_path, 0)
