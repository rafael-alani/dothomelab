# Codex SSH development VM

VM116 `codex-dev` is a separate Debian 13 development machine at
`192.168.0.116`: four virtual CPUs, 8 GiB RAM and a 200 GiB thin root disk.
The original 24 GiB disk was expanded online on 2026-12-05 using the procedure
below; changing the provisioner does not resize an existing VM.
VM101 is untouched and remains outside this workflow. No Symphony service is needed.
Branchline and Docker previews run on [CT114](../staging/branchline/README.md);
this VM edits source and sends Git bundles over authenticated HTTPS.

[Hermes](hermes/README.md) runs in its own Compose project on VM116.
Its private HTTPS sign-in is independent of the SSH desktop and the
Branchline worker. The desktop-only access rules below still apply.

## Provision and verify

On PVE, inspect available storage/RAM and confirm that guest ID 116 and `.116`
are free. Supply one authorized SSH **public** key to the explicit provisioner:

```bash
python3 hosts/codex-dev/provision.py --public-key /absolute/path/to/operator.pub --dry-run
python3 hosts/codex-dev/provision.py --public-key /absolute/path/to/operator.pub
qm config 116
qm guest exec 116 -- cloud-init status --long
qm guest exec 116 -- findmnt /workspace
qm guest exec 116 -- ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

The provisioner requires at least 90 GiB available on `rpool`, verifies the
pinned Debian cloud image `20261116-2664` by SHA-512, creates the narrow directory mapping and starts
the VM. It refuses another workload's guest ID and leaves an existing
`codex-dev` VM unchanged; rerunning is not a repair or replacement operation.
This is separate from the full homelab bootstrap and HAOS VMA restore contract.
The headroom check is an operational minimum, not a reservation for all 200 GiB.
The root zvol is thin-provisioned; root writes and the separate `/workspace`
virtiofs mount consume the same SSD pool. Monitor actual pool availability rather
than adding the free-space figures reported for those two mounts.

Cloud-init installs Git, Python, tmux, Java 21, Chromium, the QEMU guest agent,
Node `24.22.3`, bubblewrap and Codex CLI `0.171.0` through
`/usr/local/bin/codex`. It also installs the pinned browser integration and
the persistent desktop below (TigerVNC, Openbox, noVNC, Firefox ESR and helpers),
plus the official ChatGPT/Codex Linux desktop package `26.1123.101703`.
The workstation also includes Thunar, a tint2 taskbar, Mousepad, rsync, ripgrep, jq and
official VS Code `1.149.0`. Its pinned installer preserves an existing editor
version and leaves automatic Microsoft repository enrollment off.
Current acceptance includes an unexplained PVE reboot; VM116 recovered, but
unattended reliability remains open. See the [incident and recovery evidence](../../docs/evidence/2026-12-05-persistent-dev-pc.md#unexpected-host-reboot-and-observed-recovery).
The cloud image, package/npm registries
and Node distribution are external rebuild inputs. Review cloud-init completion
before using the machine. Confirm the VM's SSH host fingerprint through the
PVE guest agent before accepting it on the client; never disable host-key checks.
Configure a client alias using the authorized key:

```sshconfig
Host codex-dev
    HostName 192.168.0.116
    User codex
    IdentityFile ~/.ssh/homelab
    IdentitiesOnly yes
