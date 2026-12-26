#!/bin/bash
# Non-interactive VM116 installation. Only the initial password comes through stdin.
set -euo pipefail
cd "$(dirname "$0")"
base=/opt/hermes-116
data=/workspace/hermes116
test "$(findmnt -rn -o SOURCE /workspace)" = codex-workspace
test "$(findmnt -rn -o FSTYPE /workspace)" = virtiofs
test ! -L "$data"
test ! -L "$base"
if [[ ! -x "$base/agy" ]]; then
    archive=/workspace/.hermes-1.6.4.tar.gz
    if [[ ! -f "$archive" ]]; then
        archive="$base/agy-1.6.4.tar.gz"
        curl -fsSL --retry 2 -o "$archive" --max-time 1200 \
            'https://storage.googleapis.com/antigravity-public/antigravity-cli/1.6.4-4620199824064512/linux-x64/cli_linux_x64.tar.gz'
    fi
    printf '%s  %s\n' ec5844c3130cd78b9ccdb10ec9bf6f6ec960933b4cc3efe7c23c6a80b4635591d2a4b3cc9d8e25c5afe0b60adddca3452cbea67112bade42f09240ad5e1d3272 "$archive" | sha512sum -c - >/dev/null
    tar -xOzf "$archive" antigravity >"$base/agy.new"
    chmod 755 "$base/agy.new"
    mv "$base/agy.new" "$base/agy"
fi
"$base/agy" --version
test -s "$base/tls/client-ca.pem"
if [[ ! -e "$data" ]]; then
    install -d -o 10000 -g 10000 -m 700 "$data"
fi
test "$(stat -c '%u:%a' "$data")" = 10000:700
if [[ ! -e "$base/tls/server.key" ]]; then
    umask 077
    openssl req -new -x509 -newkey rsa:3072 -nodes -days 730 -subj '/CN=hermes116.internal' \
        -addext 'subjectAltName=DNS:hermes116.internal' -addext 'extendedKeyUsage=serverAuth' \
        -keyout "$base/tls/server.key" -out "$base/tls/server.pem" 2>/dev/null
fi
openssl x509 -in "$base/tls/server.pem" -checkend 604800 -noout >/dev/null
umask 022
printf 'd /run/hermes116 0755 root root -\n' >/etc/tmpfiles.d/hermes116.conf
systemd-tmpfiles --create /etc/tmpfiles.d/hermes116.conf
docker compose config --quiet
# Derive the scoped patch from the exact image. Never read a previous overlay.
image=$(docker compose config --images hermes)
[[ "$image" == nousresearch/hermes-agent@sha256:* ]]
docker run --rm --network none --read-only --entrypoint cat "$image" /opt/hermes/cron/scheduler.py |
    python3 -B research/scheduler_overlay.py
if [[ ${1:-} == prepare ]]; then echo 'VM116 mount, TLS and Compose checks passed'; exit; fi
if [[ ! -f "$data/skills/gemini/SKILL.md" ]]; then
    install -d -o 10000 -g 10000 -m 700 "$data/skills" "$data/skills/gemini"
    install -o 10000 -g 10000 -m 600 gemini.md "$data/skills/gemini/SKILL.md"
fi
if [[ ! -f "$data/config.yaml" ]]; then
    install -o 10000 -g 10000 -m 600 config.yaml "$data/config.yaml"
    install -o 10000 -g 10000 -m 700 -d "$data/work" "$data/.gemini" "$data/.gemini/antigravity-cli"
    install -o 10000 -g 10000 -m 600 /dev/null "$data/.gemini/antigravity-cli/settings.json"
    printf '%s\n' '{"useG1Credits":false}' >"$data/.gemini/antigravity-cli/settings.json"
fi
# Never rotate or overwrite an existing account as part of a redeployment.
if ! grep -q '^  basic_auth:' "$data/config.yaml"; then
    docker compose run -T --rm --no-deps --user hermes -e HOME=/opt/data \
        --entrypoint /opt/hermes/.venv/bin/hermes hermes webapp password --username rafael --password-stdin >/dev/null
fi
grep -q '^  basic_auth:' "$data/config.yaml"
docker compose config --quiet
docker compose up -d --wait --wait-timeout 170 hermes
docker exec -u hermes -e HOME=/opt/data hermes116 python3 -c '
import urllib.request,json
doc=json.load(urllib.request.urlopen("http://127.0.0.1:9120/api/status",timeout=8))
assert doc.get("auth_required") is True and "basic" in doc.get("auth_providers", [])
print("Webapp authentication gate active")'
docker compose config --quiet
docker compose up -d --wait --wait-timeout 120
docker exec hermes116-tls nginx -t
