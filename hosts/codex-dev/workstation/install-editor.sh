#!/usr/bin/env bash
# Root in VM116: pinned official editor; existing installations are left alone.
set -Eeuo pipefail
[[ "$EUID" -eq 0 && "$(dpkg --print-architecture)" == amd64 ]] || {
  echo 'Run as root inside the amd64 development VM' >&2; exit 1;
}
version=1.149.0-1796167719
digest=8a0c1d93050d34d35efee5814ac69b55f14ff175f5f05ebfde448850b0f3ad72
current="$(dpkg-query -W -f='${db:Status-Status} ${Version}' code 2>/dev/null || true)"
case "$current" in
  installed\ *)
    echo "Preserving installed VS Code ${current#installed }; upgrades are a separate operation."
    exit 0 ;;
  ''|not-installed\ *|config-files\ *) ;;
  *) echo 'VS Code has an incomplete package state; inspect before repairing it.' >&2; exit 1 ;;
esac
if [[ -e /usr/local/bin/code || -L /usr/local/bin/code ]]; then
  echo 'Preserve the existing /usr/local/bin/code launcher; inspect it before package installation.' >&2
  exit 1
fi
cache=/var/cache/codex-editor
install -d -m 0755 "$cache"
package="$cache/code_${version}_amd64.deb"
retained="/workspace/tools/vscode-downloads/code_${version}_amd64.deb"
if [[ ! -f "$package" ]]; then
  if [[ -f "$retained" ]]; then
    install -m 0644 "$retained" "$package"
  else
    curl --fail --location --proto '=https' --tlsv1.2 --silent --show-error \
      'https://vscode.download.prss.microsoft.com/dbazure/download/stable/fd90a6deb021003d28f232fd2199a70348aa3d28/code_1.149.0-1796167719_amd64.deb' \
      -o "$package"
  fi
fi
printf '%s  %s\n' "$digest" "$package" | sha256sum --check --status
# Keep updates manual and do not claim the global copilot command.
printf '%s\n' 'code code/add-microsoft-repo boolean false' \
  'code code/add-copilot-command boolean false' | debconf-set-selections
DEBIAN_FRONTEND=noninteractive apt-get install --no-install-recommends -y "$package"
