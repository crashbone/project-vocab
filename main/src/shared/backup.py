"""Dumps the database of hidden/.env into ~/backups (pg_dump custom format)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # main/src

import os
import time

from shared.common import log, read_env, run, start_step

BACKUP_DIR = Path.home() / "backups"


def backup():
    env = read_env()
    database = env["POSTGRES_DB"]
    BACKUP_DIR.mkdir(mode=0o700, exist_ok=True)
    path = BACKUP_DIR / f"{database}-{time.strftime('%Y-%m-%d_%H%M%S')}.dump"
    # Created before pg_dump writes into it, so that only the owner can ever read it.
    os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    run(
        ["pg_dump", "-Fc", "-h", env["POSTGRES_HOST"], "-p", env["POSTGRES_PORT"], "-U", env["POSTGRES_USER"],
         "-f", str(path), database],
        # The password goes through the environment: arguments are logged and visible to others.
        extra_env={"PGPASSWORD": env["POSTGRES_PASSWORD"]},
    )
    log(f"Backup written to {path}")


if __name__ == "__main__":
    start_step(__file__, __doc__, "Backup", backup)
