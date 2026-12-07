"""Builds the frontend and reloads nginx, which serves dist/ (Linux server)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # main/src

from shared.common import check_restarted, port_sockets, run, start_step

FRONTEND_PORT = 443


def restart() -> bool:
    """Whether nginx listens after the reload."""
    # build-only: the type check also checks archived projects, which do not compile.
    run(["npm", "run", "build-only"])
    run(["systemctl", "reload", "nginx"])
    return bool(port_sockets(FRONTEND_PORT))


def restart_step():
    check_restarted([] if restart() else [FRONTEND_PORT])


if __name__ == "__main__":
    start_step(__file__, __doc__, "Frontend restart", restart_step)
