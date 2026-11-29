"""
Helpers of the deploy step scripts. Standard library only at import time, so that every script can
start outside the venv; third-party packages are imported inside functions.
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

ROOT = Path(__file__).resolve().parents[3]
SRC_DIR = ROOT / "main" / "src"
ENV_PATH = SRC_DIR / "hidden" / ".env"
LOG_PATH = Path(__file__).resolve().with_name("deploy.log")

REMOTE = "origin"
BRANCH = "main"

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


def read_env() -> dict:
    """The values of hidden/.env."""
    from dotenv import dotenv_values

    if not ENV_PATH.is_file():
        raise DeployError(f"Missing {ENV_PATH}")
    return dotenv_values(ENV_PATH)


# ---------- Commands ----------

def execute(command: list[str], timeout: float | None = None,
            extra_env: dict | None = None) -> subprocess.CompletedProcess:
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
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0", **(extra_env or {})},
    )


def capture(command: list[str], timeout: float | None = None) -> str:
    """Runs a query command and returns its output without logging it."""
    result = execute(command, timeout)
    if result.returncode != 0:
        raise DeployError(f"{' '.join(command)} failed: {result.stderr.strip()}")
    return result.stdout


def run(command: list[str], extra_env: dict | None = None):
    """Runs a deploy step and logs the command and its output."""
    log(f"$ {' '.join(command)}")
    result = execute(command, extra_env=extra_env)
    for output in (result.stdout, result.stderr):
        if output and output.strip():
            log(output.rstrip())
    if result.returncode != 0:
        raise DeployError(f"Command failed with exit code {result.returncode}: {' '.join(command)}")


def venv_python() -> Path | None:
    relative = "Scripts/python.exe" if sys.platform.startswith("win") else "bin/python"
    python = ROOT / ".venv" / relative
    return python if python.exists() else None


def python_executable() -> str:
    return str(venv_python() or sys.executable)


# ---------- Server restart ----------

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


def restart_server(command: list[str], cwd: Path, log_path: Path, port: int, env: dict) -> bool:
    """Replaces whatever listens on the port. False if the new server does not listen."""
    stop_listener(port)
    return start_server(command, cwd, log_path, port, env)


def check_restarted(failed_ports: list[int]):
    if failed_ports:
        raise DeployError(f"Not listening after the restart: port(s) {failed_ports}")


# ---------- Entry points ----------

def run_logged(title: str, step) -> int:
    """Runs a step and logs its outcome. A step returns False if the user stopped it."""
    try:
        log(f"{title} started.")
        log("Stopped by the user." if step() is False else "Done.")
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


def start(script: str, main):
    """Exits with main(arguments), after switching to the .venv interpreter if there is one."""
    argv = sys.argv[1:]
    python = venv_python()
    if python is not None and Path(sys.prefix).resolve() != (ROOT / ".venv").resolve():
        # stdin passed on explicitly: without it Windows can give the child of a detached process a new console.
        sys.exit(subprocess.call([str(python), str(Path(script).resolve()), *argv], stdin=sys.stdin))
    sys.exit(main(argv))


def start_step(script: str, description: str, title: str, step):
    """Entry point of a step script without arguments."""
    def main(argv: list[str]) -> int:
        argparse.ArgumentParser(description=description).parse_args(argv)
        return run_logged(title, step)

    start(script, main)
