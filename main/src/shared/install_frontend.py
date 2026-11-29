"""Installs the npm packages."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # main/src

from shared.common import run, start_step


def install():
    run(["npm", "install", "--no-save"])


if __name__ == "__main__":
    start_step(__file__, __doc__, "Frontend installation", install)
