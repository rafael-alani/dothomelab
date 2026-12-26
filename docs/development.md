# Development

This repository contains Bash/Python operations scripts, Compose definitions,
service configuration, and macOS helpers. There is no local app server or
repository-wide build. Clone on the operator machine; use Python 3, Bash, and
Node for the relevant checks, plus Docker Compose for Compose validation.

PVE tools and production `/root/.env` belong on PVE. Do not copy production
secrets to a laptop or run installers/bootstrap as local development setup.
Configuration names live in [.env.example](../.env.example); the source map is
in [architecture](architecture.md#source-map).

## Choose checks for the change

Run from the repository root; select the relevant checks rather than every
suite. Production scripts target their declared PVE/Debian runtime; macOS's
system Bash may lack required features.

```bash
# Documentation
python3 scripts/check-docs.py
git diff --check

# Shell syntax (substitute the changed file)
bash -n scripts/deploy-compose.sh

# Repository-only media contract; no live access
bash provision/verify-media-contract.sh --repository
```

| Changed subsystem | Isolated check |
|---|---|
| Obsidian conflict repair | `python3 clients/obsidian/test_repair_sync_conflicts.py`; live Folder Notes/Waypoint exclusion regression |
| Saved-reference archive and boards | `python3 -m unittest discover -s hosts/infra/reference-media -p 'test_*.py'`; client virtualenv `python -m unittest discover -s clients/reference-media -p 'test_*.py'`; `node --test clients/reference-media/obsidian/test-*.cjs`; actual Obsidian playback acceptance |
| Proton archives (Linux with Bash, jq, GNU tar/coreutils) | `bash hosts/infra/obsidian-sync/tests/test-proton-identifiers.sh`; `bash hosts/infra/obsidian-sync/tests/test-proton-backup.sh`; `bash hosts/infra/obsidian-sync/tests/test-proton-readback.sh` |
| Shared observability | `python3 -m unittest discover -s hosts/infra/observability -p 'test_*.py'`; `python3 hosts/staging/test_routes.py`; CT110 `bash hosts/infra/observability/validate.sh` |
| Proton source/runtime guards | `python3 hosts/infra/obsidian-sync/tests/test_source_verification.py`; `python3 hosts/infra/obsidian-sync/tests/test_backup_runtime.py` |
| Immich update checkpoints | `python3 hosts/apps/immich/test_checkpoint.py`; actual isolated restore of the PBS-recovered dump and original files |
| Project production | `python3 hosts/production/test_production.py`; shell syntax, quiet Compose, promtool config and Alloy validation on the declared runtime |
| Staging | `python3 scripts/test_initialize_meta_egg_jellyfin.py`; `python3 hosts/staging/test_initialize_env.py`; `python3 hosts/staging/test_deploy.py`; `python3 hosts/staging/test_lifecycle.py`; `python3 hosts/staging/test_sync_homarr.py` |
| Staging dashboard | `python3 hosts/staging/test_sync_homarr.py` |
| Branchline previews | `python3 hosts/staging/previews/labrador/test_prepare.py`; `python3 hosts/staging/previews/labrador/test_cleanup.py`; `python3 hosts/staging/previews/labrador-migration/test_prepare.py`; `python3 hosts/staging/branchline/test_migration_runner.py`; `python3 hosts/staging/branchline/test_install_runner.py`; `node --test hosts/staging/branchline/test_gateway.mjs hosts/staging/previews/labrador-migration/test_ingress.mjs`; staging deploy/env/route tests above; real Compose build, fixture login and retained-data restart separately |
| Hermes VM116 | Run `python3 -B clients/codex-dev/test_hermes_zotero.py`. In `hosts/codex-dev/hermes` run `python3 -B -m unittest test_burn test_quota`, `python3 -B research/test_library.py`, `python3 -B research/test_gemini.py` and `bash -n guest.sh`. With the pinned Hermes interpreter and this directory on PYTHONPATH run the standalone `research/test_{board,direction,enroll,flow}.py` scripts in fresh processes. Verify the overlay against the pinned image and follow [Researcher](../hosts/codex-dev/hermes/README.md#researcher) for live checks. |
| Codex VM116 | `python3 hosts/codex-dev/test_configure_client.py`; `python3 hosts/codex-dev/browser/test_install.py`; `python3 -m py_compile hosts/codex-dev/provision.py hosts/codex-dev/configure-client.py hosts/codex-dev/browser/install.py hosts/codex-dev/branchline/install.py`; PVE provisioner/client configurator `--dry-run`; cloud-init, virtiofs, account execution and actual MCP browser interaction verified separately |
| VM116 persistent desktop | `python3 hosts/codex-dev/workstation/test_install.py`; `python3 clients/codex-dev/test_sync_skills.py`; `python3 -m py_compile hosts/codex-dev/workstation/*.py clients/codex-dev/sync-skills.py`; `bash -n clients/codex-dev/open-desktop.sh 'clients/codex-dev/Remote Development PC.command' hosts/codex-dev/workstation/install-desktop-app.sh hosts/codex-dev/workstation/install-editor.sh hosts/codex-dev/workstation/editor.sh hosts/codex-dev/verify-workspace-recovery.sh`; `node --check hosts/codex-dev/workstation/verify-disconnect.mjs`; actual disconnect/browser acceptance in the [runbook](../hosts/codex-dev/README.md#independent-agents-and-a-visible-desktop) |
| VM116 Skill Circuits environment | `python3 hosts/codex-dev/workflows/skill-circuits/test_export_inputs.py`; `python3 hosts/codex-dev/workflows/skill-circuits/test_prepare.py`; `python3 hosts/staging/previews/labrador/test_prepare.py`; actual bounded build, private Compose validation, fixture UI and E2E acceptance in the [runbook](../hosts/codex-dev/README.md#first-development-cohort-and-source-access) |
| VM116 development database recovery | `python3 hosts/codex-dev/workflows/skill-circuits/test_backup.py`; read-only live identity plan, private logical dump and isolated same-image restore in the [runbook](../hosts/codex-dev/README.md#skill-circuits-database-recovery); enroll only the optional VM116 pre-snapshot hook after acceptance |
| Private Codex dashboard tile | `python3 -m unittest discover -s hosts/infra/homarr -p 'test_*.py'`; `bash -n hosts/infra/homarr/apply-managed-apps.sh`; retained SQLite backup and live `--codex-only` apply checks |
| Production dashboard / runtime cleanup | `python3 hosts/infra/homarr/test_production_board.py`; `python3 scripts/test_cleanup_runtime.py`; Bash syntax for affected restore-test/apply scripts |
| Exact legacy staging Gradle cache retirement | `python3 scripts/test_remove_legacy_gradle_caches.py`; read-only live archive/content/consumer checks before the explicitly scoped removal |
| Obsidian blog publisher | `npm ci --prefix hosts/infra/blog-publisher`; `npm test --prefix hosts/infra/blog-publisher`; `python3 hosts/infra/blog-publisher/test_install_vault.py`; `python3 hosts/infra/blog-publisher/test_run.py`; `python3 hosts/staging/test_editorial.py`; `python3 hosts/staging/test_deploy.py` |
| Public blog tunnel | `python3 -m unittest discover -s hosts/infra/blog-tunnel -p 'test_*.py'`; shell syntax and quiet Compose on CT110 |
| WUD | `python3 hosts/infra/wud/test_run_updates.py`; `node --test hosts/infra/wud/test_compat.cjs` |
| n8n owner recovery | `python3 hosts/infra/n8n/test_owner.py`; existing owner state is preserved; `--verify-login` separately tests initial credentials |
| Routine OS/cache maintenance | Bash syntax on PVE; `systemd-analyze verify` on the installed unit; `/usr/local/sbin/dothomelab-os-update --dry-run` on PVE (refreshes metadata, no package/cache mutation) |
| Optional Paperless-GPT | `python3 hosts/apps/paperless-gpt/test_policy.py`; `python3 hosts/infra/homarr/test_optional_service.py` |
| Aurral integrations | `python3 hosts/apps/aurral/test_configure.py`; authenticated `flow-acceptance.py --verify --navidrome` on CT112 after loading the deployment dotenv (no generation) |
| Contentflow recovery | `prepare.py` verifies retained source/image hashes; `verify.py` checks the exact image, narrow mounts and real n8n-to-Contentflow health on CT110; an isolated image-load/clean-host restore remains a separate check |
| Native blog review inputs | `python3 hosts/blog/test_build.py`; `bash -n hosts/infra/blog-publisher/export-review.sh` |
| Storyteller | `python3 hosts/apps/storyteller/test_reconciler.py` |
| Soularr | `python3 hosts/servarr/soularr/test_request_scoped_soularr.py` |
| Shelfarr / qBittorrent access | `python3 hosts/servarr/shelfarr/test_qbittorrent_access.py`; live Shelfarr verifier checks persisted and effective access policy |
| Cross-seed | `python3 hosts/servarr/cross-seed/test_configure.py` |
| ECHO profile / podcasts | `python3 clients/snowsky-echo/test_install_hifimule_profile.py`; `python3 clients/snowsky-echo/test_sync_pinepods_to_echo.py` |

The workstation installer's 19 tests include preserving older/newer Svelte
extension versions, installing the pinned version only when absent, and stopping
after inventory failure or mismatched installation readback. Separately, a real
`.svelte` CSS diagnostic appeared and cleared after repair in Restricted Mode.
Svelte compiler diagnostics are disabled in that mode; completion and debugging
remain untested. See the [desktop runbook](../hosts/codex-dev/README.md#independent-agents-and-a-visible-desktop).

Validate Compose with `docker compose --env-file <safe-env> -f <compose> config
--quiet`. Local placeholders must never be deployed; `.env.example` may leave
required values empty. Production validation follows [operations](operations.md#deploy-a-production-change).

Branchline application/CLI tests belong to its source repository. The
[preview runbook](../hosts/staging/branchline/README.md) owns the paired runtime
release; the [VM runbook](../hosts/codex-dev/README.md) owns SSH setup. Keep UI
selection tests, authenticated Git round trips and real preview acceptance
distinct: mocked runner responses do not demonstrate a working Labrador build.

## Verification limits

The docs checker covers required pages, local links/heading anchors, and history
navigation. It does not fetch external URLs, execute examples, or validate prose
and UI behavior. Live verifiers can mutate test state: WebDAV writes/deletes
probes and restore tests retain isolated containers/data. Read a verifier before
running it. A prose edit does not need the full fleet verifier.

Guest sync exports committed `HEAD`, not local edits. Record the intended
revision and actual checks; keep secrets out of logs and evidence. See
[CONTRIBUTING](../CONTRIBUTING.md) for completion expectations.
