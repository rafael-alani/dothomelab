# Reference collector recovery — 2026-11-29

All 1,258 current Instagram saves are verified archived following the normal
scheduled flow. The requested recent Yaay Cooking/persimmon-mochi reference is
not verified retrieved; Yaay reconnection remains unresolved. This report began
on November 29; final checks completed after midnight on November 30 CET.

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
No regular Chrome credentials were read. The full enumeration subsequently
passed, as detailed below.

## Repair and checks

The repair on `codex/reference-collector-recovery` adds recurring backlog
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
recovery. The release passes 53 client tests, 30 archive/transcript tests and 23
Node display/workflow tests; the documentation/link and whitespace checks pass.

## Installed candidate

The archive endpoint is installed at `9d7e9ccb516dc2d742353df82ec76a72defe5467`.
That release's normal LaunchAgent completed Instagram acquisition. The final
collector is `fbabbda6dfdb57e27521f3fca464e8611601e4f9`; the plugin is
`a1a338c75d59c80889dd204717e0e35eeb6bbf66`. All are retained on the published
review branch. Acquisition was not invoked through a one-off import script.
The final collector's immediate and subsequent 60-second scheduled checks both
exited zero, preserving the exact completed worker state without rescanning.

The source failure handling also removes legacy success timestamps attached to
failed scans. Source-controlled expiry is still possible; renewed Chrome cookies
are persisted and reconnection marks the ordinary worker due.

The final integrity audit found all 3,364 real immutable objects intact;
the pre-existing writable calibration object is excluded from user-media completeness.
Native Obsidian playback remains unverified in this session. The collector and
request-driven endpoint still lack application-level Pulse coverage; the archive
status and launchd state are the workflow health indicators.

## Instagram acceptance

The normal launchd job completed the source inventory at **23:58:48 CET on
November 29** and finished acquisition at **23:59:44**. Its 100 API pages and 27
visible collection grids agreed with no UI-only/API-only posts or source gaps.
The result has 1,258 current posts, 28 catalog collections including derived
Unfiled, and 2,533 memberships. Every collection's identity and order agree
with the server ledger; every current post has a matching ordered media receipt.

Two missing posts were downloaded automatically. Zero original posts remain
pending and there are no acquisition retries. Both new H.264 videos are 720×1280;
their durations are 53.519 and 20.384 seconds. FFprobe and first-frame decoding
pass. The final archive has 1,911 real canonical posts and 3,364 real objects,
14,272,300,619 bytes. Every real hash, size and immutable permission check passes;
SQLite integrity, receipt links and object accounting pass.

The actual vault catalog, evaluated with the exact installed display model,
shows 1,258 archived Instagram cards, zero missing assets and zero differences
between displayed assets and completion receipts. The picker now keeps an
Instagram original's completed status independent of a pending Yaay copy.
This validates the catalog/model, not a fresh native Obsidian playback session.

Yaay remains explicitly `needs_sign_in`; 683 known saved versions from its older
inventory are queued. This does not certify current Yaay discovery, nor the
requested mochi reference. Yaay failures neither delay Instagram backlogs and
checkpoint continuation nor repeat its completed inventory before the daily
deadline. Source expiry remains controlled by Instagram and Yaay.

Private evidence is retained under
`/Users/rafael/Library/Application Support/dothomelab-references/reconciliation/20261129-recovery/`:
`server-before-instagram.json`, `server-final.json`, `instagram-final.json`,
`instagram-comparison.json` and `worker-final.json`. These operator-owned
verification records are retained for Yaay follow-up and acceptance; they contain
no session credentials or transport URLs and are outside Git and vault sync.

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

The original plugin is retained at
`/Users/rafael/Library/Application Support/dothomelab-references/rollback/20261129T223332Z/reference-boards`;
the intermediate plugin is retained at
`/Users/rafael/Library/Application Support/dothomelab-references/rollback/20261129T224751Z/reference-boards`.
Collector releases and the exact previous forced-key configuration also remain.
These are operator rollback artifacts, removable only after acceptance. No
shared media, annotations or historical inventories are deleted by this repair.
No Docker builds or temporary containers were introduced. Existing Infra Pulse,
Homarr and speech containers remain healthy, and the transcription timer active.

The canonical checkout retains the published review revision. The active task
worktree `/Users/rafael/.codex/worktrees/4ee3/dothomelab` remains for unresolved
Yaay reconnection; archive it through Codex after that follow-up is complete.
