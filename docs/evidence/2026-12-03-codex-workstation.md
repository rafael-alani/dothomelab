# Independent Codex workstation acceptance — 2026-12-03

The request was to run Codex agents and browser/extension tests on the homelab
without occupying the laptop, and to retain work after closing its connection.
VM116 `codex-dev`, Debian13 at `192.168.0.116`, already had an authenticated
CLI, isolated Playwright MCP, durable `/workspace` and the Branchline worker.
It initially had no graphical desktop. VM101 and staging runtimes were unchanged.

## Installed revision and boundary

Workstation source: `0d9e01ae808450eb7d790c3817ebbb0091245316`.
Scoped Homarr source: `6571984d81099eb5c75ba0de93234588576ca0b7`,
on review branch `codex/agent-workstation`, following `7fb7048` and `3636d0d`.
VM source is retained under `/workspace/tools/workstation/releases/<commit>`;
`/workspace/config/workstation-commit` records the installed revision.
Follow-up documentation commits do not change this runtime. Shared LXC
`DEPLOYED_COMMIT` markers were not changed by the tile-only update.

The user connected the Codex SSH host. The app lists a remote `skill-circuits`
project at `/workspace/repos/skill-circuits` on `remote-ssh-discovered:codex-dev`.
The managed backend reports `0.173.0` after its native updater; the shell CLI
remains `0.171.0`. Seven new user services are active/enabled, login linger is on,
and the existing Branchline worker remains active. A oneshot backend unit is
supplemented by the actual daemon version/status check.

The visible desktop uses TigerVNC/Openbox, Chromium and Firefox ESR153.8.0.
Profiles are private canonical appdata under `/workspace/browser-profiles`.
noVNC and CDP bind only `127.0.0.1:6080` and `127.0.0.1:9222`; VNC uses a
mode-0600 Unix socket with no TCP listener. WebSocket handshake returned 101 for
the viewer's own localhost origin and 403 for an unrelated origin. SSH host-key
checking stayed enabled. No laptop cookies, production environment or PVE key
were installed in the VM. Native account-relay registration remains off.

## Disconnect and browser acceptance

The maintained `workstation/verify-disconnect.mjs` used the managed daemon's
WebSocket control protocol through SSH, with workspace sandboxing and automatic
approval review. It submitted one bounded verification turn and terminated only
its own transport, without sending `turn/interrupt` or stopping the backend.

| Checkpoint | UTC / evidence |
|---|---|
| Client disconnected | `2026-12-03T16:05:05.261Z` |
| First successful timestamp write | Unix `1796313908.1758385`, after disconnect |
| Second write | Unix `1796313928.176702`, 20.001 seconds later |
| Task result written | Unix `1796313968.0737858`, about 63 seconds after disconnect |
| Reconnected history | Turn `completed`, error null; same saved thread |

The remote agent used `desktop_browser` to open a new example.com tab and saved
a browser screenshot, then captured and inspected the full desktop. The title
was **Example Domain**; the website's current body has no heading, so the first
test's assumed heading check failed. The agent recorded that honestly. The
maintained prompt now checks actual title/body instead. Visual inspection
confirmed the rendered page; this was a fixture assumption, not a browser failure.

Evidence remains private under
`/workspace/verification/disconnect-2026-12-03T16-04-59-348Z/result.json`, with
screenshots in `/workspace/browser-artifacts`. The test client initially used
incorrect line framing and timed out before starting a task; the corrected
WebSocket bridge succeeded. No orphaned test proxy remained.

The viewing SSH tunnel was separately closed and reopened. Desktop PID4126,
Chromium PID4161 and Firefox PID5420 remained identical. The viewer returned 200
and visually displayed Firefox's installed **LinkedIn Connect** temporary add-on.
The service reloads that development add-on on startup through `web-ext`, using
the same profile; it does not disable Firefox signing policy.

## Source, tests and monitoring

OpenAI's [Linux app guide](https://learn.chatgpt.com/docs/linux/linux-app)
and [release notes](https://help.openai.com/en/articles/6825453-chatgpt-release-notes)
confirmed Debian13 and native browser support. The official package
`chatgpt_26.1123.101703_amd64.deb` was downloaded from the guide's vendor URL,
retained, and SHA-256 pinned:
`96e9fe1a07d7d818fba7fd01645a5ff8ec4a9bc717cb72028cdf586d98ffa731`.
Its versioned vendor URL returned 200. Installation through the PVE guest agent
exited 0 with 11 new packages and no upgrades/removals. The package installs
OpenAI's signing key and apt source; the installer does not disable sandboxing.

`codex-desktop-app.service` launched the actual Linux app on display `:1`.
The viewer visibly showed the Codex home screen, account avatar and saved remote
verification chat without another sign-in. It kept PID 7234 with zero restarts;
its config/data directories are mode 0700 under `/workspace/desktop-app`, and
the app writes its Chromium state there. VM memory had 5.7 GiB available and no
new non-loopback listener appeared. Existing desktop/browser/worker services
remained active. Native Browser Use acceptance inside that UI remains pending;
the automation tool does not permit operating Codex's own UI. Linux general
desktop Computer Use and account-relay device pairing are not claimed.

The selected extension project at `/workspace/repos/linkedin-connect` matches
the operator's seven selected source/test/manifest/lockfile/README files:
tree digest `8c5d5971749d8f2fb49a091a6314df4f1befb998c8344dee4a9ceed5c5469afe`.
`npm ci --ignore-scripts` completed; all 31 tests and extension lint passed on
the VM (zero lint errors, warnings or notices). No LinkedIn account mutation
was performed. Other extensions/native bridges were not migrated implicitly.

Local checks passed: six client configuration tests, three isolated-browser
installer tests, two private workstation-write tests and five Homarr tests;
Python compilation, shell/Node syntax and documentation checks. Provisioning a
new guest was not repeated, because the explicit provisioner preserves VM116.

Pulse verification passes for its declared Docker guests, and its resource API
reports VM116 online with working guest agent, four CPUs and 8 GiB RAM. Native
desktop/backend services are not individually covered by Pulse; their systemd
and daemon checks passed. There was no host or guest reboot.

Homarr's private **Admin** board has **Codex desktop · SSH tunnel** on all three
layouts. Its destination is the locally tunnelled viewer; it intentionally needs
`clients/codex-dev/open-desktop.sh` first and has no server-side ping. Quiet
Compose validation passed before the tile-only update. The private Admin HTTPS route returned 307 to authentication; Homarr returned healthy;
SQLite integrity passed for current state and rollback. All 71 existing apps,
141 items, 455 layout entries and five boards matched the pre-change database.

## Rollback and limits

Prior installer releases and private config backups are retained. The Homarr
rollback copy is
`/srv/appdata/docker/homarr/db.sqlite.pre-managed-20261203T161430.739788`.
Reinstalling a prior runtime does not undo later browser-profile changes; a full
dashboard restore would undo later user edits. No appdata was recursively removed,
reowned or chmodded. No new backup or restore was needed for runtime installation;
existing scheduled encrypted appdata scope contains the durable workspace.

This verifies a real client disconnect, not physical laptop shutdown, a full VM
reboot, or disaster recovery. LinkedIn sign-in, authenticated extension use and
a native in-app Browser Use check remain user-assisted steps. A task needing human approval may pause while
disconnected. VM-native browser tools work independently; laptop-only plugins,
Mac apps and full cross-platform feature parity are not claimed. Source and recovery
instructions are published on the review branch, never promoted to `main`.
