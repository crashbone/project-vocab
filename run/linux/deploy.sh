#!/bin/sh
exec python3 "$(dirname "$0")/../../main/src/shared/deploy.py" "$@"
