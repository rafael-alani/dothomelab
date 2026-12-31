# Homelab user manual

Start at [Homarr](https://rafael.media) or a service below. Connect to the home
LAN or configured Tailscale path for private HTTPS services. Each application
has its own account and permissions; Homarr does not provide a shared login.
Some older routes have different access policies, so a `rafael.media` hostname
alone does not mean private access.

Public access to [Jellyfin](https://stream.rafael.ink) and
[Immich](https://pictures.rafael.ink) is enabled as a Cloudflare Tunnel trial.
Use each app's existing login; no client VPN is needed. Playback and uploads
still need user acceptance, and uploads above Cloudflare's 100 MB request limit
can fail. The private Immich address below remains available on LAN/Tailscale.

This manual describes Git-declared workflows. [Status](docs/status.md) records
last verification, unavailable services, and pending account/device acceptance.
Detailed deployment procedures belong to the [service runbooks](docs/reference/service-policies.md).

## Roles and data

Service users work within their granted libraries and permissions. Application
administrators manage that app; the homelab operator manages hosts, deployment,
and recovery. Pulse access also grants Docker lifecycle control.

Acquisition services organize permanent libraries; readers consume them.
Application state lives in appdata, while large media lives in shared storage.
**Shared media is outside appdata PBS backups**; see [coverage](docs/operations.md#backup-and-recovery).
Obtain accounts from the operator and keep credentials out of issue/task logs.

## Capability index

| Goal | Entry points | Instructions |
|---|---|---|
| Watch or request films/series | [Jellyfin](https://stream.rafael.ink), [Seerr](https://jellyseerr.rafael.media) | [Watch/request](#watch-and-request-films-or-series) |
| Take notes while a film keeps playing | [Film-introspect staging](https://film-introspect.staging.rafael.media) | [Screening notes](#take-notes-during-a-screening) |
| Invite a Jellyfin user | [Wizarr](https://wizarr.rafael.media) | [Invitations](#invite-someone-to-jellyfin) |
| Inspect acquisition | [Radarr](https://radarr.rafael.media), [Sonarr](https://sonarr.rafael.media), [Bazarr](https://bazarr.rafael.media), [Prowlarr](https://prowlarr.rafael.media), [qBittorrent](https://qbittorrent.rafael.media); NZBGet on Servarr port 6789 | [Queues](#inspect-acquisition) |
| Inspect stalls/storage/playback | [Cleanuparr](https://cleanuparr.rafael.media), [Sortarr](https://sortarr.rafael.media), [Jellystat](https://jellystat.rafael.media) | [Queues](#inspect-acquisition) |
| Request and play music | [Aurral](https://aurral.rafael.media), [Navidrome](https://navidrome.rafael.media); operator tools [Lidarr](https://lidarr.rafael.media), [slskd](https://slskd.rafael.media) | [Music](#request-and-listen-to-music) |
| Acquire and read books | [Shelfarr](https://shelfarr.rafael.media), [Listenarr](https://listenarr.rafael.media), [BookOrbit](https://bookorbit.rafael.media), [Kavita](https://kavita.rafael.media), [Audiobookshelf](https://audiobookshelf.rafael.media) | [Books](#acquire-and-read-books) |
| Review book metadata | [Grimmory](https://grimmory.rafael.media), Audiobookshelf | [Metadata](#review-book-metadata) |
| Create readalouds | [Storyteller](https://storyteller.rafael.media) | [Readalouds](#create-an-aligned-readaloud) |
| Listen to podcasts | [PinePods](https://pinepods.rafael.media) | [Podcasts](#subscribe-to-and-sync-podcasts) |
| Use desktop/portable media | SMB, Kew, Feishin, HifiMule/EchoList | [Desktop and ECHO](#use-desktop-media-and-snowsky-echo) |
| Browse photos / show a slideshow | [Immich](https://immich.rafael.media), [ImmichFrame](https://immichframe.rafael.media) | [Other services](#use-other-services) |
| Archive/process documents | [Paperless](https://paperless.rafael.media), [Stirling-PDF](https://pdf.rafael.media), [SnapOtter](https://snapotter.rafael.media) | [Other services](#use-other-services) |
| AI-assisted document metadata | [Paperless-GPT](https://paperless-gpt.rafael.media) — optional; disabled | [Restrictions](#use-other-services) |
| Sync research attachments | [Zotero WebDAV](https://zotero.rafael.media/zotero/) | [Zotero](#sync-zotero-attachments) |
| Recipes, cocktails, URL downloads | [Mealie](https://mealie.rafael.media), [Bar Assistant](https://bar.rafael.media), [yt-dlp](https://yt-dlp.rafael.media) | [Other services](#use-other-services) |
| Home automation | [Home Assistant](https://ha.rafael.media) | [Other services](#use-other-services) |
| Sync Obsidian / access files | [Syncthing](https://syncthing.rafael.media), SMB, [Cockpit](https://vault.rafael.media) | [Files](#sync-obsidian-and-access-shared-files) |
| Private automation | [n8n](https://n8n.rafael.media) | [Other services](#use-other-services) |
| Fleet administration / observability | [Pulse](https://pulse.rafael.media), Portainer, [PVE](https://proxmox.rafael.media), [PBS](https://backup.rafael.media), [Prometheus](https://prometheus.rafael.media), [Loki](https://loki.rafael.media/ready) | [Administration](#administer-the-homelab) |
| Test a development branch | [Film-introspect staging](https://film-introspect.staging.rafael.media), [Form & Field studio](https://ff.staging.rafael.media/create) | [Staging](#test-a-staging-branch) |
| Review branches and run their previews | [Branchline](https://branchline.staging.rafael.media), SSH `codex-dev` | [Branch graph and previews](#preview-and-edit-a-branch-graph) |
| Use the development assistant | [Hermes](https://hermes.rafael.media) | [Connect to Hermes](#connect-to-hermes) |
| Set a research goal and prioritize papers | [Hermes](https://hermes.rafael.media) | [Research with Hermes](#research-with-hermes) |

## Connect to Hermes

1. Join the home LAN or connect to Tailscale with homelab DNS and the LAN
   route. Use **https://hermes.rafael.media**. The private Homarr Admin
   board links to the same gateway.
2. On the operator Mac, open [the password shortcut](clients/codex-dev/hermes-password.command).
   It uses your existing SSH access and copies the password directly to the
   clipboard. Sign in as `rafael`. Save the password securely and clear
   the clipboard. Anyone with this login can use the container terminal.
3. For first-time setup, open the [Webapp](https://hermes.rafael.media)
   and run `hermes-connect` in **Terminal**, outside chat. Complete the
   ChatGPT and Google prompts for the subscriptions you want to use.
   Allow optional research only for an account with paid overages
   off. Run `hermes-connect` again to change each provider's permission.
4. In [Desktop](https://hermesagent.com/docs/user-guide/multi-connection-desktop)
   use **Settings → Machines → Add machine → Remote machine → Sign in**.
   In [Mobile](https://hermesagent.com/docs/user-guide/mobile) use
   **Connect to a Self-Hosted Server → Direct**. Use the same HTTPS URL
   and gateway account on both devices. Pair notifications in the phone's
   settings if desired.
5. Try `/model daily`, then send a message. Try `/gemini` followed by a
   standalone task for Google. See the [provider and reset policy](hosts/codex-dev/hermes/README.md).
   Your regular Codex workstation and its Branchline worker remain separate.

## Research with Hermes

Open [Hermes](https://hermes.rafael.media) and choose **Researcher** in Agents.
The default **Personal Assistant** handles plans and reminders. **Developer**
handles technical investigations on demand. The critic is a temporary
subagent for the Sunday review. Each persistent agent has its own memories.

In a **new Researcher chat**, type `/profile-review` or ask “Walk me through
my research profile one decision at a time.” Correct an assumption and approve
a memory edit. Repeat in the other agents if you want to calibrate them too.
Use this chat for follow-ups such as “Which result this week would change
the experiment?”

### Choose the next question

1. Discuss a new idea in a **new Researcher chat**. Then update the existing
   pinned **Research direction** goal with **Edit** or `/goal add` and add
   the next questions to the board. Pausing this goal stops future work
   across all seven routines. The pinned **Spare research** goal controls
   both automatic and manually requested spare work. Each goal has a one-turn cap.
   **Resume** starts a turn immediately, which may finish or pause the goal.
   Pinning keeps a chat visible and prevents auto-archiving. Unpinning it
   leaves the routine bindings intact. For a separate, finite task, use
   `/goal <objective and completion criteria>` in a new chat. It starts
   right away and reports completion there. It does not replace either
   scheduled goal.
2. Open **Kanban → Research**. Raise the priority of a ready card or add an
   unassigned one with a concrete question and success criterion. Higher
   numbers go first, then older cards. A comment can narrow the comparison,
   such as “Compare grasp success with the same wall-clock budget.” Leave
   existing assignments as they are so a separate worker does not start.
3. Check the board for run summaries. **Deep research** and **Spare research**
   can claim the top eligible card. A complete, sourced answer moves it to
   **Done**. Partial findings move to **Blocked** for review so the next
   **Ready** question can advance. Read the reason and refine the question
   before returning it to **Ready**. Completing a card leaves both goals
   unchanged. There is no separate completion alert. Check the Researcher
   chat for regular reports or `/opt/data/work/research` for the Markdown notes.

### Adjust research routines

Open Researcher's **Routines** to edit a schedule or pause a single routine.
These are the initial times in Europe/Amsterdam, including daylight saving.

| Routine | Schedule |
|---|---|
| Paper discovery | Daily at 06:00 |
| Deep research | Daily at 10:00 |
| Technology radar | Monday, Wednesday and Friday at 14:00 |
| Research synthesis | Sunday at 16:00 |
| Learning review | Wednesday and Sunday at 18:00, with a question for you |
| Research critic | Sunday at 19:00 |
| Spare research | Check at minutes 02, 17, 32 and 47 each hour |

Automatic spare research can start one **Ready** card per check from 10 hours to 50
minutes before the provider's weekly reset. Starts are at least 15 minutes
apart, so at most 37 fit in that window. Both weekly quota and any reported
five-hour quota must have **more than 20% left**. A run can cross that
threshold. A five-hour reset alone never triggers work.

For an [authorized live test](hosts/codex-dev/hermes/README.md#scheduled-acceptance-with-a-live-allowance),
the scheduler can take its first Codex card early. After a successful
test, Deep research works from the standing goal when it reaches the
original questions at priorities 1 and 2, saving them for that week's
automatic window while surplus remains. Raise priority above 2 to make
one available to Deep research again. New cards are unaffected.

Spare results stay in Kanban, the goal chat and the library. Hermes
does not redeem saved resets or buy credits.
Checks require machine capacity and provider permission. The provider
receives a question and evidence, so keep secrets out of goals and cards.
Failed or interrupted runs and missing quota confirmation stop spare work
for that provider until a new weekly window. Pause the spare goal or routine
to stop future attempts. The six regular routines can still consume quota
for research, automatic reviews and chat delivery.

### Start a limited Codex research session

As the owner, open a normal **Researcher** chat in the Webapp. Keep both
standing goals active and the **Spare research** routine enabled.

| Action | Chat | Webapp terminal |
|---|---|---|
| Check progress or confirm idle | `/research-burn status` | `hermes-research status` |
| Start with the default limit | `/research-burn start` | `hermes-research start` |
| Limit the session to three starts | `/research-burn start 3` | `hermes-research start 3` |
| Stop new manual starts | `/research-burn stop` | `hermes-research stop` |

Choose any whole number from 1 to 24. The default is 24 starts. You can
start earlier than the automatic ten-hour window. The session ends at the
start limit, after six hours or 50 minutes before the weekly reset, whichever
comes first. The existing routine checks every 15 minutes. Its first start
may wait for a fresh capacity reading. Each start uses Codex for the
highest-priority eligible **Ready** question, with the same quota reserve
and machine limits as automatic research. An empty queue, a failed check,
a changed reset time or an increase in weekly allowance ends the session.

**Before using a saved reset**, stop the manual session and wait until
`/research-burn status` shows it is idle. A card already running can finish.
Apply the reset yourself under **Settings → Usage** for your Codex account.
Hermes cannot see your saved reset count. Automatic research remains
independent. Pause **Spare research** too if you want to prevent automatic
spare work.

### Find a shortlisted paper

Open **My Library → Hermes** in Zotero. Shortlisted arXiv papers wait on
the server until the Mac is awake, signed in, running Zotero and connected
to the homelab. The importer checks every 30 minutes. Regular Zotero sync
handles metadata and [WebDAV](#sync-zotero-attachments) handles stored PDFs.
Other publications stay in the Markdown index with a manual import flag.

Research runs on VM116 with the Mac asleep. Personal Intelligence stays
disconnected. See [operations and recovery](hosts/codex-dev/hermes/README.md#researcher).

## Watch and request films or series

1. Search Jellyfin first and play the title if available.
2. If missing, choose the exact film/series in Seerr and submit a request using
   your granted permissions. Check its status instead of requesting it again.
3. After Radarr/Sonarr import and library discovery, play it on your client.

Success means the intended title plays in your permitted library. A request can
wait for approval, sources, quality matches, or import; use the owning queue to
investigate. Do not move/delete torrent files to force progress.

## Take notes during a screening

Open [Film-introspect](https://film-introspect.staging.rafael.media) from the LAN
or Tailscale. Search a film title: Meta Egg looks up its metadata online and
searches for matching English subtitle releases when you select the result.
Selecting a discovered film saves its metadata in Meta Egg. Opening a matching
subtitle version automatically saves its timed transcript for reuse after
restarts; the movie video is not copied. Choose the release matching your copy.
If subtitle setup is missing or the
provider cannot supply a track, the app explains the remaining step. It needs
no Jellyfin account. **Sintel (2010)** is bundled with licensed English subtitles
for trying the complete workflow without provider setup. Play the
[official film](https://video.blender.org/videos/watch/0eb052d0-fd51-43e6-aa33-ecdbf77a5d40)
on another screen to try the workflow.

1. Search for **Sintel**, choose the result and cut, then open the screening and
   choose the English subtitle track.
2. Under **Sync with the screen**, use **External screen — set the clock**.
   Enter the film's elapsed time and press **Sync now**, or sync to a matching
   line of dialogue. Use **−0.5 s** / **+0.5 s** to correct alignment.
3. Focus **Quick note** at the moment you want to capture. Its timestamp and
   subtitle view hold while the film and app clock keep advancing.
4. Press **Save & catch up** or **Cmd/Ctrl+Enter**. The note keeps the held
   timestamp, and the subtitles return to where the film is now. Saved notes
   appear under **Notes in this cut**; the film does not need to pause.

The app does not automatically detect an external film's clock, pauses or seeks.
Realign it when needed. Metadata discovery does not guarantee a matching
transcript. Subtitle downloads require the operator's OpenSubtitles application
key and remaining provider allowance; a release label does not prove the copy
playing on screen. Jellyfin session following is an optional separately
configured integration. See the
[pilot evidence](docs/evidence/2026-10-22-screening-standalone-pilot.md) and
[operator runbook](hosts/staging/README.md#film-introspect-settings).

## Invite someone to Jellyfin

As a Wizarr administrator, configure the intended server and permissions, then
create the invitation from [join-stream.rafael.ink](https://join-stream.rafael.ink).
The recipient redeems it and signs into [Jellyfin](https://stream.rafael.ink).
Verify access to the intended libraries. Remote guests need a public-origin
invitation; `wizarr.rafael.media` is private. Setup details:
[Wizarr](hosts/apps/wizarr/README.md).

## Inspect acquisition

Check the owning service's queue/import error before its download client:
Radarr for films, Sonarr for TV, Lidarr for music, Shelfarr for ebooks, Listenarr
for audiobooks. Prowlarr manages sources; Bazarr handles subtitles. Sortarr is
read-only storage analytics and Jellystat shows playback statistics.

Cleanuparr handles managed stalled torrents through the owning Arr with
blocklisting/replacement searches. Never delete those directly in qBittorrent.
Cross-seed is a VPN-only background helper, not an import path. Operator details
are in the [acquisition runbooks](docs/reference/service-policies.md).

## Request and listen to music

1. Select an artist/album in Aurral and request it; track it in **Activity**.
2. Lidarr searches immediately. Eligible unresolved requests can later use
   Soularr/slskd, with deliberate grace periods and retry limits.
3. After import/scan, find the album in Navidrome or Jellyfin. Check artist,
   track order, and actual playback.

Lidarr owns permanent music; Aurral's generated flows use a separate library.
The generated **Homelab Library Blend — saved generation** playlist now plays
in Aurral and Navidrome. Its source flow has no recurring schedule. Save a flow
as a fixed playlist to retain its current tracks; enabling the flow publishes
its changing selection and schedules regeneration. DroppedNeedle is retired.
See [Aurral](hosts/apps/aurral/README.md) for requests and flows.

## Acquire and read books

1. Request the intended work, language, edition, and format through Shelfarr
   (ebooks) or Listenarr (audiobooks).
2. Let the owner import the completed download. Readers discover canonical
   files through their scan/watch schedule; Audiobookshelf has a daily fallback
   scan with its watcher disabled.
3. Open ebooks/PDFs/comics/manga in BookOrbit or Kavita, and audiobooks in
   Audiobookshelf. Check a page/chapter and progress resume.

Readers must not move/rename canonical files. Shelfarr's direct providers,
non-admin uploads, and Libation integration are disabled. Readarr is retired;
its small settings/history database is retained for recovery, and shared books
remain with the current ebook services.
Physical reader setup follows [BookOrbit](hosts/apps/bookorbit/README.md) or
[Kavita](hosts/apps/kavita/README.md). Acquisition constraints are in
[Shelfarr](hosts/servarr/shelfarr/README.md) and [Listenarr](hosts/servarr/listenarr/README.md).

## Review book metadata

This is operator-assisted publication with focused rollback. In Grimmory,
review EPUB proposals against identifier, title, author, language, and edition.
Its completeness score is not identity confidence; ambiguous matches stay held.

For audiobooks use Audiobookshelf's reviewed native embed tool with stream copy,
existing chapters, and a retained backup. Verify codec, duration, and chapters.
**Never write audiobooks through Grimmory**; its M4B pilot destroyed streams and
chapters. Exact procedures: [Grimmory](hosts/apps/grimmory/README.md) and
[Audiobookshelf](hosts/apps/audiobookshelf/README.md).

## Create an aligned readaloud

The EPUB/audio need the identical canonical `author/title` key. Storyteller
stages verified copies without modifying either source.

1. In **Books**, filter **Missing readaloud** and select the imported pair.
2. Choose **Actions → Begin processing → Continue where left off**.
3. Let the single-worker queue finish, then test alignment, chapters, and resume.

Ambiguity, changed sources, or low space need the operator's reconciler report;
do not edit SQLite or rename originals to force processing. Accepted readalouds
are not disposable cache. See [Storyteller](hosts/apps/storyteller/README.md).

## Subscribe to and sync podcasts

1. In PinePods add a feed or import OPML; download/play an episode and check
   saved progress.
2. Enable **Settings → Podcast Sync Settings** for GPodder. Configure a
   compatible client with the PinePods HTTPS origin and your account.
3. Play/pause on each client and verify progress reaches the other.

OPML transfers subscriptions, not progress. Audiobookshelf's former podcasts
are retained but inactive; do not migrate progress by editing databases.
See [PinePods](hosts/apps/pinepods/README.md) for client-sync details.

## Use desktop media and SNOWSKY ECHO

On the LAN, connect Finder to `smb://192.168.0.110/Media` with your Samba account.
Kew reads `/Volumes/Media/music`; the [macOS helper](clients/macos-media/README.md)
reconnects without providing an offline cache. Its guide covers Tailscale exit
node **Allow Local Network Access**. Feishin can use Navidrome and your account.

For ECHO, follow the [card runbook](clients/snowsky-echo/README.md): HifiMule sync
into `Music/Managed` → EchoList into `Music/Playlists` → optional PinePods compiler
into `Podcasts/PinePods` → check/eject → refresh and test on-device. Never select
canonical server music as an output destination.

## Sync Zotero attachments

Zotero account sync handles metadata; WebDAV handles personal-library
attachments only, not group-library attachments.

1. Open **Settings → Sync → File Syncing**, enable **My Library**, select **WebDAV**.
2. Enter `https://zotero.rafael.media/zotero/` and the operator-provided WebDAV
   credentials; click **Verify Server**.
3. Run native Zotero sync and open a known attachment on the other client.

If only metadata arrives, inspect the originating client's upload status, then
refresh/reopen the downstream reader. See [Zotero](hosts/apps/zotero-webdav/README.md).

## Sync Obsidian and access shared files

Proton Drive keeps dated recovery archives for synced notes, shared photos,
Immich originals and recovery credentials. A daily check starts a new full
backup after 14 days; retention keeps two verified generations as they become
available. Photos and Immich originals receive a complete file/content check
before upload, and every cloud part is downloaded and checksum-verified before
success or deletion of an older generation. These archives are recovery copies;
changes since the last completed cycle wait for the next backup. Check the
[backup status](docs/status.md) and ask the operator to restore into a separate
folder. The [backup runbook](hosts/infra/obsidian-sync/README.md) owns the procedure.

Syncthing keeps the Obsidian vault synchronized in both directions. Edit on a
paired device, verify synchronization reaches up-to-date, and review conflicts.
New devices/folders need explicit pairing; see [Syncthing](hosts/infra/obsidian-sync/README.md).

SMB `Media` is read-only consumption; `Vault` is read-write administration, not
an alternative media organizer. Vault remains LAN-only; this Mac can also reach Media through the private VPN. Cockpit offers
operator file access, including appdata that SMB does not export. See
[file access](hosts/infra/cockpit/README.md). Replication is not off-site backup.

## Build saved-reference boards

Open or create your own private Excalidraw or Canvas board in Obsidian. The demo
boards and acceptance artifacts have been removed from the vault after review;
they are not required to use the plugin.

Use the command palette's **Reference Boards: Add a reference to this board**
to choose a source and folder, then browse post thumbnails. Open one folder
level at a time; use breadcrumbs or **Back** to go up. Folder search covers the
current level. Select a post
to preview and seek through its carousel members before choosing a full video
or excerpt. Cached transcripts appear below the preview; their timestamps seek
the video without starting playback. Search stays within that collection; source order and publication
date sorting are separate. Pending posts and removed memberships have explicit
status. Use
**Choose excerpt or capture frame on this board** to edit one card or capture a
still. Videos begin paused and play inside cards; starting another pauses the
previous player. Add ordinary Excalidraw notes and arrows around them. Removing
a card never deletes the original.

**References/Archive** shows the ongoing import, collection lists and retry
status. Retrieval drains backlogs in recurring batches while the Mac is awake,
then switches to daily inventories. Failed scans remain visibly incomplete and
retry after an hour; Instagram can continue while Yaay needs reconnection.
When an existing Yaay share link is configured, its shared collections continue
retrieving without login. Status still warns that private and unfiled saves have
not been verified; older saved references remain available.
**Reference Boards: Reconnect saved sources** opens the
collector browser for renewed sign-in; closing it resumes automatic retrieval. It does not wait for a board to
open. An overdue daily fetch runs on the next awake check; the Mac is not woken.
Original videos stay on the server; notes, thumbnails and frames sync normally.
Keep private References content out of Blog articles and their linked inputs.
At home use the normal Media connection; away, enable Tailscale first. External
playback acceptance is still pending. See the [reference workflow runbook](clients/reference-media/README.md).

## Give reference videos to an agent

Use **Reference Boards: Create an agent brief from videos** from any note; a
board is optional. Use the same folder browser and thumbnail grid as board-add.
Click a card to preview it, then use the checkboxes below the video to select it.
For a carousel, choose each wanted **Video N** explicitly. Selection survives
search, sorting and movement between collections and sources, up to 50 videos.
The preview stays visible and pauses when you navigate. The bottom **Selected
videos** list shows everything chosen: drag the menu handle left of a title to
reorder, or focus it and press Up/Down. Click the title to preview that video;
**Remove** and **Clear selection** remove selections and their captured frames.

Optionally describe the agent's task. **Copy text** copies the ordered transcripts,
timestamps, source links and quality warnings. Paste into your browser agent.
To include images, seek a selected video and click **Capture this frame** for each
wanted moment. Then **Copy images** and paste again: it copies one image sheet
labeled by episode and timestamp, with up to 50 chosen frames. Paste the text
before copying images, since each copy replaces the clipboard.

Cached transcripts are recognized automatically. Use **Request / refresh
transcripts** for pending evidence. Copying text and saving require every selected
transcript. **Save agent brief** creates private Markdown and JSON evidence under
**References/Briefs**, plus an embedded PNG sheet when frames were captured.
Give the Markdown and PNG to your agent; clipboard actions create no files.
Closing the browser discards its unsaved selection. The command does not launch
Symphony or merge code. Existing board and excerpt/frame commands still work.

In plugin settings, **Video storage and retrieval**, **Speech-to-text**, and
**Video understanding** are independent choices. This version supports the local
archive and a local server speech model; no model runs on the Mac. Hosted options
are disabled. Visual context uses selected captured frames, which you attach
explicitly to an agent; automatic visual analysis is not enabled. Transcripts
are prepared after acquisition and cached, with pending/retry states and quality
warnings retained. Refresh checks the server without scraping Instagram again.

## Use other services

Sign into the appropriate app and complete any first-login password/MFA steps.
Use a small input first and inspect the result before replacing an original.

| Service | Workflow and local restriction |
|---|---|
| Immich | Upload/browse photos and albums; open an original to confirm upload. Shared originals need separate protection. |
| [ImmichFrame](hosts/apps/immichframe/README.md) | Open the private slideshow on a LAN/Tailscale display. Empty results need key/collection/connectivity checks, not a database reset. |
| [Paperless](hosts/apps/paperless-ngx/README.md) | Upload → wait for processing → correct title/tags → verify search and original download. Originals live in appdata. |
| [Paperless-GPT](hosts/apps/paperless-gpt/README.md) | Optional and disabled; no external key is required. When enabled, sends selected content to OpenAI, has no native auth, stays private; automatic PDF replacement is disabled. |
| [Stirling-PDF](hosts/apps/stirling-pdf/README.md) | Choose a tool → upload a copy → process → download and inspect pages/content. |
| [SnapOtter](hosts/apps/snapotter/README.md) | Choose a file/media tool → upload a copy → process and inspect output. Configured limit: 500 MiB; installed version/packs determine tools. [Tool reference](https://docs.snapotter.com/). |
| Mealie | Add/import a recipe, correct ingredients/instructions, save and reopen it. |
| [Bar Assistant](hosts/apps/bar-assistant/README.md) | Use Salt Rim at `bar.rafael.media` for ingredients/cocktails; save and find the record again. API/search hosts are supporting endpoints. |
| [yt-dlp](hosts/apps/yt-dlp-web-ui/README.md) | Submit URL/options → wait → verify playback. Site/extractor restrictions can fail a job. Output is separate from organized libraries. |
| [Home Assistant](docs/haos-vm.md) | Use the relevant dashboard and confirm actual device state. Device-specific configuration lives in HAOS; integrations/restores require operator work. |
| [n8n](hosts/infra/n8n/README.md) | Configure credentials in-app → test limited inputs → inspect downstream effects → activate. Public webhook ingress is disabled. |
| [Contentflow](hosts/infra/contentflow/README.md) | Custom n8n companion that prepares Obsidian publication bundles, records delivery receipts and scans incoming media. External publication is disabled; the media scan still uses example inputs. It is separate from the automatic blog publisher and has no standalone web UI. |

## Administer the homelab

The private [Production board](https://rafael.media/boards/Production) links to
the public blog. The [Staging board](https://rafael.media/boards/Staging) keeps
preview applications separate. Grafana and Umami live on the existing managed
home/admin boards and use the shared Infra services.

Pulse shows guests, containers, and capacity; its agents allow Docker lifecycle
actions but image updates stay with WUD. PVE monitoring is read-only through
`PVEAuditor`. Use the guest's Portainer for inspection while keeping desired
configuration in Git. PVE owns guests/storage; PBS owns backup history.

The shared tools run on Infra and cover multiple projects/environments:

| Tool | Use it when you want to know… |
|---|---|
| [Umami](https://analytics.rafael.media) | Which pages people view, how they arrive, and which tracked controls they use |
| [Grafana — Homelab](https://grafana.rafael.media/d/homelab/homelab) | How hosts, guests and services behave over time |
| [Grafana — Blog](https://grafana.rafael.media/d/blog/blog) | Whether blog pages respond and which requests fail or are slow |
| [Prometheus](https://prometheus.rafael.media) | Which checks/metrics are collected and whether alert conditions are active |
| Loki, through Grafana Explore | Which recorded request or service-state event explains a problem |

Start with Grafana's **Project → Environment → Guest → Service** filters, then
choose a time range at the top right. Choose `blog` and `production` for the
public website, `blog` and `staging` for the preview, or All for an overview.
The Blog dashboard has its own Environment selector. Filters organize the same
shared data stores; they do not create separate installations or restrict an
operator's access to other projects.

For readership, open Umami and choose **The Night Archive — production** or
**The Night Archive — staging**, then the same time range. Pages shows pageviews
and estimated visitors; Referrers shows where visits came from. Events contains
map controls and note visibility/time events. A pageview is a tracked view,
not a person. A visitor is an anonymous estimate; blockers, disabled JavaScript,
DNT and failed collection reduce the count. Your own preview/tests add traffic.
The [note readership report](hosts/infra/observability/README.md#note-readership)
combines note events into attention estimates, not proof someone read a note.

When the blog seems down, select its environment in Grafana and check endpoint
success, then latency/errors. A passing check means the configured request
worked from inside the homelab; it does not prove the website works from outside
or that every browser interaction works. When a request fails, open Explore,
choose Loki, and start with `{service_name="blog",environment="production"}`.
Add `| json | status >= 500` for server errors or `| json | status = 404` for
missing pages. Keep the time range narrow. Access logs count assets and bots
as well as pages, so request totals should not equal Umami readership.

For resource pressure, use Homelab's CPU, memory and disk panels with the Guest
filter. Check freshness alongside the values: missing or stale data means the
collector needs attention, not zero usage. Fleet state changes are in Loki;
raw logs from every application are not collected automatically. Prometheus's
Targets page shows scrape failures; `up == 0` finds failed scrapes, while
`probe_success == 0` finds failed endpoint checks. Those are different failures.

Alerts currently evaluate conditions but **do not send notifications**. No
external uptime observer is configured. Metrics/logs retain up to 30 days
(Prometheus also has a 20 GB limit); Umami keeps its existing history. Sign in
with the operator account. Private access, installation, adding services and
backups belong to the [shared runbook](hosts/infra/observability/README.md).

Pi-hole/NPM are operator DNS/proxy tools. WUD's UI is loopback-only. Follow
[operations](docs/operations.md) before making changes.

## Understand Pulse's storage display

Pulse's Docker page reports the filesystems its guest agent detects and groups.
It is not a list of disks assigned exclusively to that guest. SSD `rpool` backs
guest roots and appdata; HDD `vault` holds shared media. Repeated pool figures
across guests describe shared capacity, not additional copies to add together.

| Guest | Actual storage visible to it |
|---|---|
| Servarr | SSD root/appdata plus the HDD shared tree at `/data` |
| Infra | SSD root/appdata plus the HDD shared tree at `/vault/shared` |
| Apps | SSD root/appdata plus `/data` and narrower HDD media mounts |
| Staging | SSD root/staging appdata, plus only the photos/archive HDD subdirectories required by Stillroom |
| Production | SSD root/production appdata; no HDD media mount |

The October 27 check found that Pulse grouped the first three guests by pool,
but displayed only the root for Staging/Production. Staging's HDD subdirectories
were mounted and accessible despite their omission. Production's SSD-only view
matches its isolation policy. Use Proxmox's guest/storage view and the shared
Grafana guest measurements for capacity decisions; an operator can confirm exact
paths and quotas with `pct config`, `findmnt`, `df` and `zfs list`.

ZFS quotas are ceilings, not reserved space. A guest with a 500 GiB quota can
show less usable space when the shared SSD pool is short on free blocks. Pulse's
Docker agent also reported the same physical-host memory total across these
LXCs; it was not each guest's RAM allocation. These reporting limits do not
justify adding broader mounts or increasing guest quotas.

## Publish a project to production

Application-code production releases use the application's `main` branch.
Blog content publishes automatically to **https://rafael.ink**: set `status:
published` in Obsidian to publish; set `draft` to remove it from production and
retain it on [private staging](https://blog.staging.rafael.media). Saves to
published articles and their embedded sources update the public site too.
Refresh the browser after the build; no separate release command is needed.

In Umami select **The Night Archive — production** for public readership and
**The Night Archive — staging** for preview traffic. Grafana’s **Blog** dashboard has an Environment selector; the old
**Blog — production** bookmark remains available. Monitoring is separate from publication;
notification delivery and external uptime observation are not configured.

## Test a staging branch

Open the separate [Staging Homarr board](https://rafael.media/boards/Staging)
for staging applications. Newly registered apps appear within roughly two
minutes; disabled Symphony apps and removed Compose registrations disappear.
Your main and mobile home boards stay unchanged. Operator details are in the
[staging runbook](hosts/staging/README.md#push-a-staging-release).

[The Night Archive](https://blog.staging.rafael.media) serves the blog privately
on LAN/Tailscale. Code follows its private repository's `staging` branch.
The connected `Blog/` tree controls the private preview's complete structure.
Deleting a section, topic or article removes it on the next successful sync/build;
Git seed content cannot restore it. Descriptions may stay empty, including on
published articles. Published content updates production automatically.

For writing, open `Blog/_Start here` in your Mac Obsidian vault and insert a Blog
template into the current note with **Templater: Insert Blog article** (or the
corresponding Blog command). **Insert Blog photo** uses inline attachment and
description fields; **Jump to next cursor location** advances between them.
Embed existing notes with `![[Note name]]`; their YAML
is ignored. Add `cover-media` and `cover-alt` for grid cards. `Blog/Articles.base`
separates drafts and published selections. Both preview on staging after sync;
published selections also update production automatically.
Excalidraw embeds now follow their original notes and recursively linked resources.
A nonempty YAML `title` overrides the filename/folder label. Folder metadata and
optional page bodies live together in `folder/folder.md`, with Waypoint at the top.
Higher `order` values come first; unordered notes use newest `publishedAt`. Blank
`lastEditedAt` follows the wrapper modification date. Heading embeds omit their
selected heading and retain subheadings. Synced edits refresh the static preview automatically without restarting
the website. The [publisher runbook](hosts/infra/blog-publisher/README.md) owns setup and recovery.

Film-introspect uses Meta Egg’s online discovery and bundled Sintel catalog for its
[screening note workflow](#take-notes-during-a-screening). Jellyfin is optional;
process health alone does not prove alignment with an externally playing film.

Push the intended application change to its declared `staging` branch. The
two-minute poller builds before cutover and accepts a healthy candidate or
restores the previous data generation. Confirm the change and existing notes.
Failed candidates are held for review/retry; do not modify data pointers to
force them. Enrollment/rollback: [staging runbook](hosts/staging/README.md).

## Preview and edit a branch graph

Open [Branchline](https://branchline.staging.rafael.media) on LAN/Tailscale and
sign in with its scoped token. Use the repository picker beside the Branchline
name, then choose the two branches to review. Each repository keeps its own
graph, edits, plans and selections. The graph
reads Branchline's imported Git workspace; it does not fetch external remotes
automatically. Refresh after an SSH submission or another writer's change.

The [Librador](https://branchline.staging.rafael.media/?repository=local-librador&from=baseline&to=migration),
[Labracore](https://branchline.staging.rafael.media/?repository=local-labracore&from=baseline&to=migration)
and [Labradoor](https://branchline.staging.rafael.media/?repository=local-labradoor&from=migration&to=boot4)
review links open their imported before/after comparisons. These include local
branches without publishing them to GitLab or GitHub. Libraries have no standalone
UI; use the Labracore migration node’s **Previews** panel for the combined Boot 4
[Skill Circuits preview](https://bl-12900.staging.rafael.media). It consumes the
migrated Librador and Labradoor libraries; its
[integration diff](https://branchline.staging.rafael.media/?repository=local-skills-boot4&from=baseline&to=integration)
is available separately. The private test login is `admin1` / `admin1`;
`cseteacher1` / `cseteacher1` exercises the teacher role. This migration runner
allows one running preview, independently of the existing Skill Circuits previews.
Preview runners and automatic implementation workers are enrolled per repository;
importing source alone does not enable either. See the
[dated migration evidence](docs/evidence/2026-11-30-branchline-migration-review.md)
for the exact revisions and current runtime checks.

- Click a node for its diff/editor. Drag empty canvas to select several nodes;
  Shift adds, and Command/Ctrl toggles selection. Hold Space or use the middle
  mouse button to pan. Escape clears selection.
- Right-click a node and choose **Preview**, or use **Preview selected**. A
  right-click on an existing selection previews that group. **Preview graph**
  queues all writable nodes in the current range, excluding read-only anchors.
  Keyboard users can focus a node and open its menu with Shift+F10.
- Open **Previews** for URLs, status, logs, Stop/Cancel and limits. Builds and
  running previews have separate limits; this host currently allows one build and sixteen
  running previews. More nodes wait for capacity. **Stop deletes that preview
  and its database** after the operator's recovery checkpoint; starting the
  stopped branch creates a fresh environment and database.
- Each branch has one active preview and one current row. Repeated Preview
  requests reuse it. A changed commit or build recipe marks it outdated; use
  **Restart preview** to stop it first and then build the current version.
  Restart resets preview data under the same policy as Stop. Existing data
  and code do not change merely because a branch moved.
- The preview list follows the graph from ancestors to descendants; previews
  outside the selected range appear under **Other branches**. **Stop all** in
  the dialog or canvas toolbar stops every active/queued preview in this
  repository, including those outside the range. **Stop selection** in the
  canvas toolbar affects only selected branches. Controls show pending work
  while cleanup runs; repeated clicks do not submit another stop.
- A failed or interrupted run releases its resources before becoming finished.
  **Cleanup failed** means its branch and capacity remain reserved; use
  **Retry cleanup** after the reported problem is resolved. Historical logs and
  protected recovery archives remain separate from live preview resources.
  Cleanup retains bounded application logs with known configured credentials
  redacted, so failure details remain available after the containers are removed.
- Closing Branchline, disconnecting SSH or signing out leaves previews running.
  Reconnect with the same access token to see the same environments and URLs.
  A service restart may ask you to sign in again; it does not reset preview state.
- New Labrador previews include `admin1` / `admin1` for administration and
  `cseteacher1` / `cseteacher1` for teaching. Older previews need the
  [additive admin fixture](hosts/staging/previews/labrador/README.md#data-and-lifecycle)
  applied once; changing the recipe alone does not update their accounts.

Use **Planning** to draft the next change through your normal Codex conversation.
Copy the plan reference into the agent; Branchline MCP retrieves graph and source
context and keeps the grounded plan in sync. **Files** and **Architecture** show
the same planned modifications. Save manual code edits into the plan, then use
**Submit plan & start implementation** after reviewing it. The VM starts one
session per task and waits for prerequisites. The original branches remain
unchanged; result branches appear for review and previews. **Discuss selection**
optionally sends graph context to chat through a copied reference or an editable
browser annotation. Setup, retained sessions and worker limits are in the
[VM integration runbook](hosts/codex-dev/README.md#branchline-planning-and-implementation-sessions).

For agent work, `ssh codex-dev`, check out a Branchline node, run Codex in that
isolated checkout, commit and submit. The
[SSH runbook](hosts/codex-dev/README.md#connect-to-branchline) gives the commands
and credential setup. Submission updates one branch with a concurrency check;
it does not automatically propagate to descendants or push an external remote.
Browser edits retain Branchline's propagation, conflict-warning and undo flow.
Resolve/undo a partial propagation before submitting new SSH work.

Agents on `codex-dev` can test ready previews using their Chromium browser tools:
real clicks and forms, screenshots, console and network inspection. Ask the agent
to test the branch's changed flow; it finds the URL through `branchline status`.
These preview browser sessions are isolated. See [browser setup and artifacts](hosts/codex-dev/README.md#browser-testing-from-codex).

The operator owns [preview recipes, larger-host limits and recovery](hosts/staging/branchline/README.md).
Only trusted development code belongs here; preview fixtures contain no production
data. Codex account sign-in is a separate user step when rebuilding the VM.

### Bring another project onto the VM

Authenticate Git inside `codex-dev` for the host that actually stores the
repository. GitLab authentication does not grant GitHub access. Connecting an
account neither publishes missing laptop projects nor clones its repositories.
First preserve each project's branches and local edits, then clone or transfer
that project into a distinct folder under `/workspace/repos`. Configure its
dependencies and development settings separately; Git does not carry ignored
configuration or browser sign-ins.

For everyday Git, worktrees and handoff, add each repository's own root folder
as a **remote project on codex-dev**. For the copied Mac Skill Circuits history,
choose `/workspace/repos/skill-circuits-mac`; the older saved
`/workspace/repos/skill-circuits` project has different history. Saving the parent
folder is not a substitute for matching repository projects during handoff.
Remote-project commands and file edits execute on the selected host.
See the [official remote-project guide](https://learn.chatgpt.com/docs/remote-connections#connect-to-an-ssh-host).

Before relying on a newly added project, check these complete journeys:

| Check | Observable success / remaining acceptance |
|---|---|
| Git access and identity | Fetch the intended private remote and branch; confirm the correct checkout and preserved edits. Private GitLab/GitHub access remains pending. |
| Work on the right computer | Ask the new remote chat to report `hostname`, `pwd` and Git branch/status; all identify the intended VM checkout. |
| Build and use the application | Make an isolated edit, run the real build/tests and use the matching application in the VM browser. Skill Circuits' four active E2E tests passed; LinkedIn account interaction remains pending. |
| Move work between computers | Use the disposable acceptance chat for Mac → VM → Mac, then compare history, files, branch and required ignored settings. Native round-trip acceptance remains pending. |
| Disconnect and return | Start a bounded task, sleep the laptop, reconnect and continue the same remote chat. Intentional transport-disconnect tests passed; physical sleep and off-LAN access remain pending. |
| Keep accounts and data | Reopen the intended VM browser/app and verify sign-in and saved state. Human account steps remain pending. |
| Recover a mistake | Restore into a separate directory or isolated database and compare contents. Two source-file restores and a local MySQL restore passed; PBS database and full profile/workspace recovery remain unproven. |

### Leave an agent working while the laptop is closed

Select the **remote** `codex-dev` project in Codex and start the task there.
Its agent and tools run on the homelab. You can close the connection and return
to that remote chat later; Stop cancels work, while disconnecting does not.
Approvals and website sign-in can still require your attention.

For signed-in websites or extension tests, ask for the VM's persistent browser.
In Finder, open `Remote Development PC.command` in
`/Users/rafael/Repos/dothomelab/clients/codex-dev`. It opens the VM's desktop
through a private SSH tunnel. The taskbar identifies **VM116 / codex-dev** and
opens Terminal, Files, VS Code, Chromium, Firefox and Codex. Keep source and
editor work under `/workspace/repos`. The equivalent terminal command is
`bash clients/codex-dev/open-desktop.sh` from your homelab checkout.
Close the viewer whenever you want. The Homarr Admin tile
**Codex desktop · SSH tunnel** also opens it while that tunnel is running.
The visible desktop is shared, so only one agent should control it at a time;
parallel preview tests use isolated browsers. See the
[connection and desktop runbook](hosts/codex-dev/README.md#independent-agents-and-a-visible-desktop)
for CLI sessions, reconnecting, installed extensions and capability limits.

The VM also runs the full Linux ChatGPT/Codex desktop app. For its native
Browser Use and plugin workflows, start the chat **inside that app in the VM
viewer**; its **This computer** is the VM. Leave the VM app open when you close
the viewer. The app's own browser has a separate sign-in from Firefox/Chromium.

At home, use the LAN; away, connect the Mac to the existing homelab Tailscale
subnet route first. VM116 does not need its own Tailscale installation. The
launcher does not connect the VPN for you. Off-LAN and actual laptop sleep/wake
checks remain pending; a real client-disconnect test passed.

To move work, use Codex's native handoff to a compatible saved project on the
other machine, then verify the host, branch and edits before continuing. Running
turns, browser logins and services do not move. The prepared acceptance chat is
currently blocked by automatic approval review pending an unambiguous destination
and approval to retry; its composer/queue also needs checking. The Branchline
checkout has
different history from the Mac repository. Follow the
[handoff procedure](hosts/codex-dev/README.md#switch-work-between-mac-and-vm)
to choose the correct destination and preserve ignored configuration. Native
chat round-trip acceptance is pending; file-only SFTP round-trip passed.

The [current workstation evidence](docs/evidence/2026-12-05-persistent-dev-pc.md)
records 61 Skill Circuits tests on your copied Mac branch, 117 on the separate
Branchline branch, and 31 LinkedIn Connect tests, plus graphical editor and
clipboard checks, disconnect persistence, resource use and recovery limits.
The isolated app now builds Skills `36d5ac3e` with upstream Core `918e6636`;
teacher login and course UI passed visibly after the original stack restarted.
The stable VM loopback proxy serves the app at `http://127.0.0.1:18084/`; its four unchanged active E2E tests passed
with zero failures, a 1536 MiB/1 CPU runner cap and `DEFAULT_TIMEOUT=5000`.
App start/stop remains an operator-root task even if the pending direct Docker
access for `codex` is approved; agent-owned Docker lifecycle remains pending.
A local isolated restore matched all 95 table counts, checksums and roles. The original stack restarted
healthy, and the single PVE backup prehook ran successfully. A subsequent
guest-agent channel fault was repaired without a restart. After your explicit
approval, the reviewed helper update and a fresh scoped database backup passed;
its scheduled backup hook is enabled again. The old helper and previous dump
remain available, and no application restart was needed. VM116 now has
a 200 GiB SSD-backed root disk, with about 176 GiB free after the online expansion.
Its root and durable workspace share the SSD pool; their free space is not additive.
See the [storage and cleanup evidence](docs/evidence/2026-12-05-ssd-cleanup.md).
The next scheduled PBS capture of this database dump has not happened; a database
restore from PBS remains unproven. Account sign-ins and native in-app
Browser Use remain user steps. Native handoff, GitLab reachability/authorization,
off-LAN access and physical laptop sleep remain pending; the unexplained PVE
reboot leaves unattended reliability open. Complete Mac/VM parity and full
workstation recovery remain unverified.

## Troubleshooting

Change personal preferences in the app/client, users and library permissions
in native administration, and deployment settings through the operator's Git
configuration. External credentials belong only in the documented secret store.
Background workers, databases, and proxies support the workflows above; a
retained container or old dashboard tile does not establish a supported service.

| Problem | First useful action |
|---|---|
| Private service inaccessible | Check LAN/Tailscale, DNS, hostname; distinguish timeout, 403, and 502 |
| Login fails | Check the app identity and account drift; do not reset shared credentials to diagnose it |
| Requested media absent | Check acquisition queue, import, then reader scan; do not move/delete files |
| One client fails | Record client/version and a representative item; server health does not prove device acceptance |
| Zotero files absent / SMB unavailable | Use the specific client workflow above |

Report goal, service, time, client, expected/actual result, and sanitized error.
Recovery and cleanup follow [operations](docs/operations.md); secrets and private
content never belong in issue logs.

## Remove a development project

Use the [coordinated removal process](hosts/staging/README.md#coordinated-project-removal)
for Mac, VM, staging and GitHub cleanup. Preview with `agentctl project plan`,
review its exact inventory, then apply/resume the saved plan. Retirement and
removal of active copies are separate stages; recovery history is retained.

## Archive photos selected in Immich

Use [Stillroom staging](https://stillroom.staging.rafael.media) with owner albums
named `Archive: …`. Wait for tracking, then trash the album assets and leave
them in trash until archiving finishes. First complete the disposable sample
check in Activity. Originals and companions move to `/shared/archive/temp`
(`/vault/shared/archive/temp` on PVE) after the five-minute undo window.
Sort completed batches into `archive/body-update` between runs. Restoring in
Immich alone cannot restore moved files; use the documented filesystem restore.
See the [staging workflow](hosts/staging/README.md#stillroom-external-library-archiving).
