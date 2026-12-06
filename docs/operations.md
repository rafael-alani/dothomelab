# Operations

Run host commands on `root@192.168.0.250` and enter LXCs with `pct exec`.
Follow [AGENTS](../AGENTS.md) and the [affected service runbook](reference/service-policies.md)
for authorization, data risk, and special upgrade requirements.

## Inspect before changing

Use the affected guest/service rather than inspecting the fleet for every edit:

```bash
# On PVE; read-only
pct list
zpool status -x
pct config 112
pct exec 112 -- docker ps --format 'table {{.Names}}\t{{.Status}}'
pct exec 112 -- cat /opt/dothomelab/DEPLOYED_COMMIT
systemctl show dothomelab-appdata-backup.service \
  -p Result -p ExecMainStatus -p InactiveEnterTimestamp
systemctl show dothomelab-wud-update.service \
  -p Result -p ExecMainStatus -p InactiveEnterTimestamp
```

For mount/permission issues inspect `findmnt`, `stat`, `namei`, and all consumers.
For access failures check client DNS/routing, NPM policy/upstream, then direct
service health. Read bounded logs privately; do not dump environments, raw
Docker inspection, or expanded Compose into task output. See
[user troubleshooting](../USER_DOC.md#troubleshooting) and the
[proxy runbook](../hosts/infra/proxy/README.md).

## Deploy a production change

An agent needs an explicit production deployment request in the active prompt.
For generated applications on CT115, use the [production runbook](../hosts/production/README.md)
and its gated activation command. A main-branch push alone never deploys.
The generic shared-environment helper rejects CT114/115.

1. Establish affected data, downtime, rollback, and acceptance checks. Routine
   changes use scheduled backup evidence; schema/data mutations need focused
   rollback. Apply the [development checks](development.md).
2. Commit the intended change and check out that revision on PVE. Guest sync
   exports `HEAD`, not local edits. It moves an existing
   `/opt/dothomelab.previous` to a dated retained path before replacing it. CT110
   sync/deploy rejects candidates that remove the installed Proton source checks;
   its [protected backup runtime](../hosts/infra/obsidian-sync/README.md#protect-the-installed-backup-runtime)
   remains independent of the shared guest archive.
3. Sync the affected guest, run its documented preparation/deployment, and then
   focused verification. Preparation can mutate configuration/mounts; verifiers
   can write probes or create retained test data. Read them first.
4. Confirm `DEPLOYED_COMMIT`, endpoint health, DNS/TLS, and the affected user
   journey. Record results and limits. A code revert cannot undo a schema change.

Example for an already reviewed Navidrome rollout, on PVE:

```bash
scripts/sync-guest-repo.sh 112
pct exec 112 -- /opt/dothomelab/hosts/apps/navidrome/prepare.sh
scripts/deploy-compose.sh 112 hosts/apps/navidrome/compose.yaml
pct exec 112 -- /opt/dothomelab/hosts/apps/navidrome/verify.sh
```

The generic deploy helper temporarily copies mode-0600 `/root/.env` into guest
`/run`, validates Compose quietly, **pulls current tags**, and runs `up -d`, then
removes the temporary env. Review image policy first; use the special runbook
for exact-image repairs, coupled upgrades, or CT114's scoped environment.

CT102/110/112/113 share the intended infrastructure revision. CT114/115 can
retain independently released helper archives: a shared-service repair must
not silently change their next application build. Fleet verification requires
their archive markers to identify retained Git commits and uses the project
verifiers for installed application/data state. Record those separate revisions;
a valid marker alone does not establish an up-to-date or accepted release.

## Updates

Successful scheduled appdata backup hands off through `OnSuccess` to
[routine host maintenance](../hosts/common/README.md): same-release Debian/PVE/PBS
package updates and bounded Staging/Production build-cache cleanup. Then
[WUD](../hosts/infra/wud/README.md) updates eligible containers sequentially with
health checks and retained images. There is no separate update timer or automatic
PVE reboot. Backup success does not prove maintenance succeeded; inspect the
handoff journal before retrying.

[Service policies](reference/service-policies.md) identify manual cohorts and
busy-job guards. [Staging](../hosts/staging/README.md) instead owns branch builds,
independent data generations, failed-candidate holds, and data-aware rollback.

[Branchline](../hosts/staging/branchline/README.md) is a staging exception: its
web and native runner are manually released together, and its stable Git/preview
state is not rolled back with web code. Explicit Stop deletes the live preview
and database after verifying its protected recovery archive; closing a browser
leaves previews running. Capacity limits bound concurrent work. The separate
[Codex VM116 runbook](../hosts/codex-dev/README.md) owns SSH provisioning and
authentication; VM101 remains untouched.

## Service monitoring and dashboard enrollment

Apply these checks when adding, moving, renaming, or retiring a service:

1. Follow the [Pulse runbook](../hosts/infra/pulse/README.md). Containers on an
   enrolled Docker host are discovered automatically. For a new Docker LXC,
   update `PULSE_DOCKER_CTIDS`, enroll its agent, and keep bootstrap consistent.
   On PVE, run `python3 hosts/infra/pulse/configure-monitoring.py --verify` and
   confirm the affected containers appear online. PVE guest discovery alone
   does not prove monitoring of applications inside a VM or native processes;
   record those gaps explicitly. Container health is not an end-to-end uptime probe.
2. Give each user-facing application or administration UI a working Homarr tile
   on the appropriate private board. For shared services, maintain
   `hosts/infra/homarr/reconcile-managed-apps.sql` and its apply-script checks;
   inspect the script, retain a current SQLite rollback copy, and verify the
   affected board and destination after applying. Background workers, databases,
   and caches need Pulse coverage but no standalone tile unless they have a
   useful UI. Preserve user-owned tiles and existing access restrictions.
3. Staging projects use the [Staging board sync](../hosts/staging/README.md#push-a-staging-release).
   Verify its registry and `python3 hosts/staging/sync-homarr.py --check` on PVE.
   Shared administration UIs and production sites need their own managed tiles;
   the staging sync does not discover them. Dashboard enrollment does not
   authorize production activation or public exposure.
4. Report the verified Pulse host/container coverage, board and destination URL,
   and any exceptions. Retire only the affected managed entries when a service
   is removed; keep unrelated tiles, telemetry history, and rollback material.

VM116's SSH-only desktop uses the managed Homarr **Admin** tile from
`reconcile-codex.sql`. For that tile alone, run the reviewed
`hosts/infra/homarr/apply-managed-apps.sh --codex-only` inside CT110 after quiet
Compose validation. The helper retains a SQLite backup and checks every Admin
layout; it leaves other boards unchanged. Its localhost destination requires the
operator's SSH tunnel, so server-side ping is disabled. See the
[VM desktop runbook](../hosts/codex-dev/README.md#independent-agents-and-a-visible-desktop).

## Runtime cleanup

Before creating or retaining migration/release artifacts, apply the
[retention lifecycle](#retention-lifecycle); completion includes reconciling its
retirement work, not only stopping old containers.

At test, migration and release completion, inventory all affected guests, including
CT114/115. Classify running services, successful temporary tests, retired runtimes,
failed diagnostics, disposable build cache and durable rollback material. A name
containing `migration` or an image-update warning does not establish that a
container is disposable. In particular, the `immich_migration_*` names are live
production services; local staging/production images need their Git deployment
path rather than registry update checks.

Explain exact cleanup targets and retained material before mutation. Successful
restore tests remove their stopped containers (and their private test network
where applicable), retaining restored data and evidence. Failed tests stop and
report the retained containers for diagnosis. Record owner, reason, recovery path
and the condition for removing any retained artifact; keeping an artifact is an
explicit exception, not an indefinite silent default.

For already retained containers, use `scripts/cleanup-runtime.py` inside the
owning guest through `pct exec`. It plans by default; `--container NAME` is
repeatable and `--apply` executes that exact selection. It refuses disagreement
between Docker's list/inspect lifecycle states, preserves bind mounts, volumes,
networks and images, and saves credential-bearing container metadata under the
guest's canonical appdata `runtime-cleanup/` with mode 0600. Never print or copy
that metadata into Git. Recreate a removed service from its retained Compose
revision, image and data; the saved inspection identifies original mounts,
including anonymous volume names. Removed writable container layers and build
cache are not backed up by this helper; durable state must already be mounted.
If a migration moved a read-only Git configuration, `--source-archive PATH`
requires the missing file in a retained guest archive with `DEPLOYED_COMMIT`;
the archive path is saved with the cleanup metadata. Missing writable data fails.

CT110/114/115 may additionally use `--prune-build-cache` after an authorized cleanup:
the helper takes its cleanup lock (and the deployment lock on CT114/115) and
prunes unused default-builder cache to a 5 GB target, keeping all existing image
IDs and data generations. Cache is regenerated
by later builds. Cache shared with retained images can keep Docker's reported
total above the target. Check disk usage after the operation; reclaimable estimates
and ZFS free-space gains differ. Under capacity pressure, an authorized unused-cache
cleanup can use `--prune-build-cache 0GB` to retain no disposable build cache;
the same image, container and durable-data preservation checks still apply.
No timer or broad `system prune`, image/volume prune,
release-generation deletion, or automatic production deployment is introduced.
Deleting retained images, datasets, dumps or generations still needs the explicit
authorization and verified rollback in [AGENTS](../AGENTS.md).

Before declaring completion, compare running containers and retained images,
verify the affected application URLs and shared monitoring, run Pulse coverage
and the Staging Homarr sync check, and inspect the changed board. Removed Pulse
resources may take an agent reporting cycle to disappear; preserve historical
telemetry. Separate guest quotas from shared-pool usage when reporting capacity;
see [the storage display explanation](../USER_DOC.md#understand-pulses-storage-display).

For explicitly authorized unused-image cleanup, `scripts/archive-unused-images.py
PLAN.json` checks one reviewed guest plan; `--apply` archives and then removes
only its exact image IDs without force or parent pruning. The private plan lists
ordered layers, tags/digests, protected IDs and hashes of applicable release and
preview state files. Inspect every container, current/previous release, ready or
built preview, WUD rollback and custom recovery image when preparing it. An image
without an attributable reference is retained. Immich and its database images
remain verification-only for the December 5 cleanup.

Docker export can materialize temporary tar data inside the guest before writing
the HDD archive. Partition a large reviewed set into small disjoint batches,
prove their union is unchanged, and leave guest/pool headroom for each export.
The guest export wrapper ties its child to a private input-pipe lease so stopping
the PVE caller also cancels that owned export; never kill the Docker daemon or
manually remove its internal temporary directories.

Archives and receipts live under private HDD
`/vault/shared/retention/docker-images-20261205/ct*-*/`. The helper checks every
saved image config and uncompressed layer hash, compressed archive SHA-256,
container identities, protected images and release metadata before removal.
For an OCI index identity, verification follows its content-addressed
index/manifest/config/layer graph and checks descriptor sizes and digests;
the image ID need not equal the runtime configuration digest. Shared runtime
configurations do not reduce the required coverage of selected index IDs.
See the [OCI index](https://github.com/opencontainers/image-spec/blob/main/image-index.md)
and [descriptor](https://github.com/opencontainers/image-spec/blob/main/descriptor.md)
contracts.
It serializes backup/update and guest deployment/build operations. Unsupported
archive formats or changed state stop cleanup; keep partial receipts for review.
These are same-host retention copies outside appdata PBS, not an off-host backup
or a demonstrated clean-daemon restore. Recovery starts by checking the SHA-256
in `verified.json`, loading `images.tar.zst` into an isolated compatible Docker
daemon and comparing image IDs/layers against `plan.json`; restore its recorded
tags only after review. Registry digest associations are not promised by local
image loading. Keep these archives until the operator accepts the remaining
rollback coverage and explicitly authorizes their retirement. The focused check
is `python3 scripts/test_archive_unused_images.py`.

The December 5 staging cleanup also has an exact legacy-cache retirement tool,
`scripts/remove-legacy-gradle-caches-20261205.py`. It accepts only the twenty
fixed anonymous Gradle volume names from the restore-verified November 24
archive, with no general volume-prune interface. After the image cleanup has
finished and the operator has reviewed the exact target/rollback plan, run its
`--execute-exact-20-after-images-done` action on PVE. It takes the existing
backup/update/staging/build locks, rechecks archive and live contents, refuses
container/configuration/open-file consumers, preserves other volumes/images and
container identities, and uses only non-force `docker volume rm` for those names.
It stops at the first discrepancy and retains per-volume intent/result receipts
under `/vault/shared/retention/ssd-cleanup-20261205/legacy-gradle-cache-cleanup`.
Do not rerun an uncertain partial operation; reconcile its receipts first.
Rollback recreates the recorded volume names, driver and labels, then restores
their archived cache contents and ownership/modes; Docker creation timestamps
are new. Keep the original archive/manifest and its verified private HDD copy.
The focused fixture check is `python3 scripts/test_remove_legacy_gradle_caches.py`.

## Retention lifecycle

The [December 5 storage review](evidence/2026-12-05-ssd-cleanup.md#why-storage-accumulated)
found old migration copies and release/image history surviving alongside their
replacements. The existing build-cache cap does not retire those data classes.
Apply this procedure when preparing a migration, release, recovery test or
cleanup; record the decisions in its existing evidence report and private
artifact manifest, rather than creating another inventory system.

1. Inventory existing recovery coverage and copies before making another.
   Identify which exact data/revision each protects, whether its recovery method
   is verified, and which live consumers still need it. Reuse an adequate
   scheduled backup or verified archive; justify any additional copy by the
   specific recovery gap. Rebuildable caches need no new archive by default.
2. Budget both source and copy, including export scratch space. Separate SSD/HDD
   allocation, snapshot-held blocks and logical Docker sizes. Bulk retired build
   outputs need an explicit reason to stay on SSD. Moving recovery material to
   HDD frees SSD capacity but still consumes storage and needs retirement.
3. Before retaining a new artifact, record its exact path/ID, measured size,
   owner, creation date, purpose, restore evidence/limits, review date and concrete
   retirement condition. Name the missing test or decision and who must resolve
   it. A review date prompts a decision; it never authorizes deletion by age.
   Keep credentials and sensitive manifests outside Git.
4. At cutover or test completion, reconcile each old copy against the accepted
   replacement and current/previous release, preview and data references.
   Complete authorized retirement in the same task after its guards pass.
   Otherwise hand over the exact retained paths, bytes, remaining acceptance or
   authorization, owner and next review date. Revisit outstanding items before
   another operation creates more copies; "keep for safety" is not a sufficient
   retirement condition. Unique durable data remains protected.
5. At handoff, report new, reused, removed and still-retained artifacts and the
   measured pool change. Verify that successful temporary jobs have ended.
   Retire superseded diagnostic copies when authorized evidence retention is
   satisfied, while preserving the authoritative recovery copy and receipt.

This procedure preserves the [permission boundaries](../AGENTS.md#permission-and-rollback-boundaries).
It introduces no automatic archive/image/volume deletion. Existing retained
material still requires reference checks, applicable rollback verification and
explicit task authorization; generic prune commands are not this lifecycle.

## Synchronize personal worker skills

The [agent instruction](../AGENTS.md#personal-skill-synchronization) makes this
part of editing an already installed personal skill during work in this repo.
Local sources are `/Users/rafael/.codex/skills/<name>`. VM101 has a separate
Symphony catalog at `/etc/openhands-symphony/skills.json`; these files do not
automatically sync through Syncthing. This is an agent completion workflow,
not a background watcher or a change to VM101's recovery scope.

1. Inspect the selected live catalog entries over `ssh afa@192.168.0.126`.
   Confirm the names are already installed and record the catalog digest.
   Read the installed `/opt/openhands-symphony/scripts/install_skill_catalog.py`
   before executing it. Use that version locally for packaging; a source-checkout
   copy is suitable when its checksum matches the installed script.
2. Validate each changed skill and its referenced resources. Package only the
   selected directories with the installer's `pack` command, using a fresh output
   directory. Include supporting files, not just `SKILL.md`; review for secrets.
   The installer checks file types, sizes, credential patterns, and hashes.
3. Copy the bundle to a fresh directory under `/home/afa` on VM101. Confirm the
   catalog has not changed since inspection, then run the installed installer:

   ```bash
   # Mac: use a verified copy of the installed installer and a fresh bundle path.
   python3 /path/to/install_skill_catalog.py pack \
     --source /Users/rafael/.codex/skills --skill document-creation \
     --output /tmp/selected-skill-bundle
   # VM101: substitute the exact uploaded bundle path.
   sudo -n python3 /opt/openhands-symphony/scripts/install_skill_catalog.py install \
     --bundle /home/afa/selected-skill-bundle
   ```

4. Verify as `openhands-agent`: the catalog resolves each selected name to the
   new immutable release, its embedded instructions match the local `SKILL.md`
   after the installer's resource preamble, and every resource matches the bundle
   manifest and is readable. Compare the retained prior catalog to confirm all
   unrelated entries are unchanged. Report the release and verification result;
   failed access or validation leaves synchronization incomplete.

The installer retains `catalog-before-<sha256>.json` and immutable resources under
`/opt/openhands-symphony-skills/releases/`. Keep them for rollback and accepted
tasks. Restore the previous catalog only if there have been no intervening
catalog updates; otherwise restore just the affected entries while preserving
later changes. No service restart is required. Newly accepted tasks resolve the
updated catalog; existing accepted tasks, retries, and inline instruction copies
retain their original text. Do not edit notes or trigger work during synchronization.

## Backup and recovery

| Material | Protection / required input |
|---|---|
| Git | Clone the intended committed revision |
| Appdata and `/root/.env` | Daily encrypted PBS job; supported database hooks prepare logical/SQLite recovery copies |
| Native identities and HAOS VMA | Included under appdata; sensitive recovery material |
| `/vault/shared` | Excluded, including shared binds presented beneath appdata paths |
| Proton's Obsidian/photos/environment scope | Not protection until authenticated, run, restore-tested, and enabled |
| LXC roots | Rebuildable; not recovery inputs |
| VM116 | Workspace under appdata; explicit runtime provisioner, no completed VM/workspace restore proof |
| Branchline previews | Stable Git, queue, artifact bundle and per-preview database/seed state under staging appdata; no MySQL restore proof |
| VM101 | Outside this repo's recovery scope |

The [PBS runbook](../backup/pbs/README.md) owns snapshot/freeze, retention,
verification, and restore procedures. PBS is on this physical host; keep its
encryption key off-host. A successful job exit alone is not restore evidence.

For full recovery follow [rebuild.md](rebuild.md), including prerequisites,
`--dry-run`, `--appdata-source`, and `--restore-latest`. Existing guests are
retained; absent VM104 uses its [verified VMA](haos-vm.md). For one application,
use its runbook and matching database version; retain current and restored data
until identity, records, files, progress, and a representative workflow pass.
[Status](status.md) links actual recovery evidence and outstanding tests.
