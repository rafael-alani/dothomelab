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
The official login was reopened in that profile. No regular Chrome credentials
were read. Fresh authenticated enumeration is still required.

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
recovery.

The preceding integrity audit found all 3,362 real immutable objects intact;
the writable calibration object is excluded from user-media completeness.
Native Obsidian playback remains unverified in this session. The collector and
request-driven endpoint still lack application-level Pulse coverage; the archive
status and launchd state are the workflow health indicators.

## Rollback boundaries

The `saved_versions` table is additive. Preserve its newer catalog and all media
when rolling code back; never restore an old catalog over later acquisitions.
Retain exact preceding endpoint, Mac collector and plugin releases. A scoped
SQLite backup and integrity/count verification are required before installing
the new archive schema. No shared media, annotations or historical inventories
are deleted by this repair.
