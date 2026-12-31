# Project status

Verified **2026-12-31**, [automatic Spare research](../hosts/codex-dev/hermes/README.md#scheduled-acceptance-with-a-live-allowance).
VM116 gateway `30782d0` ran the native 12:32 Europe/Amsterdam check against
the current Codex allowance. VM root opened the first slot early for this
reset only. The scheduler selected the highest-priority Ready card, then
saved a sourced partial finding, posted it to Kanban and the pinned Goal
and parked the card for review. Its claim and verification were 89 seconds
apart. Three Ready cards remained. No manual request or reset was used.

The session ledger recorded eight research and three background-review
calls, 46,730 input tokens, 2,531 output tokens and 336,497 cached input tokens.
Weekly quota showed 95% left at admission and postcheck. The percentage
cannot establish this job's exact share of usage. After removal of the
temporary file, the 12:47 scheduled check reported 94% left and `too_early`.
No second session started. After cooldown the ledger allowed slot 2.
Read-only checks confirmed Deep research could take priority 3 while
priorities 2 and 1 remained reserved for that reset. The normal pre-reset
window and multiple consecutive starts were tested with fixtures only.
Older silent skips contain no quota decisions, so their cause is unverified.

The 88 local checks passed. The pinned image also passed the 61 scheduler,
board, Goal and quota tests. Both SQLite checks, private login, socket,
session revocation and all Admin tile layouts passed. The PVE sampler
remains on `8b4f085` and ingress on `0b7026a`. Only the gateway and
ingress remained in the project. The operator retains `73ee8b4` for
[gateway rollback](../hosts/codex-dev/hermes/README.md#execution-and-rollback)
until replacement recovery is verified and retirement is authorized.
Rollback preserves the personal data and receipts and cannot recover quota.
Staging Homarr matched. All 35 shared probes and 43 scrape targets were up.
Pulse saw VM116 online without per-container Hermes coverage. Its fleet
check still lacked command support on Servarr and Staging.

Verified **2026-12-26**, [manual Codex research](../USER_DOC.md#start-a-limited-codex-research-session).
VM116 gateway `73ee8b4` registered the Researcher owner command. The
installed command dispatcher and `hermes-research status` returned the
same weekly balance and reset time. Both reported idle, with zero quota
claims and no manual authorization. Live start and reset redemption were
not exercised. Disposable profiles tested the start, stop, duplicate
request, quota reserve, reset change and weekly balance increase paths.
The Webapp sign-in, pinned chats, board, socket and logout checks passed.
The gateway and ingress were the only project containers. The PVE sampler
and ingress remain on `8b4f085` and `0b7026a`. The operator retains
`cc5185f` for [gateway and plugin rollback](../hosts/codex-dev/hermes/README.md#manual-codex-research)
until replacement recovery is verified and release retirement approved.
The existing Pulse coverage gaps below were unchanged.

Deployed **2026-12-26**, [spare research](../hosts/codex-dev/hermes/README.md#spare-research).
VM116 gateway `cc5185f` can keep taking Ready cards while the weekly and
any reported five-hour balances each exceed 20%. The sampler remains on
`8b4f085` and ingress on `0b7026a`. The two pinned Goals, seven Routines
and nine Ready cards survived the restart. Authenticated chat listing,
Kanban counts, socket and logout checks passed. The Codex reader validated
a single weekly window. A direct pre-agent check returned a silent skip
with zero claims outside the reset window. Disposable tests covered the
next week, the full
37-start window, stopping after eight simulated ten-point jobs and moving
on after a sourced partial finding. Live spending near reset is unverified.
The operator retains `8b4f085` as the gateway rollback release while the
PVE sampler uses it. Follow the [retirement checks](../hosts/codex-dev/hermes/README.md#release-ownership)
before removing older releases. Pulse still sees the VM without individual
Hermes containers and lacks command support on Servarr and Staging.

Verified **2026-12-26**, 17:33 Europe/Amsterdam, [Research controls](../USER_DOC.md#choose-the-next-question).
The Hermes gateway and PVE sampler ran `8b4f085`. Ingress used
`0b7026a`. PVE writes fresh capacity samples only. Researcher kept all six
scheduled routines and added **Spare research**. The authenticated Webapp
showed two pinned Goal chats and the shared Research board. Nine open
questions were imported. A live Learning review produced a source-linked
question about the highest priority, a Done card, a matching Goal note,
a background review and two new Bot Chat messages. Both SQLite checks
passed. The manual and 17:32 scheduled spare checks both skipped silently
with no quota claims. Host and VM headroom passed. The usage
reader accepted the weekly-only Codex response outside the eligible
window. Gemini lacked authentication. An eligible run, evidence readback,
limits, edits and pauses were exercised with disposable data and simulated
quota. Live pre-reset spending remains untested.

The gateway was healthy. The Mac passed private Webapp login, socket and
logout checks. The Admin tile and Staging Homarr matched. Pulse reported
VM116 online without per-container coverage. The fleet check still lacked
command support on Servarr and Staging. Only the gateway and ingress
remained in the Hermes Compose project. The operator retains `d17eff4`
for gateway rollback and the old PVE release for rollback and active VM
ingress until the [release retirement conditions](../hosts/codex-dev/hermes/README.md#release-ownership)
are met. Keep spare work paused on older code.

Earlier verification **2026-12-26**, 16:55 Europe/Amsterdam, [Hermes research](../hosts/codex-dev/hermes/README.md#researcher).
The VM116 gateway used `d17eff4`. Its ingress and the independent PVE
quota timer used `0b7026a`. All three agent titles and memory files
were present. Six Researcher routines reported future Amsterdam times.
One manual trigger of the scheduled deep dive used native model access,
keyless search and the arXiv reader. It wrote a paper note, experiment
and daily report. The usage store recorded a background review. That
review edited the research skill, and the private Bot Chat had two
messages. The generic web extractor could not extract with the configured
search-only provider. Ten existing Zotero records were filed and one
new preprint imported with its PDF. All eleven local files were present
and all eleven attachment checksums matched WebDAV archives. The Mac
importer's first launchd run exited zero. Authentication, socket and
logout checks passed after gateway replacement. At that point the other five scheduled
jobs, physical phone, offsite use, another Zotero client and restore
of these new files were untested. No Personal Intelligence integration.

Deployed **2026-12-26** [Hermes on VM116](../hosts/codex-dev/hermes/README.md).
At initial deployment the VM runtime and PVE quota timer used `0b7026a`. The CT110 route and tile
helper used `f59c63d`. From the Mac, a native authorization code exchange,
mobile login header, authenticated session list and WebSocket application
message passed. Guests and revoked sessions received 401. Direct VM ingress
without a client certificate was rejected. The private Admin tile and mobile
connector were present. The first quota check reported no provider logins.
Account consent, live model calls, the physical phone and push delivery,
offsite VPN access and restore were unverified at that point. Pulse reported VM116
online, with no Docker agent inside that VM. The fleet check also lacked
command capability on Servarr and Staging. Both previous Skill Circuits
containers, the implementation worker and two staging previews remained up.

Verified **2026-12-08**: [Branchline development curriculum](evidence/2026-12-08-branchline-development-data.md)
replaces the default preview E2E dataset with the real development loaders.
Teacher OOP, AD and previous-year R&L access, populated circuits, admin/student
login and unchanged counts across an application restart passed. Fresh starts
use the installed recipe; existing databases were not converted. Catalog behavior
is unchanged. Preview-only MySQL compatibility and remaining limits are recorded
in the evidence.

Completed **2026-12-05**: [selected SSD cleanup and Immich verification](evidence/2026-12-05-ssd-cleanup.md)
removed three obsolete staging blog trees, 419 reviewed Docker image entries
and twenty archived Gradle cache volumes. Net SSD allocation fell 262.77 GiB,
from 92% to 64%; shared dataset availability rose from 40.40 to 303.15 GiB.
All 284 retained image records match, including 25 protected Immich records;
all 42,146 inspected old-photo files matched retained content without removal.
The 125 remaining original containers were unchanged; a scheduled Proton helper
completed normally. Existing snapshots and verified HDD rollback archives remain.
Final dashboard, monitoring, native-origin and VM116 checks passed after
reconciling verifier assumptions. The report retains the raw verifier failures,
client-dependent public HTTPS 403, pre-existing Paperless fault and Storyteller
health drift whose proposed restart still awaits explicit approval.

Partially accepted **2026-12-05**: [Persistent remote development PC](evidence/2026-12-05-persistent-dev-pc.md)
adds VS Code with persistent Svelte support, files/terminal launchers, a labeled
taskbar and seventeen portable personal skills to VM116. Fresh remote skill
discovery and explicit skill use passed. CSS diagnostics inside Svelte files
were visibly raised and cleared while retaining Restricted Mode. Actual remote
editing, clipboard, resizing, file
round-trip and a fresh intentional client-disconnect task plus same-chat
continuation passed. Skill Circuits passed 61 tests on the copied Mac branch
and 117 on its separate Branchline branch; LinkedIn Connect passed 31 and
extension lint. Two nonsecret
source files were restored from a verified scheduled backup with matching bytes
and ownership. Native chat handoff, GitLab reachability/authorization, external
account journeys, off-LAN access and physical laptop sleep remain pending. The existing
Branchline checkout has different history from the Mac source, and its stopped
preview must not be confused with a ready preview of another revision. This is
not complete Mac/VM parity or full workstation recovery. An unrequested PVE
reboot interrupted the initial matching-source application UI check; VM116 and its
services restarted automatically, durable files/chat history remained, and
Chromium tabs were restored through its recovery button. The reboot cause
remains unknown, so unattended reliability is not accepted. The isolated app now
builds the actual Mac Skills revision `36d5ac3e` with upstream Core `918e6636`.
Teacher login and course UI passed visibly after the original stack restarted.
The stable VM loopback proxy serves the app at `http://127.0.0.1:18084/`; all four unchanged active E2E tests passed
with zero failures, a 1536 MiB/1 CPU runner cap and `DEFAULT_TIMEOUT=5000`.
The earlier test-profile login 404 and 1 GiB/1500 ms E2E timeouts remain recorded.
Docker/Compose are installed; direct Docker access for `codex` awaits approval after automatic review rejected
the root-equivalent group change. App start/stop remains an operator-root task,
including if that group change is later approved; agent-owned Docker lifecycle
remains pending. A local isolated restore matched all 95 table counts, checksums
and roles. The original stack restarted healthy, and the single PVE backup
prehook is installed and ran successfully. A later guest-agent transport hang was repaired without a restart during
[SSD cleanup and the 200 GiB root expansion](evidence/2026-12-05-ssd-cleanup.md).
After explicit user approval, the reviewed helper fix `1fde258` was installed,
one scoped development-database dump passed SHA verification with all 95 source
table counts/checksums agreeing before and after the dump,
and only the VM116 backup hook was re-enabled. Previous helper/dump recovery
copies remain; the application and database stayed healthy without restarting.
The next scheduled PBS capture of the new database dump has not happened; a
database restore from PBS remains unproven.

Verified **2026-12-03**: [Independent Codex workstation](evidence/2026-12-03-codex-workstation.md)
connects the desktop app to VM116 over SSH and adds persistent Firefox/Chromium
and a private graphical viewer. The official full Linux app is also installed
and visibly opens with the existing Codex sign-in. An actual Codex turn finished browser and desktop
checks after its client disconnected; reconnecting recovered its result. The
viewer tunnel also reconnects without restarting browsers. LinkedIn Connect is
loaded in Firefox and passes 31 tests and extension lint on the VM. Pulse reports
the VM online; its native user services have separate manual health checks.
The private Homarr Admin tile and retained rollback database are verified.
LinkedIn account sign-in, native in-app Browser Use acceptance, a full VM
reboot/restore and parity with laptop-only plugins remain unverified.

Verified **2026-11-30**: [Branchline migration review and preview](evidence/2026-11-30-branchline-migration-review.md)
opens Librador, Labracore, Labradoor and the combined Skill Circuits integration
in separate repository workspaces. The running Boot 4 UI consumes the migrated
libraries; admin/teacher login, programme navigation, module creation/editing,
icons and reload persistence pass. An application restart preserves all 99
table counts and 745 rows, with fresh browser acceptance afterward. The four
application suites pass 1,199 tests. Existing sixteen ready previews and nine
built previews are retained. Production data migrations and external TU Delft
integrations remain untested; application commits remain local for publication.

Researched **2026-11-30**: [Yaay retrieval alternatives](evidence/2026-11-30-yaay-retrieval-research.md)
verifies that the supplied Cooking share link exposes the requested persimmon
mochi video. All 14 Cooking videos return MP4 headers; the linked public profile
exposes 85 saves on 21 boards, including eight new to the archive inventory.
A collector fallback keeps that scope explicitly partial and preserves older
records. Scheduled full-file acquisition is the next acceptance check; private
and unfiled library access remains unverified.

Verified **2026-11-30**: [Reference collector recovery](evidence/2026-11-29-reference-collector-recovery.md)
archives all 1,258 current Instagram saves through the normal scheduled flow,
including two missing posts. All 27 source grids, 2,533 memberships, ordered
receipts and 3,364 real media hashes pass; the installed display model marks every
current Instagram post archived. The renewed login survives restart and retries
are source-independent. Yaay remains disconnected after its web UI became
app-only; its current completeness and the requested mochi reference are not
verified. Native Obsidian playback was not retested.

Repaired **2026-11-24**: [Branchline cold-start deadlines and admin acceptance](evidence/2026-11-24-branchline-startup-timeout.md)
extends the preview startup allowance after three applications were declared
unhealthy while still initializing. All three exact-commit retries are ready;
the current list has eight ready previews and no failed rows or pending cleanup.
All eight databases contain the admin fixture; HTTPS admin login and authorization
pass on the repaired previews, with browser admin-mode acceptance on track
navigation. Existing working previews retained their runtime and data. Worst-case
load, full feature workflows and a new restore remain untested.

Installed **2026-11-24**: [Branchline verified resource cleanup](evidence/2026-11-24-branchline-resource-invariant.md)
makes verified teardown mandatory for Stop, Cancel, failures and interrupted
runs, with blocked ownership and retry on cleanup failure. The paired release
adds ancestor ordering and bulk Stop controls. It reconciled 26 old failed runs,
released fourteen empty networks and queued ten exact network-failure retries,
preserving all fourteen ready previews. One separate application-health failure
remains undiagnosed. Follow-up `f14ce77` is now deployed to both services and
passed the real-Docker diagnostics/redaction check. All sixteen currently ready
previews kept their 32 containers; eight built previews wait for capacity with
no duplicate branches or cleanup pending. HTTPS, Compose, Pulse and Homarr
checks pass. Twenty unused legacy Gradle caches have a restore-verified archive;
their deletion awaits separate explicit approval. Protected recovery archives
and shared build cache remain intentional retained resources.

Installed **2026-11-24**: [One Branchline preview per branch](evidence/2026-11-24-branchline-single-preview.md)
reuses active previews across commit/recipe changes, replaces them only through
an explicit restart and shows one current row per branch. The paired web/runner
release passed 79 Node tests, four browser tests and live reuse checks. Both
running previews and the current recipe were preserved. Pre-existing failed
preview starts remain; live duplicate retirement and database restore were not
exercised in this release.

Updated **2026-11-23**: [Labrador preview administrator fixture](evidence/2026-11-23-labrador-preview-admin.md)
adds `admin1` to new previews and the existing `285-01` preview without resetting
its database. HTTPS admin/teacher login, admin-mode switching and admin track
lookup pass. The recipe update retained all 32 running preview containers.
Fresh full-build acceptance and the existing teacher denial's HTTP 500 remain
outside this check.

Installed **2026-11-20**: [Branchline planning and agent integrations](evidence/2026-11-20-branchline-planning.md)
adds branch-free planning, MCP context and plan editing, layered file maps, and
manual modifications carried into execution. VM116 runs one separate Codex
session per submitted task in dependency order; a two-agent acceptance preserved
a human edit, published a checkpoint and exercised browser access. Both live MCP
transports and the deployed UI pass. All 50 original branch tips are unchanged
and eleven previews remain ready. Native desktop annotation delivery, an actual
Claude session, cloud network access and restore of new plan records remain
unverified; the private network boundary is unchanged.

Updated **2026-11-20**: [Branchline capacity, cleanup and reconnect persistence](evidence/2026-11-20-branchline-capacity-cleanup.md)
raises staging to 32 GiB and one build/eleven running previews. All eleven are
ready and retain their IDs, SHAs, URLs and 22 containers across a runner restart.
Fresh authenticated sessions recover the same list. Explicit Stop now removes
the preview and its live database after verifying a protected recovery archive;
an isolated cold restore matched all 99 table counts. All preview HTTPS routes,
Pulse coverage and the staging dashboard check pass. Simultaneous heavy use,
build headroom and clean-host recovery remain unverified.

Installed **2026-11-20**: [Branchline previews and independent SSH development](evidence/2026-11-20-branchline-previews.md)
hosts the graph workbench privately on staging, reuses existing Labrador Compose
files, and supports single, selected and whole-graph preview queues. Real login
works on the final and partial stacks; a restart preserves all 99 table counts.
Drag/modifier selection, queue limits, cancellation, language services and the
VM116 SSH Git round trip passed. All 50 branch tips remain unchanged. Defaults
were one build and three running previews, superseded by the follow-up above.
A signed-in VM Codex agent now tests
both previews through isolated Playwright browsers, including real fixture login,
desktop/mobile screenshots and console checks. Mobile card clipping/footer overlap
was observed and left unchanged. Production MySQL compatibility and clean-host
recovery are not claimed.
An unexpected PVE reboot during final checks temporarily interrupted access;
staging, VM116 and both previews recovered automatically. Its cause is unknown.

Updated **2026-11-05**: [maintenance automation follow-up](evidence/2026-11-05-maintenance-automation.md)
adds backup-gated same-release OS updates and bounded build-cache cleanup, repairs
n8n registry/stable-release discovery, makes unused Paperless-GPT explicitly
optional, and enrolls Contentflow's exact source/image in canonical recovery.
A genuine Aurral flow plays through both Aurral and Navidrome; DroppedNeedle is
retired with its appdata/image preserved. Full bootstrap dry run and fleet OS
maintenance dry run pass. The first scheduled automatic apply and a clean-host
rebuild remain untested; major/schema-sensitive upgrades and PVE reboots retain
explicit operator control.

The preceding [software maintenance](evidence/2026-11-05-maintenance.md) updated
PVE and all six LXCs, rebooted onto fixed kernel 7.0.14-28-pve, migrated Immich
to 3.3.6/PostgreSQL 18.6, updated Home Assistant Core 2026.11.0/OS 18.4 and the
manual application cohorts, retired Readarr, and restored SSD headroom. Its
verified HA recovery archive and earlier protected PBS checkpoint are retained.
The README selects the published maintenance recovery branch explicitly.

Enabled as a trial **2026-11-20**: [public media tunnel](evidence/2026-11-20-public-media-tunnel-trial.md)
routes `stream.rafael.ink` and `pictures.rafael.ink` through the existing connector,
with trusted origin TLS and public HTTP-to-HTTPS redirects. Both login pages open
in Chrome; health and unauthenticated API protection checks pass. DDNS excludes
all three tunnel names, with scoped rollback retained. Pulse and existing Homarr
entries remain present; blog probes pass. Authenticated playback, uploads,
offsite mobile use and live rollback remain untested. Cloudflare's media policy
and Free-plan request-size limits still apply; this supersedes the November 5
report that both media endpoints were unreachable. [Alternatives research](evidence/2026-11-05-public-media-ingress-alternatives.md)
remains available if the trial is inadequate.
The [November 20 free-tier research](evidence/2026-11-20-free-media-ingress-research.md)
identifies NetBird's free beta and Seawise's capped free media relay, but finds no
verified unrestricted free replacement preserving both custom domains and native
media workflows. Pangolin now explicitly documents hosted throttling. No
alternative was deployed.

Created **2026-11-05**: [manual pre-update backup](evidence/2026-11-05-manual-update-backup.md)
successfully captured 401 GB of encrypted appdata and recovery environment.
An actual PBS-recovered Immich checkpoint passed all 67 table counts, nine
extension versions and all 868 managed-original file hashes. The corrected
recovery helper is published; no app was upgraded. Full PBS verification passed
with zero errors and the snapshot is protected. At 12:15 CET, live Immich 3.0.3,
checkpoint hashes and the managed-file inventory still passed. External photos
are outside PBS; their separate 43,087-file Proton generation is now verified.

Repaired **2026-11-05**: [Proton interrupted download verification](evidence/2026-10-17-proton-backup-activation.md#november-5-interrupted-read-back-and-repair)
installs protected v6 (`9212b54`) with bounded read retries, saved verification
per cloud revision, and no repeat upload after a failed read of a complete
generation. The resumed November 2 cycle completed at 09:37 CET: all 53 distinct
photo parts passed read-back verification, all four dataset success markers match,
and no incomplete-cycle marker remains. Source/runtime, retry/retention tests
and live monitoring passed; older releases remain retained.

Repaired **2026-11-05**: [Obsidian documentation sync conflicts](evidence/2026-11-05-obsidian-sync-conflicts.md)
excludes generated docs from competing Folder Notes/Waypoint writes and fixes
Waypoint's unchecked parent writer. All 1,022 conflict/cache files were archived
privately and removed; two lost document bodies were restored. Mac/CT110 show
zero conflicts and 100% synchronization. VM101 remains off and the iPhone offline;
their post-reconnect state and plugin reloads remain unverified.

Installed **2026-11-04**: [Reference Boards clipboard and ordered context](evidence/2026-11-04-reference-clipboard.md)
adds direct text/PNG copying, chosen frames, preview-side checkboxes and a persistent
bottom selection list with reorder handles. Native Chrome paste and exact private
Markdown/JSON/PNG export, mouse dragging and keyboard reordering passed. Version 0.5.0 remains on the review branch.
After acceptance, 43 demo/test/redundant files were removed from the vault with
a verified private recovery copy; the active library and named seven-episode brief remain.

Audited **2026-11-04**: [Reference archive against live Instagram and Yaay](evidence/2026-11-04-reference-archive-audit.md)
confirms 1,890 canonical identities and current memberships, plus intact hashes
and sizes for all 3,343 real files. Completeness remains false: Yaay retains a
20-image saved variant absent from the archive's two-image original receipt;
30 boards have section-order drift and 66 sections have post-order drift.
One Yaay record is unavailable, although its 14-member Instagram original is
archived. Daily fetching is healthy but skips already-completed variants.
The report records exhaustive pagination, exact discrepancies and verification
limits. Media, annotations and read-only playback configuration are unchanged.

Installed **2026-11-04**: [shared Reference Boards browser](evidence/2026-11-04-reference-shared-browser.md)
adds progressive folders, cached transcript previews and independent multi-video
selection in the existing grid. Native Grind/Yaay navigation, keyboard selection,
exact three-video export and board-add excerpt checks passed. Version 0.4.0 stays
on `codex/reference-media-boards` for review; source accounts and infrastructure
are unchanged.

Completed **2026-11-04**: [Reference Boards collection browsing and retrieval](evidence/2026-11-04-reference-collection-browser.md)
reconciles all 45 Grind posts and the entire Instagram/Yaay inventory. All 1,890
unique source posts are archived: 1,804 videos and 1,539 images, with zero pending
items. Exact collection filtering, grouped carousels, paused previews, seeking,
independent excerpts and existing boards passed native Obsidian acceptance.
A scoped Media SMB caching fix restored new-video playback. Daily fetching and
read-only server media remain in place; external-network and sleep/wake checks
remain deferred. The candidate stays on `codex/reference-media-boards`.

Installed **2026-11-04**: [local video context and agent briefs](evidence/2026-11-04-reference-agent-context.md)
adds a third Reference Boards command and three independent provider settings.
Whisper runs in a reusable authenticated Infra container, with no Mac inference;
all seven selected Grind episodes have cached transcripts. Real Obsidian selection,
request and export passed with seven ready results. Hosted providers and automatic
visual analysis remain unavailable; captured frames can be supplied separately.
Pulse covers the container and the shared probe passes; native transcription job
completion is checked through systemd/receipts rather than a Pulse job monitor.
Symphony's future agent managers and VM validation workflow remain unimplemented.

Restored **2026-11-04**: [public blog through Cloudflare Tunnel](evidence/2026-11-04-public-blog-tunnel.md)
serves `https://rafael.ink` through an outbound CT110 connector and the existing
trusted NPM route, bypassing the provider's CGNAT. Independent Dutch/German
HTTPS probes return 200; browser navigation, analytics, Pulse and shared probes
pass. DDNS excludes only the apex, and private staging stays private. Release
`9234544` is deployed and published on `codex/public-blog-tunnel`. The report
records rollback metadata, retained source archives and rebuild dependencies;
other public service hostnames were not migrated.

Mac-only update **2026-11-03**: [daily reference catch-up](evidence/2026-11-02-reference-media-boards.md#daily-catch-up-follow-up)
keeps frequent initial retrieval, then automatically limits source fetching to
one session per 24 hours. Local scheduling/upgrade tests pass; server access is
unavailable for live verification. No homelab deployment is required for this
change; the existing queue resumes when connectivity returns.

Installed workflow **2026-11-02**: [saved-reference media and Obsidian boards](evidence/2026-11-02-reference-media-boards.md)
uses Excalidraw inline players with independent clips, a scoped immutable archive
and automatic awake-only acquisition. A 24-post sample repeated idempotently;
Yaay's 690 saves are inventoried and Instagram/backfill continues. Normal home
playback, paused starts, clip bounds and looping pass. External-network playback
was deferred by Rafael; sleep/remount, full backfill and native-process monitoring
remain explicit gaps. No new media backup or public service was introduced.

Operational repair **2026-10-29**: [Prowlarr reconnect and Season 1 retrieval](evidence/2026-10-29-prowlarr-reconnect-cyberpunk.md)
restores six public sources by sharing the VPN with FlareSolverr and refreshing
expired URLs. Cyberpunk Season 1’s advertised 4K pack is downloading through
Sonarr; its ten 1080p episodes remain in Jellyfin alongside Season 2 in 4K.
Servarr, Pulse and dashboard checks pass. Download completion, actual 4K quality,
automatic import and several remaining indexer failures are explicit limits.
Private trackers were excluded at Rafael’s request.

Incident recovery **2026-10-28**: [unexpected host reset](evidence/2026-10-28-host-reset-recovery.md)
confirms an abrupt restart at 13:43 CET without a recorded cause. Six LXCs and
HAOS recovered automatically; restarting Homarr repaired its disconnected
Docker bridge interface. All 89 containers and 34 existing monitoring probes
pass, and dashboard/blog/Pulse endpoints work from the Mac. VM101 stays off at
Rafael's request. Recurring SATA CRC errors on drive `D7JE3UKN` require physical
connection inspection; both pools currently report no known data errors.
The reset cause, three pre-existing inactive routes and monitoring limits remain
explicit in the report; service recovery is not proof of a hardware fix.

Accepted release **2026-10-28**: [blog image media and constellation optimization](evidence/2026-10-28-blog-excalidraw-media-staging.md#accepted-production-activation--october-28-follow-up)
serves blog `a2127f5` on production with the matching tested exporter. Twenty
live browser checks across Chromium, Firefox and WebKit, production analytics,
published-only input and shared monitoring pass. Staging uses normal live content
again. The previous complete production site and exporter source are retained for
rollback. Six missing-note warnings are unchanged from the preceding live export;
physical-phone performance and independent external-WAN access remain unverified.

Focused audit **2026-10-27**: [updates and reproducibility](evidence/2026-10-27-update-and-reproducibility-audit.md)
finds working but incomplete backup-gated WUD updates: n8n is behind after
recurring registry errors, while Readarr's retired image has no pullable platform
manifest. PVE and six LXCs have 777 package upgrades available with no unattended
installation; manual application/security maintenance is also due. Today's PBS
backup and server verification passed, as did the live media contract and HAOS
VMA checksum. Clean bootstrap nevertheless stops on an absent Paperless-GPT
credential. The default clone branch, runtime image drift, undeclared Contentflow
runtime and July HA recovery inputs remain reproducibility gaps. The report
records versions, priorities and verification limits; no upgrades or restores ran.

Focused release **2026-10-27**: [submenu availability](evidence/2026-10-27-blog-menu-availability.md)
installs accepted blog `80238c9` on staging and production. Empty submenus show
**Soon 🙏** on the right; populated rows remain unmarked. Photography has content
only on private staging and remains labeled empty in production. Local checks,
the browser regression, all deployed area lists and shared monitoring pass;
previous complete sites are retained for rollback.

Focused release **2026-10-27**: [responsive blog galleries](evidence/2026-10-27-blog-responsive-gallery.md)
installs blog `71caea0` on staging and production. Phones show one uncropped photo
per row; tablet/desktop rows and static HTML use the library's responsive layout.
Thirty gallery browser cases and 93 unit tests pass. Real staging photos and
lightbox controls pass Chromium/WebKit checks; public pages remain healthy and
the draft gallery stays private. Previous complete releases are retained.

Focused release **2026-10-27**: [blog folder notes and map lifecycle](evidence/2026-10-27-blog-folder-notes.md)
migrates all 34 connected vault indices to same-name folder notes, renders About
and direct galleries, adds exact title/date/priority rules and suppresses selected
embed headings. Cold map navigation and browser-Back panning pass in Chromium
and WebKit on private staging. Blog `583faca` is now installed on both staging
and production, including two-line sentence-case dates and removal of the map
footer help/duplicate link. Insert-only Templater commands and inline photo cursor
stops are installed locally. Public HTTP checks, all ten environment probes,
Pulse, Homarr and fresh production logs pass; automatic publication is healthy.
The evidence records backups, draft selection and remaining limits.

Focused release **2026-10-27**: [native automatic blog publication](evidence/2026-10-27-blog-native-publication.md)
replaces the blog Docker builds/servers and deployment polls with native,
event-driven static publishing. Measured Mac-save-to-public-HTTPS text edits take
10.3–10.5 seconds; published-to-draft takes 10.6 seconds and retains private preview.
Both sites run blog `ee48d3e`. Current/previous static releases are retained,
superseded blog containers are removed, and production build-cache cleanup
reported 13.44 GB reclaimed. Both environments' five HTTP probes and fresh access
logs pass; Pulse guest coverage and Homarr destinations are verified. Native
process resource metrics and untested recovery limits are recorded in the evidence.

Focused release **2026-10-27**: [Astro and Obsidian photo galleries](evidence/2026-10-27-blog-astro-galleries.md)
publishes blog `2f0ec42` at `https://rafael.ink`. Astro builds static pages with
incremental caching; responsive galleries preserve original photos and show
optional descriptions only in the blurred lightbox. Gallery/photo Templater
files are installed and synced, and map actions use the requested first row.
Staging and production browser/analytics acceptance pass. Production contains
nine published entries and zero drafts; all five probes and fresh sanitized logs
pass. The previous release remains retained. The evidence records local checks,
the existing missing-note gaps and the limits of rollback/WAN verification.

Focused follow-up **2026-10-27**: [runtime cleanup and Production dashboard](evidence/2026-10-27-runtime-cleanup.md)
removed 23 stopped restore/migration containers and reclaimed about 197 GB of
Docker build cache on Staging/Production. All 91 running containers remain covered
by Pulse, with no retired entries; all 34 endpoint probes pass. Homarr now has a
private Production board for the blog, alongside the shared Grafana/Umami tiles
and six synchronized Staging tiles. A current-schema link option fixes recurring
Staging sync drift after Homarr restarts. Successful restore tests now remove their
temporary containers; agent instructions require cleanup and enrollment checks.
Images, volumes, restored data and rollback artifacts remain. The evidence records
storage-reporting limits, remaining integration errors and rollback boundaries.

Focused release **2026-10-27**: [course-map opening and production acceptance](evidence/2026-10-27-blog-map-production.md)
published blog `1de2b14` to `https://rafael.ink` with all nine course maps. Each
opens fitted before zooming to its configured starting note; controls use the
requested label and responsive rows. Ten live browser cases and both real
analytics cases pass. Stored note events, fresh sanitized logs and all five
current production probes were verified. Publication folder-history and
monitoring-target fixes are installed from homelab `ebc39f9`. Previous releases
remain retained; three pre-existing missing source-note targets, independent WAN
verification and an actual rollback/restore remain outside this acceptance.

Focused check **2026-10-27**: [shared observability on Infra](evidence/2026-10-27-shared-observability-infra.md)
moved the existing Umami, Grafana, Prometheus, Loki and Blackbox services to CT110.
The shared dashboards filter project/environment/guest/service; Umami retains
separate website IDs. Both blog environments send to the shared backend, with
only small local log collectors on CT114/115. Browser events and stored counts,
sanitized log ingestion, dashboard datasources, endpoint checks, Pulse coverage
and Homarr tiles were verified. Original data/history and rollback copies remain;
collection had a cutover gap. Notification delivery and WAN monitoring remain
unconfigured. That observability task did not promote or redeploy public blog code.

Focused check **2026-10-27**: [Pulse availability and dashboard coverage](evidence/2026-10-27-pulse-dashboard-coverage.md)
verified HTTPS authentication, all 92 running Docker containers across five
Docker LXCs, all six LXCs and both VMs. The reported access failure was not
reproduced from the home network; the route remains LAN/Tailscale-only. Homarr's
six staging tiles were synchronized; missing Grafana/Umami and public-blog tiles
were subsequently resolved by the consolidation and cleanup follow-ups above.
Agent completion explicitly requires Pulse and Homarr checks.

Focused follow-up **2026-10-27**: the blog now accepts blank descriptions and
treats each Obsidian export as the complete content tree. Deleted folders,
articles and maps no longer return from Git; rerunning the authoring installer
does not recreate deleted starter notes. Blog implementation `223f288f` and
verification record `944cc301` preserve Rafael's site name/homepage sentence and
remove descriptive filler. Homelab implementation `68cba604` is installed on
CT110/CT114; health checks use Home so About remains optional.

All 44 Blog description properties were cleared with verified originals in the
Mac vault's `.blog-publisher-backups/descriptions-20261027T084406717599/`.
`changed-files.json` identifies the notes; `authoring-files.json` identifies four
guide/template edits. Restore individual files only after comparing subsequent
author changes. The synced export
`97852657583716210cf018321ad4cedfa45601a0bb770dd0f919ea0724049924`
has 44 empty preview descriptions, 34 empty published descriptions, nine private
maps and no published maps. Ideology is absent in both trees. The three previously
unavailable source-note targets remain unchanged.

The normal publisher/staging timers delivered that digest with blog `944cc301`
to the private preview. All 21 sitemap pages pass live metadata checks: normal
and Open Graph descriptions are blank except Rafael's homepage sentence. Live
desktop/phone no-JavaScript empty-section and 404 checks pass, as do deployment
health and quiet Compose validation. `/ideology` returns 404 and its link is
absent from the open menu. This final content-only update used the existing
static-tree refresh.

Local checks pass: blog typecheck, 87 unit tests, static build, five focused
Chromium cases, 19 exporter tests, four installer tests, seven editorial tests
and the static activation regression. Desktop and phone screenshots were
inspected. Prior source archives are retained on CT110/CT114 at
`/opt/dothomelab.before-copy-20261027` and
`/opt/dothomelab.previous-before-copy-20261027`; the first matches the previous
installed archive byte-for-byte. Publisher image
`dothomelab/blog-publisher:before-copy-20261027` and prior staging releases remain.
Rollback requires deliberately reinstalling the saved publisher/source revision
and selecting a retained staging release; no live rollback or data restore was
performed. At that point public production remained at `8e2fcec6`; that authoring
task did not promote main or activate production.

Focused follow-up **2026-10-27**: [blog URL renames](evidence/2026-10-27-blog-url-renames.md)
makes folder and article names determine canonical paths while permanent IDs
retain former addresses for redirects. The publisher also tracks folder history;
the staging importer excludes renamed draft-map fallbacks from public inputs.
The private preview now uses `/technical-write-ups/ai`; 29 HTTPS redirect/destination
pairs and the browser topic-to-map journey pass. The report records regression
checks, installed revisions and retained rollback inputs. That URL task did not change production.

Focused follow-up **2026-10-27**: [blog map controls and starting notes](evidence/2026-10-27-blog-map-controls.md)
adds the native navigation checkbox, matching canvas actions, optional blank
starting-note fields and the initial stricter off-canvas rendering. The follow-up
sets MDL's introduction and restores prior card retention/preloading in a separate
commit, keeping off-canvas Umami filtering. A regression also fixes
staging imports after simultaneous parent/topic folder renames. The report
records checks, retained rollback inputs and the pre-existing WebKit reload gap.

Focused follow-up **2026-10-26**: [blog changes 111–113](evidence/2026-10-26-blog-live-maps.md)
move all nine private course maps onto the original Syncthing vault graph, with
article-relative reading links and publisher-owned route history. Filenames and
folder names supply labels; ordering stays in `_index`. Content-only updates use
an atomic static-tree refresh without replacing the web container. A timestamped
Mac edit five folders deep reached staging through the normal timers with code,
container ID, start time and restart count unchanged. Live browser
checks pass for all nine maps and real Umami note visibility/time events; the
read-only report returns counts, totals and mean/median completed episodes.
Three original note targets remain unavailable and are named in the evidence.
This change stays on staging; no production release or main promotion occurred.

Focused follow-up **2026-10-26**: the [first production blog activation](evidence/2026-10-25-production-scaffold.md#first-production-activation--october-26-2026)
published accepted `origin/main` revision `8e2fcec638e48a9866a985647188f4cb626bb234`
at **https://rafael.ink** through Cloudflare and NPM to SSD-backed CT115. The
activation guard now tolerates unrelated infrastructure commits, while retaining
production runtime/shared-import drift checks; the first Git fetch allows enough
time for the repository history. Installed platform `fc039780` passed ten
regression tests. Public HTTPS, browser Home/About navigation and production
Umami events passed. Five production probes, seven scrapes, four alert-rule
evaluations, both Grafana datasources and sanitized production Loki ingestion
passed; staging's five probes/seven scrapes stayed healthy. Private listening
and telemetry administration paths return 404. Source archives, release inputs
and a checked NPM rollback copy remain. No live rollback/restore or physical
phone check was performed. Alert notification delivery/external uptime monitoring
remain unconfigured; npm reported 17 dependency advisories during the accepted
application build, without dependency changes in this infrastructure repair.

Focused follow-up **2026-10-26**: the private blog now serves code
`8e2fcec638e48a9866a985647188f4cb626bb234` with editorial digest
`3eacec18a2d12c9962cac2fa007f32d94ed57a948a6019d042f82a609afec19d`.
Eight additional course exports use their own primary mind maps; the reading
identity follows the hamburger and hides in expanded maps. The
[publisher](../hosts/infra/blog-publisher/README.md) installed on CT110 at
`c58f53148bf0cbdb2c55e46c75f0a7571e97d1ea` preserves the About body, editable
at `Blog/about/about.md`. Rafael's subsequent comments in the About route are
preserved: the rendered page shows only its heading, while the biography remains
saved and exported. Its original empty notes are retained under the vault's
`.blog-publisher-backups/about-20261026T203726758329/` (copy back only after
comparing later author edits). Prior publisher images/source archives and staging
release bundles remain; no vault/PBS restore or production publication was performed.
Local checks passed: 82 blog unit tests, static build/typecheck, 15 focused Chromium
cases, three WebKit cases, 11 publisher tests, two installer tests and four
editorial-adapter tests. The About follow-up passes typecheck, 82 unit tests,
static build and the updated no-JavaScript heading-only browser check.
Five live Chromium cases pass against the deployed revision: all nine course
maps and their standalone indexes, heading-only About without JavaScript,
expanded map/header controls at four widths, and desktop/phone direct reading URLs.
Quiet Compose, HTTP health and running container revision checks pass. Physical
iPhone behavior remains untested.

Focused follow-up **2026-10-25**: [SSD production scaffold](evidence/2026-10-25-production-scaffold.md)
created CT115 with isolated appdata, Pulse enrollment, separate production
analytics/dashboard/monitoring and an explicit main-only publication command.
At that checkpoint the blog stayed off and `rafael.ink` retained its placeholder;
remote blog `main` was absent. The October 26 activation above supersedes that
publication state. Shared services were healthy; alert delivery and external
uptime observation remain unconfigured.

Focused follow-up **2026-10-25**: [Obsidian blog publishing](evidence/2026-10-25-obsidian-blog-publisher.md)
adds the CT110 export timer, checked immutable content inputs in CT114, and Mac
Templater authoring. The existing embedded note renders as a labeled draft at
the private staging URL. Published-only exports exclude drafts. Production
hosting/approval handoff and real-photo author acceptance remain outstanding.

Focused follow-up **2026-10-23**: [blog picnic and private audio](evidence/2026-10-23-blog-picnic.md)
deployed blog `0907f6a` to its private staging URL. Real MP3 playback/seek,
persistent player/navigation, and phone layout pass. Only one read-only music
copy is exposed; Vincent remains pending. Main awaits Rafael’s acceptance.

Focused follow-up **2026-10-23**: [Umami/Grafana relocation](evidence/2026-10-23-observability-apps-move.md)
moved the shared services and their data to CT112 at `1abc719`. Logical restore
matched all 27 Umami table counts; Grafana SQLite integrity and 92 table counts
passed. Existing private URLs and authenticated access work; blog/collectors
remain running on CT114. Rollback state is retained outside staging.

Focused follow-up **2026-10-23**: [blog observability](evidence/2026-10-23-blog-observability.md)
adds private Umami/Grafana, five passing blog probes and verified blog access-log
delivery to existing Loki. Browser/database checks agree on 16 fixture pageviews
and four map events; DNT and blocked tracking preserve reading. Blog preview
`eac3c89` remains on staging. No alert receiver, external outage observer, new
resource exporter or database restore proof was provided by that initial rollout.

Last live review: **2026-10-12**, Europe/Amsterdam; PVE `afa`, read-only from the
operator Mac, code baseline `c2661dd`. The [baseline report](evidence/2026-10-12-documentation-baseline.md)
contains commands, full revisions, and limits. Documentation edits on October 13
are not a new live review.

Focused follow-up **2026-10-17**: [staging dashboard and test-app retirement](evidence/2026-10-17-staging-dashboard.md)
installed automatic Homarr enrollment at `77ad73f` and retired the three dummy
Symphony deployments and their routes. Film-introspect remains healthy; the
separate Staging board is generated without changing home-board selections.

Focused follow-up **2026-10-27**: [Proton reverification](evidence/2026-10-17-proton-backup-activation.md#reverification-october-27-2026)
confirmed the October 18 four-source success, matching current cloud checksum
lists, all 54 photo parts, and successful environment/Immich sample downloads.
The timer is healthy; the next full scheduled run is expected November 2.
[V5 was subsequently restored](evidence/2026-10-17-proton-backup-activation.md#v5-restoration-and-deployment-protection-october-27-2026)
at `4bcab90`, with a separately installed, immutable-image runtime and deployment
downgrade guards. Live service/readiness checks passed. Today's check did not
repeat full photo or Obsidian payload downloads; the next full v5 production
cycle and later note changes await the scheduled run.

Focused follow-up **2026-10-17**: [Form & Field staging](evidence/2026-10-17-ff-staging.md)
accepted app revision `2ecef28a1` at `ff.staging.rafael.media` with private HTTPS,
working source exports, 37 passing tests, and active branch polling. CT110/114
use homelab implementation `ef8bc7f`; Film-introspect remained healthy. No new
PBS or clean-host restore test was performed.

Focused follow-up **2026-10-18**: [Stillroom staging](evidence/2026-10-18-stillroom-staging.md)
connects CT114 to production Immich 3.0.3 with a dedicated read key and narrow
photos/archive mounts. Only `Archive:` albums qualify; zero candidates or real
moves at handoff. The disposable compatibility gate awaits the user's sample.
68 application tests, live API schema checks, private HTTPS and a disposable
archive-filesystem move/restore passed. CT114 uses homelab implementation
`748016b` plus subsequent evidence updates. Existing staging apps stayed healthy.

Focused follow-up **2026-10-18**: [Blog staging](evidence/2026-10-18-blog-staging.md)
accepted source `dfb3fcd` at private `blog.staging.rafael.media`. GitHub is private;
CT114 uses a dedicated read-only deploy key. Static routing, trusted HTTPS,
client navigation, all four staging apps, and Homarr enrollment passed.

Focused follow-up **2026-10-21**: the [initial screening preview](evidence/2026-10-21-screening-mvp-staging.md)
verified the service link and synthetic note timing, but depended on an
unconfigured Jellyfin account. That dependency is superseded by the
[October 22 standalone pilot](evidence/2026-10-22-screening-standalone-pilot.md):
Meta Egg bundles one real licensed film, Sintel, and its timed English subtitles.
The companion clock works with an external screen; Jellyfin is optional. The
real-film browser check captured a note at 1:56 while playback continued, then
saved at 2:20 and caught up to the correct subtitle. The note persisted after
reload and final deployment. Meta Egg `7b5a53f` and final Film-introspect
`8b909f0` were installed with the homelab runtime configuration from `71321d1`;
all five staging app verifiers passed. Broader catalog coverage and Rafael's
preview acceptance remain open; no candidate is promoted to main.

A [later October 22 discovery fix](evidence/2026-10-22-screening-online-discovery.md)
now resolves **At Eternity's Gate (2018)** online through Meta Egg and returns
its metadata to Film-introspect. Installed: Film-introspect `566d22c`, Meta Egg
`f95343b`, homelab runtime `1ed87e0`. Existing notes and Sintel cues were retained.
Automatic English subtitle lookup/download is implemented but awaits a dedicated
OpenSubtitles API key; this film's transcript and real synchronization remain
unverified. No candidate is promoted to main.

## Observed readiness

November 5 live evidence is in the [maintenance report](evidence/2026-11-05-maintenance.md)
and [automation follow-up](evidence/2026-11-05-maintenance-automation.md).

| Area | Result | Limit |
|---|---|---|
| PVE / guests | PVE 9.2.25, running fixed kernel 7.0.14-28-pve after approved reboot; all six LXCs and VM104 running; VM101 remains off | Clean-host rebuild untested; VM101 outside managed recovery |
| Storage | Both pools healthy; canonical mounts and media/free-space contract pass | No new scrub or broad shared-media restore |
| Docker | Running: CT102 20, CT110 21, CT112 41, CT114 6, CT115 1; native blog outside Docker | Container health is not full user-journey acceptance |
| Music | Genuine generated Aurral audio and its fixed Navidrome playlist both pass authenticated playback | Recurring flow remains disabled; physical speaker/device playback untested |
| Appdata backup | Protected November 5 pre-upgrade 401 GB checkpoint passed full PBS verification and selective Immich restore | New migration/recovery inputs await the next scheduled backup; shared media outside PBS |
| Updates | OS/cache policy installed on seven systems; full dry run passed; n8n registry repair and WUD discovery passed | First scheduled OS/cache apply pending; schema-sensitive cohorts and reboot remain manual |
| Rebuild inputs | Full bootstrap dry run passes; GPT optional; Contentflow image/source recovery enrolled; HA VMA verified | No destructive empty-host/VM104 restore |
| Proton | November 2 cycle completed November 5: all 53 photo parts and all four dataset success markers verified | Later changes await scheduled backup; broad independent shared-data backup remains incomplete |

## Drift requiring follow-up

- CT102/110/112/113 use the published maintenance infrastructure revision.
  CT114 `db2f54f` and CT115 `9c2c154` retain independently released helpers;
  specific OS/cache helpers were installed separately. Project application
  releases were not promoted or replaced by this follow-up.
- Contentflow's application repository has no Git remote. Its verified exact
  image/source archives are current recovery inputs; future application releases
  must publish a source revision and refresh those artifacts deliberately.
- WUD does not rewrite Compose version baselines. Keep restored data and declared
  image versions compatible; current input validation does not prove every
  possible future schema rollback or clean-host recovery.
- The public media ingress gaps are tracked above. No complete external exposure
  review or unrelated legacy-route cleanup was performed in this maintenance.

## Acceptance and evidence

Earlier tests retain their original scope; the November maintenance reports
identify the checks actually repeated. [The manual](../USER_DOC.md) owns workflow steps.

| Area | Established evidence | Still open or unverified |
|---|---|---|
| Recovery | [Migration samples](compose-project-migration.md), [native state](rebuild.md#recovery-material), [HAOS](haos-vm.md) | Clean-host/destructive VM104 restore; physical provisioning external; broad independent shared-data backup absent |
| Music | [Aurral requests](aurral-v2-request-pipeline-2026-07-26.md), [Soularr import](slskd-purple-rain-import-2026-09-17.md), [metadata](music-metadata-canonicalization-2026-07-26.md) | Physical device/session playback remains untested. [Generated Aurral and Navidrome audio](evidence/2026-11-05-maintenance-automation.md#music-acceptance-and-retirement) passed. |
| Books | [Phase 3](media-pipeline-phase-3-evidence-2026-07-25.md), [Listenarr](listenarr-addition-2026-07-28.md), [metadata pilot](book-metadata-canonicalization-2026-07-26.md) | Physical readers; BookOrbit recovery-account drift. Listenarr search test did not grab a release. |
| Readalouds / podcasts | [Storyteller fixture](media-pipeline-phase-4-evidence-2026-07-25.md), [PinePods/GPodder](media-pipeline-phase-5-evidence-2026-07-26.md) | Other books/formats, physical mobile/ECHO acceptance; no unrestricted metadata safety claim |
| Obsidian / Proton | [November 5 verification](evidence/2026-10-17-proton-backup-activation.md#november-5-interrupted-read-back-and-repair): protected v6, complete November 2 cycle, all four datasets and 53 photo parts verified | Later notes await scheduled backup; phone pairing; live versioning disabled |
| Zotero / desktop | [October repair](zotero-lxc-outage-2026-10-07.md), [SMB reconnect](macos-media-reconnect-2026-09-17.md), [routing](macos-media-tailscale-2026-09-24.md) | Native attachment upload/reader refresh and current client sessions |
| Staging | [Platform acceptance](staging-addition-2026-10-04.md), [standalone screening pilot](evidence/2026-10-22-screening-standalone-pilot.md), [online discovery](evidence/2026-10-22-screening-online-discovery.md) | OpenSubtitles key, live transcript retrieval and alignment; broader film/cut coverage and user acceptance; optional Jellyfin device following; clean-host restore |
| Accounts / first use | [Historical state](current-state.md#known-external-or-unfinished-items) | Wizarr setup/redemption, Bar Assistant first-use, authenticated yt-dlp download, SnapOtter/Stirling first-login, Kavita first-use were not reinspected |

Other open items: Loki collects declared blog access logs and fleet state events;
raw application logs from every service are not collected. Pulse disk/temperature and
Docker image-update actions remain disabled. The October incident leaves the
host restart cause unknown and physical SATA cable/power inspection conditional
on recurring errors. Managed guest/service recovery passed the approved November 5 reboot. Retained rollback
assets require a separate cleanup task.

Update this page only when new evidence changes readiness, with date, revision,
environment, and limits. Keep older reports in the [evidence index](evidence/README.md).
