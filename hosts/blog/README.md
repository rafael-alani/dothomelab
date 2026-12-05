# Native static blog publication

Obsidian saves trigger publication without a Git commit, Docker build, test gate,
manual approval or deployment poll. Refresh the browser to see the new files.
`published` updates the public site and preview; `draft` removes the article and
its assets from public output and retains the private preview.

## Flow and ownership

1. Syncthing receives the Mac edit on CT110. A native Python service long-polls
   its local index events, debounces 0.5 seconds, then runs the Node exporter.
2. The exporter uses Syncthing file deltas, cached source text and hardlinked SSD
   media. Unchanged map dependency graphs are reused; editing a selected source
   or adding a matching missing note invalidates its graph. Restarts reconcile the full index once; warm runs inspect changed paths.
   Completed exports atomically replace staging `editorial/current.json`.
3. PVE's `dothomelab-blog-publish.path` immediately invokes `publish.py`. It
   hardlinks only the published tree and filtered history/manifest into production
   appdata, then builds both environments concurrently. New exports during a build
   are picked up before the worker exits.
4. Native builders retain installed code, dependencies and Astro/map caches. They
   replace imported content completely, generate once, build Astro and switch a
   symlink. Native nginx serves files on the existing guest port 8084. Only changed
   redirects require nginx reload. HTML/assets revalidate on browser refresh.

The blog application owns its portable static build and optional
`STATIC_OUTPUT_DIR`. This directory owns host assignments in `environments.json`,
nginx, native toolchain, triggering and publication. The website has no vault
mount, database or runtime secret. CT115 never receives preview content or the
private listening media. Existing proxy access controls, TLS and separate
analytics identities remain in place.

Content refreshes use the installed code revision. Staging's existing branch
poller updates code from `origin/staging`; explicitly requested production code
releases update `origin/main`. Content publication does not wait for either.

## Install and recover

After synchronizing the committed repository into the guests, run on PVE:

```sh
pct exec 114 -- bash /opt/dothomelab/hosts/blog/install-web.sh
pct exec 115 -- bash /opt/dothomelab/hosts/blog/install-web.sh
pct exec 110 -- bash /opt/dothomelab/hosts/infra/blog-publisher/install.sh
bash hosts/blog/install-publisher.sh
```

On the Mac, reduce the vault watcher delay from ten seconds to one with
`python3 hosts/blog/configure-client.py --vault /path/to/vault`. It updates only
that folder's watcher settings through the local authenticated API. Refresh the
installed authoring guide with the publisher's `install-vault.py --refresh-authoring`.

`measure.py --vault /path/to/vault --output /path/to/results.json` creates one
explicitly temporary article, measures HTTPS publication/edit/draft/republish/delete
and removes its own note. Run only when public timing probes are in task scope.

The installers retain dependencies between runs. The web installer enables but
never starts the listener before a build. During the one-time Docker migration,
build first, stop only the corresponding old blog web container and start
`dothomelab-blog-web.service`; other Docker services remain independent.
`publish.py` starts the native listener after a successful build. A production
`current.json` enrolls an already activated site; a new scaffold stays private
until its initial explicit activation. Full recovery reuses retained code/content
metadata and rebuilds replaceable guest-root files; npm/Git access is required if
those caches were lost.

Native state:

- `/srv/appdata/docker/<environment>/blog/editorial`: immutable editorial inputs.
- `blog/current.json` and `previous.json`: code/content revisions and stage timings.
- `/var/lib/dothomelab-blog`: disposable Git mirror, installed workspace, caches
  and `site/<release>/client`. `site/current` selects the served release. Only the
  current and previous generated sites remain; redundant code extraction copies
  are removed after success. Git history and editorial inputs remain retained.
- `/var/lib/dothomelab-blog-publisher`: native exporter dependencies on CT110.

## Retire the legacy Docker blog copies

On PVE, `scripts/archive-legacy-blog.py` plans by default. Its exact selections
are `staging-builds` and `production-builds` (the old guest-root blog build
trees), `staging-static`, and `staging-releases` / `production-releases` (only
the corresponding old blog appdata subdirectories). It never selects native
`/var/lib/dothomelab-blog`, editorial inputs, configuration, deploy keys, release
metadata or another application. Both current and previous native sites, their
Git object connectivity, serving pointer and HTTP health must pass first.

