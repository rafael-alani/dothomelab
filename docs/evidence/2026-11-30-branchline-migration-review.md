# Branchline migration review readiness — 2026-11-30

The request is to review Librador, Labracore and Labradoor through Branchline,
including a running Skill Circuits UI consuming the migrated versions. The
application migration and runtime integration checks are distinct from making
their source available for review. Existing application branches, user changes,
production data and the default Skill Circuits workspace are preserved.

## Repository review

The initial live catalog contained only the default Skill Circuits workspace;
there was no GitHub account connection. These application repositories use
TU Delft GitLab, and the Boot 4 branches are local. No GitLab access or application
publication was used for this task.

Branchline staging and the native preview runner were released together at
`3a9e7bd8270c190d69ad39ea9f696017ceb11147`. The importer now registers independent
`local-*` workspaces in the existing repository picker, with the same identity
used by HTTP, MCP, language sessions and Git transfers. Existing workspace IDs
are refused rather than overwritten. Only committed source is imported;
untracked application configuration and local working edits are excluded.

| Workspace | Comparison | Changed files |
|---|---|---:|
| [Librador](https://branchline.staging.rafael.media/?repository=local-librador&from=baseline&to=migration) | `badd1d7` → `76187ea`, Boot 4 OpenRewrite branch | 13 |
| [Labracore](https://branchline.staging.rafael.media/?repository=local-labracore&from=baseline&to=migration) | `ea7be6c` → `b59cd3e`, Boot 4 OpenRewrite branch | 66 |
| [Labradoor](https://branchline.staging.rafael.media/?repository=local-labradoor&from=migration&to=boot4) | `2fe33b7` → `73ad026`, Boot 4 consumer compatibility | 12 |
| [Skill Circuits](https://branchline.staging.rafael.media/?repository=local-skills-boot4&from=baseline&to=integration) | `b92bd29` → `cb68b312`, combined Boot 4 integration | 10 |

The initial Door snapshot is not a Boot 4 migration. The local migration report
records Boot 4 work for Librador and Core only. Its original
`cda96f5` → `2fe33b7` comparison remains available. The new `boot4` node records the subsequent compatibility changes separately.

The private workspace directories are under
`/srv/appdata/docker/staging/branchline/workspace/repositories/local-<name>`.
Every imported Git ref matched its recorded local SHA, and `git fsck` passed
before registration. Existing default plans and refs were not replaced.

Verification performed:

- 25 real-Git import, workspace, HTTP and planning integration checks passed,
  including repository isolation, edit/undo, MCP selection, bundle export,
  path validation and refusal to overwrite existing workspaces.
- Browser assets built; `git diff --check` passed.
- Live HTTPS graph/diff, file-tree and architecture endpoints worked for all
  four workspaces. Their changed-file counts match local Git.
- An authenticated Chromium session opened each `build.gradle.kts` diff and
  switched repositories through the picker without page errors. An early
  file click during loading was being silently ignored; file controls now
  disable while loading. Four browser regression checks passed, and live
  Java editing connected to Eclipse JDT. The Core screenshot was inspected.
- A fresh installed stdio MCP process discovered and read all four workspaces,
  and retrieved the migration preview state. The Mac
  Codex configuration points to the immutable matching integration bundle;
  existing chats retain their previously loaded tool schema until reconnected.
- The default runner retained sixteen ready previews and nine built previews
  waiting for capacity, with unchanged active limit sixteen.

Local browser evidence and exact source manifest are retained under
`/Users/rafael/Repos/branchline/.data/migration-review-20261130`. The Mac's prior
Codex configuration is retained privately as
`/Users/rafael/.codex/config.before-branchline-local-repositories-20261130.toml`.

## Runtime integration

The selected Core source is compiled on CT114 together with pinned Skills source
and a verified offline dependency bundle. This uses the existing E2E Docker
recipe and fixture SQL, with a fresh MySQL 9 database. Java/frontend compilation
is offline; public image/package retrieval is limited to build preparation.
The running network is internal, preventing GitLab release-history calls and
production integrations. No GitLab fetch, push, API or test traffic was used.

| Component | Local branch / source | Verified commit |
|---|---|---|
| Librador | `codex/boot-4-openrewrite` | `76187eafb22475b11dc5b49408e65c10270ecfd7` |
| Labracore | `codex/boot-4-openrewrite` | `b59cd3e0f18f2063c85f33825bbc582a080908b1` |
| Labradoor | `codex/boot-4-branchline` | `73ad026a905e10f7173eabb197b250e6da94d46a` |
| Skill Circuits | `codex/boot4-branchline-integration` | `cb68b3125c789f6e1bf8f001ab07f6be9b9e6959` |

Skills needed the Boot 4 dependency/module changes, the Liquibase starter, and
Hibernate's replacement cascade constant. Door needed Spring Security 7 and
HTTP client API adaptations. Fresh exact-commit tests pass: Librador 46,
Core 984, Skills 120 and Door 49
(1,199 total; no failures, errors or skips). BootJar, formatting and direct
offline compilation also pass. Core’s fresh resolved dependency hashes match
the frozen bundle exactly. The final deltas
were reviewed using the Labrador senior-dev and review skills. Application commits remain local for
Rafael to publish; existing application checkouts and unrelated edits are retained.

The bundle manifest SHA-256 is
`2aae538ca32a9397eaf00057876b7a60049cc57287a24262adbcda17cc831a4f`.
It pins 256 Core and 322 Skills compile/runtime JARs, including Librador
`1.7.0-boot4-SNAPSHOT` (`571c2465…`) and Door `1.8.1-boot4-SNAPSHOT`
(`a6554845…`). It verifies 323 Core and 529 Skills source files. It is retained at
`/srv/appdata/docker/staging/branchline-artifacts/labrador-migration/artifacts-v4`;
Mac source/test evidence lives under
`/Users/rafael/Repos/Labrador/migrations/2026-11-30-branchline`.

The migration runner has its own queue/socket and ports 12900–12919, one running
preview, and a 3 GiB + 64 MiB service ceiling. Both runners share one build lock. The
existing sixteen ready previews and nine built previews are retained. Before
this addition CT114 had about 7 GiB available memory and 62 GiB appdata space.

The committed helper release is `fdef26b67a04f2d89991008955a81e0bf5d384f9` on
`origin/codex/branchline-migration-previews`. Its immutable guest archive is
`/opt/dothomelab-branchline/releases/fdef26b67a04f2d89991008955a81e0bf5d384f9`,
with the matching `DEPLOYED_COMMIT`; the unrelated general guest archive stays
at `2b190656`. Branchline is manually deployed, so the existing branch poller
does not revert this Compose mapping. Final migration recipe:
`46cc8dd6215835510b6d7d3ad2d2bbe6eb1ce74809f49f30f6482b48cb9fb514`.

Runtime acceptance found and repaired the following integration failures:

- Gateway code and copied fixture directories inherited unreadable modes from
  the installer. Only these new code/source paths gained readable modes;
  secret files and database permissions stayed private.
- Docker cannot publish this host's ports from an internal-only bridge. A
  disposable comparison reproduced that behavior. A 64 MiB ingress sidecar
  now joins both networks; only it publishes a port, while application and
  database containers retain the internal network. Forwarding checks cover
  headers, cookies, bodies, queries and upgrades.
- OpenAPI Generator 7.17 changed optional PATCH collection defaults to empty
  arrays, causing login to clear relationships. Door restores the previous
  defaults while preserving deliberate empty-list updates.
- The E2E course seed omitted Core's required `is_archived` value, and the
  fixture API permission misspelled `PROGRAM_READ`. Correcting these restores
  teacher login and administrator programme navigation. A real persistence
  check covers first-login person creation.
- Boot 4's resource chain no longer recognizes the old WebJars locator. The
  CSS and font requests failed with 404 before replacing it with the supported
  lite locator. Both request-level regressions and the full suite pass.

Twenty-four recipe, installer, cleanup, gateway and ingress checks pass.
Quiet Compose/deployed-revision checks, Pulse CT114 coverage and the unchanged
seven-application Homarr board pass. Java/frontend build inputs are verified
against the immutable bundle; the runner configuration pins its resolved path.

Final preview `b59cd3e0f1-e4e36e1e` is available at
[Skill Circuits](https://bl-12900.staging.rafael.media), opened successfully from
Branchline's ready row. Fresh browser sessions pass `admin1` and `cseteacher1`
login/authorization, administrator mode and rendered programme navigation,
teacher course navigation, and creating/renaming a module with reload
persistence. The versionless icon CSS and WOFF2 font return 200 and valid
payloads; screenshots show the restored controls. No browser errors, failed
same-origin requests or external requests occurred in the login/workflow checks.
The fixture programme has no visible course placements in its selected edition
view; the teacher's Reasoning and Logic course contains the saved review module.

Runtime inspection verifies all three healthy containers, exactly matched
Librador/Door JAR hashes in the actual application, and internal-only
application/database networks with only the ingress proxy publishing port
12900. Restarting only the application container preserved every table count:
99 tables and 745 rows before and after. The database container ID and start time
were unchanged; the application start time changed. Fresh login and workflow
checks passed again, including the saved module name and administrator mode.
The original sixteen previews remained ready, nine built previews remained
queued for capacity, and an existing preview URL still returned HTTP 200.
Protected `runtime-before.json` and `runtime-after.json` records are retained
with the live release checks.
Earlier reachable attempts were stopped using the runner's `retainData` mode.
Their complete databases/build trees remain under
`/srv/appdata/docker/staging/branchline/migration-preview-state/retained`:
`b59cd3e0f1-2abdef46`, `b59cd3e0f1-d7a2ef86` and `b59cd3e0f1-7d299cf4`.
State snapshots are in `branchline/release-checks/migration-review-20261130`
beneath staging appdata; all four immutable artifact bundles remain available.

## Rollback and limits

Branchline's previous paired code release `f14ce775b095312daff122af8178d6b51c84aafd`
is retained. Reverting web/runner code does not roll back the Git workspace;
the older release does not expose the new local repository IDs. Retain imported
Git, graph, plans and selections as a unit. Do not overwrite edited workspaces
with the initial import or remove preview data to roll back application code.

This fixture acceptance does not prove production schema compatibility, external
TU Delft integrations, worst-case concurrent load or a new backup/restore test.
The VM116 implementation worker has not been enrolled for the new workspaces.
