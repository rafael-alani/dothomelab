# Hermes on VM116

[Connect a device](../../../USER_DOC.md#connect-to-hermes) · [VM116](../README.md) · [Observed status](../../../docs/status.md)

VM116 runs Hermes 1.1.1 and a small Nginx ingress in Docker Compose. Both
images are pinned to manifest digests. CT110 provides private HTTPS through
its existing wildcard certificate and Nginx Proxy Manager custom HTTP include.
The route requires a LAN or tailnet source and authenticates both ends of
the encrypted connection to VM116. The backend accepts only CT110 with the
dedicated client certificate. No new public DNS, router or firewall rule is
needed. The raw gateway port stays inside Docker. Do not enable the legacy
dashboard, public API or host networking for this deployment.

The gateway's budget is 2 CPU cores and 4 GiB inside the existing 4 vCPU,
8 GiB VM. Hermes gets its own directory, isolated CLI sessions and disposable
working files. VM116's operator and the Docker administrator are trusted.
The container has no Codex home, general workspace mount, Docker socket,
Branchline credential or production environment. Signing into the private
[Webapp](https://hermes.rafael.media) grants shell access to this container.
The signed-in owner can change its settings. Keep the password in the
operator's password manager. Access uses a single local account on a private
network. There is no independent MFA on that account.

## Providers and spare quota

Run `hermes-connect` in the authenticated Webapp terminal. Skip already
linked accounts on subsequent runs. Use only one login per provider. The
final two questions set the local consent for each provider on every run.
Answer no if credit overages or the account are uncertain. This declaration
is user-supplied. Neither the scheduler nor the CLI can verify every paid
account setting. Other clients on a shared subscription affect its quota.

- The native default is `openai-codex`. Use `/model daily` for `gpt-6-sol`
  or `/model review` for `gpt-6.2-sol` if offered on the account.
  [Hermes provider guidance](https://hermesagent.com/docs/integrations/providers).
- Google AI Pro uses `/gemini <task>` with Google's official Antigravity CLI
  and `gemini-4-hydrogen-medium`. This skill delegates one task, so the chat
  model can also spend a turn. Verify model availability with `agy models`.
  [Google headless mode](https://antigravity.google/docs/cli/headless/) and
  [credit settings](https://antigravity.google/docs/plans/). Credit overages
  are off in the seeded CLI settings and the background request. The Pro
  subscription is not an API key. No paid fallback is configured.
- The [mobile connector](https://hermesagent.com/docs/user-guide/mobile)
  handles phone pairing. Enable push only from the desired phone.
- The PVE timer checks once per quarter hour. It passes only available
  host memory and SSD space through QGA. VM116 records that sample and its
  own memory and activity in a transient, read-only container mount. The
  service invokes the quota checker directly. No SSH key or PVE token is
  available to Hermes. Read-only usage checks can occur before opt-in.
- The policy requires fresh known session and weekly windows, 35% weekly
  and 20% short-window remaining, 50 minutes to 10 hours until weekly reset,
  at least 16 GiB available host RAM, 2 GiB available VM RAM and 90 GiB free
  SSD. It skips common builds, tests, Codex execution and high VM load.
  This heuristic cannot detect every interactive task. It claims the
  earliest eligible window before generation, with one job per check and
  per provider reset time. An interrupted or failed claim is retained.
  Thresholds cannot guarantee the final remaining balance.
- The job generates one short private capacity review based only on numeric
  measurements. View reports in the Webapp terminal under `/opt/data/burn`.
  There is no automatic commit, preview, publication or delivery to others.
  Missing or changed provider schemas skip work. Review both CLI schemas
  when upgrading. The Codex client uses the pinned Hermes internal API.
  For immediate suspension, disable the timer on PVE and check whether
  an already claimed report is running. Turn either provider off by
  rerunning the setup command.

## Provision or recover

Use a committed release. The VM provisioner is separate from LXC bootstrap.
Confirm the VM identity, capacity, guest agent, workspace mount, operator-managed
Docker and Compose, absence of competing routes and availability of
`172.30.116.0/28` and port 19443 before installing. Prepare the guest
[development workstation](../README.md) first. A clean rebuild needs the
same wildcard certificate on CT110, the restored private appdata, and the
operator-only credential material below. There are no new production dotenv
keys. Never pass the shared production environment to Hermes.

The following exports the exact scope from a clean Git checkout on the Mac.
Use a fresh release ID only. Review `deploy.py` and `guest.sh` first.

```bash
set -eo pipefail
rev=$(git rev-parse HEAD)
dest="/opt/dothomelab-hermes/releases/$rev"
git archive HEAD:hosts/codex-dev/hermes | ssh root@192.168.0.250 -- \
  "set -eu; test ! -e '$dest'; install -d -m700 '$dest'; cd '$dest'; tar -xf -; printf '%s\\n' '$rev' > DEPLOYED_COMMIT"
```

On PVE enter the new release directory. Run each step separately and stop
at any error. The VM-only archive is retained under `/opt/hermes-116/releases`.
The shared CT110 guest archive stays unchanged. Allow time to pre-pull
the pinned images on VM116, especially on a fresh machine. For a slow link
prestage the checksum-verified Antigravity 1.6.4 Linux AMD64 archive as
`/workspace/.hermes-1.6.4.tar.gz` in the guest. The checksum is checked
again before extracting the executable. Remove this specific transport copy
after verifying the installed bytes.

```bash
python3 -B deploy.py prepare
python3 -B deploy.py up
python3 -B deploy.py route
python3 -B deploy.py tile
python3 -B deploy.py check-tile
python3 -B deploy.py timer
systemctl list-timers hermes116-burn.timer
```

The operator runs quiet VM Compose validation. CT110 gets only the dedicated
proxy files and tile transaction. CT110 Compose syntax validation uses inert
values because no shared stack is deployed. Live proxy validation uses
`nginx -t` before reload. Existing unrecognized includes or different
certificates require manual review. The first launch seeds the configuration
and Gemini skill. Redeploying leaves existing private settings alone.
Use `node clients/codex-dev/check-hermes.mjs` from the Mac with Node 22+
and the SSH host key already verified. It exercises native sign-in, a
session socket and logout without printing the secrets or invoking a model.
Run `python3 -B -m unittest -v test_burn.py` in this directory.

## Recovery limits and rollback

- Back up `/srv/appdata/docker/codex-dev/workspace/hermes116` as private
  appdata. VM116 maps that directory to `/opt/data` in the container.
  [SQLite rollback journals](https://hermesagent.com/docs/user-guide/docker#persistent-volumes)
  are deliberate on virtiofs. Do not attach live WAL data from another
  filesystem. Stop only the gateway for a consistent recovery operation with
  authorization. Restore test copies in isolation with no network or timers.
- Protect PVE `/root/.config/hermes116` and VM116 `/opt/hermes-116/tls`
  separately as secrets. The former contains the operator password and
  client key, the latter the VM TLS key. Neither private location is assured
  by the workspace backup. The CT110 NPM copies live under
  `/srv/appdata/docker/infra-nginx-proxy-manager/data/nginx/custom/hermes116`.
  Check the two internal certificates before December 2028. If private
  material is lost, plan explicit re-enrollment and replacement with the
  owner. Do not overwrite or silently rotate it.
- Disable `hermes116-burn.timer` first. The timer points to the scoped
  release under `/opt/dothomelab-hermes/current`. For a gateway rollback,
  withdraw only the dedicated NPM include after verifying its exact contents,
  test Nginx and reload. Use `docker compose stop` from the verified
  `/opt/hermes-116/current` project on VM116. Leave all state, unrelated
  containers and databases intact. A code rollback cannot reverse a schema
  change. Retain the Homarr snapshot until the owner accepts the tile and
  scheduled recovery is verified. Undo only the tile's own rows in a reviewed
  transaction if needed. Avoid rolling back newer board edits.

## Researcher

Three native Hermes profiles share the gateway and the existing model login.
The default profile is Personal Assistant. Only Researcher has recurring work.
Developer has no Branchline integration. The [user guide](../../../USER_DOC.md#research-with-hermes)
covers the review conversation, schedule and Zotero. No Obsidian, external
memory, n8n or Personal Intelligence connection is needed. The separate
pre-reset capacity report keeps its original consent and purpose.

The private appdata is authoritative. Preserve `SOUL.md`, `memories/`,
`skills/`, `profile.yaml`, `profiles/{researcher,developer}/` (including
jobs, plugins, sessions and settings), and `work/research/` with the rest of
the gateway. The initial agenda and personal files are deliberately outside
Git. Do not reseed restored profiles. Restore a consistent copy with schedules
suspended in isolation before enabling a single gateway owner.

### Implementation

- [Research setup](research/setup.py) seeds fresh profiles only. It refuses
  existing libraries, memories, customized personas and non-fresh named
  settings. It is not a migration or a replacement for a backup. To set up
  an empty gateway, first create the named profiles as `hermes` with
  `hermes profile create researcher --no-alias --no-credentials` and the
  equivalent command for `developer`. They use native default OAuth fallback.
- Run the release's `research/setup.py` from its own directory in the gateway,
  as UID 10000 with `HOME=/opt/data`. Use `python -B setup.py seed` with
  `HERMES_HOME=/opt/data` and an operator-reviewed **private** JSON stream.
  Each of `default`, `researcher` and `developer` maps `SOUL.md`,
  `memories/USER.md` and `memories/MEMORY.md` to text. `library` maps relative
  Markdown paths to text. `queue` lists bare arXiv IDs. Keep this stream off
  disk and out of logs. Run `python -B setup.py schedule` with
  `HERMES_HOME=/opt/data/profiles/researcher` after seeding. Use a disposable
  copy of the code in the container or a read-only mount of the release's
  research directory. Existing routine names are skipped. New jobs start paused.
- The [profile plugin](research/plugin/__init__.py) supports read, create
  and append on bounded Markdown files and queues validated IDs with exclusive
  creation. The [reader](research/plugin/arxiv.py) uses a fixed arXiv origin,
  a bounded subprocess and no redirects. The installed keyless search backend
  only searches. Never infer full text from a search snippet. No shell, general
  file tools or MCP are assigned to these jobs. Only the critic routine gets
  delegation. This is a tool policy within a single trusted gateway account.
  Profiles share an OS identity. Never expose the gateway to untrusted users.
- The pinned image hardcodes cron review suppression. Before Compose starts,
  [the overlay generator](research/scheduler_overlay.py) verifies the upstream
  file hash, compiles the change and mounts the result read-only. Only Researcher
  cron has review suppression off and both thresholds set to one. The native
  review still needs an eligible turn or tool use. The job waits up to 180
  seconds for an active review before teardown. Review may cost extra quota
  even if nothing is worth saving. Interactive settings stay at their defaults.
  A changed upstream source fails preparation until reviewed. Test a new image
  with a real isolated profile before changing the pinned checksum.
- Check all three agent titles and the Researcher tool list, then run one
  bounded routine. Verify a new private note, native review usage and chat
  delivery before resuming the other five. `bot-chat` performs another agent
  turn. It can queue a report until the agent chat is available. If validation
  fails, pause the routines. For rollback, use the previous verified release's
  Compose file, run `docker compose config --quiet`, then
  `docker compose up -d --wait --no-deps hermes` and verify authentication.
  Repoint the VM release link after validation. The old image behavior skips
  cron review. Preserve all personal files and learned edits.

### Zotero on the Mac

The [importer](../../../clients/codex-dev/hermes_zotero.py) uses the approved
local Zotero client. It pulls only validated identifiers from the private
queue using the Mac's existing SSH trust. No Zotero credentials enter Hermes.
It searches the personal library by identifier and title, reuses matches,
and only uploads open arXiv PDFs for its own new records. Existing items
without attachments remain metadata-only. Review those manually. An offline
Mac or closed Zotero delays imports without interrupting server research.

From the canonical checkout, with Zotero open, local API authorized and
the LAN or VPN reachable, run each step separately. Verify queue counts,
then run again with `--apply`, `--verify` and finally `--install`. A batch
has at most ten papers. Repeat apply until the queue is clear.

```bash
~/.local/share/uv/tools/zotero-mcp-server/bin/python -IB clients/codex-dev/hermes_zotero.py --dry-run
```

The installer stages the script beside private deduplication receipts in
`~/Library/Application Support/Hermes Zotero/`. Reinstall after an upgrade.
The login agent `media.rafael.hermes-zotero` checks every 30 minutes. To
stop it use `launchctl bootout gui/$(id -u)/media.rafael.hermes-zotero`
and move its plist out of `~/Library/LaunchAgents` before next login.
This leaves all existing items and attachments intact. Removing a collection
membership in Zotero is independent of deleting an item from the library.

### Release references on 2026-12-26

The operator owns both active releases. VM116 uses
`/opt/hermes-116/releases/d17eff45321714f7a4820431576416232fcd3a49`
(262,799 bytes including the generated overlay). PVE retains its source
under `/opt/dothomelab-hermes/releases/d17eff45321714f7a4820431576416232fcd3a49`
(84,653 bytes). The prior VM116 directory
`/opt/hermes-116/releases/0b7026a202521a3a3033b18f23816e40bf5129f3`
(18,643 bytes) still supplies the live ingress and the previous gateway
configuration. Its PVE counterpart (44,259 bytes) runs the quota timer.
Review these references at the next upgrade or by 2027-01-26. Retire only
after their consumers move, a replacement rollback passes validation and
the owner approves retirement. No image, release or backup was pruned.
During the change rpool free space fell by about 23 MiB and vault by about
13 GiB fleet-wide. Pool deltas include unrelated activity. The release
sizes above describe the Hermes files only.
