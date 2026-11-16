#!/usr/bin/env bash
# Build the private svn-obskit wheel into vendor/ so Docker images can install it without GitHub
# credentials inside the build. Uses whatever git credentials this machine already has.
#   GIT=git.exe scripts/fetch-obskit-wheel.sh     # WSL using the Windows credential manager
set -euo pipefail
TAG="${OBSKIT_TAG:-v0.2.0}"
GIT="${GIT:-git}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$ROOT/vendor/.obskit-src"
rm -rf "$SRC"
( cd "$ROOT/vendor" && "$GIT" clone --quiet --depth 1 --branch "$TAG" https://github.com/svnviet/observability-sdk.git .obskit-src )
rm -f "$ROOT"/vendor/svn_obskit-*.whl
python3 -m pip wheel --quiet --no-deps --wheel-dir "$ROOT/vendor" "$SRC"
rm -rf "$SRC"
ls "$ROOT"/vendor/svn_obskit-*.whl
