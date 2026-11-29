"""Updates the checked out main branch from origin."""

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
    run(["git", "merge", "--ff-only", f"{REMOTE}/{BRANCH}"])


def get_code():
    fetch()
    update()


if __name__ == "__main__":
    start_step(__file__, __doc__, "Code update", get_code)
