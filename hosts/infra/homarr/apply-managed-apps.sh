#!/usr/bin/env bash
set -Eeuo pipefail

readonly script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
source "$script_dir/../../apps/paperless-gpt/policy.sh"
validate_paperless_gpt_flag
managed_count=27
if paperless_gpt_enabled; then managed_count=28; fi
readonly homarr_root="/srv/appdata/docker/homarr"
readonly database="$homarr_root/db/db.sqlite"
readonly backup="$homarr_root/db.sqlite.pre-managed-$(date -u +%Y%m%dT%H%M%S).$$"
readonly lock="/run/lock/dothomelab-homarr-apps.lock"
readonly mode="${1:-all}"
[[ "$#" -le 1 && ( "$mode" == "all" || "$mode" == "--production-only" || "$mode" == "--codex-only" ) ]] || {
  echo "Usage: $0 [--production-only|--codex-only]" >&2
  exit 2
}

[[ -s "$database" ]] || {
  echo "Homarr database is missing: $database" >&2
  exit 1
}
[[ "$(docker inspect --format '{{.State.Status}}' homarr)" == "running" ]] || {
  echo "Homarr container is not running" >&2
  exit 1
}

exec 9>"$lock"
flock -n 9 || {
  echo "Another Homarr reconciliation is already running" >&2
  exit 1
}

integrity="$(sqlite3 -readonly "$database" 'PRAGMA integrity_check;')"
[[ "$integrity" == "ok" ]] || {
  echo "Homarr database integrity is $integrity before reconciliation" >&2
  exit 1
}

if [[ ! -s "$backup" ]]; then
  sqlite3 -readonly "$database" ".backup '$backup'"
  chmod 0600 "$backup"
fi

restart_pending=1
restart_homarr() {
  if ((restart_pending)); then
    docker start homarr >/dev/null 2>&1 || true
  fi
}
trap restart_homarr EXIT INT TERM

docker stop --time 30 homarr >/dev/null
if [[ "$mode" == "all" ]]; then
  sqlite3 -bail -cmd '.timeout 30000' "$database" <"$script_dir/retire-readarr.sql"
  sqlite3 -bail -cmd '.timeout 30000' "$database" <"$script_dir/reconcile-managed-apps.sql"
  if ! paperless_gpt_enabled; then
    sqlite3 -bail -cmd '.timeout 30000' "$database" <"$script_dir/disable-paperless-gpt.sql"
  fi
fi
if [[ "$mode" != "--codex-only" ]]; then
  sqlite3 -bail -cmd '.timeout 30000' "$database" <"$script_dir/reconcile-production.sql"
fi
if [[ "$mode" != "--production-only" ]]; then
  sqlite3 -bail -cmd '.timeout 30000' "$database" <"$script_dir/reconcile-codex.sql"
fi

integrity="$(sqlite3 -readonly "$database" 'PRAGMA integrity_check;')"
[[ "$integrity" == "ok" ]] || {
  echo "Homarr database integrity is $integrity after reconciliation" >&2
  exit 1
}

docker start homarr >/dev/null
restart_pending=0
trap - EXIT INT TERM

deadline=$((SECONDS + 180))
while ((SECONDS < deadline)); do
  health="$(
    docker inspect --format \
      '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' \
      homarr 2>/dev/null || true
  )"
  [[ "$health" == "healthy" ]] && break
  [[ "$health" == "unhealthy" ]] && {
    docker logs --tail 50 homarr >&2
    echo "Homarr became unhealthy after managed app reconciliation" >&2
    exit 1
  }
  sleep 5
done
[[ "$health" == "healthy" ]] || {
  echo "Homarr did not become healthy after managed app reconciliation" >&2
  exit 1
}

