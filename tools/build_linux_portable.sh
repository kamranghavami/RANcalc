#!/usr/bin/env bash
# Build the Linux standalone executable using a portable CPython interpreter
# (python-build-standalone) instead of the WSL distro's system Python, so the
# resulting binary links against an old/compatible glibc baseline instead of
# requiring whatever brand-new glibc the WSL distro itself ships.
#
# Run from WSL (or any Linux shell) with this repo checked out / mounted.
set -euo pipefail

# Use only the portable interpreter, the build venv and this repo. Inherited
# PYTHONPATH entries are searched before both, so PyInstaller could bundle
# unrelated modules from them.
unset PYTHONPATH

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ $(uname -s) != Linux || $(uname -m) != x86_64 ]]; then
    echo "This build requires x86_64 Linux (native or WSL)." >&2
    exit 1
fi

PORTABLE_PY="$HOME/portable-cpython-3.12/bin/python3"
VENV_DIR="$HOME/nr-channel-build-portable/.venv"
PORTABLE_URL="https://github.com/astral-sh/python-build-standalone/releases/download/20261201/cpython-3.12.16%2B20261201-x86_64-unknown-linux-gnu-install_only.tar.gz"

if [ ! -x "$PORTABLE_PY" ]; then
    if command -v curl >/dev/null; then
        download=(curl -fL -o)
    elif command -v wget >/dev/null; then
        download=(wget -O)
    else
        echo "Downloading portable CPython requires curl or wget. On Debian/Ubuntu, run: sudo apt install curl" >&2
        exit 1
    fi

    echo "Portable CPython not found; downloading it to ~/portable-cpython-3.12 ..."
    archive=$(mktemp)
    trap 'rm -f -- "$archive"' EXIT
    "${download[@]}" "$archive" "$PORTABLE_URL"
    mkdir -p "$HOME/portable-cpython-3.12"
    tar -xzf "$archive" -C "$HOME/portable-cpython-3.12" --strip-components=1
    rm -f -- "$archive"
    trap - EXIT
fi

if [ ! -x "$PORTABLE_PY" ]; then
    echo "Portable CPython could not be installed at $PORTABLE_PY" >&2
    exit 1
fi

if [ ! -d "$VENV_DIR" ]; then
    "$PORTABLE_PY" -m venv "$VENV_DIR"
fi

"$VENV_DIR/bin/python" -m pip install --quiet --upgrade pip
"$VENV_DIR/bin/python" -m pip install --quiet -r "$REPO_DIR/requirements.txt" -r "$REPO_DIR/requirements-dev.txt"

cd "$REPO_DIR"
"$VENV_DIR/bin/python" -m PyInstaller ran_calc.spec --noconfirm --distpath dist --workpath build/linux

echo "Build complete: $REPO_DIR/dist/RanCalc"