```bash
python3 scripts/archive-legacy-blog.py --target staging-builds
# After reviewing that exact plan, repeat its selection with an unused archive path:
python3 scripts/archive-legacy-blog.py --target staging-builds --apply \
  --archive-dir /vault/shared/retention/ssd-cleanup-20261205/blog-reviewed-1
```

Repeat `--target` for other reviewed selections. Run one archive job at a time.
Apply creates private uncompressed GNU tar archives on HDD, preserving numeric
PVE ownership, hardlinks, safe internal symlinks, ACLs and extended attributes.
It compares archive contents against the source, records SHA-256, syncs the
archive, then rechecks source metadata fingerprints and live ownership under
the existing build/deployment locks before removal. Changed sources, escaping
symlinks, nested mounts, container references or live process consumers refuse
cleanup. Long archival does not hold the native publication lock. A failure
retains the archive and receipt; a deletion failure can leave a partial source,
so inspect its recorded phase before retrying. Never prune these archives as
part of ordinary build-cache cleanup.

To inspect rollback, enter the selected target's private archive directory and
restore into a **new empty** directory, never over a live tree:

```bash
sha256sum --check SHA256SUMS
mkdir -m 0700 restore-inspection
tar --extract --numeric-owner --same-owner --same-permissions --acls --xattrs \
  --file source.tar --directory restore-inspection
```

The receipt records the original PVE path and guest identity. Keep the PVE UID
mapping when returning a reviewed restored tree; guest-root archives are not
intended for extraction directly inside an unprivileged guest. The full archive
comparison verifies the retained copy; it does not prove a live application
rollback. `/vault/shared` is outside appdata PBS, and this retained copy is on
the same host, not an off-host backup. Test with
`python3 scripts/test_archive_legacy_blog.py`; its GNU-tar round trip requires
the declared Linux runtime.

Read `journalctl -u dothomelab-blog-publisher` on CT110 and
`journalctl -u dothomelab-blog-publish` on PVE for export/build timings. A failed
export/build leaves the last served files; correcting the source triggers another
attempt. To retry immediately, restart the exporter service or start the PVE
publication service. These are operational diagnostics, not edit-time gates.

For a stateless rollback, pause the PVE path and CT110 publisher, point
`site/current` at the retained previous complete release and reload native nginx.
Restore the matching `current.json` before resuming, or the next content event
will build from the newer recorded code. Keep the last Docker images/release
metadata from migration until native rollback/rebuild is verified. Analytics
state is separate and must not be rewound with website files.

## Review exporter changes privately

An exporter code change can alter both editorial trees. Before production
authorization, generate a separate private snapshot using the committed guest
archive on CT110, then select it on CT114:

```sh
pct exec 110 -- bash /opt/dothomelab/hosts/infra/blog-publisher/export-review.sh
# Use the revision printed by the export above.
pct exec 114 -- python3 /opt/dothomelab/hosts/blog/build.py \
  --environment staging --refresh-code --review-input REVISION
```

The exporter uses an isolated guest runtime and
`staging/blog/review-editorial`; it neither replaces CT110's active exporter nor
writes the watched live editorial pointer. The staging builder records
`review-input.json` and keeps that snapshot selected across code polling and
normal publication triggers. Staging Obsidian edits are therefore frozen at that
snapshot during review. Run the review export and select its new revision to
refresh it. Production ignores review input selection and retains normal content
publication. The flags reject production use.

After installing an accepted exporter through its normal installer, resume
automatic staging content with `build.py --environment staging --live-input`.
The same command cancels a review; select a compatible earlier code revision
when reverting a candidate that requires new exporter metadata. The review
snapshot/runtime remain retained until acceptance or cancellation is verified;
infrastructure owns their cleanup. Normal site retention still preserves the
current and previous generated releases.

## Monitoring

Native nginx emits sanitized JSON to journald with
`SYSLOG_IDENTIFIER=dothomelab_blog`. Existing scoped Alloy collectors label
staging and production separately. Existing Prometheus HTTP probes cover the
native origins and HTTPS routes; Pulse covers the guests, while the web server
is now a systemd service rather than a Docker container. Existing Homarr URLs
remain unchanged. See the [production runbook](../production/README.md) and
[shared observability](../infra/observability/README.md).
