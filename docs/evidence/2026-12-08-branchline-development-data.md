# Branchline development curriculum — 2026-12-08

## Cause and change

The default Skill Circuits previews used E2E SQL, which assigned `cseteacher1`
only to Reasoning and Logic (2025/2026 Q1). An authenticated request to the old
`track-columns` preview reproduced that exact result. The development loaders
were disabled. The catalog tab already existed in the application; Rafael
explicitly chose to keep that behavior.

Homelab release `43153e9373a29ed2e90a4d7cc5a67273ea50dda5`, published on
`codex/branchline-development-data`, installs default recipe
`93928cd5f84c99fb4d6d9d7a7008aea6cac41696effe14c40bbd85bdca88e0c7` on CT114.
It enables the actual development loaders once per fresh database. The shared
adapter's E2E default remains intact for VM116 and the separate migration runner.
The accepted Branchline web/native runner remains `3a9e7bd8270c190d69ad39ea9f696017ceb11147`.

The retained bundle is
`/srv/appdata/docker/staging/branchline-artifacts/labrador/artifacts-development-20261208`.
It pins Core `bca96c304b2a219db589d53788e695d5b89651cc`, a one-line fixture fix
changing API-key expiry from 42 years to one year. The original seed failed on
MySQL because its 2068 expiry exceeded TIMESTAMP range. That application commit
is retained locally on `codex/preview-development-seed`; no GitLab access or
application push occurred. The previous artifact bundle remains available.

A second fresh test exposed Skills' historical 2078 checkpoint deadline. The
recipe now migrates an empty Skills database first, widens only
`checkpoint.deadline` to `DATETIME NOT NULL`, then starts its development loader.
This is preview compatibility, not a production schema migration. Skills source
and its branch SHA remain unchanged. Core's development authentication bypass
is stopped before Skills starts; normal API authentication remains active.

## Verification

The final isolated canary used Skill Circuits
`7fbd76a1923eb94509d97fb40e423908dbc25fbb` (`final-review-stack`) and the corrected
Core bundle. Compose validation passed before startup and restart. Java and
frontend sources were compiled offline against the pinned dependencies; Gradle
and GitLab were not contacted. Locked public npm installation was used.

Authenticated HTTP checks established:

- Teacher, admin and student login succeeded; admin authorization remained true.
- `cseteacher1` saw current OOP, Algorithms & Datastructures and Software Quality
  & Testing, plus previous-year OOP, AD and Reasoning & Logic.
- OOP edition 2, AD edition 3 and R&L edition 13 returned populated circuits
  containing two, one and one groups respectively.
- Unauthenticated Core person lookup returned 401.
- An ordinary application-container restart preserved all 99 table counts and
  all seed-marker timestamps; the same login and circuit checks passed again.
- 43 focused recipe, installer, migration-adapter and persistent-VM adapter
  tests passed. Documentation checks and `git diff --check` passed.

The live runner reports the new recipe and `LABRADOR_SEED_MODE=development`.
All lifecycle statuses matched the snapshot immediately before installation;
no existing preview database was converted. Existing environments need a fresh
Branchline start/restart to use this recipe. No browser rendering, every-branch
acceptance, full guest reboot, or production migration was tested.

## Evidence, rollback and cleanup

Private operator evidence and byte-verified pre-install runner configurations:
`/srv/appdata/docker/staging/branchline/release-checks/development-seed-20261208`.
It contains before/after counts, build provenance and the disposable acceptance
probe. Restore the saved runner configurations and restart their corresponding
runner services to restore the previous recipe; that does not undo new preview
data. Recipe/version inputs remain pinned under `/opt/branchline-recipes`.

All four task canaries (`7fbd76a192-d8c5e001` through `7fbd76a192-d8c5e004`)
were stopped and removed with the existing cleanup helper. It byte-verified
protected recovery archives before removing their exact directories and image
tags. No test containers, networks or active MySQL directories remain. The
preview operator owns these diagnostic archives in `branchline/preview-recovery`;
retirement can follow confirmation of the user's freshly restarted previews and
explicit archive-removal authorization. Shared cache/images were not pruned.
