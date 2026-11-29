"""Installs the Python packages of requirements.txt."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # main/src

from shared.common import python_executable, run, start_step


def install():
    run([python_executable(), "-m", "pip", "install", "-r", "requirements.txt"])


if __name__ == "__main__":
    start_step(__file__, __doc__, "Backend installation", install)
