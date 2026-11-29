"""Restarts the backend (Linux server)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # main/src

from shared.common import (SRC_DIR, check_restarted, python_executable, restart_server, server_environment,
                           start_step)

BACKEND_PORT = 5174


def restart() -> bool:
    """Whether the new backend listens."""
    return restart_server([python_executable(), "-m", "backend"], SRC_DIR, SRC_DIR / "output.log",
                          BACKEND_PORT, server_environment())


def restart_step():
    check_restarted([] if restart() else [BACKEND_PORT])


if __name__ == "__main__":
    start_step(__file__, __doc__, "Backend restart", restart_step)
