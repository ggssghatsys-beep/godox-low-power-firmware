#!/bin/sh
set -eu
script=$1
shift
exec "${PYTHON:-python3}" -B "$(dirname "$0")/$script" "$@"
