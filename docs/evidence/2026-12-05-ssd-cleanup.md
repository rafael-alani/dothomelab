# SSD cleanup and Immich verification

Cleanup results, **2026-12-05 (Europe/Amsterdam)**. The user authorized
removing legacy staging blog copies and unused Docker storage, with Immich
verification only. The maintained cleanup/verifier source is published on
`codex/persistent-dev-pc` at `2ace40856fe9deb98930a8d10f22d1b89b109431`.
The blog job and photo verifier use the identical relevant files from `6495b02`;
initial CT102/110/112 image cleanup used `2ace408`, including the verified
export-cancellation fix.
The OCI index verification correction is published at
`280145b99b50c9d19725cd9f72447fed56da68c1` for the later Staging/Production work.
Infra build-cache cleanup uses the published `c270f41` extension of the same
guarded runtime helper.
The three obsolete blog trees, all 419 selected image entries and twenty exact
legacy cache volumes are removed. Final storage measurement and the reconciled
named service checks passed, with the verifier/client limitations and existing
application-health gaps recorded below.

## Why storage accumulated

Documentation follow-up, **2026-12-06**. The December 5 inventory and earlier
deployment records establish these mechanisms:

- The [October 27 native blog migration](2026-10-27-blog-native-publication.md#verification-and-operational-cleanup)
  deliberately retained old Docker images and release/configuration directories
  until native recovery was verified or the owner retired the fallback. The
  December audit found three obsolete staging build/static/release trees still
  alongside the native replacement, totaling 158.58 GiB of directory allocation.
  The current native builder already keeps only current/previous generated
  sites; those three obsolete trees were outside that retention path.
- [Staging deployment](../../hosts/staging/README.md#push-a-staging-release)
  creates independent data generations and preserves failed candidates, images
  and source bundles. The prior runbook explicitly warned that they accumulate
  and require separate cleanup. [Routine maintenance](../../hosts/common/README.md)
  bounds unused build cache while preserving images and data; it cannot retire
  this older release history. The December review safely selected 419 image
  entries while preserving 284 required or insufficiently attributed entries.
- The [twenty old Gradle caches](2026-11-24-branchline-resource-invariant.md#behavior-and-cause)
  came from inherited image volumes surviving container removal. November 24
  fixed the lifecycle for new runs and moved new runtime caches to bounded tmpfs;
  the old volumes awaited explicit deletion approval. They occupied only
  1.61 MiB and were not a material cause of SSD pressure.
- The pre-cleanup appdata audit also measured 202.56 GiB of migration rollback,
  and ZFS snapshots kept blocks after live deletion. These are separate retained
  data classes. Their names or age do not establish that they are redundant;
  this cleanup did not authorize their blanket removal.

The process gap was **retirement left unresolved after creating or retaining
recovery material**. Existing safeguards prevented automatic data loss, but
did not bound the lifetime or size of every retained copy. These records do not
identify every original creator or prove that every archive was unnecessary.

The three blog archives (159.62 GiB) and 39 verified image archives (59.32 GiB)
on HDD were created by this cleanup to preserve rollback while removing the
selected SSD sources. Image archives were split into bounded batches because
Docker export also uses guest-root scratch space; they are not 39 full-system
backups. Their owners and retirement conditions are recorded below. Moving
copies to HDD is capacity relief, not final archive retirement or offsite backup.

Future agents must follow the [retention lifecycle](../operations.md#retention-lifecycle)
before creating copies and at cutover/handoff: reuse verified recovery coverage,
budget source plus copy, name an owner and review date, and close or explicitly
hand over concrete retirement conditions. `AGENTS.md` now requires that procedure.
This follow-up changes documentation only; it adds no automatic pruning and
does not claim the remaining archives have been retired.

## Which systems use the SSD

The physical SSD is a **Samsung SSD 980 1TB**, providing the **928 GiB rpool**.
The consistent pre-cleanup sample at **11:40:08 CET** measured allocation of
922,213,441,536 bytes (858.88 GiB), with 74,218,971,136 bytes (69.12 GiB)
raw pool free and 43,376,959,488 bytes (40.40 GiB) shared dataset availability.
ZFS reported 92% allocated. Dataset availability is lower than raw pool free
because ZFS reserves pool headroom.
Guest quotas and virtual disk sizes do not reserve that amount of physical SSD.

The final sample at **19:33:41–53 CET**, after all removals, measured allocation
of **640,071,610,368 bytes (596.11 GiB, 64%)**, raw free space of **331.89 GiB**,
and shared dataset availability of **303.15 GiB**. The observed net reduction
is **282,141,831,168 bytes (262.77 GiB)**. This compares the same pool counter
across the operation and includes ordinary concurrent activity; it is not an
image-only estimate or a sum of Docker logical sizes. The pool counter moved by
only 8.3 MiB during the twelve-second final capture. Both pools reported ONLINE.

| SSD consumer | Before, GiB used | After, GiB used | Explanation |
|---|---:|---:|---|
| Shared appdata | 416.74 | 327.90 | Includes VM workspace and 19.12 GiB snapshot-only blocks |
| CT112 Apps root | 133.55 | 87.13 | Includes 39.58 GiB snapshot-only blocks after cleanup |
| CT114 Staging root | 119.11 | 37.34 | Retained previews, Docker and OS; no snapshots |
| PVE host root | 57.41 | 57.44 | Host system and retained operational material |
| CT110 Infra root | 44.60 | 17.30 | Includes 3.04 GiB snapshot-only blocks after cleanup |
| CT115 Production root | 28.11 | 26.20 | Retained blog builds/images and OS |
| CT102 Servarr root | 26.50 | 9.57 | Docker and OS |
| ISO/template storage | 20.31 | 20.31 | PVE local storage |
| VM116 Codex root disk | 8.85 | 8.88 | Expanded 24 → 200 GiB thin disk; workspace counted in appdata |
| VM104 HAOS disk | 5.38 | 5.39 | 32 GiB virtual disk |
| CT113 PBS root | 1.77 | 1.77 | PBS datastore itself is on HDD |

These are ZFS dataset accounting figures, including snapshot-only blocks where
shown; their sum is not an exact raw-pool allocation reconciliation. Parent
datasets are excluded to avoid counting descendants twice. VM101's
256 GiB virtual disk is a qcow2 file on HDD `/vault/data`; its attached Ubuntu ISO
is on SSD. The four 12 TB WDC disks provide the separate `vault` HDD pool.
VM116's original 10 GiB guest free-space display was separate from free capacity
in the underlying shared SSD pool. Its requested root expansion completed during
this operation; the disk is now 200 GiB with about 176.28 GiB available inside
the root filesystem. Root and `/workspace` draw from the same SSD pool, so their
reported free-space figures must not be added together.

The pre-cleanup shared-appdata audit counted hardlinks once across the tree: migration
rollback 202.56 GiB, staging 104.32 GiB, Immich 47.25 GiB, Home Assistant
12.66 GiB, production 9.46 GiB, Codex workspace 5.32 GiB and other applications
16.23 GiB. Separate subtree scans can double-count cross-tree hardlinks.

All sixteen original snapshot names and creation timestamps remain, plus the
authorized VM116 pre-grow snapshot. Appdata snapshot-only use stayed 19.1155 GiB;
CT110 increased from 1.0857 to 3.0375 GiB and CT112 from 38.1104 to 39.5846 GiB
as deleted live blocks remained referenced by snapshots. The VM116 snapshot
holds about 23.2 MiB of unique blocks at the final sample. No old snapshots were
deleted. Host available memory measured about 3.87 GiB out of 62.64 GiB; VM116
remains at four vCPUs and 8 GiB RAM.

Private baseline/final measurements and the read-only recipe were retained at
`/vault/shared/retention/ssd-cleanup-20261205/final-storage` with full destination
readback. `after.json` SHA-256 is
`58a2724c3c657504a7894c157f5cd240b37d5fbc794d7d8aab9693ddc482518b`;
the three-file `checksums.json` SHA-256 is
`fb6ab4a0cabc9ffa76d61e9e80e769807545ef3342b8ce67b2a138311c58a144`.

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
Within the blog-removal comparison window, all eleven appdata and two CT112
snapshots retained identical names, creation times and usage; snapshot-only
totals stayed 19.1155 and 38.1109 GiB respectively. The earlier 11:40 baseline
for CT112 was 38.1104 GiB. These are separate checkpoints, so the later
unchanged comparison must not be presented as exact equality with 11:40.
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
the retained restore-verified archive. An exact-name retirement helper is
published at `0d3cb49f109698c337637024881257f3950f88a8`, with fifteen passing
fixtures and independent review of its consumer/mount guards. All twenty were
removed after image completion and fresh live checks, finishing at
**19:32:15 CET**. The bounded unit exited successfully and became inactive.
All 46 receipt/archive files passed checksum readback; before/after continuity
receipts are byte-identical for containers, images, other volumes and deployment
state. The original archive/manifest and prepared rollback plan remain.
Private evidence is under
`/vault/shared/retention/ssd-cleanup-20261205/legacy-gradle-cache-cleanup`;
its `checksums.json` SHA-256 is
`fbe5876d1b1cf629a905fc013a6ca6fdbf3dc7aa2e83b9f86aaa91694b209907`.
Only exact non-force volume removals were used. Two small cancelled-preview
diagnostic directories remain retained.
Safe ownership evidence is retained at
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
All **419 selected image entries across guests** completed at **19:15:30 CET**.
The first 340 completed at 18:33:28 CET; fresh inventory checks and three
maintained dry-runs passed before the additional 79 entries were processed.
Every completed batch has a verified archive and passed its final exact-image,
protected-image and runtime checks. The final cross-guest audit passed: all
284 retained image IDs, tags, registry digests and ordered layers match the
original inventory, including all 25 protected Immich-related records.

| Guest | Before | Removed | Retained |
|---|---:|---:|---:|
| CT102 Servarr | 156 | 118 | 38 |
| CT110 Infra | 139 | 79 | 60 |
| CT112 Apps | 186 | 85 | 101 |
| CT114 Staging | 216 | 136 | 80 |
| CT115 Production | 6 | 1 | 5 |
| **Total guest-image entries** | **703** | **419** | **284** |

Docker still labels the following retained image storage as reclaimable. These
figures include required rollback, preview, manual/custom recovery, unattributed
and Immich-related images; they were deliberately protected, not selected for
deletion. They are Docker logical accounting, not additional physical SSD space
that this operation promises to release.

| Guest | Retained image count | Docker-reported reclaimable images |
|---|---:|---:|
| CT102 | 38 | 6.069 GB |
| CT110 | 60 | 8.150 GB |
| CT112 | 101 | 47.580 GB |
| CT114 | 80 | 8.674 GB |
| CT115 | 5 | 8.146 GB |

Staging now has zero Docker volumes and zero build cache. Other guests' small
volumes remain outside the selected staging-cache retirement: CT102 ten
(1.581 MB), CT110 three (15.4 MB), and CT112 fourteen (1.503 MB, two active).
No generic volume prune was run. Build cache is zero elsewhere except CT112's
149.7 MB, which remains untouched under the Immich verification-only boundary
(Docker currently reports only 475 bytes reclaimable there).

CT114's earlier export stopped before removal after a verifier format mismatch,
described below. The final pool measurement follows export cleanup and the
separately guarded twenty-volume cache retirement.

There are **39 verified recovery archives**, totaling **63,697,154,593 bytes**
(59.32 GiB), plus two retained diagnostic archives. The final private index at
`/vault/shared/retention/docker-images-20261205/index.json` passed readback with
SHA-256 `74406af3439476f38a68920aadfd72bad81da44320c42cad64e4c9f40121cc46`.
It records archive/receipt paths and hashes, ownership and retirement conditions.
Finalization checked the retained per-batch evidence; it did not repeat a full
read of every archive body or load them into an empty Docker daemon.

**125 original containers retained their IDs, images and restart counts.**
Their final start timestamps predate the original inventory; the per-batch
start-time comparisons also passed. The original 126th was CT110's scheduled
`obsidian-sync-proton-drive-run-5992351a6ab4`, a temporary `docker compose run
--rm` helper. It remained present in every CT110 batch baseline through
16:59:39 CET, then its independent Proton cycle completed successfully by
18:56:09 CET. All four success-cycle markers agree, the parent job exited zero,
and the live runner uses the expected automatic removal. Its image remains
unchanged. The Docker event buffer no longer contains the exact child-exit
event, so that timestamp is not claimed. The initial missing-container
observation is retained alongside reconciliation SHA-256
`e93856bb7f9bffd7489970dbcfdfc9dcc2a9e4065249547bf8faaf320f5b6f0a`.
Storyteller's separately described health change remains the known exception;
cleanup did not intentionally restart a container.

An independent audit found no owned cleanup/coordinator/watcher/export or guest
lock processes, active cleanup units, or cleanup timers. Private receipt
`runtime-cleanup-final.json` has SHA-256
`c891d49d63c74a028f83701ad7b9094fe563ee3ba52735ae2fb1f6a8f03b9379`.
Its collector initially stopped because `systemctl list-unit-files` returns
one for an empty matching set; only that expected-empty return-code handling
was corrected. The original attempt and diagnostic receipt are retained.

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

CT114's first batch exported and compressed successfully but failed the original
verifier's assumption that a selected image ID is always a configuration digest.
Its 25 selected IDs are OCI indexes pointing to runtime manifests and BuildKit
attestations; some share configurations, giving twenty Docker compatibility
manifest rows. The 700,785,106-byte archive remains at
`docker-images-20261205/ct114-85hdevbs/images.tar.zst`; its zstd frame check passed.
No verification/completion receipt or image deletion occurred, and all 216
CT114 images remained. The corrected verifier follows the entire selected
index/manifest/config/layer graph, including BuildKit attestations, checking
descriptor sizes/digests and ordered uncompressed runtime-layer hashes. It
rejects incomplete graphs, cycles, ambiguous runtimes and unsupported formats.
All 36 focused tests passed on Mac and Linux. A read-only check of the actual
retained archive then passed for **25 roots and 224 files**, in 14.7 seconds
with 40.3 MiB peak memory. Archive SHA-256:
`082d1806d5f1725ea971d5de7c611e42ccad684fa07f32701067ed4f9c50dbd4`.
Proof and safe classification of all remaining Staging/Production selected IDs
are retained under `docker-images-20261205/oci-index-verifier-review-tndeyo5w`.
Independent review found no blocking issue. The correction was published as
`280145b99b50c9d19725cd9f72447fed56da68c1`, with helper SHA-256
`a71925feed4d45d909b13c1dc884a27cdc5e554e97063eea3a2b524e89b78e1a`.
The initial CT114 retry used its unchanged plans on that release; the later
CT114/115/Paperless extra phase also used it. Completed selections and protected
images were not reclassified. This check proves archive integrity,
not an isolated Docker-load restore.

At the later 79-image phase, one CT114 attempt stopped before archive creation
or removal. Its 18:35:34–35 CET preflight overlapped the normal staging poller's
18:35:30–37 run, which holds the same deployment lock. The original error text
identified only `ValueError`; the measured overlap, source lock ownership and
subsequent unchanged validation support deployment-lock contention. After the
poller completed, the maintained dry-run passed for the same 68 selected and
80 protected images, and the unchanged operation resumed under fresh locks.
No guard was relaxed and no service interrupted. The private contention
receipt is `docker-images-20261205/extra-plans-20261205/preflight-contention.json`,
SHA-256 `4c392a78c6d182e675a56948809882bb3d4be3b43f40d3bd0fbf57285f977597`.
The second preflight at 18:40:04–05 CET also overlapped a poller run
(18:40:00.204–08.081). An identical bounded-unit dry-run passed afterward.
The live timer is `OnUnitInactiveUSec=2min`, recorded in
`extra-plans-20261205/poller-timer-proof.json`, SHA-256
`0d058bb2453a029c2d0be8e37fb18e69e9f2377da47a3e18b1950b4ddd874591`.
Launching promptly after a successful poller completion resolved the contention;
the timer, locks and selected plans were unchanged.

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

A later noVNC check of the actual Thunar window initially showed its cached
10.1 GiB value. Reloading alone did not update it; navigating Home and back to
File System visibly changed the root status bar to **176.3 GiB free**. The
sidebar was temporarily hidden to read that status in the narrow viewer, then
restored. No guest or file-manager restart was used.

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

A private HDD audit copy now retains 18 management, disk-growth/config/GPT and
backup-verification files (57,162 bytes) under
`/vault/shared/retention/ssd-cleanup-20261205/vm116-verification`. Every destination
byte count and SHA-256 matched; directories are root0700 and files root0600.
Its `checksums.json` SHA-256 is
`8b543ae585ed00bc4bd293ec0f86c4b01a4e32021c5c4b454d72279bd7f52d8c`.
Original receipts remain. This is evidence retention, not a backup of the VM
disk, database, workspace or account credentials; none of those contents were
copied into this audit directory.

## Final health and dashboard checks

After all twenty volume removals, the reviewed verification unit and its narrow
follow-up confirmed:

- Pulse inventory coverage for CT102/110/112/114/115 and their Docker resources.
- Homarr staging check: no row changes, seven managed apps.
- Shared monitoring: fresh fleet metrics, dashboards, datasources and rules,
  plus the authorized unique 404 probe arriving in Loki.
- Both native blog units active and both origins returning 200; all ten
  content/TLS probes and fourteen scrape targets were one.
- VM116 guest-agent ping, viewer port6080 and Skill Circuits port18084 passed.
  Root available space was 189,274,705,920 bytes (176.28 GiB); workspace
  availability was 325,500,403,712 bytes (303.15 GiB), sharing the SSD pool.

The original raw verifier failures are preserved rather than relabeled as
passes. Pulse's standalone script requires literal `rcourtman/pulse:latest`,
while the unchanged runtime uses the equivalent `docker.io/rcourtman/pulse:latest`.
The separately checked image ID/canonical tag, running/healthy state, Compose
project/WUD settings, direct/private HTTPS endpoints and canonical appdata
ownership (1000:1000, mode700) all passed. The Infra wrapper initially looked
for `/root/.env` inside the guest, while the canonical dotenv is on PVE; its
default expectation of three DDNS domains was also stale. The corrected
invocation supplied only the PVE-declared one-domain set and nonsecret optional
GPT flag, and passed. No service/configuration change was needed.

The public production URL returned 200 to ordinary curl but 403 to default
Python urllib through Cloudflare. Native origins and the maintained probes
passed. This is a client-dependent limitation; the specific Cloudflare rule
was not established or changed. These checks do not prove every client or
authenticated user journey, nor a uniformly healthy fleet: Storyteller and
the previously unhealthy Paperless remain separate gaps.

Both owned cache-cleanup and final-health units ended inactive/dead with PID0
and success. All 69 files across cleanup, health and follow-up evidence passed
checksum and private-mode readback. Under
`/vault/shared/retention/ssd-cleanup-20261205`:

| Receipt | SHA-256 |
|---|---|
| `final-health/checksums.json` | `93092994cf9adca32195164217271aab11e68f3f1da0bfceb37d8f77c64351eb` |
| `final-health-followup/checksums.json` | `fcefafb561c060284b60de6c6222f02f10718655bd74fdca5642ba5d533609b1` |
| `final-readback-20261205.json` | `fc2406b7d52ebf684d40fb7655bbaadbbf1236096be5393e506b0147b04c22fe` |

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

The homelab operator owns the retained task artifacts. No successful temporary
application containers were created by this cleanup; the archive/export units
are checked for completion separately. Retention is deliberate:

| Artifact | Reason and retirement condition |
|---|---|
| Blog/image HDD archives and their plans/receipts | Verified rollback content; keep until cleanup and remaining recovery coverage are accepted, then require explicit retirement authorization. |
| VM116 `pre-grow-200g-20261205` root snapshot and `/root/vm116-disk-expansion-20261205` receipts | Root expansion rollback/audit; keep until the expansion and a replacement recovery path are accepted. Snapshot rollback requires a separately authorized VM stop. |
| Guest `retained-before-1fde258-20261205` and PVE `/root/vm116-backup-repair-20261205` | Previous helper/marker and installation proof; keep until the new helper and scheduled-hook behavior are accepted. Previous logical dumps remain recovery data; deleting them requires separate authorization. |
| Immich verification evidence plus `/var/tmp/immich-photo-verify-20261205-ye8hzenl` | Reproducible file/hash audit; the original cache can be retired after acceptance of its checksum-verified HDD evidence copy. No Immich source/recovery data is selected. |
| Image sample, lease test, interrupted zero-byte export, failed CT114 archive and OCI regression proof, named in the image archive index | Export-format/cancellation diagnostics; retire only after the completed archive evidence supersedes them and cleanup acceptance is recorded. |
| `/root/dothomelab-cleanup-plans-20261205` and `/root/dothomelab-cleanup-releases` | Reproduce the exact selection and helper version; retain through cleanup acceptance and consolidate only after their HDD/Git recovery references are verified. |

The private HDD rollback copies live beneath
`/vault/shared/retention/ssd-cleanup-20261205/blog-staging-verified` and
`/vault/shared/retention/docker-images-20261205`. Keep them until cleanup and
remaining rollback coverage are accepted and their retirement is explicitly
authorized. They are same-host copies outside appdata PBS, not off-host backups.
Blog archives preserve numeric ownership, ACLs, xattrs and links and are compared
against live source bytes before deletion. Image archive content verification is
not a demonstrated restore into an empty Docker daemon.

Focused checks passed: 12 blog tests on Linux (including an actual tar
archive/compare/extract round trip), 36 image tests on Mac and Linux, fifteen
legacy-cache tests on Mac and Linux, four runtime cleanup tests, seven photo
verification tests and documentation link checks.
A fresh complete image inventory also confirmed all 216 CT114 image IDs survived
build-cache cleanup. A real 31 MB Docker OCI export
passed config/layer verification with unchanged container identities. Its
temporary receipt/archive is retained under
`/vault/shared/retention/docker-image-verify-l97aba11` until the production-sized
archives supersede this diagnostic copy.

Paperless-ngx was already unhealthy before cleanup. Storage measurement and
the reconciled checks above are complete; the recorded health/client/verifier
limitations remain.
The canonical checkout contains the published helper revision; the pre-cleanup
Git recovery ref is `codex/recovery-pre-ssd-cleanup-20261205` at `77c841f`.
Inspect it in a separate worktree rather than resetting an active dirty checkout.
Task worktree `/Users/rafael/.codex/worktrees/438a/dothomelab` remains active for
this operation and the pending workstation handoff; other chats' worktrees were
not removed.
