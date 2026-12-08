# Labrador previews

This recipe consumes each selected Skill Circuits snapshot's existing
`end_to_end/compose.yml`, `docker/Dockerfile` and
`docker/labracore/Dockerfile`. It does not add infrastructure commits to feature
branches. LabraCore and Skill Circuits retain the upstream combined application
image. The generated override isolates MySQL storage, assigns one private web
port, disables optional Jaeger, sets resource limits and keeps source mounts
read-only. The source Compose file is the first `-f` input; the generated
`compose.override.yaml` is second. Compose 2.24.4 or newer is required for
`!override` port replacement.

## Build inputs

The runner supplies `BRANCHLINE_SOURCE`, `BRANCHLINE_PREVIEW_DIR`,
`BRANCHLINE_PREVIEW_ID`, `BRANCHLINE_SHA`, `BRANCHLINE_PORT` and the unique
`COMPOSE_PROJECT_NAME`. Configure `LABRADOR_ARTIFACTS` as the absolute retained
dependency-bundle directory and `LABRADOR_BIND_IP` as the staging LAN address.
`LABRADOR_APP_MEMORY` and `LABRADOR_APP_CPUS` default to `2g` and `2`.
`LABRADOR_JAVA_IMAGE`, `LABRADOR_NODE_IMAGE` and `LABRADOR_DATABASE_IMAGE` select
the Java 21 and Node 24 builders and MySQL runtime; deployment pins their
verified registry digests in the retained `builder-images.json`.

`prepare.py` verifies every dependency and LabraCore source hash against the
bundle's `manifest.json`. It compiles the exact Java sources with Java 21 and
packages the current resources and frontend. It never reuses old application
classes. Private dependency JARs are prepared offline; compilation and Vite
execution have no network. npm installation permits only locked public npm
registry artifacts and disables lifecycle scripts. Project Gradle scripts and
GitLab are never invoked. The existing Core Dockerfile's remote clone is
replaced only in the generated build context with the locally compiled artifact.

The bundle belongs at
`/srv/appdata/docker/staging/branchline-artifacts/labrador/artifacts-development-20261208` on CT114.
It contains `dependencies/core`, `dependencies/skills`, `core-source` and a
hash manifest. The development bundle pins Core `bca96c3`, whose fixture API key expires after
one year rather than 42 years (beyond MySQL TIMESTAMP range). Core source excludes application configuration; configuration
comes from the selected Skill Circuits recipe. Retain the bundle as a recovery
input, outside Git. A new dependency or Core revision requires a new reviewed
manifest and runner recipe revision; an incompatible source fails compilation.
The selected `build.gradle.kts` must match the bundle's accepted build-contract
hashes, so dependency changes cannot silently compile against an older bundle.
`build-provenance.json` records the actual application revisions, recipe,
dependency manifest and source Compose hash for each environment.

## Data and lifecycle

Branchline sets `LABRADOR_SEED_MODE=development`. Fresh previews use the pinned
LabraCore `development` loader and the selected Skill Circuits snapshot's
`development-data` loader, so their course IDs, memberships and circuit examples
agree. This includes OOP, Algorithms & Datastructures and previous-year Reasoning
& Logic for `cseteacher1`; branches with the additive seed also contain its
programme/track examples. Older branches retain their own smaller circuit seed.
Accounts such as `admin1` and `cseteacher1` use their username as their fixture
password. Keep these previews private; no production data is supplied.

Only the selected snapshot's E2E API-key SQL is reused, with its historical
`PROGRARM_READ` typo corrected to `PROGRAM_READ`. E2E user/course/role SQL is not
loaded in development mode. Core's development profile bypasses API authentication,
so the launcher stops that initialization process and restarts Core with normal
API authentication before starting Skills. No application source is rewritten.

