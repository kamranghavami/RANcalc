#!/usr/bin/env bash
set -eu

cd -- "$(dirname -- "$0")"
exec bash tools/build_linux_portable.sh
