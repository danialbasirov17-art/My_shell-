#!/bin/sh
set -eu

if [ "$#" -ne 1 ]; then
  echo "usage: $0 path-to-mysh" >&2
  exit 2
fi

python3 "$(dirname "$0")/test_shell.py" "$1"