Before the Skills loader runs, the launcher starts Skills on loopback to apply
its migrations, stops it, and widens the fresh `checkpoint.deadline` column to
`DATETIME NOT NULL`. Its historical 2078 fixture exceeds MySQL TIMESTAMP range.
This preview-only schema adaptation preserves the application source and is not
a production migration. Readiness requires the completed Skills seed marker.

Each loader runs once per fresh database. Completion markers in `seed-state`
are written only after successful startup; ordinary container/service/host
restarts omit the loaders and retain both MySQL and markers. An interrupted seed
is held rather than rerun over partial data. Use Branchline **Restart preview**
to archive the old environment and initialize a fresh one. Never remove markers
alone or enable a loader against an existing E2E database.

Installing a new recipe marks existing previews **Outdated**; it does not change
their data. **Restart preview** rebuilds the selected branch with the new recipe
and development data. Existing E2E previews remain usable until restarted. The
shared adapter defaults to `e2e` for other callers, including the persistent
VM116 workflow, preserving their database and initialization contract.

After the runner removes owned runtime resources for Stop, Cancel or failure, pinned `cleanup.py`
creates and byte-verifies a protected cold recovery archive outside the active
preview directory. It then removes that directory, including MySQL/seed state,
and the exact preview's two image tags. It excludes rebuildable `build-core` /
`build-skills` directories and MySQL's ephemeral socket link from the archive.
The helper refuses containers still using the environment, unsafe filesystem
targets and incomplete/corrupt archives. It never globally prunes shared images,
volumes or build cache. Builder containers carry `io.branchline.preview=<id>`
so interruption recovery can remove them even if the preparation process died.
The runtime Gradle cache uses 16 MiB tmpfs; only legacy anonymous caches at that
reviewed path are disposable. Database data remains an owned bind mount. See the [recovery policy](../../branchline/README.md#failure-stop-and-recovery).

**Preview MySQL uses `lower_case_table_names=1` from its first initialization.**
Historical Skill Circuits migrations mix uppercase and lowercase table names;
the final stack fails on a default case-sensitive Linux MySQL instance when
creating an index on `BOOKMARK_LIST`. The explicit preview setting preserves
the selected application commit and permits those historical snapshots to run.
It does not establish migration compatibility with a case-sensitive production
database. Never apply this setting to an already initialized data directory;
retain the old environment and allocate a fresh one.

Liquibase still runs all schema migrations. Skill Circuits' staged preview
configuration sets Hibernate `ddl-auto=none`; LabraCore retains its original
validation. The final stack's `track.course_memberships_imported`
migration creates a MySQL TINYINT boolean while Hibernate's strict validation
expects BIT. This avoids altering application commits or rewriting the schema;
it is another reason preview acceptance does not prove production schema
validation. A JDBC metadata probe with `tinyInt1isBit=true`, with
`transformedBitIsBoolean=true`, and with `tinyInt1isBit=false` returned TINYINT
(JDBC type -6, size 3) in all three cases, so those narrower connector options
do not resolve this column. Both compatibility settings belong to this preview
recipe only.

MySQL runs as UID/GID 999 with dropped capabilities. Preparation changes only
the newly allocated environment's MySQL directory ownership. A clean build
uses bounded disposable containers; cancellation stops the named builders.
The application runtime and database are managed by the preview runner, not
started by preparation. Validate the merged Compose quietly before every start.

Fresh starts migrate both Core and Skills before serving HTTP. The application
health check allows ten minutes of startup grace, then thirty five-second
attempts; the runner waits up to fifteen minutes including MySQL initialization.
Successful health checks finish startup immediately. This accommodates the
observed concurrent-build contention without disabling health checks or migrations.

## Verification

Run `python3 hosts/staging/previews/labrador/test_prepare.py` and
`python3 hosts/staging/previews/labrador/test_cleanup.py`. Actual acceptance
also requires a Docker build, merged-policy validation, real MySQL migrations,
fixture login and UI checks, and a restart with unchanged database records.
Local Java compilation alone does not establish those runtime behaviours.
