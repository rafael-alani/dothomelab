# SSD cleanup and Immich verification

Execution checkpoint, **2026-12-05 (Europe/Amsterdam)**. The user authorized
removing legacy staging blog copies and unused Docker storage, with Immich
verification only. The maintained cleanup/verifier source is published on
`codex/persistent-dev-pc` at `2ace40856fe9deb98930a8d10f22d1b89b109431`.
The blog job and photo verifier use the identical relevant files from `6495b02`;
image cleanup uses `2ace408`, including the verified export-cancellation fix.
Infra build-cache cleanup uses the published `c270f41` extension of the same
guarded runtime helper.
Final cleanup and verification results are still being collected.

## Which systems use the SSD

The physical SSD is a **Samsung SSD 980 1TB**, providing the **928 GiB rpool**.
Before cleanup its allocation was 922,194,399,232 bytes (858.86 GiB), with
74,238,013,440 bytes (69.14 GiB) pool free. ZFS reports 92% allocated. Dataset
availability is lower than raw pool free because ZFS reserves pool headroom.
Guest quotas and virtual disk sizes do not reserve that amount of physical SSD.

| SSD consumer | Before cleanup, GiB used | Explanation |
|---|---:|---|
| Shared appdata | 416.74 | 397.62 live plus 19.12 snapshot-only blocks |
| CT112 Apps root | 133.55 | 95.44 live plus 38.11 snapshot-only blocks |
| CT114 Staging root | 119.11 | Legacy blog builds, Docker and OS; no snapshots |
| PVE host root | 57.41 | Host system and retained operational material |
| CT110 Infra root | 44.60 | 43.52 live plus 1.09 snapshot-only blocks |
| CT115 Production root | 28.11 | Retained blog builds/images and OS |
| CT102 Servarr root | 26.50 | Docker and OS |
| ISO/template storage | 20.31 | PVE local storage |
| VM116 Codex root disk | 8.85 | 24 GiB virtual disk; workspace is shared appdata |
| VM104 HAOS disk | 5.38 | 32 GiB virtual disk |
| CT113 PBS root | 1.77 | PBS datastore itself is on HDD |

These are ZFS dataset accounting figures, including snapshot-only blocks where
shown; their rounded sum is not an exact pool-allocation reconciliation. VM101's
256 GiB virtual disk is a qcow2 file on HDD `/vault/data`; its attached Ubuntu ISO
is on SSD. The four 12 TB WDC disks provide the separate `vault` HDD pool.
VM116's original 10 GiB guest free-space display was separate from free capacity
in the underlying shared SSD pool. Its requested root expansion completed during
this operation; the disk is now 200 GiB with about 176.28 GiB available inside
the root filesystem. Root and `/workspace` draw from the same SSD pool, so their
reported free-space figures must not be added together.

The shared-appdata audit counted hardlinks once across the tree: migration
rollback 202.56 GiB, staging 104.32 GiB, Immich 47.25 GiB, Home Assistant
12.66 GiB, production 9.46 GiB, Codex workspace 5.32 GiB and other applications
16.23 GiB. Separate subtree scans can double-count cross-tree hardlinks.

## Staging cleanup

Reviewed exact obsolete trees total **158.58 GiB filesystem allocation**:

| Target | GiB | Status |
|---|---:|---|
| CT114 `/var/lib/dothomelab-staging/blog` | 67.57 | Verified archive; source removed |
| `/srv/appdata/docker/staging/blog/static-site` | 52.31 | Verified archive; source removed |
| `/srv/appdata/docker/staging/blog/releases` | 38.70 | Verified archive; source removed |

Both native current and previous sites remain at
`/var/lib/dothomelab-blog`; the selected commit is
`86e07b900317a59cfbe78b7c53587f73e938f184`. Their Git objects, current symlink,
HTTP health and absence of live consumers of the obsolete trees passed before
cleanup. The helper also rejects escaping symlinks, nested mounts and changed
sources. Production legacy blog trees were not selected.

The first source removal completed at 12:44:50 CET. Its 72,704,675,840-byte
archive passed GNU tar comparison and SHA-256
`f89dd213ff64fc3138ad989aadd38ae627f9c6be399382b68e93fc4bfb5205e8`.
CT114 root usage fell by 72,486,043,648 bytes (67.51 GiB) during this step;
pool-wide changes also include concurrent Docker work. The native repository
has no alternate object store, borrowed configuration or symlink dependency on
the removed trees.

