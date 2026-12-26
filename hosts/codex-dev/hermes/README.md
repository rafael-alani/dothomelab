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
