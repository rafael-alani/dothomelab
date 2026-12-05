# PBS appdata backup

## Current status

Observed **2026-11-05**: the requested manual backup-only run successfully wrote
`host/afa-appdata/2026-11-05T04:02:54Z` (400,818,803,834 logical bytes), including
current application state and encrypted `recovery-env.conf`. No WUD handoff ran.
An actual recovered Immich checkpoint passed all 67 table counts, all nine
extension versions and the complete 868-file managed-original hash inventory.
The environment bytes and operator recovery-key copy also matched.

PBS verify-new completed **TASK OK at 07:24 CET**, with zero errors, and the
snapshot is **protected from retention**. After every selected recovery file and
the isolated database passed, the reader's traversal of unrelated content was
intentionally stopped to release its lock; this was not a full CLI restore.
The November 2 Proton cloud cycle also finished at 09:37 CET; the 12:15 CET
recheck confirmed all four dataset markers and healthy Immich 3.0.3. See the
[manual backup evidence](../../docs/evidence/2026-11-05-manual-update-backup.md)
for retained artifacts, recovery steps, current acceptance and coverage limits.

PBS runs in protected unprivileged CT113 with `vault/pbs_datastore` at
`/mnt/datastore/appdata`. The daily timer and its success-only WUD handoff remain
enabled. The July 24 recovery baseline separately verified restoration of the
Samba/Tailscale state, Infra/PBS account hashes and direct-recovery PBS key;
those checks are historical, not a claim that every current app has been restored.

The November 5 maintenance upgraded PBS to 4.2.9-1. The installer disables
the unlicensed enterprise Deb822 source before and after installation and uses
the configured non-subscription repository. Inside the PBS LXC, it masks the
ZFS mount/share/event services installed as dependencies: PVE owns the pools
and provides the datastore mount; the guest has no `/dev/zfs`.

## Scope

The only recurring backup source on the SSD is `rpool/appdata/docker`, mounted
at `/srv/appdata/docker`. LXC guest root disks are intentionally excluded. The
managed HAOS VM is represented by a separately created, fully verified VMA
recovery image under `home-assistant/vm`; protected native HA backups are under
`home-assistant/backups`. The production `/root/.env` is added as
`recovery-env.conf` whenever it exists and is non-empty.

The PBS datastore is the dedicated HDD dataset `vault/pbs_datastore`, bind-mounted into the PBS LXC at `/mnt/datastore/appdata`. `/vault/shared` is not copied into PBS because it already lives on the same HDD pool.

This is a host-local recovery design, not full off-site protection. Loss of
the `vault` pool would remove both `/vault/shared` and the PBS datastore.

## Backup mechanics

The daily systemd timer:

1. runs executable hooks under `/etc/dothomelab/backup-pre.d`;
2. briefly cgroup-freezes the configured appdata-writing LXCs without checkpointing or stopping them;
3. flushes pending writes and snapshots `rpool/appdata/docker`;
4. immediately resumes the LXCs and runs post hooks;
5. sends encrypted `appdata.pxar` and optional `recovery-env.conf` archives to PBS;
6. destroys only its own temporary ZFS snapshot.

