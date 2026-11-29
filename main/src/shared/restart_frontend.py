"""Restarts the frontend (Linux server)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # main/src

from shared.common import ROOT, check_restarted, restart_server, server_environment, start_step

FRONTEND_PORT = 443
FRONTEND_NODE_OPTIONS = "--max-old-space-size=3072"


def restart() -> bool:
    """Whether the new frontend listens."""
    env = {**server_environment(), "NODE_OPTIONS": FRONTEND_NODE_OPTIONS}
    return restart_server(["npm", "run", "dev"], ROOT, ROOT / "output.log", FRONTEND_PORT, env)


def restart_step():
    check_restarted([] if restart() else [FRONTEND_PORT])


if __name__ == "__main__":
    start_step(__file__, __doc__, "Frontend restart", restart_step)
