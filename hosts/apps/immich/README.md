# Immich updates and PostgreSQL recovery

Immich and its database remain manual. The baseline is Immich 3.3.6,
PostgreSQL 18.6, VectorChord 1.1.1, pgvector 0.8.7 and Valkey 9.1.3.
The PostgreSQL Dockerfile pins the upstream extension image and installs the
current PostgreSQL patch. Rebuilding requires that image and the exact Debian
PGDG package versions to remain available. Preserve the installed image for
offline rollback; a registry-independent rebuild has not been tested.

`IMMICH_DB_DATA_LOCATION` names the parent mounted at `/var/lib/postgresql`;
the database lives below `18/docker`. Bootstrap validates existing version-18
data and builds the image from Git. It never converts a PostgreSQL 14 directory.

For a future database migration, run `checkpoint.py capture <label>`, then
`migrate-postgres.py <checkpoint> <new-parent>` inside CT112. The helper is
specific to this 14-to-18 transition: it restores logically on an isolated
network, checks every table count and managed-original hash, checks extension
versions and indexes, and leaves the production database untouched. It rejects
an existing destination. Inspect its source before adapting it to another major.

After a successful rehearsal, capture again with `--quiesce`. This stops the
server and machine-learning writers and deliberately leaves them stopped.
Restore that fresh checkpoint to a different, absent `postgres18-*` directory.
Only then update the PVE dotenv path, validate Compose quietly, replace the
database and start the writers. Run `verify.sh 3.3.6` and compare checkpoint
counts before accepting the cutover. Never copy database files between majors.

Retain the old database directory, old image, private runtime inspection and
dotenv backup with the checkpoint. Rollback before new writes means restoring
that path and the old database image/mount in Compose. Once the new database
accepts writes, switching back loses those writes; reconcile or restore them
before rollback. Successful isolated containers are removed automatically;
their data and receipts remain until the upgrade is accepted. Failed tests are
stopped and retained for diagnosis.

## Verify retained photo copies

[`verify-immich-retained-photos.py`](../../../scripts/verify-immich-retained-photos.py)
compares every retained regular file by SHA-256 against canonical photos,
archive files and optional managed-original roots. Run on PVE after checking the
mounts, with low I/O/CPU priority and a private receipt directory outside all
source trees:

```sh
ionice -c3 nice -n19 python3 scripts/verify-immich-retained-photos.py \
  --retained /srv/appdata/docker/migration-rollback/apps-immich-20260723/current-state/old-photos-cold \
  --target canonical=/vault/shared/media/photos \
  --target archive=/vault/shared/archive \
  --target managed_upload=/srv/appdata/docker/immich/upload/upload \
  --target managed_library=/srv/appdata/docker/immich/upload/library \
  --target managed_profile=/srv/appdata/docker/immich/upload/profile \
  --receipt-directory /var/tmp/immich-retained-photos-review \
  --max-seconds 7080
```

Only the receipt directory is written. For a long detached run, use a bounded
systemd unit with `ProtectSystem=strict`, only that directory in `ReadWritePaths`,
one CPU, 512 MiB memory and no swap; give the unit deadline a margin beyond the
script's time budget. Progress is saved every fifteen seconds. Repeat the same
command and receipt directory to resume: cached hashes are reused only when
device, inode, length, mtime and ctime still match. Receipts contain aggregate
counts and hashed path identifiers, not personal filenames.

Accept content duplication only when `result.json` says `status=complete` and
`all_regular_files_duplicated=true`, with zero unmatched files and stable final
inventories. Symlinks, other mounts and special files are explicitly excluded;
inspect their counts before extending the conclusion beyond regular files.
Metadata matches, samples and a timed-out run are insufficient. Even a complete
match proves neither backup coverage nor restoration: shared photos and archive
are outside appdata PBS coverage, and cloud protection needs its own verified
generation. This verifier never deletes files, creates backups, restores a
database or authorizes retirement of recovery material.
