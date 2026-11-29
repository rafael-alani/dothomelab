# Reference collector recovery — 2026-11-29

The source archive is not yet certified current. The requested recent Yaay
Cooking/persimmon-mochi reference is absent from the last complete inventory.
The user has prioritized restoring all available Instagram saves while Yaay
reconnection remains unresolved.

## Observed failure

The installed Mac collector `1839be6c5fe017425cff05f1c0b9134607247d5a`
last completed source inventories on November 23: 1,259 Instagram items in 28
collections and 700 Yaay records in 265 collections. Later failed scans still
advanced its success timestamp and next daily due time. A zero acquisition queue
therefore concealed undiscovered saves.

Yaay's live `/login` and `/boards/` now show **Yaay lives in the app**. Its
public GraphQL schema still exposes authentication, full board/saved sync and
list enumeration. The replacement API adapter and local email-code reconnection
are candidates; authenticated retrieval and session longevity remain unverified.
Search-engine login snippets describe the older page, not the observed UI.

After the reported Instagram sign-in, the collector's dedicated profile still
had no Instagram session cookie and its Saved-grid check raised `SignInRequired`.
The official login was reopened in that profile. The subsequent sign-in persisted
successfully: a closed-and-reopened browser read all 27 Saved collection grids.
No regular Chrome credentials were read. Fresh full enumeration is running.

## Repair and checks

The candidate on `codex/reference-collector-recovery` adds recurring backlog
batches, hourly source retries, explicit incomplete status and session renewal.
Yaay failures do not delay available Instagram acquisitions. A native Yaay saved
version has a separate ordered-manifest receipt, preserving the original and
previous versions. Both independent originals and saved versions enter the
ordinary queue; the audit and picker distinguish them.

The regression checks cover failed scans with empty queues, resuming after login,
independent Instagram progress, catch-up media URL refresh, retained originals,
retired saves, API pagination, login validation and ordered display. Fixtures
do not prove current authentication or live download completeness. Installation,
scheduled-run evidence and source/receipt parity must be recorded before claiming
recovery. The release passes 51 client tests, 30 archive/transcript tests and 22
Node display/workflow tests; the documentation/link and whitespace checks pass.

## Installed candidate

The archive endpoint, desktop collector and plugin are installed at
`9d7e9ccb516dc2d742353df82ec76a72defe5467`, verified on the remote review branch.
Launchd started the normal worker and reports its 60-second interval. Acquisition
has not been invoked through a one-off import script. The initial scheduled
Instagram scan is in progress; its final receipt parity remains to be checked.

The source failure handling also removes legacy success timestamps attached to
failed scans. Source-controlled expiry is still possible; renewed Chrome cookies
are persisted and reconnection marks the ordinary worker due.

The preceding integrity audit found all 3,362 real immutable objects intact;
the writable calibration object is excluded from user-media completeness.
Native Obsidian playback remains unverified in this session. The collector and
request-driven endpoint still lack application-level Pulse coverage; the archive
status and launchd state are the workflow health indicators.

## Rollback boundaries

The `saved_versions` table is additive. Preserve its newer catalog and all media
when rolling code back; never restore an old catalog over later acquisitions.
Retain exact preceding endpoint, Mac collector and plugin releases. A scoped
SQLite backup was verified before installing the new schema:
`/srv/appdata/docker/reference-media/rollback/20261129-before-saved-versions/catalog.sqlite`.
All nine preceding tables matched the backup counts; the installed catalog's
integrity and retained counts also pass. This is the operator-owned pre-migration
rollback artifact; retain it until source retrieval and rollback acceptance are
complete. Do not restore it over new acquisitions.

The preceding plugin is retained at
`/Users/rafael/Library/Application Support/dothomelab-references/rollback/20261129T223332Z/reference-boards`;
collector releases and the exact previous forced-key configuration also remain.
These are operator rollback artifacts, removable only after acceptance. No
shared media, annotations or historical inventories are deleted by this repair.
No Docker builds or temporary containers were introduced. Existing Infra Pulse,
Homarr and speech containers remain healthy, and the transcription timer active.