The second removal completed at 13:01:56 CET. Its 56,851,425,280-byte archive
passed comparison and SHA-256
`4af422da19fa9c983fbb6eb69040e2364ae7635bac4c1d2e2fec20bbe8e00258`.
Shared appdata usage fell by 56,107,405,312 bytes (52.25 GiB), with native
postchecks passing. Existing snapshots were preserved.

All three removals and native postchecks completed successfully by 13:12:51 CET.
The final 41,834,178,560-byte archive passed comparison and SHA-256
`afd4ef124bae98c5a858c570372fe5575d4779a1c3a79cc79c2c6bca20a670ec`.
After asynchronous ZFS frees settled, the combined CT114-root/appdata reduction
was **156.51 GiB**; source tree accounting had totaled 158.58 GiB. Dataset deltas
include small ordinary writes and differ from summed per-directory accounting.
All eleven appdata and two CT112 snapshots retained identical names, creation
times and usage; snapshot-only totals stayed 19.1155 and 38.1109 GiB respectively.
Postchecks passed Pulse coverage, unchanged Homarr staging board, both blog
origins, ten blog probes, fourteen scrape targets, three dashboards and two
datasources. Loki's earlier 503 returned to 200 without an intervention.

Staging's unused default-builder cache was cleared with the maintained
`cleanup-runtime.py --prune-build-cache 0GB --apply`. Docker reported
**7.598 GB reclaimed**; running containers, all images and mounted data were
retained. Its receipt is
`/srv/appdata/docker/staging/runtime-cleanup/20261205T111440Z-3807695`.
Pool free after this step measured 82,507,157,504 bytes (76.84 GiB), before
subsequent archive work. Docker exports can temporarily materialize data on the
guest root, so final capacity is measured after all exports and removals finish.

Infra's unused default-builder cache was also cleared using the same full-image
retention guard. Docker reported **1.206 GB reclaimed**, with all image IDs,
running containers and mounted data retained. Receipt:
`/srv/appdata/docker/runtime-cleanup/20261205T115918Z-553745` on CT110.
CT112 build cache remains untouched because Immich is verification-only and
shared cache provenance is not sufficient to exclude it confidently.

A follow-up ownership review found about **16.37 GiB** remaining in staging
appdata: running preview data, immutable editorial/review inputs, active runner
state, referenced artifact bundles and protected recovery material. No further
large detached cache was identified. Twenty detached legacy Gradle volumes total
only 1.61 MiB of allocation (Docker reports 2.053 MB logical); their files match
the retained restore-verified archive. They remain outside the selected
image/build-cache cleanup, along with two small cancelled-preview diagnostic
directories. No volumes were pruned. Safe ownership evidence is retained at
`/vault/shared/retention/ssd-cleanup-20261205/staging-retained-owners.json`, SHA-256
`83a31d26b6114d595f85d298e54b37f2909d720c9cbbe3e8ffb8abae18b06ed5`.

## Docker image cleanup

The first reviewed set contains 340 unused image IDs: CT102 118, CT110 79, CT112 75,
CT114 68, CT115 zero. All container references, current/previous releases, ready
and built previews, required custom/manual database recovery, WUD rollback,
unattributed images, Immich and unhealthy Paperless rollback images are protected.
The first pass conservatively protects all old blog images. A separate metadata
review proved the last successful and preceding Docker release in each
environment: staging `2da30570…` / `c40af5da…`, production `32ee52db…` /
`1a67b6d4…`. Those four images remain live rollback material; another 68 staging
and one production obsolete blog image are selected for the same verified
archival procedure after the first pass. Their 7.19 GiB summed logical size is
not a physical reclaim estimate. One failed-blog image reference was already missing before
cleanup; no claim is made that this old failed release is recoverable as a whole.