```

Change `IdentityFile` to the matching local key. Password/root SSH login is
disabled. `ssh codex-dev` enters the development account; use PVE and `pct exec`
for LXC administration. The VM has no staging Docker socket, PVE private key or
production environment. Codex authentication is a user step: run `codex`, follow
its sign-in flow, and verify account access before assigning an agent task.
Installation/version checks alone do not establish authenticated Codex operation.

### Grow the existing root disk online

For the inspected Debian layout, `scsi0` is `/dev/sda` and `/` is ext4 on
`/dev/sda1`. Its start sector is 262144; BIOS/EFI partitions 14 and 15 precede
it. Reconfirm this mapping, a healthy writable filesystem, available pool space,
working QEMU guest-agent access and idle build/cleanup jobs before any grow.
Save `qm config 116`, `sfdisk --dump /dev/sda`, filesystem/partition UUIDs and
service identities in a new private operator receipt outside the guest first.
Confirm `scsi0` still maps to `rpool/data/vm-116-disk-0`; retain a task-specific
snapshot of that zvol before growth, recording its GUID and creation time.
The original 24 GiB measurements remain historical evidence.

Run the host resize once, with an absolute size (no `+`), then inspect the
guest's new disk size and the partition dry-run before applying it:

```bash
# PVE, after checking the saved configuration still matches:
qm guest exec 116 -- sync -f /
# This task-specific snapshot name must not already exist:
zfs snapshot rpool/data/vm-116-disk-0@pre-grow-200g-20261205
zfs list -Hp -t snapshot -o name,guid,creation,referenced,used rpool/data/vm-116-disk-0@pre-grow-200g-20261205
qm disk resize 116 scsi0 200G
qm guest exec 116 -- blockdev --getsize64 /dev/sda
qm guest exec 116 -- growpart --dry-run /dev/sda 1
# Continue only with a 214748364800-byte disk and unchanged partition starts,
# UUIDs, and BIOS/EFI partitions; only root partition 1 may extend.
qm guest exec 116 -- growpart /dev/sda 1
qm guest exec 116 -- blockdev --getsize64 /dev/sda1
qm guest exec 116 --timeout 120 -- resize2fs /dev/sda1
qm guest exec 116 -- df -hT / /workspace
```

Stop if the guest does not see the larger disk/partition or any check differs;
do not reboot, recreate, format, shrink or restore the old partition table as
a fallback. This sequence keeps the root mounted and leaves `/workspace`
unchanged. Check the original UUIDs, workspace identity, SSH, desktop/Codex,
Branchline, application health and pool availability afterward. A 200 GiB disk
has less usable filesystem capacity after partitioning and ext4 overhead.

The config/GPT receipt is metadata; the retained zvol snapshot preserves root
blocks. The live snapshot is crash-consistent, includes no RAM or `/workspace`,
and is not a tested guest restore. Growth has no online inverse: restoring the
old GPT or reducing the zvol after growth can truncate data. If a grow fails,
retain the enlarged disk and investigate. Rolling back the whole root snapshot
requires stopping the VM, explicit approval, and reconciling its disk/config
size; it discards all later root writes while leaving `/workspace` at its newer
state. Keep the snapshot until a separately reviewed retention decision.
See the [Proxmox resize interface](https://pve.proxmox.com/pve-docs/qm.1.html),
[growpart dry-run](https://manpages.debian.org/trixie/cloud-guest-utils/growpart.1.en.html)
and [ext4 online resizing](https://manpages.debian.org/trixie/e2fsprogs/resize2fs.8.en.html).

The 2026-12-05 grow retained the snapshot above and passed UUID, partition,
workspace, service PID/start-time and HTTP checks without a service/VM restart.
Its private config/GPT/readback receipts are on PVE at
`/root/vm116-disk-expansion-20261205`; this proves the online grow, not snapshot
restore or protection against loss of the SSD.

## Durable workspace

PVE `/srv/appdata/docker/codex-dev/workspace` is exposed through the
`codex-workspace` virtiofs mapping at `/workspace`. It belongs to UID/GID 1000
on the host and VM; this is a direct VM mapping, not the unprivileged LXC offset.
Inspect `findmnt`, `stat`, `namei` and consumers before permission changes.

| VM path | Use |
|---|---|
| `/workspace/repos` | Branchline checkouts and other source work |
| `/workspace/codex-state` | Persistent Codex state, linked from `/home/codex/.codex` |
| `/workspace/bin/branchline` | CLI copied from the accepted CT114 Branchline commit |
| `/workspace/config` | Private client configuration and scoped token file |
| `/workspace/tools/playwright-mcp` | Lockfile-addressed browser tool releases |
| `/workspace/browser-artifacts` | Private screenshot/output directory per browser session |
| `/workspace/browser-profiles` | Persistent Chromium and Firefox profiles, including private login state |
| `/workspace/desktop-app` | Private config/data for the full Linux app and its built-in browser |
| `/workspace/tools/workstation/releases/<commit>` | Retained desktop installer releases |
| `/workspace/editor/vscode` | VS Code settings, window state and extensions |
| `/workspace/cache/gradle` | Gradle wrapper/dependency cache, linked from `~/.gradle` |
| `/workspace/desktop-user` | Desktop utility settings and state |
| `/workspace/tools/personal-skills/releases/<sha256>` | Retained portable personal skill releases |

Keep work in these paths. The guest home, installed packages and root disk are
replaceable; sessions/processes are not durable recovery state. Codex account
material is sensitive and stays outside Git and logs.

## Connect to Branchline

After the paired Branchline release is accepted, run on PVE:

```bash
python3 hosts/codex-dev/configure-client.py --dry-run
python3 hosts/codex-dev/configure-client.py
```

This verifies VM116's identity, compares the accepted web commit with CT114's
source checkout, and extracts the CLI directly from that Git commit. It installs
`/workspace/bin/branchline`, the mode-0600 scoped credential at
`/workspace/config/branchline-token`, and `/workspace/config/shell.env`. The
credential travels to the UID/GID 1000 writer through stdin, never command
arguments or output. Only those files are atomically replaced; existing directory
permissions and unrelated workspace files are retained. Rerun after a paired
Branchline update. The CLI needs only Node and Git; preview builds stay on CT114.

On first setup it also creates private `/workspace/config/gitconfig` with the
agent identity `Branchline SSH <branchline@localhost>`. An existing regular,
user-owned Git configuration is preserved. This default does not represent a
personal identity; users can set their chosen name/email with `git config --global`
after loading the client environment.

The installed account's `~/.profile` sources `shell.env`, which exports PATH,
`BRANCHLINE_URL`, `BRANCHLINE_TOKEN_FILE` and `GIT_CONFIG_GLOBAL`; it contains the
token path, not its value. For an already open SSH shell, load that client
configuration explicitly:

```bash
. /workspace/config/shell.env
branchline branches
branchline checkout <node-id> /workspace/repos/<new-checkout>
```

Use a node ID returned by `branches`; the checkout directory must be new.
Run Codex in that checkout, inspect its changes and commit them. Then:

```bash
branchline submit /workspace/repos/<new-checkout>
branchline preview <node-id>
branchline status
```

Submit requires a clean worktree and checks the expected server branch tip.
It updates that one imported branch, not GitHub/GitLab and not descendants.
Refresh Branchline's graph to see the new commit. If somebody edited the branch
in the browser, fetch its current tip without replacing working files:

```bash
branchline fetch /workspace/repos/<new-checkout>
git -C /workspace/repos/<new-checkout> merge branchline/current
```

Resolve and commit any merge before submitting. A race refuses the submission
instead of overwriting the other writer. Resolve or undo outstanding partial
propagation in Branchline before further submissions. Git bundles have a
64 MiB transfer limit. See the
[Branchline source manual](https://github.com/rafael-alani/branchline/blob/staging/README.md#ssh-development-workflow)
for logs, stop and capacity commands.

## Browser testing from Codex

The VM uses [Playwright MCP](https://github.com/microsoft/playwright-mcp) `0.0.86`
over stdio with its installed Chromium. Codex can navigate, click, type, inspect
console/network failures and take screenshots. Chromium runs headlessly with its
sandbox enabled; this isolated browser requires no HTTP listener or desktop display.
Each session has an isolated profile and a private output directory, so parallel
agents do not share login cookies or lock the same browser profile.

New VMs install this through cloud-init. To install/repair an existing VM, copy
the tracked `hosts/codex-dev/browser` directory from the accepted homelab revision
to the development account, then run **as codex on the VM**:

```bash
python3 /absolute/path/to/browser/install.py
codex mcp get playwright
codex login status
```

The installer preserves authentication, other MCP entries and existing global
instructions. It refuses an unrelated server using the `playwright` name. A
pre-existing Codex configuration gets a private backup before first registration.
The launcher uses absolute paths, including in noninteractive SSH sessions.
The lockfile pins all three npm packages; installation skips lifecycle scripts
and uses the OS Chromium instead of downloading another browser.

Start a new Codex session in the source checkout and ask it to test the preview.
For example: “Use the browser tools to test this branch's ready preview. Log in
with the project's test fixture, check the changed flow, inspect browser errors,
and capture desktop and mobile screenshots.” Global agent instructions point to
`/workspace/config/browser.md`, which explains how to find ready URLs through
`branchline status`. Screenshots with automatic names land under
`/workspace/browser-artifacts/session-*`; explicitly named files resolve against
the agent's workspace instead. These artifacts can contain test-account data;
keep them private. Close the browser after testing.

Interactive Codex can ask for approval of browser actions. For an unattended
authorized check, `codex exec --approve-for-me "<specific test request>"` keeps
the workspace sandbox and sends required approvals to automatic review. Plain
`codex exec` defaults to no approval prompts and rejects browser tools that need
approval; that is not a browser installation failure. Keep the request bounded
to the intended previews and test actions.

CLI `0.143.0` selected retired ChatGPT models during acceptance; `0.171.0`
replaces it without changing account authentication or forcing a model preference.
The provisioner installs it at `/opt/codex-0.171.0`. For an existing VM, run these
commands as root **inside VM116** through the PVE guest agent:

```bash
/usr/local/bin/npm install -g --prefix /opt/codex-0.171.0 @openai/codex@0.171.0
ln -sfn /opt/codex-0.171.0/bin/codex /usr/local/bin/codex
apt-get install -y bubblewrap
```

Pass guest shell commands as one argument (for example with Python's subprocess
argument list), not an unquoted SSH command string. The earlier CLI remains
under `/opt/node-v24.22.3-linux-x64`; it is retained for rollback, but its default
model is no longer usable with this ChatGPT account.

To disable browser integration, run `codex mcp remove playwright` and remove
only its pointer line from global `~/.codex/AGENTS.md`. Keep artifacts, account
state and retained tool releases. Restoring a whole old configuration would
also discard later user settings, so compare before doing so.

## Independent agents and a visible desktop

In Codex desktop, enable the SSH host `codex-dev` and add a **remote project**
such as `/workspace/repos/skill-circuits` or `/workspace/repos/linkedin-connect`.
Start work inside that remote project. A local chat that happens to run SSH
commands still depends on its local agent. The remote project uses the VM's
managed Codex backend, account, filesystem and registered MCP tools.

The backend runs independently of its SSH transport. Closing the app, viewer or
SSH connection does not send Stop to a running remote turn. It can still pause
for a required approval or sign-in; reconnect to answer. The VM, homelab network
and internet must remain available. **Stop** explicitly interrupts work.
For a CLI-only interactive task, use `ssh -t codex-dev 'tmux new -As work'`,
start Codex in the project, and detach with Ctrl-B then D. A plain foreground
SSH shell is not itself a persistence guarantee.

The screenshot's **Control other devices** permission concerns account-based
remote access; it does not provision this workstation or move a laptop browser
onto it. This deployment uses the SSH remote-host connection. Native account
relay registration remains disabled. OpenAI's current
[remote connection guide](https://learn.chatgpt.com/docs/remote-connections)
documents Mac/Windows hosts for that device-pairing flow; Linux here uses SSH
or the private desktop viewer.
Laptop-only plugins, native Mac apps and local browser sessions do not become
VM tools automatically. The independent acceptance covers VM-native Codex,
Playwright MCP, Firefox and the desktop helper. The full Linux app is installed
and opens using the existing Codex sign-in, but its native Browser Use journey
and individual desktop-app connectors require separate acceptance.

Open the VM desktop from the operator checkout:

```bash
bash clients/codex-dev/open-desktop.sh
# Close only the viewing tunnel; VM agents and browsers keep running:
bash clients/codex-dev/open-desktop.sh --disconnect
```

In Finder, double-click `clients/codex-dev/Remote Development PC.command` in
the canonical `/Users/rafael/Repos/dothomelab` checkout. It opens the same private
viewer. Home LAN access or a connected Tailscale homelab subnet route is required;
the launcher does not enable VPN or expose any port publicly. Tailscale stays
on the existing homelab subnet router; do not install another copy in VM116.
Diagnose with
`bash clients/codex-dev/open-desktop.sh --status`.

The taskbar labels this desktop **VM116 / codex-dev**. Its buttons open Terminal,
Files, VS Code, Chromium, Firefox and Codex. Ctrl+Alt+T opens a terminal,
Ctrl+Alt+E opens the editor, Super+E opens files, and Ctrl+Alt+Space opens the
workstation menu. Existing customized shortcuts are preserved. Files opens
`/workspace/repos`; work saved elsewhere in the guest home is not covered by the
workspace contract. Both the taskbar and the root-owned `/usr/local/bin/code`
wrapper select persistent editor data/extensions on appdata, including ordinary
`code .` from a noninteractive SSH or agent shell. This does not depend on the
Branchline client environment. Mousepad is available as a lightweight text editor.

The workstation installer adds `svelte.svelte-vscode@110.3.4` to this persistent
profile only when absent; it preserves any existing extension version and user
update preferences. First installation requires VS Code Marketplace access.
Verify inventory with `/usr/local/bin/code --list-extensions --show-versions`.
The real Skill Circuits `App.svelte` rendered with Svelte language mode and
syntax colors. A temporary `.svelte` fixture produced a visible CSS `colon
expected` diagnostic, which cleared after repair. Restricted Mode remained
active; removing the owned fixture restored a clean checkout. This verifies
basic CSS diagnostics. The installed extension disables Svelte compiler
diagnostics in Restricted Mode; completion and debugging remain unverified.

The panel clock uses Europe/Amsterdam. Taskbar launches, remote resize, editor
save and clipboard transfer passed [current acceptance](../../docs/evidence/2026-12-05-persistent-dev-pc.md);
physical keyboard/shortcut comfort remains a user check. In noVNC, use the
left-side **Clipboard** panel to exchange text. Paste there, move focus back
to the VM, then use the remote application's Paste command; copy in the VM
and read the panel for the reverse direction. This is a shared desktop clipboard.

The private Homarr **Admin** board has **Codex desktop · SSH tunnel** pointing
to the same local viewer. Start the script on that computer first; the tile
cannot create SSH tunnels and is intentionally not pinged by Homarr.
The VM now has a graphical desktop on virtual display `:1`; it needs no monitor
or active viewer. Firefox and Chromium profiles live on canonical appdata.
Sign in inside the VM browser once; laptop cookies are not copied.

For native app/plugin workflows, use **ChatGPT/Codex inside the VM desktop**.
Its footer's **This computer** means VM116. Start the chat there and leave that
VM application running; closing the viewer does not close it. The standalone
Chromium/Firefox profiles and the app's built-in browser are separate, so sign
in to whichever browser the task uses. The
[official Linux preview](https://learn.chatgpt.com/docs/linux/linux-app) supports
browser workflows but not general desktop Computer Use. The Firefox helper
remains available for extension UI. Native Browser Use acceptance is pending
the user operating the VM app; the automation tool blocks control of Codex's UI.

| Agent tool | Browser ownership |
|---|---|
| `playwright` MCP | Isolated headless Chromium per session; suitable for parallel tests |
| `desktop_browser` MCP | The persistent visible Chromium; one controlling agent at a time |
| `/workspace/bin/desktop` | Screenshot, click, key and text entry for visible Firefox/extension UI |

The global agent instructions link `/workspace/config/desktop.md`. Firefox's
optional `/workspace/config/desktop/firefox-extension-project` selects one owned
project below `/workspace/repos`, with `extension/manifest.json` and installed
`web-ext`. The service loads its development add-on on each start using the same
profile. Source updates require a coordinated Firefox service restart. The
installed LinkedIn Connect copy is `/workspace/repos/linkedin-connect`; its
lockfile and source came from the operator's project. Other extensions and their
native bridges, vaults or credentials need their own explicit migration.

User services `codex-desktop`, `codex-window-manager`, `codex-desktop-panel`, `codex-desktop-viewer`,
`codex-chromium`, `codex-firefox`, `codex-desktop-app` and `codex-backend` are enabled under UID1000,
with login linger. The existing Branchline worker is separate. The backend unit
starts the managed daemon; its oneshot status alone is not daemon health.
Check actual runtime with:

```bash
ssh codex-dev 'codex app-server daemon version'
ssh codex-dev 'systemctl --user is-active codex-desktop codex-window-manager codex-desktop-panel codex-desktop-viewer codex-chromium codex-firefox codex-desktop-app branchline-worker'
ssh codex-dev 'loginctl show-user codex -p Linger; ss -ltn'
```

Only SSH is exposed for this workflow. noVNC listens on `127.0.0.1:6080`,
Chromium CDP on `127.0.0.1:9222`, and VNC on a mode-0600 Unix socket, with no
VNC TCP port. The viewer rejects WebSocket origins other than its localhost
URL. Access to the SSH account grants control of the shared browser profiles.
Pulse reports VM116's state/resources; it does **not** monitor these native user
services individually. Use the checks above to diagnose those processes.

For an existing VM, install the packages listed by `provision.py` through the
PVE guest agent, then copy `workstation/` from the accepted Git commit to
`/workspace/tools/workstation/releases/<commit>`. Run `install-desktop-app.sh`
as root through the guest agent, then `install.py` as `codex`.
Run `install-editor.sh` as root before the user installer as well. The editor
installer verifies its pinned vendor SHA-256 and preserves any installed version.
The app installer verifies a pinned SHA-256 from the official versioned package
URL, or the retained package in `/workspace/tools/chatgpt-downloads`. It preserves
an already installed version. OpenAI's package configures its signed apt source;
later desktop app updates are manual and should be coordinated with active work.
Its service uses X11 and private `XDG_CONFIG_HOME`/`XDG_DATA_HOME` under
`/workspace/desktop-app`; no sandbox-disabling launch flags are used.
Install the isolated browser integration first. The installer preserves
other MCP entries, account state and profiles, retaining private config backups.
Rerunning enables services but does not restart healthy running browsers. Record
the installed source commit in `/workspace/config/workstation-commit`.
The managed daemon is downloaded by Codex's official bootstrap and has its own
auto-updater; on 2026-12-03 it selected `0.173.0`, while the shell CLI remains
pinned at `0.171.0`. This is an external, moving rebuild input.

The operator can repeat the paid, bounded disconnect acceptance with Node22+
and the SSH alias configured:

```bash
node hosts/codex-dev/workstation/verify-disconnect.mjs start /absolute/new-receipt.json
node hosts/codex-dev/workstation/verify-disconnect.mjs read /absolute/new-receipt.json
# Once the original turn completes, prove continuation in that same chat:
node hosts/codex-dev/workstation/verify-disconnect.mjs resume /absolute/new-receipt.json
```

It starts one verification turn, cuts its own SSH transport at the first
command-start event, and leaves a private receipt. A startup timeout is recorded
separately and must not be reported as an intentional command-start disconnect.
Reconnect with `read` until completed;
inspect the receipt's remote directory and timestamps. It opens one browser tab
and keeps screenshots as evidence. This does not power off the laptop or reboot
the VM. `resume` consumes one additional turn, preserves the original proof and
records a separate continuation; a repeat refuses to submit another turn.
The [acceptance record](../../docs/evidence/2026-12-05-persistent-dev-pc.md)
states the checks actually performed.

Rollback retains both profiles, account state, source projects and artifacts.
After coordinating with active agents, stop/disable only the affected new user
services or reinstall a retained workstation release; selectively restore its
private config backups rather than replacing the whole Codex configuration.
Browser restart closes active windows. Backend restart interrupts active turns.
Do not delete the workspace or downgrade a browser over its current profile.
The dashboard change retains a mode-0600 SQLite backup through the standard
Homarr apply helper; whole-database restore would undo later dashboard edits.

## Personal coding skills

From the operator checkout, preview then apply the portable coding/documentation
cohort. This copies only selected skill resources, not Codex account files,
application connections, MCP secrets or plugin caches:

```bash
python3 clients/codex-dev/sync-skills.py --dry-run
python3 clients/codex-dev/sync-skills.py --apply
```

The helper validates hashes and the canonical VM mount, refuses unrelated skill
destinations, and records previous symlink targets under
`/workspace/tools/personal-skills/links-before-<hash>.json`. Previous releases
remain available. Start a new remote chat to discover changed skills. Restore
only a named skill's recorded link to roll back; a null prior target means it
was newly installed. Skill availability does not install its external tools or
grant service credentials. Machine-specific and infrastructure skills are
excluded from this cohort.

## Switch work between Mac and VM

Use Codex's native **Hand off** / run-location control for a saved project on
the other host. The destination must represent the same Git repository and
relative subdirectory, with compatible history. Finish or stop the active turn
first: this transfers chat history and Git work, not the exact running process.
The source chat may be archived and the destination has a new chat ID.

Before moving, record branch, commit and `git status --short`, save files, and
ensure only one agent owns the checkout. Use a new destination worktree. Preserve
any existing destination edits independently; do not rely on the app's temporary
stash as a rollback. Native transfer includes tracked and nonignored untracked
changes, but flattens staged/unstaged distinctions and excludes ignored files.
Review required ignored development configuration separately; use scoped secrets
and supported sign-in, never copy production configuration or browser cookies.
Running services and browser sessions stay on their original host.

After transfer, verify the host indicator, `hostname`, working directory, branch,
commit, file hashes/status, previous task decisions and latest checks before
continuing. Repeat these checks in the reverse direction. A local Mac chat using
SSH remains a local chat. The VM's app saying **This computer** means VM116.

The [current native fixture](../../docs/evidence/2026-12-05-persistent-dev-pc.md#native-handoff-supported-contract-and-blocked-fixture)
is blocked by automatic approval review pending an unambiguous isolated
destination and approval to retry; its composer/queue also needs checking.
The existing Branchline checkout has
different Git history from the Mac source; it is not a suitable native handoff
destination merely because its folder is called `skill-circuits`. The prepared
Mac-history checkout is `/workspace/repos/skill-circuits-mac`, initially on
`299-multiple-tracks` at `36d5ac3e`. Save that folder as the intended remote
project and verify the app actually selects it: native matching can prefer the
older same-basename project. Do not remove any existing checkout to resolve
project selection.
Both directions of native chat handoff remain unverified. See the
[official guide](https://learn.chatgpt.com/docs/remote-connections#hand-off-a-chat-between-hosts).

For LinkedIn Connect, which is not a Git repository, use SFTP into a **new**
directory. A batch should first `mkdir` that exact destination, then upload an
explicit reviewed file list; do not prefix `mkdir` with `-` (ignore errors).
Download into a separate new local directory, compare hashes and reconcile
edits before adopting either copy. This file-only workflow passed in both
directions; it does not transfer a Codex chat. Retained batches and receipts are
listed in the acceptance record. Never synchronize over the active Firefox
extension checkout while another agent or browser owns it.

## First development cohort and source access

Skill Circuits uses Java 21 and its tracked Gradle wrapper. The VM Branchline
checkout at `7fbd76a` passed all 117 unit tests using the tracked H2 test profile,
two workers and a 1 GiB Gradle heap. The separately prepared actual Mac branch
at `36d5ac3e` passed all 61 of its tests with the same bounded configuration.
This does not establish the different Mac
Boot 4 migration branch, Docker/Testcontainers E2E, LabraCore login or external
TU Delft integrations. Use a preview matching the intended commit; a historical
preview URL can be reassigned to another branch.

LinkedIn Connect in `/workspace/repos/linkedin-connect` passed all 31 tests and
extension lint. Firefox loads its development add-on from this directory. Its
LinkedIn account journey awaits user sign-in; do not send invitations or messages
as a verification step. The [remaining repository/tool inventory](../../docs/evidence/2026-12-05-workstation-inventory.md)
records separate migration needs and Mac-only applications.

GitLab access is prepared with a dedicated VM key under `/workspace/config/git-ssh`
and `core.sshCommand` pointing to that scoped SSH config. Read only
`skill-circuits.pub` there when authorizing it in the intended GitLab account;
never export its private sibling. Both Mac and VM currently time out reaching
`gitlab.ewi.tudelft.nl`; changing credentials cannot fix this reachability gap.
After routing/service access is restored and the public key is authorized,
verify a read with `git ls-remote origin HEAD` from the intended checkout.
Do not silently substitute the separate `gitlab.tudelft.nl` service.
Public GitHub HTTPS read passed; private GitHub access and push permission are
not configured or claimed.

Debian Docker/CLI 26.1.5 and Compose 2.26.1 are installed for the selected Skill
Circuits E2E workflow. The API remains Unix-only and preparation is currently
root-operated. Adding `codex` to the Docker group was rejected by automatic
approval review as a root-equivalent privilege expansion; user approval remains
pending. Do not substitute socket permissions or another privilege path.

Measured PVE RAM and SSD headroom are tight. Build serially before starting
the app/database, use explicit development-only storage/credentials, and measure
each phase. The exact upstream Core source and dependency graphs are retained;
application build, teacher login/course UI and all four unchanged active E2E
tests passed. Keep the existing
Branchline worker and production services unchanged. Reclaiming other workloads
or adding RAM is not part of this workstation change.

The operator helper is `hosts/codex-dev/workflows/skill-circuits/prepare.py`;
retain its repository-relative shared adapter when installing a release. Its
`prepare` action allocates a new environment below
`/workspace/development/skill-circuits` with a generated `runtime.env`, MySQL
directory (UID999), seed marker directory (UID0), and verified build-input copy.
It refuses an existing environment. `build` makes a new snapshot of tracked
working bytes, including edits, without ignored configuration or Git metadata;
add intended new files to Git's index first. Source contracts and dependency
versions must match the reviewed manifest. No application source is rewritten.

`build` runs serial one-CPU/1.25-GiB containers, pins builder/database images,
and refuses to run alongside this application. `start` rechecks the generated
deployment policy and validates Compose quietly before starting the private
network. Only VM loopback port 18084 is exposed; the database has no published
port. The two app JVMs share a 1792-MiB container with 384-MiB heaps; MySQL is
limited to 768 MiB. `status` reports the scoped environment; `stop` stops only
its two containers and preserves database, seed, credentials and build history.
There is no reset, volume deletion or pruning command. Root-operated use is
the current path while direct Docker access awaits approval.

Docker 26 does not activate published ports on this internal network. After
the app is healthy, `start` therefore creates an owned systemd socket at
`127.0.0.1:18084` and an unprivileged `systemd-socket-proxyd` service targeting
the verified container address. The socket is enabled across boots; `start`
refreshes its target after container recreation, and `stop` disables it before
stopping the app. Use these helpers when recreating or stopping this environment.
The proxy runs no workspace script or Docker command at boot and grants no
Docker access to `codex`. Its maintained start/stop lifecycle requires operator
root even if Docker-group access is later approved; agent-owned lifecycle
acceptance remains separate. Existing listeners, unrelated units, changed unit
contents, and conflicting effective Docker port mappings are refused.
Its root-owned state and prior configurations live in
`/var/lib/dothomelab/skill-circuits-proxy`; regenerate them with `start` after
guest-root recovery. The application and database retain their internal network.

The exact Core input export and Gradle dependency resolver are maintained beside
the helper. `e2e.init.gradle` installs only the matching managed Chromium and
bounds the unchanged test suite. Set `USE_DOCKER=false`, `HEADLESS=true`,
`BROWSER_HEADLESS=true`, `DEFAULT_TIMEOUT=5000`,
`BASE_URL=http://127.0.0.1:18084/`,
`PLAYWRIGHT_BROWSERS_PATH=/workspace/cache/playwright` and
`GRADLE_USER_HOME=/workspace/cache/gradle` when running `:end_to_end:test` against
this environment. Use the reviewed init script with `--offline --no-daemon
--max-workers=1 --rerun-tasks` and
`-Dorg.gradle.jvmargs=-Xmx256m -XX:ActiveProcessorCount=1`; preserve shell quoting
around that last argument. The accepted runner used one CPU, 1536 MiB, no swap,
a ten-minute deadline and loopback-only network access. The earlier 1-GiB run
with the source's 1500-ms timeout failed two tests; both results are retained.
The successful run changed resource/timing settings without changing assertions.
A separate local MySQL restore passed as described below; neither result proves
a database restore from PBS.

