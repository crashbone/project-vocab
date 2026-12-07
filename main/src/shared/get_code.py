"""Resets the checked out main branch to origin (force pushes included)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # main/src

from shared.common import BRANCH, REMOTE, capture, run, start_step

GIT_TIMEOUT_SECONDS = 60


def fetch_remote():
    capture(["git", "fetch", REMOTE], timeout=GIT_TIMEOUT_SECONDS)


def fetch():
    run(["git", "fetch", REMOTE])


def update():
    run(["git", "checkout", BRANCH])
    # Hard reset instead of a fast-forward: also follows a force-pushed main. Local server changes are discarded.
    run(["git", "reset", "--hard", f"{REMOTE}/{BRANCH}"])


def get_code():
    fetch()
    update()


if __name__ == "__main__":
    start_step(__file__, __doc__, "Code update", get_code)
