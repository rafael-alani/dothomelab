#!/usr/bin/env bash
# Open the private VM desktop; closing the viewer leaves remote work running.
set -Eeuo pipefail
control_dir="${TMPDIR:-/tmp}/codex-dev-desktop-${UID}"
mkdir -p "$control_dir"
chmod 700 "$control_dir"
socket="$control_dir/ssh.sock"
if ! ssh -S "$socket" -O check codex-dev >/dev/null 2>&1; then
  ssh -M -S "$socket" -fnNT -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 \
    -L 127.0.0.1:6080:127.0.0.1:6080 codex-dev
fi
url='http://127.0.0.1:6080/vnc.html?autoconnect=1&resize=remote'
if [[ "${1:-}" == --no-open ]]; then
  printf '%s\n' "$url"
elif command -v open >/dev/null; then
  open "$url"
else
  xdg-open "$url"
fi
