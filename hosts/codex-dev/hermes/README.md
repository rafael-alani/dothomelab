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

### Spare research

The **Spare research** Routine replaces the capacity report and uses the
existing per-provider opt-ins. It checks at minutes 02, 17, 32 and 47 each
hour in Europe/Amsterdam. Delivery stays local. A skipped check does not
start a research turn. Pause the spare goal or Routine to suspend future
work. Check any running card separately. Use `hermes-connect` to revoke
permission for one provider.

- The PVE timer samples host memory and SSD space every 15 minutes. QGA
  passes only those totals to VM116, which adds guest memory and activity
  to a transient read-only mount. [Admission](burn.py) requires a sample
  no older than five minutes. Hermes handles quota and generation.
  Keep at least 16 GiB available host RAM, 2 GiB available VM RAM and 90 GiB
  free SSD. The activity check skips high load, common builds, tests and
  Codex work. It can miss interactive use.
- [Quota checks](quota.py) allow automatic starts from 10 hours to 50 minutes before
  the provider's weekly reset. Weekly quota and any reported five-hour
  quota must each have **more than 20% remaining**. A single run can cross
  the threshold. A five-hour reset alone never triggers spending.
  Only Pro and ProLite may use a weekly-only Codex response, after checking
  the plan and raw windows against the usage API. Unknown, stale or
  contradictory data skips work.
- Each check can start one eligible **Ready** card. Spare runs cannot overlap.
  Starts are at least 15 minutes apart, which allows at most 37 starts in
  the 550-minute window. Further work requires a valid quota recheck after
  the previous run. A failed, interrupted or unverified run closes spare
  spending for that provider and weekly reset. Each new weekly reset has
  separate accounting. Unused opportunities expire. Keep the claim and
  verification records in `/opt/data/burn`.
- Check `/opt/data/burn/automatic.jsonl` for timestamped decisions. A silent
  Routine marked successful may have skipped every model call. The history
  records Codex reset epochs, percentages and outcomes without provider
  responses or card text. A single check can write several entries as it
  revalidates the reading. The prior 256 KiB segment is kept alongside it.
  Only a matching claim, verification, sourced note and board update prove
  completed work. A reset that moves early can bypass the entire window.
- Codex uses `gpt-6-sol` with 12 iterations and an interrupt after 480 seconds.
  Background review can add time and quota. [Gemini](research/gemini.py)
  requires authenticated `agy` with included usage. It receives a short
  question, objective and up to two matching arXiv abstracts. The review
  must cite a supplied source and quote a matching passage. This establishes
  abstract-level evidence only. Neither path uses a fallback model.

#### Scheduled acceptance with a live allowance

Only with explicit permission to use existing quota, VM root can open
the first Codex slot early for one weekly reset. Confirm no request is
active, the ledger is empty for that reset and a real question is Ready.
Use the validated weekly reset epoch as the sole content of a new regular
file `/run/hermes116/codex-first-window` on VM116, owned by root with mode
0644. It is read-only inside the gateway. Create it less than 15 minutes
before a scheduled check. It expires after 15 minutes, on a changed reset
or at the first claim. Remove that exact temporary file after the check.
Do not invoke a Routine or a model directly. The early slot counts toward
the same 37 starts. All capacity, consent, quota floors, goals, provider,
queue and verification rules apply. Even an out-of-window postcheck must
match the original Codex reset.

For that tested reset only, a verified early run lets Deep research leave
the original seed questions at priorities 1 and 2 for the regular window.
It uses the standing goal while the Spare routine and goals are active,
Codex still has surplus and another slot is available. Raising priority
above 2 or pausing Spare releases a question back to daily selection.
No card status is changed by the reservation.

### Manual Codex research

