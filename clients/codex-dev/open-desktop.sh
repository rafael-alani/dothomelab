#!/usr/bin/env bash
# Open the private VM desktop; closing the viewer leaves remote work running.
set -Eeuo pipefail
control_dir="${TMPDIR:-/tmp}/codex-dev-desktop-${UID}"
umask 077
if [[ -L "$control_dir" || ( -e "$control_dir" && ( ! -d "$control_dir" || ! -O "$control_dir" ) ) ]]; then
  echo "Refusing unexpected desktop control directory: $control_dir" >&2
  exit 1
fi
mkdir -p "$control_dir"
chmod 700 "$control_dir"
socket="$control_dir/ssh.sock"
if [[ "${1:-}" == --disconnect ]]; then
  ssh -S "$socket" -O exit codex-dev
  exit
fi
[[ "$#" -eq 0 || ( "$#" -eq 1 && "$1" == --no-open ) ]] || {
  echo 'Usage: open-desktop.sh [--no-open|--disconnect]' >&2
  exit 2
}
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