if [[ "$mode" != "--production-only" ]]; then
  codex="$(sqlite3 -readonly "$database" "
    SELECT count(*) FROM item_layout il JOIN item i ON i.id=il.item_id
    JOIN board b ON b.id=i.board_id JOIN app a ON a.id=json_extract(i.options,'$.json.appId')
    WHERE i.id='dhlcodexdesktopitem001' AND b.name='Admin' AND b.is_public=0
      AND a.href='http://127.0.0.1:6080/vnc.html?autoconnect=1&resize=remote'
      AND json_extract(i.options,'$.json.pingEnabled')=0;
  ")"
  expected="$(sqlite3 -readonly "$database" "SELECT count(*) FROM layout JOIN board ON board.id=layout.board_id WHERE board.name='Admin' AND board.is_public=0;")"
  [[ "$codex" -gt 0 && "$codex" == "$expected" ]] || { echo 'Codex desktop tile verification failed' >&2; exit 1; }
fi
if [[ "$mode" == "--codex-only" ]]; then
  echo "Private Codex desktop tile verified; SQLite rollback retained at $backup"
  exit 0
fi
production="$(sqlite3 -readonly "$database" "
  SELECT count(*) FROM item_layout il
  JOIN item i ON i.id=il.item_id JOIN board b ON b.id=i.board_id
  JOIN app a ON a.id=json_extract(i.options,'$.json.appId')
  WHERE b.id='dhlproductionboard00001' AND b.name='Production' AND b.is_public=0
    AND i.id='dhlproductionblogitem01' AND a.href='https://rafael.ink';
")"
[[ "$production" == "3" ]] || { echo 'Production board verification failed' >&2; exit 1; }
if [[ "$mode" == "--production-only" ]]; then
  echo "Production board verified; pre-change SQLite backup retained at $backup"
  exit 0
fi