Paperless review retained four versions: current 3.5.1 (`e48f5c431ce5…`),
immediate predecessor 3.5.0 (`cfcdce2fcc9b…`), last journal-proven healthy
3.4.2 (`1135cf639679…`, November 4), and recorded WUD previous 3.4.1
(`354dc6ebeb86…`). Ten older application images have no container or inspected
checkpoint reference and join the same verified archival procedure. PostgreSQL,
Valkey, all data and the unhealthy current container are preserved. Keeping an
image does not establish that its database downgrade would be compatible.
The combined disjoint selection is **419 image entries across guests**.
CT102 completed all eight batches: **118 removed, 38 retained**, with verified
archives and unchanged container identities. The remaining 301 selected entries
are still being processed at this checkpoint. The final pool measurement waits
until all image exports and temporary Docker data have settled.

The helper saves exact IDs to private HDD archives, checks image config identity,
every uncompressed layer hash and the compressed archive checksum, then removes
only reviewed references without force or parent pruning. Guest deployment,
preview build, backup and updater locks prevent overlapping managed mutations.
Container identity and relevant release metadata must remain unchanged.
The reported Docker reclaimable total is not the expected physical space gain:
shared layers, protected rollback images, compression and snapshots all matter.

The first 118-image CT102 export was stopped before verification/removal because
Docker materialized guest-root temporary data before emitting its archive.
Stopping its PVE unit did not stop the attached guest client; its exact argv and
recorded process identity were verified before terminating only that owned
client. Docker then removed its own temporary data, returning to 1 KiB in its
temporary directory. All 156 original CT102 images remained. The interruption
left a zero-byte archive at `docker-images-20261205/ct102-ge7jwhad` with no
verification/completion receipt. The fixed helper now cancels the owned export
on caller-pipe closure; a real cross-guest cancellation test passed.

The unchanged 340-image set was divided into 32 disjoint batches, ordinarily
at most 6 GiB summed logical image size. Two reviewed old SnapOtter images are
singletons of about 8 GB, requiring at least 16 GiB guest and dataset headroom.
The original and batch selections are retained privately; no broad Docker prune
or manual deletion of Docker's internal directories was used.

## Immich verification only

The retained `old-photos-cold` subtree contains **42,146 regular files** totaling
220,714,527,336 apparent bytes. Full SHA-256 comparison completed with
**42,146 matches and zero unmatched files**: 41,311 matches in canonical photos
and 835 in the archive. Every regular source file was included, and final source
and target identities remained stable. No Immich images, photos, databases or
recovery material were removed or changed.

The bounded read-only job used one CPU, 512 MiB memory and idle I/O. It paused
after 33,410 matches when HDD contention increased, retained its validated hash
cache, and finished successfully after resuming while image exports were paused.
SQLite integrity passed, with 84,292 hashes and 42,146 comparison rows matching
the file count and byte sum. The second unit exited successfully after 1,095
seconds; peak memory was 71 MiB and no memory-limit events occurred.

Sixteen private evidence files (50,048,191 bytes), including the result, cache,
verifier source, PBS metadata/catalog and resource receipts, were copied to
`/vault/shared/retention/ssd-cleanup-20261205/immich-verification` with every
destination checksum read back. Its `checksums.json` SHA-256 is
`40caf7d3e261c460b977001f4303de86a0c3c02e89cbd9f0da7076a0abeaaa36`;
`full/result.json` SHA-256 is
`d200b50a017ae835732ccf6b0590fcb5c8f3dd1db25c8c11980881f8fe17af0e`.
Original diagnostics remain in `/var/tmp/immich-photo-verify-20261205-ye8hzenl`.

The protected PBS snapshot `host/afa-appdata/2026-11-05T04:02:54Z` reports
verification `ok`; its catalog includes exactly 42,146 regular files in this
retained subtree. The latest `2026-12-05T01:03:06Z` snapshot also reports `ok`
but is not protected. Catalog membership and repository verification do not
prove a byte-for-byte restore of this subtree. The earlier isolated Immich
database/managed-original restore did not restore `old-photos-cold`.
Canonical photos and the matching archive are on the same HDD pool; these checks
do not establish independent offsite coverage.

## VM116 guest management and root capacity