## Skill Circuits database recovery

The maintained `workflows/skill-circuits/backup.py` operates only the named
`mac-36d5-core-918e` development environment and its `labracore`/`skills` schemas.
Install the reviewed file as root-owned mode 0755 at
`/usr/local/lib/codex-dev/skill-circuits-backup.py` in VM116; its parent must be
root-owned and not writable by other users. Fresh cloud-init embeds this file.
It imports no workspace code. Through PVE's guest agent, inspect its read-only
plan before creating a logical recovery copy:

```bash
qm guest exec 116 -- python3 -I /usr/local/lib/codex-dev/skill-circuits-backup.py plan
qm guest exec 116 --timeout 900 -- python3 -I /usr/local/lib/codex-dev/skill-circuits-backup.py backup
```

The helper validates the local daemon, container identity, pinned MySQL image
and exact canonical mounts. It creates a new private `backups/backup-*` directory
and a transactional dump. Before/after row counts, table checksums and retained
fixture identities must agree; a failed check leaves the previous `latest.json`
pointer intact. Concurrent writes can make this conservative check fail; it
does not freeze the live database. Credentials stay inside the container and
private recovery files; never print the SQL or private log.

For an isolated restore trial, finish active tests and use the maintained
development helper's `stop` action to stop this app, database and proxy. Run
`restore-test` with an explicit successful `--backup` directory and a new
`--directory` directly below this environment's `restore-tests/`. It starts the
same MySQL image on a new internal network with no published ports, one CPU,
768 MiB and no extra swap. It compares all table counts/checksums and recorded
fixture identities. A successful check removes only its stopped test container
and private network; restored data, dump and receipts remain. Failures retain
the stopped test runtime for diagnosis. Restart the original environment with
its maintained `start` action and verify the application UI. This does not
replace the live database or establish full VM/account/browser recovery.

