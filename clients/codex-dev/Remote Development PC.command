#!/usr/bin/env bash
# Finder entry point; all connection behavior stays in the maintained launcher.
set -Eeuo pipefail
exec bash "$(cd -- "$(dirname -- "$0")" && pwd)/open-desktop.sh" "$@"
