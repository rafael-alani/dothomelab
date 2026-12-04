# VM116 persistent development PC — active checkpoint

Status: **in progress**, 2026-12-05 (Europe/Amsterdam). This is an execution
checkpoint, not completed acceptance. Task branch `codex/persistent-dev-pc`
starts at `df5b09260504133e9a9e2994c165d8ab130e218c`; the initial task worktree
was stale at `963f6ac`. Existing canonical/workstation branches were preserved.

## Acceptance checklist

| Journey | Current evidence / next action |
|---|---|
| Open remote desktop from Mac | Existing launcher opened private SSH tunnel; noVNC rendered VM Chromium and Firefox |
| Operate VM browser visually | Navigated VM Chromium to Example Domain through noVNC and inspected rendered result; direct key input had modifier/punctuation trouble, clipboard-assisted navigation worked |
| Comfortable desktop | Preparing persistent Openbox launchers, lightweight editor/file manager and visible VM identity; resize/clipboard still require acceptance |
| Codex remote execution | Saved Mac project points to `remote-ssh-discovered:codex-dev:/workspace/repos/skill-circuits`; CLI authenticated; managed daemon running; new task acceptance pending |
| Native VM app/browser/connectors | App service running; actual native Browser Use and account checks need user participation |
| Client disconnect | Historical Dec 3 pass; fresh bounded task and same-session readback pending |
| Physical laptop sleep | Human step, distinct from transport disconnect; availability requested |
| Mac → VM → Mac with edits | Native `handoff_thread` discovered; capability/edge-case inspection underway; no custom replacement implemented |
| Actual development workflows | VM Skill Circuits and LinkedIn Connect present; branch/dependency inspection underway; priority selection requested |
| Skills / integrations | Mac personal skill inventory 60 directories / 4.30 MB; VM has system skills and five MCP names; deliberate scoped configuration pending |
| Home / away access | Home SSH works; existing private Tailscale route under inspection; no public exposure |
| Durable state / recovery | `/workspace` is canonical virtiofs appdata; scheduled-backup evidence and isolated file recovery still to inspect; no VM rebuild claim |

## Observed revisions and capacity

Read-only PVE/VM SSH inspection on Dec 5: Debian 13.8; 4 vCPU, 8 GiB VM RAM,
24 GiB root. VM available RAM 5.9 GiB; root 8.4 GiB used / 15 GiB available.
PVE available RAM 7.8 GiB, no swap. `rpool` ONLINE, 852/928 GiB allocated (91%);
canonical appdata has about 47.1 GiB available. No allocation change planned.

Installed workstation source marker remains
`0d9e01ae808450eb7d790c3817ebbb0091245316`. CLI `0.171.0`, authenticated using
ChatGPT; managed daemon `0.174.0`. Java 21.0.13.1, Node 24.22.3, Git 2.47.3.
Desktop/window manager/viewer/Chromium/Firefox/Linux app/backend/Branchline
worker all active; login linger enabled. Browser/viewer listeners remain on
loopback. Runtime health alone does not establish a user journey.

VM Skill Circuits: clean `codex/branchline-final-review-stack` at
`7fbd76a1923eb94509d97fb40e423908dbc25fbb`. Mac canonical Skill Circuits differs:
`299-multiple-tracks` at `36d5ac3e`; migration worktree is
`codex/boot4-branchline-integration` at `cb68b312`. Preserve all identities.
LinkedIn Connect has no Git repository on either machine; do not assume Git
handoff covers it. Many other Mac repos contain uncommitted changes.

## Scope decisions and human steps

Initial consolidated questions request first workflow cohort, home/away access,
and availability for native account interaction and physical sleep acceptance.
No account cookies or credentials copied. Personal Intelligence needs explicit
vault/Sheets/Basic Memory configuration; source/config copying alone is not parity.
SquirrelVoice/SquirrelTranslate require macOS. Creative/ML toolchains are not
installed merely to resemble the Mac; capacity and actual workflow govern scope.

## Rollback and limits

No live package, service or persistent configuration changes yet. Existing
source, profile, account and service state retained. Only the private viewer
tunnel and a public test page were used. Closing the viewer does not stop VM
services. Keep retained releases/config backups; never downgrade browsers over
current profiles. Backend/desktop restarts must be coordinated with active work.

Next: verify native handoff contract, prepare desktop changes, establish scoped
Git access and repository checks, then repeat observed UI and persistence tests.