Guest-agent management recovered at **13:38:49 CET** without a VM, service,
desktop or host restart. The guest agent was running throughout, but supported
PVE ping/exec requests timed out. After checking that the channel was idle and
had only the expected client, a bounded `guest-sync-delimited` request with the
documented leading `0xFF` reset byte returned its matching nonce. Supported
`qm guest cmd 116 ping` and a harmless root `id -u` then passed. QEMU PID39337,
guest-agent PID680, its zero restart count and socket inode4330 were unchanged.
The installed PVE client omits the recommended parser-reset byte. This supports
a framing-state diagnosis; it does not establish what originally caused it.
See the [QEMU guest-agent protocol](https://www.qemu.org/docs/master/interop/qemu-ga-ref.html#command-guest-sync-delimited).
Private local receipt SHA-256:
`d667c82ef64cc77ec890e41a4d8ed12c153b0b36f4d6660d3c58aa7efb2066a7`.

The 200 GiB expansion completed, with the original config/GPT and service
baseline retained privately under `/root/vm116-disk-expansion-20261205` on PVE.
After syncing the root filesystem, a root-only rollback snapshot was created:
`rpool/data/vm-116-disk-0@pre-grow-200g-20261205`, GUID
`16808201586084352896`. Its initial referenced size is 9,504,219,136 bytes.
The host zvol has grown to 214,748,364,800 bytes. The partition dry-run proposed
only extending root partition 1 from 50,069,471 to 419,168,223 sectors, retaining
start sector 262144. The applied GPT exactly matched that proposal; disk/partition
IDs and BIOS/EFI partitions 14/15 were unchanged. The kernel reported the expected
214,614,130,176-byte root partition, and mounted ext4 expansion completed once.
`df` then reported 211,157,901,312 bytes total (196.65 GiB) and 189,275,078,656
bytes available (176.28 GiB). Root UUID and workspace mount/inodes/owners/modes
were unchanged. The snapshot is a
crash-consistent root-disk copy, with no RAM or `/workspace` contents. A rollback
would require an explicitly authorized VM stop and discard later root writes;
restoring the old GPT or shrinking the live disk is not a safe inverse.

PVE added resize-time/identity metadata when writing the new disk size. The
strict config guard stopped for review before partition changes; installed PVE
code confirmed those fields, with all other config unchanged. QEMU PID39337,
SSH/QGA/Docker system service identities, all desktop/browser/Codex/Branchline
user service identities and both application containers' IDs/start times were
unchanged afterward. Guest-agent ping, normal SSH and viewer/app HTTP checks
passed. The pool remained 73% allocated with 217.06 GiB dataset availability at
this checkpoint; the new snapshot held about 4.7 MiB of unique blocks. No service
or guest restart, stop, reboot, formatting or shrinking occurred.

Final private disk verification receipt SHA-256:
`bf47b1622efc1fe100a79983ed3b01afa679b493a579c9138377c788a28993d3`.
The provisioner now requests 200 GiB for a new VM and still refuses to mutate an
existing VM. Its 90 GiB pool-headroom check is an operational minimum, not a
reservation for the entire thin disk. Compile, documentation and diff checks
passed, with an independent review finding no actionable issue.

Guest management recovery made the previously staged database-helper repair
possible. Automatic approval review initially rejected the prepared
installation of `1fde258`, one scoped Skill Circuits development-database logical
dump, and re-enablement of only `80-codex-dev-database`, requiring explicit user
approval for those effects. The user subsequently approved that exact action.
The rejection happened before SSH process creation or lock acquisition; no
workaround was attempted. Readback immediately after the rejection confirmed
installed helper `44e284c`,
hook mode0644 and absence of either proposed repair receipt/rollback directory.
The reviewed one-shot payload remains private on the Mac at
`/private/tmp/vm116-acceptance-20261205/repair-backup-helper-20261205.py`, SHA-256
`cfe7022e899ae855eea5253971f7e45de0f23633436ef86ae25ed1947df80b9a`.
After that approval, the same payload ran once and passed at **16:26 CET**.
The installed helper/marker now identify `1fde258`; helper SHA-256 is
`312c75d6d360693436e9553c48102abc05e6e89bf9ea84af56e82996ea8dd896`.
The former helper/marker remain in the root-only guest directory
`/usr/local/lib/codex-dev/retained-before-1fde258-20261205`.

The still-disabled single hook created
`/workspace/development/skill-circuits/mac-36d5-core-918e/backups/backup-20261205152620-e4e93683`:
a 224,959-byte dump, SHA-256
`b8e80e49ea6f01a7a0a762c6cd8d680c33f21c082156d577aacd0cf5bc2203b9`,
with all 95 source table counts and 95 checksums across `labracore` and `skills`
agreeing before and after the dump. These source fingerprints agreed at both
capture boundaries, and the SHA-256 verifies the retained dump bytes; this was
not a new import/restore test of that dump.
The preceding `backup-20261205013908-aa5fc5d5` also retained its verified hash
`8b996f4119a6318cc140db18779937542e7f1cc09dbe1647d885e0dcc07e7945`.
Both application containers kept identical IDs/start times and healthy status;
application HTTP returned 200. Only then was `80-codex-dev-database` changed to
mode0755; the eight other hooks' hashes/modes were unchanged. All operation locks
were released before image cleanup resumed.

PVE receipt `/root/vm116-backup-repair-20261205/result.json` has SHA-256
`0717c8a0ddeb7f1eab6fd4e72d65961cf4850334db4d31c35eea52e913244efb`.
No fleet backup, application restart or new restore trial ran. The scheduled
hook is enabled again; a future scheduled PBS capture and database restore from
PBS remain separate acceptance work. Keep the retained helper/dump for rollback
until a reviewed retirement; disable only this hook before restoring its old
helper if that rollback becomes necessary.

## Storyteller health drift

Storyteller was healthy in the initial inventory and became unhealthy during
this operation. Its container/image/start time and zero restart count remained
unchanged; no CT112 images had been removed when the fault was diagnosed.
Readium's listener was absent and `/api/health` returned 500. No container or
guest OOM was recorded.

The shipped supervisor stopped a child after a health timeout and launched a
replacement. Its delayed force-kill callback still referenced the mutable child
field, killing that replacement roughly four seconds later. The shutdown flag
also remained set. Logs and shipped code establish this persistent failure
mechanism; the initial timeout trigger is unproved. A version upgrade or source
patch was not performed.

A same-container graceful restart is prepared, with unchanged image/config/mount
fingerprints, no active/queued jobs or inbox work, no held reconciler lock, and
verified existing database backups. **It has not run.** Automatic approval review
rejected the production restart as outside the explicit cleanup request; the
user's approval for that exact action is pending. No indirect workaround was
attempted. Fresh guards must pass again before a restart. The existing supervisor
defect could recur even after runtime recovery.

Safe diagnosis and plan receipts are retained under
`/vault/shared/retention/ssd-cleanup-20261205/storyteller-diagnosis` with root-only
permissions; both destination hashes matched. Manifest SHA-256:
`493f3703de68e095ebea87e7a8372d71024ab7b6e6c5651c6c7195e90c373c78`.

## Retention and validation limits

The homelab operator owns the new private HDD rollback copies beneath
`/vault/shared/retention/ssd-cleanup-20261205/blog-staging-verified` and
`/vault/shared/retention/docker-images-20261205`. Keep them until cleanup and
remaining rollback coverage are accepted and their retirement is explicitly
authorized. They are same-host copies outside appdata PBS, not off-host backups.
Blog archives preserve numeric ownership, ACLs, xattrs and links and are compared
against live source bytes before deletion. Image archive content verification is
not a demonstrated restore into an empty Docker daemon.

Focused checks passed: 12 blog tests on Linux (including an actual tar
archive/compare/extract round trip), 25 image tests on Mac and Linux, four runtime
cleanup tests, seven photo verification tests and documentation link checks.
A fresh complete image inventory also confirmed all 216 CT114 image IDs survived
build-cache cleanup. A real 31 MB Docker OCI export
passed config/layer verification with unchanged container identities. Its
temporary receipt/archive is retained under
`/vault/shared/retention/docker-image-verify-l97aba11` until the production-sized
archives supersede this diagnostic copy.

Paperless-ngx was already unhealthy before cleanup. Final service/Pulse/Homarr
checks and actual SSD gains remain pending here until the jobs complete.
The canonical checkout contains the published helper revision; the pre-cleanup
Git recovery ref is `codex/recovery-pre-ssd-cleanup-20261205` at `77c841f`.
Inspect it in a separate worktree rather than resetting an active dirty checkout.
Task worktree `/Users/rafael/.codex/worktrees/438a/dothomelab` remains active for
this operation and the pending workstation handoff; other chats' worktrees were
not removed.
