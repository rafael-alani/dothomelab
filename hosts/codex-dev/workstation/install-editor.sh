#!/usr/bin/env bash
# Root in VM116: pinned official editor; existing installations are left alone.
set -Eeuo pipefail

check_launcher() {
  local launcher_source="$1" launcher_target="$2"
  if [[ -e "$launcher_target" || -L "$launcher_target" ]]; then
    if [[ -L "$launcher_target" || ! -f "$launcher_target" || ! -O "$launcher_target" ]] ||
        ! cmp -s "$launcher_source" "$launcher_target"; then
      echo "Preserve the unrelated launcher: $launcher_target" >&2
      return 1
    fi
  fi
}

install_editor() {
  local launcher_source="$1" launcher_target="$2"
  local version=1.149.0-1796167719
  local digest=8a0c1d93050d34d35efee5814ac69b55f14ff175f5f05ebfde448850b0f3ad72
  local current cache package retained
  [[ -f "$launcher_source" && ! -L "$launcher_source" ]] || {
    echo 'Expected the tracked editor.sh launcher beside this installer' >&2; return 1;
  }
  check_launcher "$launcher_source" "$launcher_target"
  current="$(dpkg-query -W -f='${db:Status-Status} ${Version}' code 2>/dev/null || true)"
  case "$current" in
    installed\ *)
      echo "Preserving installed VS Code ${current#installed }; upgrades are a separate operation." ;;
    ''|not-installed\ *|config-files\ *)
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
      DEBIAN_FRONTEND=noninteractive apt-get install --no-install-recommends -y "$package" ;;
    *) echo 'VS Code has an incomplete package state; inspect before repairing it.' >&2; return 1 ;;
  esac
  # Microsoft's postinst removes /usr/local/bin/code; restore only our known wrapper.
  check_launcher "$launcher_source" "$launcher_target"
  if [[ ! -e "$launcher_target" ]]; then
    install -m 0755 "$launcher_source" "$launcher_target"
  fi
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  [[ "$EUID" -eq 0 && "$(dpkg --print-architecture)" == amd64 ]] || {
    echo 'Run as root inside the amd64 development VM' >&2; exit 1;
  }
  install_editor "$(cd -- "$(dirname -- "$0")" && pwd)/editor.sh" /usr/local/bin/code
fi
