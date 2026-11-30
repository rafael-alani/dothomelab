# Labrador migration preview

Branchline's `local-labracore` workspace runs the selected Core commit with a
pinned migrated Skill Circuits consumer. Librador and Labradoor have no standalone
UI; the combined application exercises their declared dependency versions.
Their independent Branchline workspaces retain code comparisons. This recipe does
not claim every historical branch is buildable: a changed Core Gradle dependency
contract needs a reviewed bundle before it can run.

## Retained build inputs

The operator supplies
`/srv/appdata/docker/staging/branchline-artifacts/labrador-migration/artifacts`.
This can be a symlink to a retained immutable versioned bundle such as
`artifacts-v2`; installation pins the resolved directory in the runner
configuration, so changing the alias does not change an installed recipe's inputs.
Its manifest extends the [existing Labrador contract](../labrador/README.md):

- `dependencies.core` and `dependencies.skills` list the compile/runtime JARs
  with relative filenames and SHA-256 hashes.
- `coreSource` verifies the retained source baseline in `core-source`.
  The actual build compiles Branchline's selected Core snapshot, including new
  source files, and records its SHA separately.
- `skillsSource` verifies every retained file copied from `skills-source`;
  `skillsSha` records that integration commit. Include its frontend, existing
  Dockerfiles, E2E Compose, fixture configuration and initialization SQL.
- `coreBuildContracts` and `skillsBuildContracts` allow reviewed
  `build.gradle.kts` hashes. `sourceShas` records the four application/library
  commits, and `libraryArtifacts` records the versions and built hashes for
  Librador and Labradoor. Preview provenance retains these fields, replacing
  the Core source SHA with the selected branch's actual commit.

The adjacent `builder-images.json` requires exactly `LABRADOR_JAVA_IMAGE`,
`LABRADOR_NODE_IMAGE` and `LABRADOR_DATABASE_IMAGE`, each pinned by SHA-256 image
digest. Sources, JARs, manifests and image pins are recovery inputs in staging
appdata; keep them outside Git. No production configuration is supplied. The
recipe verifies the manifest before invoking the existing offline compilation
and packaging helpers. Public base-image/package retrieval happens during
preparation; Java compilation and frontend compilation have no network. Gradle
and GitLab are never invoked on staging.

Core, Skill Circuits and MySQL use an `internal: true` network. A 64 MiB Node HTTP
entry point joins that network and a separate ordinary ingress bridge, forwarding
only to the fixed Skill Circuits service. Only this entry point publishes the
allocated port. Docker's internal network suppresses published-port connectivity,
so the separate entry point preserves browser access without giving application
clients an external route. Fixed release-history endpoints and other production
integrations remain unreachable. This is deliberate fixture acceptance, not
proof of those integrations.

## Install and use

Use the committed homelab release containing this recipe, and a Branchline web
release supporting `local-*` workspaces. Import `local-labracore` and restore the
verified bundle first. Deploy the Branchline Compose definition, then run
`hosts/staging/branchline/install-runner.py` in CT114. That installer enrolls the
migration runner when both inputs exist, and continues to require them after
enrollment. To reinstall only the migration runner after the paired release:

```sh
# PVE, after syncing the committed helper archive to CT114:
pct exec 114 -- python3 /opt/dothomelab/hosts/staging/branchline/install-migration-runner.py
```

The installer verifies the accepted web/native version, source/dependency hashes,
image pins and disjoint ports before starting anything. It refuses a migration
runner with an active build/start/stop operation. The default recipe must be from
this release so both runners share `/run/branchline-preview/build.lock`. The
installer retains prior migration configuration and immutable recipe directories.
It never rewrites the default queue or stops existing previews.

Open the migration node in `?repository=local-labracore`, then request its preview.
The fixed Skill Circuits UI still supplies the existing fixture journeys and
`admin1` / `admin1` login. The generated provenance records selected Core, fixed
Skills, libraries, dependency manifest and both preparation scripts.

## Capacity and rollback

The runner owns `/run/branchline-preview/migration.sock`,
`branchline/migration-runner.json`, `branchline/migration-preview-state`, and ports
12900–12919. It allows one build and one running preview, with a 3 GiB + 64 MiB total
service limit. Runtime directories remain under the existing `staging/previews`
root, with globally unique preview IDs. The private gateway queries both runner
sockets and requires exactly one active record for the allocated port; an
unavailable peer does not hide a running preview from the other runner.

Closing Branchline retains the runtime. Stop uses the existing protected archive,
byte verification, exact-image removal and live-data cleanup described in the
[Branchline runbook](../../branchline/README.md#failure-stop-and-recovery).
The same cleanup helper protects both recipes. Retained archives remain private
and are not removed by an installer or code rollback.

For a software rollback, retain the workspace, bundle, queue and current database
first; finish active operations, select the earlier compatible web/native/helper
release, and restore its retained migration configuration if required. A source
revert does not roll back database state. Disable the migration runner when its
required recovery inputs are missing; do not substitute old library artifacts.
The default workspace and runner do not depend on migration runner availability.

Run the recipe and installer tests plus the gateway test before release. Real
acceptance separately requires a Docker build, MySQL migrations, teacher/admin
login, an ordinary Skill Circuits workflow, and a retained-data restart.
