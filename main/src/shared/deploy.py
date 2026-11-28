"""
Deploy and database migration script.

    python main/src/shared/deploy.py                           choose the pending migrations
    python main/src/shared/deploy.py --migrations [NAME ...]   apply exactly these (no name: none)

Windows / Mac: applies SQL migrations only.
Linux (server): updates main from origin, installs packages, applies the migrations and restarts
the backend and the frontend. The first failing step stops the run; there is no rollback.

Importing this module has no side effects; the backend uses its listing functions. Third-party
packages are imported inside functions so that the script can start outside the venv.
"""

import argparse
import os
import re
import signal
import subprocess
import sys
import time
import traceback
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve()
ROOT = SCRIPT_PATH.parents[3]
SRC_DIR = ROOT / "main" / "src"
ENV_PATH = SRC_DIR / "hidden" / ".env"
LOG_PATH = SCRIPT_PATH.with_name("deploy.log")

MIGRATIONS_GIT_PATH = "main/migrations"
MIGRATIONS_DIR = ROOT / MIGRATIONS_GIT_PATH
TRACKING_TABLE = "schema_migrations"

REMOTE = "origin"
BRANCH = "main"

BACKEND_PORT = 5174
FRONTEND_PORT = 443
FRONTEND_NODE_OPTIONS = "--max-old-space-size=3072"

GIT_TIMEOUT_SECONDS = 60
# Lets the HTTP response of the deploy request leave before the backend is stopped.
RESPONSE_DELAY_SECONDS = 3
STOP_TIMEOUT_SECONDS = 15
START_TIMEOUT_SECONDS = 60
POLL_SECONDS = 0.5


class DeployError(Exception):
    pass


def is_server() -> bool:
    return sys.platform.startswith("linux")


def log(message: str):
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}"
    with open(LOG_PATH, "a", encoding="utf-8") as log_file:
        log_file.write(line + "\n")
    try:
        print(line, flush=True)
    except (OSError, UnicodeError):
        pass  # No usable console; the log file has the line.


# ---------- Commands ----------

def execute(command: list[str], timeout: float | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        command,
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        # Fail instead of waiting for credentials nobody can type.
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )


def capture(command: list[str], timeout: float | None = None) -> str:
    """Runs a query command and returns its output without logging it."""
    result = execute(command, timeout)
    if result.returncode != 0:
        raise DeployError(f"{' '.join(command)} failed: {result.stderr.strip()}")
    return result.stdout


def run(command: list[str]):
    """Runs a deploy step and logs the command and its output."""
    log(f"$ {' '.join(command)}")
    result = execute(command)
    for output in (result.stdout, result.stderr):
        if output and output.strip():
            log(output.rstrip())
    if result.returncode != 0:
        raise DeployError(f"Command failed with exit code {result.returncode}: {' '.join(command)}")


# ---------- Migration listing ----------

def fetch_remote():
    capture(["git", "fetch", REMOTE], timeout=GIT_TIMEOUT_SECONDS)


def folder_migrations() -> list[str]:
    return sorted(path.name for path in MIGRATIONS_DIR.glob("*.sql"))


def remote_migrations() -> list[str]:
    """Migrations on origin/main, as of the last fetch."""
    output = capture(
        ["git", "ls-tree", "--name-only", f"{REMOTE}/{BRANCH}", "--", f"{MIGRATIONS_GIT_PATH}/"]
    )
    return sorted(Path(line).name for line in output.splitlines() if line.endswith(".sql"))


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
    from dotenv import dotenv_values
    from psycopg2.extras import RealDictCursor

    if not ENV_PATH.is_file():
        raise DeployError(f"Missing {ENV_PATH}")
    env = dotenv_values(ENV_PATH)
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
                cursor.execute((MIGRATIONS_DIR / name).read_text(encoding="utf-8-sig"))
                cursor.execute(f"INSERT INTO {TRACKING_TABLE} (filename) VALUES (%s);", (name,))
                conn.commit()
            except Exception:
                conn.rollback()
                log(f"Failed: {name} was rolled back.")
                raise
            log(f"Applied {name}")
    finally:
        conn.close()


# ---------- Server restart ----------

def venv_python() -> Path | None:
    relative = "Scripts/python.exe" if sys.platform.startswith("win") else "bin/python"
    python = ROOT / ".venv" / relative
    return python if python.exists() else None


def python_executable() -> str:
    return str(venv_python() or sys.executable)


def port_sockets(port: int) -> str:
    return capture(["ss", "-ltnpH", f"sport = :{port}"]).strip()


