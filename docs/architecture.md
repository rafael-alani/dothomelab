# Architecture

Git declares a rebuildable homelab on PVE node `afa`. This page explains its
boundaries; [inventory.env](../provision/inventory.env) owns exact identities and
resources, and [status](status.md) records running state and drift.

## System map

| Host / guest | Responsibility |
|---|---|
| PVE `afa` — `192.168.0.250` | ZFS, guest lifecycle, appdata backup and update handoff |
| CT102 Servarr — `.102` | VPN-backed acquisition and media organization |
| CT110 Infra — `.110` | DNS, NPM, Homarr, SMB/Cockpit/Tailscale, monitoring, automation |
| CT112 Apps — `.112` | User applications, readers, and narrowly scoped metadata writers |
| CT113 PBS — `.159` | Encrypted appdata backup history |
| CT114 Staging — `.114` | Isolated Git-branch builds and application data generations |
| CT115 Production — `.115` | Manual `origin/main` releases; SSD appdata; dormant until explicit activation |
| VM104 HAOS — `.125` | Home Assistant with Supervisor, native backups, and VMA recovery |
| VM116 Codex dev — `.116` | Codex desktop over SSH, Branchline worker and [private Hermes gateway](../hosts/codex-dev/hermes/README.md) behind CT110 |
| VM101 | Unmanaged by this repository |