The owner can use `/research-burn status`, `/research-burn start [N]` and
`/research-burn stop` in a normal Researcher Webapp chat. The terminal
equivalents are `hermes-research status`, `hermes-research start [N]` and
`hermes-research stop`. See the [command examples](../../../USER_DOC.md#start-a-limited-codex-research-session).

- A manual session can start before the automatic ten-hour window. It uses
  Codex only, with the same opt-in, capacity, no-fallback and quota checks.
  Weekly quota and any reported five-hour quota must each exceed 20%.
  The existing **Spare research** routine checks every 15 minutes. The
  first request may wait for a fresh capacity sample. No new job is created.
- Both standing goals apply. Take one highest-priority eligible **Ready**
  card per check. The session ends at the earliest of six hours, the start
  limit (1–24, default 24) or 50 minutes before the weekly reset. Count
  claimed starts even if the run fails. An empty queue, failed check or
  unverified claim ends the session.
- A changed weekly reset time ends the session. An observed increase in
  remaining weekly allowance also ends it, even with the same reset time.
  Stopping blocks new manual starts. A running card may finish. Wait for
  idle status before applying a [saved reset](https://help.openai.com/en/articles/20001516-managing-usage-with-gpt-6-astra-in-chatgpt-and-codex)
  under **Settings → Usage** for Codex. Hermes cannot count or redeem saved
  resets. Automatic research keeps its own schedule and controls.

[Command handler](research/plugin/__init__.py) runs the [controller](research/demand.py)
in a subprocess under the Researcher profile. Preserve `burn/on-demand.json`
if present. An interrupted claim blocks more manual work. Stop a stale
request after checking the running card and reviewing the last report.
On upgrade, compare the installed Researcher plugin with the previous
release. Replace only the matching managed `plugins/research-library/__init__.py`
as the Hermes user, retaining the old release for rollback. Restart the
gateway and verify the owner command and terminal status. Never use a
live start to smoke-test a deployment.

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
Run `python3 -B -m unittest -v test_burn.py test_quota.py` in this directory.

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
- Pause the Researcher routines and check active runs before rollback.
  Disable `hermes116-burn.timer` on PVE. Its release lives under
  `/opt/dothomelab-hermes/current`. For a gateway rollback,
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
covers goals, scheduling, the review conversation and Zotero. Obsidian,
external memory, n8n and Personal Intelligence remain disconnected.

The private appdata is authoritative. Preserve `SOUL.md`, `memories/`,
`skills/`, `profile.yaml`, `profiles/{researcher,developer}/` (including
jobs, plugins, sessions, goal bindings and settings), `kanban/boards/research/`,
`burn/` and `work/research/` with the rest of the gateway. The initial
agenda and personal files stay outside Git. Do not reseed restored profiles.
Restore a consistent copy with schedules suspended in isolation before
enabling a single gateway owner.

### Goals and the Research board

Two [pinned Researcher chats](research/direction.py) hold editable goals.
**Research direction** governs the six scheduled routines and all spare work.
**Spare research** adds a second condition for spare work alone. Use **Edit**
or `/goal add` to adjust the criteria. An ordinary chat turn can consume the
one-turn limit. Discuss new ideas in a separate chat, then edit the existing
goal and board cards. Scheduled notes preserve the turn budget. Closing a
card leaves the goals unchanged and sends no separate completion alert.

The [Research board](research/board.py) is shared across profiles. Each run
records a receipt and considers the highest-priority ready question, oldest
first on ties. Deep and spare research can claim that card directly. A
complete, sourced result closes it. Partial results, abstract-only Gemini
checks and failures move it to **Blocked** for review. A sourced partial
result with a valid quota recheck allows the next eligible **Ready** card
to advance. Other routines leave the question open. Edit a card in Hermes or run
`hermes kanban --board research edit <id> --priority 20`. Add new questions
as unassigned scratch cards. Keep `kanban.default_assignee` unset and reserve
`research-queue` and `research-routine` as names without profiles. Assigning
a real profile can launch a native Kanban worker outside this schedule.
Keep `database.journal_mode: delete` in every profile on virtiofs.

### Enrollment and checks

- [Research setup](research/setup.py) seeds fresh profiles only. It refuses
  existing libraries, memories, customized personas and non-fresh named
  settings. To set up an empty gateway, create the named profiles as `hermes` with
  `hermes profile create researcher --no-alias --no-credentials` and the
  equivalent command for `developer`. They use native default OAuth fallback.
- Run the release's `research/setup.py` from its own directory in the gateway,
  as UID 10000 with `HOME=/opt/data`. Use `python -B setup.py seed` with
  `HERMES_HOME=/opt/data` and an operator-reviewed **private** JSON stream.
  Each of `default`, `researcher` and `developer` maps `SOUL.md`,
  `memories/USER.md` and `memories/MEMORY.md` to text. `library` maps relative
  Markdown paths to text. `queue` lists bare arXiv IDs. Keep this stream off
  disk and out of logs. Run `python -B setup.py schedule` with
  `HERMES_HOME=/opt/data/profiles/researcher` after seeding. Compose mounts the
  release at `/opt/homelab/research` read-only. Setup skips existing routine
  names and creates the six regular routines paused.

For a seeded Researcher, use the prepared release on VM116. Check the
intended `DEPLOYED_COMMIT`, retain the previous release, and confirm that
no research turn is in flight. Enroll with only the gateway stopped so
the enrollment process owns the session database. Leave ingress running.
Stop on any error and inspect the existing bindings before retrying.

```bash
set -e
docker compose config --quiet
docker compose stop hermes
docker compose run -T --rm --no-deps --user hermes \
  -e HOME=/opt/data -e HERMES_HOME=/opt/data/profiles/researcher \
  -e PYTHONPATH=/opt/hermes:/opt/homelab -w /opt/hermes \
  --entrypoint /opt/hermes/.venv/bin/python hermes -B -m research.enroll
docker compose config --quiet
docker compose up -d --wait --no-deps hermes
```

Enrollment preserves the six existing routines, including edited prompts
and times. Check both goals, the Research board and all seven routines.
Keep the goal sessions, `research-goals.json`, `research-routines.json`,
`scripts/research-quota.py` and the board's
`research-session` together during recovery. Investigate missing bindings
or a conflicting board before any new enrollment.

### Execution and rollback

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
  bounded regular routine. Verify the card summary, private note, native
  review usage and chat delivery. `bot-chat` performs another agent turn.
  It can queue a report until the agent chat is available. Check spare work
  separately against an eligible reset window. A successful capacity check
  cannot demonstrate model execution or a successful quota recheck.
- If validation fails, pause all seven routines. An older gateway can ignore
  the goal and board checks. Keep the spare routine paused and the old
  capacity-report timer disabled during rollback. From the previous verified
  release run `docker compose config --quiet`, then
  `docker compose up -d --wait --no-deps hermes` and verify authentication.
  Repoint the VM release link after validation. Preserve all personal files,
  completed work and learned edits.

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

### Release ownership

The operator tracks the active PVE and VM116 releases through
`/opt/dothomelab-hermes/current` and `/opt/hermes-116/current`, respectively.
Verify both targets and their `DEPLOYED_COMMIT` files. Inspect the gateway
and ingress bind sources separately. Ingress can still use a prior release
after a gateway-only update. Follow the [retention lifecycle](../../../docs/operations.md#retention-lifecycle)
before retiring any release, including confirmation of remaining consumers,
verified rollback coverage and owner approval.
