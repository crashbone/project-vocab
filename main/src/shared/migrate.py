"""
Database migrations (.sql files, and .py files that define run(cursor)).

    python main/src/shared/migrate.py                           choose the pending migrations
    python main/src/shared/migrate.py --migrations [NAME ...]   apply exactly these (no name: none)

Importing this module has no side effects; the backend uses its listing functions.
"""

import argparse
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # main/src

from shared.common import BRANCH, REMOTE, ROOT, DeployError, capture, is_server, log, read_env, run_logged, start
from shared.get_code import fetch_remote

MIGRATIONS_GIT_PATH = "main/migrations"
MIGRATIONS_DIR = ROOT / MIGRATIONS_GIT_PATH
MIGRATION_SUFFIXES = (".sql", ".py")
TRACKING_TABLE = "schema_migrations"


# ---------- Migration listing ----------

def folder_migrations() -> list[str]:
    return sorted(path.name for path in MIGRATIONS_DIR.iterdir() if path.suffix in MIGRATION_SUFFIXES)


def remote_migrations() -> list[str]:
    """Migrations on origin/main, as of the last fetch."""
    output = capture(
        ["git", "ls-tree", "--name-only", f"{REMOTE}/{BRANCH}", "--", f"{MIGRATIONS_GIT_PATH}/"]
    )
    return sorted(Path(line).name for line in output.splitlines() if line.endswith(MIGRATION_SUFFIXES))


def last_commit_date(name: str, revision: str) -> str | None:
    output = capture(
        ["git", "log", "-1", "--format=%cs", revision, "--", f"{MIGRATIONS_GIT_PATH}/{name}"]
    )
    return output.strip() or None


def applied_migrations(conn) -> dict:
    """{filename: applied_at}. Expects a connection with a RealDictCursor factory."""
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT to_regclass(%s) AS tracking_table;", (TRACKING_TABLE,))
        if cursor.fetchone()["tracking_table"] is None:
            return {}
        cursor.execute(f"SELECT filename, applied_at FROM {TRACKING_TABLE};")
        return {row["filename"]: row["applied_at"] for row in cursor.fetchall()}
    finally:
        cursor.close()
        conn.rollback()  # Read only: do not leave a transaction open.


def list_migrations(conn) -> list[dict]:
    """All migrations (on the server: those on origin/main) with their commit and apply dates."""
    if is_server():
        fetch_remote()
        names, revision = remote_migrations(), f"{REMOTE}/{BRANCH}"
    else:
        names, revision = folder_migrations(), "HEAD"
    applied = applied_migrations(conn)
    return [
        {
            "name": name,
            "changed_at": last_commit_date(name, revision),
            "applied_at": applied[name].isoformat() if name in applied else None,
        }
        for name in names
    ]


# ---------- Migrations ----------

def connect():
    import psycopg2
    from psycopg2.extras import RealDictCursor

    env = read_env()
    return psycopg2.connect(
        host=env.get("POSTGRES_HOST"),
        port=env.get("POSTGRES_PORT"),
        dbname=env.get("POSTGRES_DB"),
        user=env.get("POSTGRES_USER"),
        password=env.get("POSTGRES_PASSWORD"),
        cursor_factory=RealDictCursor,
    )


def pending_migrations(names: list[str]) -> list[str]:
    conn = connect()
    try:
        applied = applied_migrations(conn)
    finally:
        conn.close()
    return [name for name in names if name not in applied]


def select_migrations(pending: list[str]) -> list[str] | None:
    """Asks which pending migrations to apply. None means stop."""
    if not pending:
        log("No pending migrations.")
        return []
    log("Pending migrations:")
    for number, name in enumerate(pending, start=1):
        log(f"  {number}. {name}")
    try:
        answer = input("Enter = all, numbers = selected, q = stop: ").strip()
    except EOFError:
        return None
    if not answer:
        return pending
    if answer.lower() == "q":
        return None
    return [pending[int(number) - 1] for number in answer.replace(",", " ").split()]


def run_migration(cursor, path: Path):
    """Runs one migration on the cursor; committing is the caller's job."""
    if path.suffix == ".sql":
        cursor.execute(path.read_text(encoding="utf-8-sig"))
        return
    # Python migrations may import the backend package (main/src is on sys.path).
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.run(cursor)


def apply_migrations(names: list[str]):
    """Applies the named migrations in file name order, each in one transaction with its record."""
    if not names:
        log("No migrations to apply.")
        return
    available = folder_migrations()
    conn = connect()
    try:
        applied = applied_migrations(conn)
        invalid = sorted(set(names) - (set(available) - set(applied)))
        if invalid:
            raise DeployError(f"Not a pending migration: {', '.join(invalid)}")
        cursor = conn.cursor()
        cursor.execute(
            f"CREATE TABLE IF NOT EXISTS {TRACKING_TABLE} ("
            "filename TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT now());"
        )
        conn.commit()
        for name in sorted(set(names)):
            log(f"Applying {name}")
            try:
                run_migration(cursor, MIGRATIONS_DIR / name)
                cursor.execute(f"INSERT INTO {TRACKING_TABLE} (filename) VALUES (%s);", (name,))
                conn.commit()
            except Exception:
                conn.rollback()
                log(f"Failed: {name} was rolled back.")
                raise
            log(f"Applied {name}")
        # Old row versions still hold the previous (possibly plain) values on disk.
        log("Vacuuming")
        conn.autocommit = True  # VACUUM cannot run inside a transaction.
        cursor.execute("VACUUM FULL pages, practice_sessions, users;")
    finally:
        conn.close()


# ---------- Entry point ----------

def migrate(names: list[str] | None) -> bool:
    """names=None asks the user. Returns False if the user stopped."""
    if names is None:
        names = select_migrations(pending_migrations(folder_migrations()))
        if names is None:
            return False
    apply_migrations(names)
    return True


def parse_migrations(argv: list[str], description: str) -> list[str] | None:
    """The --migrations argument; None if it is not given."""
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument(
        "--migrations",
        nargs="*",
        metavar="NAME",
        help="migration files to apply without asking (no name: none)",
    )
    return parser.parse_args(argv).migrations


def main(argv: list[str]) -> int:
    names = parse_migrations(argv, "Apply database migrations.")
    return run_logged("Database migration", lambda: migrate(names))


if __name__ == "__main__":
    start(__file__, main)