LXCs are unprivileged. Docker runs in CT102/110/112/114/115 and VM116; PBS and the listed Infra
native services run outside Docker. Service definitions live under `hosts/`;
[the manual](../USER_DOC.md#capability-index) maps applications to user goals.

## Network contract

Clients use Pi-hole DNS → NPM TLS routing → a published guest port → the app and
its private database. SMB is a separate LAN-only file-access path.

- PVE uses `vmbr0`, `192.168.0.250/24`, gateway `192.168.0.1`.
- Guest addresses are static with preserved MACs from inventory; router DHCP
  reservations are not rebuild dependencies.
- Pi-hole binds secondary Infra address `192.168.0.100`. The unchanged router
  advertises that DNS address; its historical TCP 80/443 forward cannot cross
  the provider's CGNAT. Public `rafael.ink` uses the outbound
  [blog tunnel](../hosts/infra/blog-tunnel/README.md) on CT110, then the existing
  trusted NPM HTTPS route. The November 20 trial also routes `stream.rafael.ink`
  and `pictures.rafael.ink` through that connector, each with its own Host/SNI.
  These three names are excluded from DDNS. Private staging stays outside the tunnel.
- NPM owns routes and certificates. Private managed routes allow LAN/Tailscale;
  older routes can differ. See the [route runbook](../hosts/infra/proxy/README.md).
- WUD reaches remote Docker over mutual TLS on TCP 2376. Never expose 2375.
  Internal database/cache containers do not need public routes.

## Storage and ownership

| Material | Canonical home | Recovery role |
|---|---|---|
| Desired configuration / scripts | Git | Recreate packages, guests, services |
| Secrets | PVE `/root/.env` | Separate protected input; Compose dotenv |
| Databases, application/native state, HAOS VMA | SSD `rpool/appdata/docker` → `/srv/appdata/docker` | Encrypted appdata PBS input |
| Media, photos, Obsidian, downloads | HDD `vault/shared` → `/vault/shared` | Separate recovery input; outside appdata PBS |
| PBS datastore | `vault/pbs_datastore` → `/vault/pbs_datastore` | 2 TiB quota; same physical host |
| Guest roots | PVE guest storage | Replaceable OS/packages/images/cache |

CT102 sees shared data RW at `/data` and appdata at `/docker`; CT110 sees both
canonical paths RW. CT112's broad `/data` is RO, with narrow RW binds for yt-dlp,
music/slskd, podcasts, and Storyteller. Its explicit `mp7`/`mp8`/`mp9` carry the
Aurral flow, Grimmory ebook, and Audiobookshelf audiobook bridges through
appdata paths. Their bytes still belong to `vault/shared`, outside appdata PBS.
CT113 receives its datastore at `/mnt/datastore/appdata`.

The existing October 22 disk-headroom change remains in effect: CT102/110/112
have 64/64/192 GiB root quotas. These thin limits reserve no pool capacity and
include replaceable Docker images/cache; appdata binds remain outside them.
The production scaffold retains these live declarations without resizing guests.

Host `101000:101000` maps to guest `1000:1000`; PBS uses host `100034:100034`
for guest `34:34`. Inspect effective mounts and every consumer before permission
work. `/vault/backups` is legacy storage and `/vault/data` contains guest disks;
neither is scratch. Exact mount/writer rules are in the
[media contract](media-data-contract.md) and inventory.

Lidarr organizes music, Shelfarr ebooks, Listenarr audiobooks, and PinePods
podcasts. Grimmory writes reviewed EPUB metadata; Audiobookshelf writes reviewed
audiobook metadata; music-metadata writes selected-release tags/art. Readers
cannot reorganize those libraries. Aurral flows and Storyteller derived assets
have separate trees. [Service runbooks](reference/service-policies.md) own the
publication and rollback requirements.

Saved-reference acquisition runs on the awake Mac and uploads through a
restricted native PVE SSH account. Immutable originals stay on shared storage;
the catalog stays in canonical appdata. Obsidian reads originals through SMB and
syncs only small reference artifacts. A native enrichment worker uploads archived
videos to the private [shared speech container](../hosts/infra/speech/README.md)
on CT110, which has no media mount or source-account credentials. Content-addressed
transcripts remain in appdata and selected evidence is exported into private
agent briefs. There is no public route; see the
[archive contract](../hosts/infra/reference-media/README.md).

## Deployment boundaries

Guests receive a Git archive at `/opt/dothomelab`, identified by
`DEPLOYED_COMMIT`. Durable state stays outside their replaceable roots. The
[rebuild contract](rebuild.md) defines required inputs and failure behavior.

Production updates follow successful appdata backup →
[same-release OS updates and bounded build-cache cleanup](../hosts/common/README.md)
→ WUD → sequential eligible replacement and health checks.
Databases and special cohorts remain manual;
there is no central PostgreSQL. [WUD](../hosts/infra/wud/README.md) owns update
rules; [operations](operations.md#backup-and-recovery) summarizes protection.

Shared Umami, its application-local PostgreSQL, Grafana, Prometheus, Loki and
Blackbox run on CT110. Central appdata is `observability`, with existing sibling
`prometheus`/`loki` stores. Pulse resource collection feeds a minute-by-minute
allowlisted export into Prometheus and resource-state events into Loki. Local
Alloy collectors on CT114/CT115 ship sanitized blog access logs with separate
project/environment labels. Dashboards filter one shared platform; Umami has
separate website IDs. See the [shared runbook](../hosts/infra/observability/README.md).

CT114 receives `/srv/appdata/docker/staging` (host `100000:100000`, guest
root) and scoped secrets. Only Stillroom additionally receives the authorized
photos/archive binds and dedicated production read API key. No whole production
appdata tree, production environment file, hardware or remote Docker socket is
exposed. Its separate
branch poller builds before cutover, verifies an independent data generation,
and accepts or rolls back. Read the [staging runbook](../hosts/staging/README.md).

[Branchline](../hosts/staging/branchline/README.md) is a manual paired release on
CT114: its web container talks to a separate native preview runner over a Unix
socket. Exact Git snapshots use reviewed existing-Compose recipes and isolated
databases, with separate build/running limits and private hostname routing.
Its Git workspace and preview data stay outside app release generations.
[VM116](../hosts/codex-dev/README.md) submits committed edits over HTTPS without
Docker or PVE credentials. A narrow virtiofs mount carries only its own persistent
workspace from appdata; VM101 and Symphony are not dependencies. Its separate
implementation worker claims submitted plans, runs one isolated agent session per
task in dependency order, and publishes result branches. Draft plans and saved
selections are canonical workspace records; agent sessions and checkout artifacts
live under the VM's durable `/workspace`. MCP connects either a local client or
a network-reachable HTTP client to the same planning and context API.

VM116 also owns a persistent graphical display, the full Linux ChatGPT/Codex app,
Firefox/Chromium profiles and the managed Codex daemon. Viewer and browser-debugging listeners remain on
loopback; the viewing client tunnels through authenticated SSH. Disconnecting
the client leaves remote processes running. Isolated Playwright sessions support
parallel tests; the signed-in desktop is shared by the development account.
Profiles and account state stay inside the VM's narrow appdata mapping, never
in Git. Mac-only plugins and local application bridges are separate integrations.

The [blog publisher](../hosts/infra/blog-publisher/README.md) reads the synced vault
with native Node on CT110. It writes selected article/media
snapshots under staging appdata; CT114 receives those exports, never a vault mount.
The release records both its Git code revision and content digest. Drafts render
only in the private preview; the native pipeline automatically builds the published subset on CT115.

## Source map

- [provision](../provision): inventory, bootstrap orchestration, fleet checks.
- [hosts](../hosts): Compose, prepare/verify scripts, native installers, runbooks.
- [scripts](../scripts): guest export, deployment, secret initialization, PKI,
  native recovery capture, documentation checks.
- [backup](../backup): PBS and Proton orchestration.
- [clients](../clients): macOS reconnect and SNOWSKY ECHO workflows.

### Stillroom staging data exception

The explicitly authorized Stillroom test adds only photos and archive binds to
CT114. Its container maps the photo tree to production Immich's `/old-photos`
path and writes complete verified bundles into `/archive/temp`. Its dedicated
API key has read permissions only. Stable tracker state survives app release
rollback because originals may have moved outside appdata. See the
[staging runbook](../hosts/staging/README.md#stillroom-external-library-archiving)
and [media contract](media-data-contract.md#photo-archiving).

### Project production

[CT115](../hosts/production/README.md) uses a 64 GiB `local-zfs` root quota
and only `/srv/appdata/docker/production` as its durable SSD bind. It has no
staging/media mounts, shared environment or remote Docker API. Its blog code
comes exclusively from `origin/main`; no background process deploys that branch.
Content publication is automatic: a completed export triggers native builds on
CT114/115, and `draft` removes public output. Native nginx serves the existing
ports and apex `rafael.ink` route. See the [static contract](../hosts/blog/README.md).

The shared CT110 observability services retain separate production website
IDs, metric jobs and environment labels, with dashboard selectors. A same-origin collection-only
proxy exposes Umami's script/send endpoints after publication; administration
stays private. Production discovery files remain empty while the app is off.
