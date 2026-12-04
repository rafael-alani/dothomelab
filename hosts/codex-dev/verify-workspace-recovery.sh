#!/usr/bin/env bash
# PVE: recover two non-secret source files without touching live VM state.
set -Eeuo pipefail
umask 077
[[ "$EUID" -eq 0 && -d /etc/pve ]] || { echo 'Run on PVE as root' >&2; exit 1; }
# This is the root-owned backup configuration, not Compose dotenv.
source /etc/dothomelab/pbs-appdata.conf
export PBS_REPOSITORY PBS_FINGERPRINT PBS_PASSWORD_FILE
snapshot=$(proxmox-backup-client snapshot list --output-format json | python3 -c '
import datetime,json,sys
rows=[x for x in json.load(sys.stdin) if x.get("backup-id")=="afa-appdata" and x.get("backup-type")=="host"]
latest=max(rows,key=lambda x:x["backup-time"])
print("host/afa-appdata/"+datetime.datetime.fromtimestamp(latest["backup-time"],datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
')
parent=$(mktemp -d /var/tmp/codex-dev-recovery-XXXXXXXX)
target="$parent/restored"
files=(codex-dev/workspace/repos/linkedin-connect/package.json codex-dev/workspace/repos/linkedin-connect/README.md)
{
  for file in "${files[@]}"; do printf 'select /%s\n' "$file"; done
  printf 'restore-selected %s\nexit\n' "$target"
} | proxmox-backup-client catalog shell "$snapshot" appdata.pxar --keyfile "$PBS_KEY_FILE"
for file in "${files[@]}"; do
  [[ -f "$target/$file" && ! -L "$target/$file" ]] || { echo "Missing restored file: $file" >&2; exit 1; }
  cmp -- "$target/$file" "/srv/appdata/docker/$file"
  [[ "$(stat -c '%u:%g:%a' "$target/$file")" == "$(stat -c '%u:%g:%a' "/srv/appdata/docker/$file")" ]]
  sha256sum "$target/$file"
done
printf 'Snapshot: %s\nRetained evidence: %s\nTwo source files match live bytes and UID/GID/mode. This is not a VM, account or browser-profile recovery test.\n' "$snapshot" "$parent"
