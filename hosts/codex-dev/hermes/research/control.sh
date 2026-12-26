#!/bin/bash
set -euo pipefail
if [[ "$(id -un)" != hermes || ( "${1:-}" == start && ! -t 0 ) ]]; then
    echo 'Use the authenticated Hermes terminal.'
    exit 1
fi
cd /opt/hermes
exec env -i HOME=/opt/data HERMES_HOME=/opt/data/profiles/researcher \
    PYTHONPATH=/opt/hermes:/opt/homelab TZ=Europe/Amsterdam \
    PATH=/opt/hermes/.venv/bin:/usr/local/bin:/usr/bin:/bin \
    /opt/hermes/.venv/bin/python -B -m research.demand "$@"