read -r \
  apps \
  items \
  layouts \
  expected_layouts \
  retired_apps \
  retired_items \
  retired_layouts < <(
  sqlite3 -readonly -separator ' ' "$database" "
    SELECT
      (SELECT count(*) FROM app
       WHERE id IN (
         'dhlpaperlessngxapp000001',
         'dhlpaperlessgptapp000001',
         'dhlprometheusapp000001',
         'dhllokiapp000000000001',
         'dhlimmichframeapp0000001',
         'dhlwizarrapp000000000001',
         'dhlbarassistantapp000001',
         'dhlytdlpwebuiapp00000010',
         'dhlsnapotterapp000000001',
         'dhlstirlingpdfapp0000001',
         'dhlslskdapp0000000000001',
         'dhlaurralapp000000000001',
         'dhlaudiobookshelfapp0001',
         'dhlkavitaapp000000000001',
         'dhln8napp000000000000001',
         'dhlpulseapp000000000001',
         'dhlgrafanaapp000000000001',
         'dhlumamiapp000000000001',
         'dhlsyncthingapp000000001',
         'dhlshelfarrapp00000000001',
         'dhllistenarrapp000000001',
         'dhlcleanuparrapp000000001',
         'dhlsortarrapp000000000001',
         'dhlbookorbitapp000000001',
         'dhlgrimmoryapp000000001',
         'dhlstorytellerapp000001',
         'dhlpinepodsapp0000000000',
         'dhlnavidromeapp000000001'
       )),
      (SELECT count(*) FROM item
       WHERE id IN (
         'dhlpaperlessngxitemdash1',
         'dhlpaperlessgptitemdash1',
         'dhlpaperlessngxitemadm01',
         'dhlpaperlessgptitemadm01',
         'dhlpaperlessngxitemdef01',
         'dhlpaperlessgptitemdef01',
         'dhlprometheusitemdash1',
         'dhllokiitemdashboard001',
         'dhlprometheusitemadm01',
         'dhllokiitemadmin000001',
         'dhlprometheusitemdef01',
         'dhllokiitemdefault0001',
         'dhlimmichframeitemdash01',
         'dhlwizarritemdashboard01',
         'dhlimmichframeitemadm001',
         'dhlwizarritemadmin000001',
         'dhlimmichframeitemdef001',
         'dhlwizarritemdefault0001',
         'dhlbarassistantdash00001',
         'dhlbarassistantadmin0001',
         'dhlbarassistantdef000010',
         'dhlytdlpwebuidash0000010',
         'dhlytdlpwebuiadmin000010',
         'dhlytdlpwebuidef00000100',
         'dhlsnapotteritemdash0001',
         'dhlsnapotteritemadmin001',
         'dhlsnapotteritemdef00001',
         'dhlstirlingpdfitemdash01',
         'dhlstirlingpdfitemadmin1',
         'dhlstirlingpdfitemdef001',
         'dhlslskditemdashboard001',
         'dhlslskditemadmin0000001',
         'dhlslskditemdefault00001',
         'dhlaurralitemdashboard01',
         'dhlaurralitemadmin000001',
         'dhlaurralitemdefault0001',
         'dhlaudiobookitemdash0001',
         'dhlaudiobookitemadmin001',
         'dhlaudiobookitemdefault1',
         'dhlkavitaitemdash0000001',
         'dhlkavitaitemadmin000001',
         'dhlkavitaitemdefault0001',
         'dhln8nitemdashboard00001',
         'dhln8nitemadmin00000001',
         'dhln8nitemdefault0000001',
         'dhlpulseitemdashboard001',
         'dhlgrafanaitemdashboard001',
         'dhlumamiitemdashboard001',
         'dhlpulseitemadmin0000001',
         'dhlgrafanaitemadmin0000001',
         'dhlumamiitemadmin0000001',
         'dhlpulseitemdefault00001',
         'dhlgrafanaitemdefault00001',
         'dhlumamiitemdefault00001',
         'dhlsyncthingitemdash0001',
         'dhlsyncthingitemadmin001',
         'dhlsyncthingitemdef00001',
         'dhlshelfarritemdash00001',
         'dhlshelfarritemadmin0001',
         'dhlshelfarritemdef000001',
         'dhllistenarritemdash001',
         'dhllistenarritemadmin01',
         'dhllistenarritemdefault1',
         'dhlcleanuparritemdash001',
         'dhlcleanuparritemadmin01',
         'dhlcleanuparritemdef0001',
         'dhlsortarritemdashboard1',
         'dhlsortarritemadmin00001',
         'dhlsortarritemdefault001',
         'dhlbookorbititemdash0001',
         'dhlbookorbititemadmin001',
         'dhlbookorbititemdef00001',
         'dhlgrimmoryitemdash0001',
         'dhlgrimmoryitemadmin001',
         'dhlgrimmoryitemdef00001',
         'dhlstorytelleritemdash01',
         'dhlstorytelleritemadm001',
         'dhlstorytelleritemdef001',
         'dhlpinepodsitemdash00001',
         'dhlpinepodsitemadmin0001',
         'dhlpinepodsitemdefault01',
         'dhlnavidromeitemdash001',
         'dhlnavidromeitemadmin01',
         'dhlnavidromeitemdefault1'
       )),
      (SELECT count(*) FROM item_layout
       WHERE item_id IN (
         'dhlpaperlessngxitemdash1',
         'dhlpaperlessgptitemdash1',
         'dhlpaperlessngxitemadm01',
         'dhlpaperlessgptitemadm01',
         'dhlpaperlessngxitemdef01',
         'dhlpaperlessgptitemdef01',
         'dhlprometheusitemdash1',
         'dhllokiitemdashboard001',
         'dhlprometheusitemadm01',
         'dhllokiitemadmin000001',
         'dhlprometheusitemdef01',
         'dhllokiitemdefault0001',
         'dhlimmichframeitemdash01',
         'dhlwizarritemdashboard01',
         'dhlimmichframeitemadm001',
         'dhlwizarritemadmin000001',
         'dhlimmichframeitemdef001',
         'dhlwizarritemdefault0001',
         'dhlbarassistantdash00001',
         'dhlbarassistantadmin0001',
         'dhlbarassistantdef000010',
         'dhlytdlpwebuidash0000010',
         'dhlytdlpwebuiadmin000010',
         'dhlytdlpwebuidef00000100',
         'dhlsnapotteritemdash0001',
         'dhlsnapotteritemadmin001',
         'dhlsnapotteritemdef00001',
         'dhlstirlingpdfitemdash01',
         'dhlstirlingpdfitemadmin1',
         'dhlstirlingpdfitemdef001',
         'dhlslskditemdashboard001',
         'dhlslskditemadmin0000001',
         'dhlslskditemdefault00001',
         'dhlaurralitemdashboard01',
         'dhlaurralitemadmin000001',
         'dhlaurralitemdefault0001',
         'dhlaudiobookitemdash0001',
         'dhlaudiobookitemadmin001',
         'dhlaudiobookitemdefault1',
         'dhlkavitaitemdash0000001',
         'dhlkavitaitemadmin000001',
         'dhlkavitaitemdefault0001',
         'dhln8nitemdashboard00001',
         'dhln8nitemadmin00000001',
         'dhln8nitemdefault0000001',
         'dhlpulseitemdashboard001',
         'dhlgrafanaitemdashboard001',
         'dhlumamiitemdashboard001',
         'dhlpulseitemadmin0000001',
         'dhlgrafanaitemadmin0000001',
         'dhlumamiitemadmin0000001',
         'dhlpulseitemdefault00001',
         'dhlgrafanaitemdefault00001',
         'dhlumamiitemdefault00001',
         'dhlsyncthingitemdash0001',
         'dhlsyncthingitemadmin001',
         'dhlsyncthingitemdef00001',
         'dhlshelfarritemdash00001',
         'dhlshelfarritemadmin0001',
         'dhlshelfarritemdef000001',
         'dhllistenarritemdash001',
         'dhllistenarritemadmin01',
         'dhllistenarritemdefault1',
         'dhlcleanuparritemdash001',
         'dhlcleanuparritemadmin01',
         'dhlcleanuparritemdef0001',
         'dhlsortarritemdashboard1',
         'dhlsortarritemadmin00001',
         'dhlsortarritemdefault001',
         'dhlbookorbititemdash0001',
         'dhlbookorbititemadmin001',
         'dhlbookorbititemdef00001',
         'dhlgrimmoryitemdash0001',
         'dhlgrimmoryitemadmin001',
         'dhlgrimmoryitemdef00001',
         'dhlstorytelleritemdash01',
         'dhlstorytelleritemadm001',
         'dhlstorytelleritemdef001',
         'dhlpinepodsitemdash00001',
         'dhlpinepodsitemadmin0001',
         'dhlpinepodsitemdefault01',
         'dhlnavidromeitemdash001',
         'dhlnavidromeitemadmin01',
         'dhlnavidromeitemdefault1'
       )),
      $managed_count * (
        SELECT count(*)
        FROM layout
        JOIN board ON board.id = layout.board_id
        WHERE board.name IN ('dashboard', 'Admin', 'HomeAssistant')
      ),
      (SELECT count(*) FROM app
       WHERE id = 'dhldroppedneedleapp00001'),
      (SELECT count(*) FROM item
       WHERE id IN (
         'dhldroppedneedledash0001',
         'dhldroppedneedleadmin001',
         'dhldroppedneedledef00001'
       )),
      (SELECT count(*) FROM item_layout
       WHERE item_id IN (
         'dhldroppedneedledash0001',
         'dhldroppedneedleadmin001',
         'dhldroppedneedledef00001'
       ));
  "
)
[[ "$apps" == "$managed_count" &&
  "$items" == "$((managed_count * 3))" &&
  "$layouts" == "$expected_layouts" &&
  "$retired_apps" == "0" &&
  "$retired_items" == "0" &&
  "$retired_layouts" == "0" ]] || {
  echo "Homarr managed state is apps=$apps items=$items layouts=$layouts expected_layouts=$expected_layouts retired_apps=$retired_apps retired_items=$retired_items retired_layouts=$retired_layouts" >&2
  exit 1
}

echo "Homarr managed tiles reconciled; pre-change SQLite backup retained at $backup"
