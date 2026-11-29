"""
Deploy script: runs the step scripts next to it.

    python main/src/shared/deploy.py                           choose the pending migrations
    python main/src/shared/deploy.py --migrations [NAME ...]   apply exactly these (no name: none)

Windows / Mac: migrations only.
Linux (server): get_code, install_backend, install_frontend, migrate, restart_backend,
restart_frontend. The first failing step stops the run; there is no rollback.
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # main/src

from shared import get_code, install_backend, install_frontend, migrate, restart_backend, restart_frontend
from shared.common import check_restarted, is_server, run_logged, start

SCRIPT_PATH = Path(__file__).resolve()

# Lets the HTTP response of the deploy request leave before the backend is stopped.
RESPONSE_DELAY_SECONDS = 3


def restart_servers():
    time.sleep(RESPONSE_DELAY_SECONDS)
    failed_ports = []
    # A server that does not come up must not keep the other one from being restarted.
    if not restart_backend.restart():
        failed_ports.append(restart_backend.BACKEND_PORT)
    if not restart_frontend.restart():
        failed_ports.append(restart_frontend.FRONTEND_PORT)
    check_restarted(failed_ports)


def deploy(names: list[str] | None) -> bool:
    """names=None asks the user. Returns False if the user stopped."""
    server = is_server()
    if server:
        get_code.fetch()
    # Asked before anything changes, so that "stop" leaves the server untouched.
    if names is None:
        available = migrate.remote_migrations() if server else migrate.folder_migrations()
        names = migrate.select_migrations(migrate.pending_migrations(available))
        if names is None:
            return False
    if server:
        get_code.update()
        install_backend.install()
        install_frontend.install()
    migrate.apply_migrations(names)
    if server:
        restart_servers()
    return True


def main(argv: list[str]) -> int:
    names = migrate.parse_migrations(argv, "Apply database migrations; on the server also deploy.")
    return run_logged("Deploy" if is_server() else "Database migration", lambda: deploy(names))


if __name__ == "__main__":
    start(__file__, main)