def is_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def wait_until(condition, timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while not condition():
        if time.monotonic() >= deadline:
            return False
        time.sleep(POLL_SECONDS)
    return True


def stop_listener(port: int):
    """Stops the process listening on the port, and nothing else."""
    sockets = port_sockets(port)
    if not sockets:
        log(f"Nothing is listening on port {port}.")
        return
    pids = sorted({int(pid) for pid in re.findall(r"pid=(\d+)", sockets)})
    if not pids:
        raise DeployError(f"Port {port} is in use, but its process is not visible (not root?).")

    def stopped() -> bool:
        return not any(is_alive(pid) for pid in pids)

    # SIGKILL does not exist on Windows, where this code only runs in tests.
    for stop_signal in (signal.SIGTERM, getattr(signal, "SIGKILL", 9)):
        for pid in pids:
            log(f"Sending signal {int(stop_signal)} to process {pid} (port {port})")
            try:
                os.kill(pid, stop_signal)
            except ProcessLookupError:
                pass
        if wait_until(stopped, STOP_TIMEOUT_SECONDS):
            break
    if not wait_until(lambda: not port_sockets(port), STOP_TIMEOUT_SECONDS):
        raise DeployError(f"Port {port} is still in use.")


def server_environment() -> dict:
    """The current environment without the hidden/.env keys, so changed secrets are read again."""
    from dotenv import dotenv_values

    secret_keys = dotenv_values(ENV_PATH).keys()
    return {key: value for key, value in os.environ.items() if key not in secret_keys}


def start_server(command: list[str], cwd: Path, log_path: Path, port: int, env: dict) -> bool:
    """Starts a detached server and reports whether it listens on its port."""
    log(f"Starting {' '.join(command)} (log: {log_path})")
    with open(log_path, "ab") as output:
        process = subprocess.Popen(
            command,
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=output,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    wait_until(lambda: process.poll() is not None or bool(port_sockets(port)), START_TIMEOUT_SECONDS)
    listening = process.poll() is None and bool(port_sockets(port))
    log(f"Port {port} is {'listening' if listening else 'NOT listening'}.")
    return listening


def restart_servers():
    time.sleep(RESPONSE_DELAY_SECONDS)
    env = server_environment()
    servers = [
        ([python_executable(), "-m", "backend"], SRC_DIR, SRC_DIR / "output.log", BACKEND_PORT, env),
        (
            ["npm", "run", "dev"],
            ROOT,
            ROOT / "output.log",
            FRONTEND_PORT,
            {**env, "NODE_OPTIONS": FRONTEND_NODE_OPTIONS},
        ),
    ]
    failed_ports = []
    for command, cwd, log_path, port, server_env in servers:
        stop_listener(port)
        # A server that does not come up must not keep the other one from being restarted.
        if not start_server(command, cwd, log_path, port, server_env):
            failed_ports.append(port)
    if failed_ports:
        raise DeployError(f"Not listening after the restart: port(s) {failed_ports}")


# ---------- Entry point ----------

def deploy(names: list[str] | None) -> bool:
    """names=None asks the user. Returns False if the user stopped."""
    server = is_server()
    if server:
        run(["git", "fetch", REMOTE])
    # Asked before anything changes, so that "stop" leaves the server untouched.
    if names is None:
        available = remote_migrations() if server else folder_migrations()
        names = select_migrations(pending_migrations(available))
        if names is None:
            return False
    if server:
        run(["git", "checkout", BRANCH])
        run(["git", "merge", "--ff-only", f"{REMOTE}/{BRANCH}"])
        run([python_executable(), "-m", "pip", "install", "-r", "requirements.txt"])
        run(["npm", "install", "--no-save"])
    apply_migrations(names)
    if server:
        restart_servers()
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Apply SQL migrations; on the server also deploy.")
    parser.add_argument(
        "--migrations",
        nargs="*",
        metavar="NAME",
        help="migration files to apply without asking (no name: none)",
    )
    args = parser.parse_args(argv)
    try:
        log("Deploy started." if is_server() else "Database migration started.")
        log("Done." if deploy(args.migrations) else "Stopped by the user.")
        return 0
    except KeyboardInterrupt:
        log("Interrupted.")
        return 130
    except DeployError as error:
        log(f"FAILED: {error}")
        return 1
    except Exception:
        log(f"FAILED:\n{traceback.format_exc()}")
        return 1


def rerun_in_venv(argv: list[str]) -> int | None:
    """Re-runs the script with the .venv interpreter. None if there is nothing to switch to."""
    python = venv_python()
    if python is None or Path(sys.prefix).resolve() == (ROOT / ".venv").resolve():
        return None
    return subprocess.call([str(python), str(SCRIPT_PATH), *argv])


if __name__ == "__main__":
    exit_code = rerun_in_venv(sys.argv[1:])
    sys.exit(main(sys.argv[1:]) if exit_code is None else exit_code)
