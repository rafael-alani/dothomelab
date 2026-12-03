#!/usr/bin/env bash
# Root in VM116: official package, pinned recovery input, normal apt dependencies.
set -Eeuo pipefail
[[ "$EUID" -eq 0 && "$(dpkg --print-architecture)" == amd64 ]] || {
  echo 'Run as root inside the amd64 development VM' >&2; exit 1;
}
version=26.1123.101703
digest=96e9fe1a07d7d818fba7fd01645a5ff8ec4a9bc717cb72028cdf586d98ffa731
current="$(dpkg-query -W -f='${Version}' chatgpt 2>/dev/null || true)"
if [[ -n "$current" ]]; then
  echo "Preserving installed ChatGPT package $current; upgrades are a separate operation."
  exit 0
fi
cache=/var/cache/codex-desktop
install -d -m 0755 "$cache"
package="$cache/chatgpt_${version}_amd64.deb"
retained="/workspace/tools/chatgpt-downloads/chatgpt_${version}_amd64.deb"
if [[ ! -f "$package" ]]; then
  if [[ -f "$retained" ]]; then
    install -m 0644 "$retained" "$package"
  else
    curl --fail --location --proto '=https' --tlsv1.2 --silent --show-error \
      "https://persistent.oaistatic.com/codex-app-prod/linux/deb/pool/main/c/chatgpt/chatgpt_${version}_amd64.deb" \
      -o "$package"
  fi
fi
printf '%s  %s\n' "$digest" "$package" | sha256sum --check --status
DEBIAN_FRONTEND=noninteractive apt-get install -y "$package"