After the guest helper and restore trial pass, explicitly enroll the optional
PVE pre-snapshot hook in an already configured backup installation:

```bash
install -m 0755 backup/pbs/codex-dev-database-backup.py /etc/dothomelab/backup-pre.d/80-codex-dev-database
```

Verify the single hook independently; do not trigger a fleet backup merely to
test enrollment. It invokes only the fixed root-owned guest helper and never
relays arbitrary guest output into the backup journal. Absent/stopped VM or
development database uses retained dumps/cold filesystem coverage, with an
explicit skip; an unhealthy or mismatched running database fails the hook.
Core bootstrap rebuilds the six managed LXCs; VM116 enrollment is an explicit
workstation step. To undo enrollment, remove the executable bit from only this
hook while retaining the file, helper and recovery data. New dumps are not in
PBS until a later scheduled backup actually captures them.

The initial guest helper and PVE hook were from
`44e284cd2b3b859dee5fe534ecf9e944487a6769`. On December 5, an isolated restore
matched all 95 table counts, checksums and retained fixture identities. The
original database restarted with unchanged contents, and teacher login/course
navigation then passed in VM Chromium through `127.0.0.1:18084`. The single
installed hook also completed successfully; no fleet backup was started.
A later guest-agent channel failure required temporarily disabling only this
new hook to preserve existing fleet backups. After channel recovery without a
service restart and explicit repair approval, the restore-readiness fix
`1fde2584c93146a99858bacf1729d1a34be298c5` was installed with its revision marker;
the old helper and marker remain in the root-owned
`/usr/local/lib/codex-dev/retained-before-1fde258-20261205` directory.
The read-only identity plan and single disabled-hook test passed: the new dump's
SHA-256 matched its receipt, and source counts/checksums agreed before and after
the dump for all 95 tables. The previous dump remains retained and verified.
Only `80-codex-dev-database` was then re-enabled as mode0755; the eight other
hooks and application/database IDs, start times and health remained unchanged.
The PVE hook itself remains the reviewed `44e284c` file. No application restart,
fleet backup or additional restore test ran. Automatic logical-dump enrollment
is restored; capture of this new dump by scheduled PBS remains unverified.
The private repair receipt is on PVE at
`/root/vm116-backup-repair-20261205/result.json`.
Receipts and retained paths are in the [acceptance record](../../docs/evidence/2026-12-05-persistent-dev-pc.md#development-database-recovery-and-restart).

## Recovery limits

The workspace lies under canonical appdata and is in the scheduled encrypted
backup scope. An isolated restore of two nonsecret LinkedIn Connect source files
from the verified 2026-12-04 appdata snapshot matched live bytes, UID/GID and mode.
No full workspace, VM116 disk, browser profile or authenticated Codex recovery
is claimed. New state created after that snapshot awaits the scheduled backup.
Repeat this narrow check on PVE with `bash hosts/codex-dev/verify-workspace-recovery.sh`;
it creates a new `/var/tmp/codex-dev-recovery-*` directory, retains the result,
and never replaces live files or initiates a backup.
Keep the client SSH key separately; a rebuild needs an
authorized public key and renewed host-key verification. Cloud-init restores
the runtime around retained workspace data, but the provisioner refuses an
existing VM or orphaned directory mapping rather than replacing it.

Do not destroy VM116, its disk, mapping or workspace as a routine rollback.
Retain its data and inspect failures through the guest agent/cloud-init first.
A controlled recreation or database restore needs its own verified rollback;
VM101 remains out of scope.

## Branchline planning and implementation sessions

Branchline MCP is available to normal Codex conversations on this VM. The
workflow skill at `/workspace/config/branchline/SKILL.md` explains how to refine
plans, read graph/source context and preserve manual edits. Planning leaves Git
unchanged. The Branchline UI's submit action dispatches one separate Codex session
per planned task; prerequisite results are merged before dependents start.

The worker is a user service, `branchline-worker.service`, under the development
account. It polls the existing private HTTPS workspace; CT114 stores no VM SSH
key. `/workspace/config/branchline-worker.json` owns the agent command, workspace,
concurrency (initially two) and four-hour task timeout. Codex runs with automatic
approval review and workspace sandboxing. Existing Playwright MCP supports
browser verification of a task's published checkpoint preview before completion.
The scoped `BRANCHLINE_RUN_CONTEXT` is passed to the task's Branchline MCP process;
it is a path to a private claim file, never a token in command output.

| Path | Purpose |
|---|---|
| `/workspace/tools/branchline/releases/<commit>` | Self-contained MCP/worker modules, checksums and workflow skill |
| `/workspace/bin/branchline-mcp` | Launcher registered in Codex MCP |
| `/workspace/bin/branchline-worker` | Service launcher |
| `/workspace/branchline-runs/<run-id>` | Isolated checkout, frozen plan, private events, result bundles |
| `/workspace/config/branchline-integration-commit` | Accepted runtime source commit |

After deploying the matching Branchline web release, build its integrations from
that committed application checkout using `npm ci && npm run build:integrations`.
Copy the resulting `dist/integrations` directory over SSH into the release path
above, retaining its `SOURCE_COMMIT` and `manifest.json`. Copy this repository's
tracked `hosts/codex-dev/branchline/install.py` to the development account, then run:

```bash
python3 /absolute/path/to/install.py --release /workspace/tools/branchline/releases/<commit> --dry-run
python3 /absolute/path/to/install.py --release /workspace/tools/branchline/releases/<commit>
systemctl --user status branchline-worker.service
codex mcp get branchline
```

The installer verifies the release manifest, refuses to replace an unrelated MCP
entry, retains account/other MCP settings, and refuses runtime replacement while
this worker has an active task. Existing worker configuration is preserved.
For a fresh VM, first run the existing client configurator to install the scoped
token and shell environment. Provisioning enables user lingering; on an existing
VM enable it once as root through PVE's guest agent:

```bash
qm guest exec 116 -- loginctl enable-linger codex
```

Lingering keeps the user service running after SSH logout and across reboot.
Start a new Codex session after MCP registration. Local desktop clients can use
the same stdio package and their own private token file; HTTP-capable clients can
connect to the private workspace's `/mcp` endpoint with its bearer token. Neither
route makes the homelab publicly reachable.

The plan UI reports session ID, retained checkout, result commit and verification
evidence. Inspect failed/interrupted sessions through SSH and `codex resume <id>`;
resuming a CLI session does not automatically reacquire a cancelled worker claim.
Use a revised plan for a new scheduled attempt. To pause new execution, stop the
worker after active tasks finish; stopping it mid-task interrupts its process
group and retains work. Roll back by reinstalling a retained compatible release
while idle. Never delete run directories, account state or graph branches as part
of runtime rollback. Scheduled appdata backup covers these paths; recovery of
these new records is not claimed without a restore test.