Database migrations can add logical dump scripts to `backup-pre.d` and cleanup
scripts to `backup-post.d`. VM116's optional
[`80-codex-dev-database` hook](../../hosts/codex-dev/README.md#skill-circuits-database-recovery)
creates a private logical copy of its named Skill Circuits development database;
the VM is not included in LXC freezing. Its enrollment and isolated restore
acceptance are separate from the five-LXC bootstrap. Neither hook directory
contained a hook during the
initial 2026-07-24 audit. The declared Paperless deployment installs
`20-paperless-database`, which creates portable `latest` and `previous`
PostgreSQL dumps before every snapshot. The declared SnapOtter deployment
likewise installs `30-snapotter-database`, with portable dumps and a retained
isolated PostgreSQL 17 restore-test path. BookOrbit installs
`40-bookorbit-database`, producing a custom-format PostgreSQL/pgvector dump,
role dump, extension inventory, and application counts before the appdata
snapshot. Its isolated `pgvector/pgvector:pg18` restore test compares those
counts without copying the live data directory. Grimmory installs
`45-grimmory-database`, producing compressed MariaDB SQL plus exact per-table
counts before the appdata snapshot; its isolated MariaDB 11.8.9 restore path
compares those counts without copying the live data directory. Storyteller installs
`50-storyteller-database`, which uses SQLite's online backup API through a
read-only connection, checks integrity and application-table counts, and
retains latest/previous copies plus hashes in appdata. Listenarr installs
`55-listenarr-database`, which uses the same SQLite online-backup boundary,
checks integrity and key application-table counts, and retains latest/previous
copies plus hashes in appdata. PinePods installs
`60-pinepods-database`, which creates a PostgreSQL 18 custom-format dump, role
dump, schema-object counts, database metadata, and hashes under canonical
appdata. Its isolated restore path compares those counts before and after
starting a private restored application copy. Other recurring databases
continue to rely on the brief freeze plus filesystem snapshot, while retained
Immich logical dumps remain migration artifacts. A failed backup is not successful
merely because the ZFS snapshot was created; the PBS client must finish
successfully.

The declared [blog observability deployment](../../hosts/staging/blog-observability/README.md)
adds `70-blog-umami-database`, running in CT110. It creates a PostgreSQL 17 custom-format Umami
dump in a new timestamped directory under
`/srv/appdata/docker/observability/backups`, checks its archive
table of contents with `pg_restore --list`, writes a checksum and advances the
`latest` link without deleting earlier dumps. This is archive validation, not
an isolated database restore or application recovery test. Umami's database,
Grafana/Alloy state, scoped runtime environment and dumps are canonical appdata;
their operator secrets also remain in PVE `/root/.env`. The guest journal spool
is replaceable runtime state and is not a guest-root backup input. No successful
hook execution or restore is established merely by this declared configuration.

The appdata job does not create a multi-gigabyte VM image every day. Run
`/usr/local/sbin/dothomelab-haos-backup` after accepted HAOS/Core migrations or
other material Home Assistant changes. It checks HA through the guest agent,
creates a snapshot-mode VMA in canonical appdata, performs full zstd and VMA
verification, writes a SHA-256 sidecar, and retains older images. Removing old
recovery images is a separate reviewed cleanup task. Daily PBS runs then
deduplicate and retain the resulting recovery image with normal appdata.

This is a scheduled backup system, not a per-change gate. Routine Compose,
proxy, dashboard, documentation, and stateless application changes must not
start an on-demand appdata job or wait for `verify-new`. Check the latest timer
result when backup coverage matters. Reserve manual runs for a task that
changes durable data or recovery secrets and genuinely needs a newer recovery
point than the latest scheduled snapshot.

## Backup-gated container updates

For an explicitly requested manual update checkpoint, run the installed backup
script in a separate transient unit without the scheduled service's `OnSuccess`
handoff. This captures the normal appdata, database hooks and recovery environment
while leaving update timing to the operator:

```bash
systemd-run --unit=dothomelab-manual-appdata-YYYYMMDDTHHMMSSZ \
  --property=Type=oneshot --property=TimeoutStartSec=6h \
  --property=Nice=10 --property=IOSchedulingClass=best-effort \
  --property=IOSchedulingPriority=7 /usr/local/sbin/dothomelab-appdata-backup
```

For current Immich, first run
`python3 hosts/apps/immich/checkpoint.py capture pre-update` in CT112 from the
intended Git revision. It creates a private timestamped checkpoint below
`/srv/appdata/docker/immich/backups`: custom-format dump, recovery roles, current
image IDs/digests/mounts, extension versions, counts from the same exported
PostgreSQL snapshot as the dump, and SHA-256 inventories for managed originals
(`upload`, `library`, `profile`). The v1-specific restore helper is historical.

After the manual PBS snapshot succeeds, wait for that snapshot's verification
and selectively restore its checkpoint and these original-media directories
into a new path below `immich/restore-tests`, preserving `immich/backups/...`
and `immich/upload/...`. Run `checkpoint.py test <restored-checkpoint-directory>`
there. It checks exact original-file inventory and hashes, restores the dump into
the recorded immutable database image on `--network none`, explicitly preserves
the captured pgvector version (image defaults can be newer), and compares every
table count and extension version. No production database is replaced. Successful
test containers are removed; failed ones are stopped and retained. Restored files,
test database data and evidence remain named recovery artifacts until separately
authorized cleanup. Production roles are retained privately for recovery, but
their passwords are not installed in the isolated trust-authenticated test.
The repository retains the [official pgvector 0.8.0 SQL definition](../../hosts/apps/immich/restore-assets/SOURCE.md)
because the live binary image lacks that older creation script. The helper
checksum-checks and copies it only into an isolated test container when needed.

This proves the captured database and managed original files. External libraries
under `/vault/shared` remain outside PBS; their separate Proton verification must
be reported independently. No generic backup authorizes an Immich upgrade or
establishes compatibility with an unspecified target release.

`dothomelab-appdata-backup.service` starts `dothomelab-wud-update.service` through `OnSuccess=`. There is no independent update timer: failed backups do not enqueue updates. The unit first performs [routine OS and bounded build-cache maintenance](../../hosts/common/README.md), then one sequential WUD run. OS maintenance failure stops the unit before image replacement. Reboots, major migrations, image pruning and volume pruning remain excluded.

The Proxmox-host wrapper enters LXC 110 and calls the central WUD API over loopback. WUD scans infra locally and apps/servarr through mutually authenticated Docker TLS endpoints. Only containers labeled for `docker.backupgated` are eligible. The runner records the old image/container IDs, updates one container at a time, waits for its replacement to become healthy, and stops at the first failure. WUD image pruning remains disabled for rollback.

The September 17 repair rejects failed image pulls before replacement,
requires a changed replacement image, surfaces incomplete registry discovery,
and retains guest runner output in the host unit's journal. WUD's passive
registry scan now runs at noon without Docker-event rescans to reduce registry
rate limiting. The nightly success-only handoff is unchanged. Use the runner's
GET-only `--audit` mode for passive inspection; see
[repair evidence](../../docs/update-automation-repair-2026-09-17.md).

The declared yt-dlp Web UI, SnapOtter application, Stirling-PDF,
DroppedNeedle, Audiobookshelf, Kavita, Shelfarr/Libation, BookOrbit, Grimmory,
Storyteller, and PinePods rolling `latest` containers are eligible and receive
post-replacement HTTP checks. Storyteller is skipped when reconciliation,
inbox import, or alignment is active; an atomic marker blocks new staging
during its replacement.
yt-dlp downloaded media is under `/vault/shared` and is outside this backup.
SnapOtter PostgreSQL/Redis and the four-container Bar Assistant project are
excluded from WUD and require their documented manual compatibility paths.
slskd is pinned to DroppedNeedle's tested 0.25.1 release and is likewise
excluded from WUD. Its music library and completed/incomplete downloads are
under `/vault/shared`, outside this backup; only slskd application state and
DroppedNeedle's configuration/SQLite/cache state are in appdata.
Audiobookshelf configuration/metadata, users, retained inactive podcast state,
scoped Shelfarr API-key records, and Kavita state are in appdata. PinePods
database/config/dumps are also in appdata, but all reader libraries, preserved
old Audiobookshelf podcast files, and active PinePods episode downloads remain
under `/vault/shared` and are not included in this backup.
Shelfarr and BookOrbit state, generated recovery secrets (including
`AUDIOBOOKSHELF_SHELFARR_API_KEY` in the separately uploaded `/root/.env`),
Listenarr state plus its generated API/admin secrets and SQLite recovery
copies, and BookOrbit/Grimmory logical dumps are in appdata/recovery inputs;
canonical ebook and audiobook files remain under `/vault/shared` and are not
copied into PBS.
BookOrbit PostgreSQL 18 is excluded from WUD and is a manual
logical-dump/restore-tested migration path.
Grimmory MariaDB 11.4.8 is likewise excluded from WUD and manually updated.
Its canonical ebook bind and Audiobookshelf's canonical audiobook bind remain
outside the appdata snapshot even though their mountpoints sit below appdata.
Storyteller's SQLite/config/manifest and consistent SQLite copies are in
appdata, while its isolated shared inbox/library and all canonical sources
remain outside PBS.
Cleanuparr's account, API connection metadata, strike state, and policy
database are in appdata; its generated administrator and recovered Arr API
keys are in the separately uploaded `/root/.env`. It has no shared-media mount
and remains excluded from WUD for manual, dry-run-verified upgrades.

Set `WUD_UPDATE_DRY_RUN=true` in `/etc/dothomelab/wud-update.conf` only while validating discovery; production omits the file or sets it to `false`.

Later on 2026-07-24 the installed
`/usr/local/sbin/dothomelab-wud-runner` was refreshed and its SHA-256 matched
the repository copy. The live runner now includes Infra NPM plus all three
Portainer/Agent external checks.

## Retention and maintenance

- backup: daily at 02:00, with up to 15 minutes randomized delay;
- retention: `keep-last=7`, `keep-daily=14`, `keep-weekly=8`, `keep-monthly=12`;
- pruning: daily on PBS;
- garbage collection: weekly;
- verification: `verify-new=true` checks new uploads, and a monthly job
  reverifies every retained snapshot;
- capacity: the PBS dataset has a 2 TiB quota to protect free space on `vault`.

PBS retention tiers are additive. With one scheduled backup per day, `keep-last=7` plus `keep-daily=14` normally keeps roughly three weeks of daily restore points before the weekly and monthly tiers.

## Credentials

The live PVE host stores:

- `/etc/dothomelab/pbs-appdata.conf`: repository and non-secret settings;
- `/etc/dothomelab/pbs-appdata.token`: backup-only API token;
- `/etc/dothomelab/pbs-appdata.key`: client-side encryption key.

All are mode `0600`. The native recovery capture also placed the key and PBS
root password hash under `/srv/appdata/docker/recovery` for direct appdata
rebuilds. Off-host copies remain mandatory for PBS-only restores: a key inside
its own encrypted appdata archive cannot unlock that archive. The ignored local
`secrets/` directory is one operator copy, not Git.

## Restore

List snapshots:

```bash
source /etc/dothomelab/pbs-appdata.conf
export PBS_REPOSITORY PBS_FINGERPRINT PBS_PASSWORD_FILE
proxmox-backup-client snapshot list
```

Restore appdata to an empty temporary path:

```bash
/usr/local/sbin/dothomelab-restore-appdata \
  host/afa-appdata/<timestamp> \
  /var/tmp/appdata-restore
```

For a full clean-node restore, let bootstrap reconnect PBS and restore the
latest snapshot into a temporary ZFS child before it activates the canonical
dataset and creates application guests:

```bash
./bootstrap.sh --restore-latest
```

Provide `/root/.env` and the off-host encryption key through
`PBS_ENCRYPTION_KEY_FILE` or `PBS_ENCRYPTION_KEY_B64`. The standalone restore
command remains useful for inspection and sampled verification.

If the SSD and PBS LXC are lost but `vault` survives:

1. reinstall PVE as node `afa`, configure `vmbr0`, and import `vault`;
2. clone Git, install `/root/.env`, and provide the off-host PBS key;
3. run `./bootstrap.sh --restore-latest`.

Never initialize, format, or recursively change ownership on a non-empty recovered datastore without first verifying its contents and UID mapping.

## Verification history

On 2026-07-23, two encrypted snapshots completed and verified successfully; the second reused 95.6% of its data. A temporary-path restore recovered 10,018 files, and 200 sampled files matched the live data byte-for-byte with identical UID, GID, and mode. The full verification job, retention simulation, and garbage collection also completed successfully.

The backup gate was tested separately on the same date. A deliberately failed backup did not start the WUD service. A successful encrypted backup completed at 15:28:18 CEST, its temporary ZFS snapshot was removed, and `OnSuccess=` started WUD at 15:28:19. WUD then updated only the disposable Servarr hello container, the replacement became healthy, the sequential runner exited successfully at 15:28:36, and the previous image remained available because pruning is disabled.

On 2026-07-24 the later on-demand job froze CT102, CT110, and CT112, uploaded a
246.784 GiB logical snapshot while reusing 244.444 GiB (99.1%), removed its
temporary ZFS snapshot, and started WUD through `OnSuccess=`. Verify-new
completed successfully. The encrypted catalog contained the five new native
recovery files, and a targeted restore matched each against live bytes and
metadata. This is not a full Apps/NPM restore or complete bare-metal recovery.
