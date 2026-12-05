# VM116 persistent development PC — active checkpoint

Initial checkpoint status: **partial acceptance; management repair and human steps blocked**,
2026-12-05 (Europe/Amsterdam). This is an execution checkpoint, not completed
Mac/VM parity. Task branch `codex/persistent-dev-pc`
starts at `df5b09260504133e9a9e2994c165d8ab130e218c`; the initial task worktree
was stale at `963f6ac`. Existing canonical/workstation branches were preserved.

Later on December 5, [SSD cleanup and the root expansion](2026-12-05-ssd-cleanup.md#vm116-guest-management-and-root-capacity)
restored guest-agent management without restarting services and grew VM116 to
200 GiB. That follow-up supersedes the management fault and 24 GiB capacity
below. After an initial automatic-review rejection and the user's explicit
approval, that follow-up installed the reviewed backup-helper fix, verified one
scoped dump and re-enabled only VM116's hook. Earlier failed checks and their
receipts remain historical evidence.

## Acceptance checklist

| Journey | Current evidence / next action |
|---|---|
| Open remote desktop from Mac | Existing launcher opened private SSH tunnel; noVNC rendered VM Chromium and Firefox |
| Operate VM browser visually | Navigated VM Chromium to Example Domain through noVNC and inspected rendered result; direct key input had modifier/punctuation trouble, clipboard-assisted navigation worked |
| Comfortable desktop | Panel, launchers and VS Code 1.149.0 installed; 1440×900 / 1200×800 resizing, clipboard text in both directions, and editor save/restoration passed; physical keyboard shortcuts pending |
| Codex remote execution | Saved Mac project points to `remote-ssh-discovered:codex-dev:/workspace/repos/skill-circuits`; CLI authenticated; two fresh managed-daemon tasks completed after client transport closed |
| Native VM app/browser/connectors | App service running; actual native Browser Use and account checks need user participation |
| Client disconnect | Fresh timeout-survival and intentional command-start disconnect both passed; exact receipts and limits below |
| Physical laptop sleep | User chose to leave this human step pending; transport disconnect does not establish sleep/wake behavior |
| Mac → VM → Mac with edits | Isolated SFTP source-copy round trip passed, including a VM edit and destination-collision refusal; native chat/Git handoff remains blocked and its existing target has unrelated Git history |
| Actual development workflows | Skill Circuits root H2 suites: 117 passed on existing Branchline checkout and 61 passed on the actual Mac branch; exact-source Docker build, stable loopback access, post-restart teacher login/course UI and all four unchanged active E2E tests passed. LinkedIn Connect: 31 passed and clean lint; external account acceptance remains open |
| Skills / integrations | All seventeen installed portable skills discovered enabled with zero errors; a fresh remote task used `ponytail-review` successfully; existing scoped Branchline status read passed; native account integrations pending |
| Home / away access | Home SSH works; existing Proxmox Tailscale subnet route is the chosen away path; no VM Tailscale installation or public exposure needed; off-LAN acceptance pending |
| Durable state / recovery | `/workspace` is canonical virtiofs appdata; two non-secret source files restored from verified scheduled PBS snapshot with matching bytes and metadata; isolated local MySQL restore matched all 95 tables, and restart preserved contents; new dumps await scheduled PBS capture; no VM/account/browser recovery claim |

## Observed revisions and capacity

Read-only PVE/VM SSH inspection on Dec 5: Debian 13.8; 4 vCPU, 8 GiB VM RAM,
24 GiB root. VM available RAM 5.9 GiB; root 8.4 GiB used / 15 GiB available.
PVE available RAM 7.8 GiB, no swap. `rpool` ONLINE, 852/928 GiB allocated (91%);
canonical appdata has about 47.1 GiB available. No allocation change planned.

A later post-install sample showed VM RAM 2.7 GiB used / 5 GiB available,
root 9.8 GiB used / 13 GiB free; PVE RAM 57 GiB used / 5 GiB available;
`rpool` 854/928 GiB allocated (92%) and canonical workspace about 45 GiB
available. These are point-in-time samples, not reserved capacity. No RAM/disk
allocation or preview removal was used to obtain this headroom.

A final idle sample after canonical-source tests showed VM RAM 2.3 GiB used /
5.5 GiB available and PVE RAM 56 GiB used / 5.7 GiB available. Root/workspace
free space stayed 13/45 GiB. Keep Gradle at two workers and a 1 GiB heap for
this cohort; no larger container/ML capacity is implied by these idle samples.

Installed workstation source advanced from
`0d9e01ae808450eb7d790c3817ebbb0091245316` to
`c50cea4b0b92eb7c59323299df289641c588d872`, recorded in
`/workspace/config/workstation-commit` with its retained release directory.
That revision includes same-chat continuation, the durable ordinary `code`
launcher and persistent Svelte support. Noninteractive SSH resolves `/usr/local/bin/code`, owned root:root
mode 0755, byte-identical to the workspace wrapper; `code --version` returned
1.149.0. Gradle's default link and ripgrep/jq were verified. CLI `0.171.0`, authenticated using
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

Final healthy-runtime read-only sample after app restart: VM available RAM
3.34 GiB, PVE available RAM 5.17 GiB; root free 10.32 GiB and workspace free
40.59 GiB. `rpool` remains 92% allocated. Workspace and guest-root capacity share
that physical pool and must not be added as independent headroom. Original
app/database containers were healthy; desktop services remained active, source
was clean, and no build/E2E/restore process remained. The first failed E2E unit
is retained as a failed record with PID0 and an empty cgroup. VM116 still has
no Tailscale binary/service and Docker still exposes only its Unix socket.

## Scope decisions and human steps

The user chose to leave account sign-ins and physical laptop sleep testing
pending. Existing Proxmox Tailscale subnet routing supplies the intended private
away path; a second Tailscale installation inside VM116 is unnecessary.
No account cookies or credentials copied. Personal Intelligence needs explicit
vault/Sheets/Basic Memory configuration; source/config copying alone is not parity.
SquirrelVoice/SquirrelTranslate require macOS. Creative/ML toolchains are not
installed merely to resemble the Mac; capacity and actual workflow govern scope.

## Desktop interaction

The viewer resized the VM display to 1440×900 and 1200×800. Clipboard text was
sent into the VM and selected editor text returned to the Mac. VS Code opened a
real repository file, saved a small reversible edit, and restored the original;
the final Git status was clean. Receipt
`/workspace/verification/editor-20261205/result.json` records edited/restored
SHA-256 values and the observed clipboard strings. This establishes those sampled
journeys, not every physical keyboard shortcut or a full repository application
workflow. Physical keyboard shortcuts remain pending.

Follow-up installed `svelte.svelte-vscode@110.3.4` into the durable VS Code
profile. The installer preserves any existing version and update preferences,
and checks the exact pinned version after a first installation. Receipt:
`/workspace/verification/svelte-20261205/result.json`. Opening the actual
`skill-circuits-mac/frontend/src/App.svelte` through ordinary `code` visibly
showed the VM116 window title, source syntax colors and Svelte language mode.
The Problems panel reported no detected problems, but the workspace remained
in Restricted Mode: that empty panel alone did not prove diagnostics, completion
or debugging. No trust setting was changed. The source remained clean and all
seven graphical units retained their post-reboot PIDs after this check.

A subsequent controlled check proved CSS diagnostics inside a `.svelte` file
while retaining Restricted Mode. An exclusively created `VM116Acceptance.svelte`
contained `.probe { color red; }`; the visible Problems panel reported
`colon expected css(css-colonexpected)` at line 4, column 18. After changing it
to `color: red`, the panel visibly cleared and the color swatch appeared. The
owned fixture was hash-checked and removed; the checkout returned clean at the
same HEAD. Receipt: `/workspace/verification/svelte-20261205/css-diagnostic-fixture.json`.
Svelte compiler diagnostics are deliberately disabled by this extension in
untrusted workspaces; completion/debugging remain untested. This check grants
no workspace trust.

After the panel-only restart, its terminal, file-manager and VS Code icons
rendered correctly and its clock showed Europe/Amsterdam. Existing desktop,
Chromium, Firefox, Linux app and Branchline-worker PIDs stayed respectively
731, 764, 765, 1057 and 729. The viewer was closed/reopened during disconnect
acceptance without destroying those sessions or their browser tabs.

Through noVNC, VM Chromium opened the existing Skill Circuits preview
`https://bl-12000.staging.rafael.media`, rendered its welcome page, and followed
**Click here to log in** to its username/password form. That preview is the
different `73f95fc` revision identified below. VM Firefox visibly listed the
LinkedIn Connect add-on, loaded LinkedIn's signed-out page, and reported that
the add-on can access that site. No account login, invitation or message was
performed. These are entry-point checks, not authenticated workflow acceptance.

## Repository checks

VM116 ran the existing clean Skill Circuits checkout at `7fbd76a1923eb94509d97fb40e423908dbc25fbb`
with a clean process environment, Java 21, the tracked `test` profile and
`jdbc:h2:mem:testdb`. The command selected root `:test` explicitly; an unqualified
`test` would also select the separate Docker/Testcontainers E2E project.

```sh
GRADLE_USER_HOME=/workspace/cache/gradle OTEL_SDK_DISABLED=true SENTRY_DSN= \
  ./gradlew --no-daemon --max-workers=2 -Dorg.gradle.jvmargs=-Xmx1g :test
```

All **117 tests passed**, with zero failures, errors or skips across 13 XML
suites, in 3m28s. Existing compiler warnings remained. The declared baseline
Labradoor/Librador Maven POMs returned HTTP200 without account credentials;
compilation and test execution then succeeded. No production environment,
application source, branch or service configuration was changed.

LinkedIn Connect used its existing VM `node_modules`: `npm test` passed all
**31 tests**, and `npm run lint` reported zero errors, warnings or notices.
These are DOM fixture and extension-package checks, not authenticated LinkedIn
browser acceptance. No invitation or message was sent.

The receipt is `/workspace/verification/repositories-20261205-QFDn1pUf/summary.json`,
with `skill-circuits.log` beside it. The canonical Gradle cache grew from absent
to 824 MiB; Skill Circuits grew from 9.2 to 18 MiB through ignored build outputs.
The source remained clean. The installer now links the absent `~/.gradle` to
`/workspace/cache/gradle`, so future ordinary Gradle commands use that same
durable cache. An existing unrelated Gradle directory/link is refused intact.

After preparing the compatible checkout described below, the same scoped command
ran against `/workspace/repos/skill-circuits-mac`, the actual Mac working branch
`299-multiple-tracks` at `36d5ac3eb7e0bc795d0e14132f7bdabfb9e5755f`.
Its tracked build/wrapper and H2 URL matched the previously tested baseline;
the test-profile differences were limited to fixture credential fields. No
ignored `application.yaml` was present or loaded. All **61 tests passed** across
eight XML suites, with zero failures, errors or skips, in 54 seconds. Git remained
clean. Receipt:
`/workspace/verification/git-history-20261205-6b4766a4adcf/canonical-tests.json`,
with `canonical-tests.log` beside it. The shared Gradle cache stayed at 824 MiB;
the new checkout grew from 9 to 17 MiB through ignored build outputs. VM available
memory was 5.5 GiB afterwards. This proves tests for that actual Mac branch, not
its full application UI or a native chat transfer.

The Mac migration branch uses Boot4.0.9/Gradle9.6.1 and retained local Maven
artifacts, unlike the tested VM Boot3.5.4/Gradle8.5 checkout. Its Mac-specific init
script paths need adaptation before use on Linux. No migration-branch acceptance
is implied. Mac canonical ignored `application.yaml` includes mail, LabraCore
API and SAML configuration keys; it was not copied. Tracked H2 test inputs suffice
for the tested suite. IDE files, generated caches and `kls_database.db` are separate
local state, not blanket transfer inputs. A full application journey additionally
needs its declared LabraCore/database fixtures and matching browser acceptance.

## Matching-source app trial and E2E prerequisites

The matching `skill-circuits-mac` checkout above completed locked frontend
installation (`npm ci --no-audit --no-fund`) and `npm run build`; Vite built
359 modules with existing Svelte warnings. Source remained clean. A temporary
`codex-skills-ui-acceptance-20261205.service` then ran `bootRun` with only the
tracked test configuration, an isolated in-memory H2 database, loopback bind
`127.0.0.1:18084`, dead-loopback LabraCore/mail endpoints, and telemetry disabled.
Its limits were 15 minutes, 2 GiB, two CPUs, and a 768 MiB JVM heap. Readiness
returned HTTP200, title `Skill Circuits`, and references to the built JS/CSS;
observed service memory was about 1.01 GiB. Logs are retained under
`/workspace/verification/skill-circuits-ui-20261205/` (`frontend-build.log` and
`app.log`). No ignored application configuration or account state was copied.

**This establishes build and HTTP readiness only.** The visible VM browser
journey was interrupted by loss of host connectivity. PVE returned at
2026-12-04 23:59:22 UTC reporting about two minutes of uptime, establishing a
host reboot. The cause was not established by this trial. The scoped stop request
could not connect before recovery; subsequent readback confirmed the transient
acceptance service inactive. The later bounded anonymous trial below is separate;
no Docker stack was started.

The H2 profile is sufficient for anonymous page readiness, not fixture login:
the non-production `LoginUserProvider` still resolves users through LabraCore.
`development-data` is unsuitable for this isolated check because its startup
loader calls LabraCore and adds roles. No login or external write was attempted.

The actual browser suite is `:end_to_end:test`. Its Java Playwright launcher
requires a compatible managed browser; installing Chromium alone does not meet
that launcher contract. With `USE_DOCKER=true`, Testcontainers launches
`end_to_end/compose.yml`: MySQL 9.0.1, Jaeger 2.10.0, and a combined Skills/real
LabraCore image, plus Testcontainers helper images. The tracked Compose publishes
database/tracing ports, permits an empty database root password, and has no
resource limits; it was **not run unchanged**. The build pins LabraCore
`918e6636`; GitLab network access was unavailable.

The existing [Labrador preview recipe](../../hosts/staging/previews/labrador/README.md)
provides a suitable pattern: retained source/dependencies verified against a
manifest, isolated database fixtures, generated nonempty credentials, private web
bind only, optional tracing disabled, and bounded serial builds. It uses real
LabraCore, not a mock. Read-only follow-up verified the retained bundle's input
contract below; its compilation/runtime compatibility remains untested. A
proposed single-stack budget is 2 GiB for the combined app,
768 MiB for MySQL, 1.25 GiB for Gradle/Playwright, and roughly 256 MiB for Docker;
allow about 6 GiB additional disk space and preserve at least 5 GiB free root
space. These are planning limits, not measured E2E requirements or approval to
start after the incident. Host stability, runtime compatibility, safe Compose
overrides, and a fresh capacity check precede any such acceptance run.

### Bounded anonymous browser follow-up

After the host returned and an idle capacity check passed, a separate transient
system unit ran as `codex` with 1.5 GiB memory, no swap, one CPU and 170 seconds
maximum runtime. `IPAddressDeny=any` plus `IPAddressAllow=localhost` applied only
to that unit and its descendants. Outside it, both loopback and VM LAN SSH
connected; inside it, loopback connected while the same VM LAN address timed
out. No host-wide firewall or networking setting changed.

The first guard expected an immediate permission error and failed closed on a
timeout. Attempt `-2` passed the corrected control but Gradle refused to read
the excluded `resolveMainClassName` task output. Attempt `-3` used an explicit
main class via an isolated init script, retaining all compilation/resource
task exclusions. It served the already-built clean `36d5ac3e` checkout with
tracked test settings, in-memory H2, loopback LabraCore/mail and telemetry off.
Only `:bootRun` executed; app startup took 16.369 seconds, peak memory was
946,991,104 bytes (about 903 MiB), and CPU time was 33 seconds. The receipt is
`/workspace/verification/skill-circuits-ui-20261205/bounded-acceptance-20261205.json`,
with logs beside it. Resource limits were supplied to the accepted transient
unit; collection prevented a separate final property readback. This was not a
limit-enforcement stress test. Network properties and the connection control
were observed directly.

Through noVNC, VM Chromium visibly rendered **Welcome to Skill Circuits!** at
`http://127.0.0.1:18084/`. Clicking **Click here to log in** reached
`/auth/login` and visibly returned **HTTP ERROR 404**. No credentials were
entered. This establishes matching-source anonymous rendering and exposes the
test-profile login gap; it does not establish login or full application parity.
The tracked test configuration requests the in-memory login page `/auth/login`,
which Labradoor 1.8.1 configures as its custom form-login page, while
`HomeController` maps GET `/login` only. HTTP readback was `/` 200,
`/auth/login` 404 and `/login` 401. Application source was not changed to hide
this mismatch. The temporary unit was stopped after the observation: inactive,
dead, result success, no listener on 18084, and clean repository status.

### Retained fixture input compatibility

The actual Mac-source build SHA256
`49963292c00be64e3f3bd87c3617245b63f3828259e774a36ef81782da9eae85`
matches CT114's retained adapter contract. All 188 Core dependencies, 252 Skills
dependencies and 323 Core source files passed checksums; required inputs,
eight SQL fixtures and all seven adapter replacement patterns exist/match.
The active recipe matches the tracked helper. These were read-only checks,
not an app build or runtime test.

The retained bundle is at
`/srv/appdata/docker/staging/branchline-artifacts/labrador/artifacts`, manifest
SHA256 `44515a25b9423d6e112db8af8d8d639fc1dade8ecbd865bde3773b4653222328`.
It supplies Core `ea7be6c322abc9f8fc7c2ee43b9266965031bf10`, whereas upstream
Skills CI pins `918e6636`. No alternate bundle/history was found there.
GitLab access is therefore unnecessary for an explicitly adapted `ea7be6c`
fixture attempt; exact upstream CI reproduction then lacked the matching
Core source/dependencies. At that inspection VM116 lacked Docker/Compose and uncached
Playwright 1.62.0/Testcontainers 1.21.3 inputs. A future isolated fixture can use
the existing adapter and `USE_DOCKER=false` E2E runner, after stability and
capacity are accepted. No claim of exact CI or runtime compatibility is made.

### Exact Core source and Docker preparation

Further read-only inspection found the exact CI Core commit
`918e66364a2c219d117683ad2419e8106910aa13` in the Mac LabraCore Git history.
This supersedes the earlier source-availability gap: no GitLab fetch is needed
for that revision. Its Boot 3.5.5/SpringDoc 2.6.0/ModelMapper 3.2.4 dependencies
differ from the retained `ea7be6c` bundle, so that bundle cannot be relabeled.
The exact tracked source and narrowly selected private Maven JAR/POM inputs
were exported into
`/workspace/tools/skill-circuits/artifacts/core-918e6636-20261205-18892b79aa4e`;
all 330 imported files were checksum-verified. Exact Core dependency resolution
passed in 2m29s; Skills exported its actual cached graph offline in 21 seconds.
The completed `manifest.json` has SHA256
`1e857f5e76ccb56f1b81be93b9ef58c243623d250f16ce75a41bca16094a5e4c`:
204 Core and 269 Skills artifacts, 254,169,273 bytes, plus 326 Core source files.
Compile, runtime and annotation-processor membership is retained separately;
no dependency version was substituted. Both bounded resolver units completed
and the Skills checkout remained clean. Receipts remain beside the manifest.
This establishes build inputs, not application runtime or E2E acceptance.

The subsequent exact-source build completed at 01:07 UTC using development
helper release `687760a66dfcc25ac90dd370f4811613edcb28fb`. Its retained generation
is `/workspace/development/skill-circuits/mac-36d5-core-918e/builds/build-20261205010338-812a7ede`;
Skills image `branchline-skills:vm116-skills-mac-36d5-core-918e-3b67fe8b`
has image ID prefix `bab23d3829c7`. The original checkout remained clean at
`36d5ac3e`. Build receipt:
`/workspace/verification/skill-circuits-build-20261205/monitor-summary.json`.
Sampled compiler containers enforced 1280 MiB, no extra swap, one CPU,
256 PIDs, dropped capabilities, no new privileges and no compilation network.
Classic Docker image RUN steps enforced the same CPU/memory/swap bounds but
used default capabilities, bridge networking and no explicit PID limit; compiler
hardening must not be attributed to those image steps. Sampled root free space
never fell below 10.316 GiB, VM available RAM 4.587 GiB, or PVE available RAM
5.954 GiB. Sampling does not establish unsampled peaks.

The isolated database and application then became healthy with no restarts or
OOM events. Actual app/database limits matched 1792/768 MiB, CPU 2/1 and no
extra swap. Browser acceptance caught a separate access failure: Docker 26.1.5
retained the requested `127.0.0.1:18084` binding in HostConfig but installed no
effective port mapping on its internal-only bridge. Host loopback refused the
connection while host-to-container `172.18.0.3:8084` and container-local HTTP
both returned 200. This matches the installed-version
[Moby internal-network behavior](https://github.com/moby/moby/blob/v26.1.5/libnetwork/endpoint.go#L573-L580).
Network isolation was retained; the maintained loopback proxy below repaired access.

Through noVNC, the actual VM Chromium opened the temporary private container
address, followed the welcome page's login link, signed in with the committed
teacher fixture, displayed **Reasoning and Logic / 2025/2026 Q1 / Editor**,
opened `/page/editions/2`, and displayed its course configuration and unpublished
visibility. It returned to My Courses. No fixture data was changed or password
saved. Receipt: `/workspace/verification/skill-circuits-runtime-20261205/ui-teacher.json`.
This supersedes the earlier H2 test-profile login 404 for this exact Docker
environment. Stable loopback access and E2E acceptance followed separately below.

Playwright 1.62.0/Testcontainers 1.21.3 preparation then completed in 81 seconds
in a separate one-CPU/1-GiB unit with zero OOM events. Managed Chromium and
headless-shell 151.0.7922.34 (revision 1234) passed version and shared-library
checks at `/workspace/cache/playwright`; no extra system packages were needed.
The maintained E2E init script preserves test selection and bounds each test
JVM to 256 MiB with one class per fork, disabling automatic browser downloads
during tests. The selected branch has four active E2E tests; none had run at
that preparation checkpoint. Receipts are under
`/workspace/verification/skill-circuits-e2e-prep-20261205/`.

The first actual E2E run at 01:20–01:22 UTC completed all four unchanged tests
against the private container address: teacher login/logout and editor/student
mode passed; checkpoint navigation and the visibility test's initial login
timed out at the source's 1500-ms default. The latter resolved and clicked its
login link before timing out on navigation. No test was skipped. The runner
hit its 1-GiB limit with 147,359 reclaim-limit events and zero OOM/OOM-kill
events; peak accounting was 1,074,376,704 bytes. This supports a resource/timing
hypothesis, not proof that all failures share that cause. Its unit terminated
and owned runner processes were gone; source remained clean. Retained receipt,
fresh XML, HTML report and logs:
`/workspace/verification/skill-circuits-e2e-20261205/`.
The failed checkpoint test may have retained a new fixture submodule; its later
skill/task/checkpoint creation was not reached. The next run used the framework's
existing `DEFAULT_TIMEOUT=5000` environment
override and a 1536-MiB runner, preserving all test assertions and this evidence.

### Stable loopback access and complete E2E run

Development release `0dd46c1877ef9899eaa2c0dc3b5e75f026fd504d` installed the
verified loopback proxy and corrected Docker's actual Go-template label syntax.
The preceding `1609253` attempt failed before unit mutation; its release remains.
All nine installed files including the marker matched their checksums; archive
SHA256 `26179322422fb95ec645abf0aa29cf9afea8369db457cbc1b2a6947d0c858e4b`.
The marker is `/workspace/config/development-commit`.

`codex-vm116-skills-mac-36d5-core-918e-loopback.socket` listens only at
`127.0.0.1:18084`, forwarding through the system's `systemd-socket-proxyd` to the
verified app address `172.18.0.3:8084`. Its service uses DynamicUser,
NoNewPrivileges, a 32-MiB/no-swap cap and 16 tasks; the socket is enabled across
boots. Actual unit syntax and limits passed. The helper refreshes its target
on start and stops/disables it before app shutdown. Both lifecycle actions
still require operator root; granting the Docker group alone would not complete
agent-owned lifecycle acceptance. The database has no published port, and its
network remains internal. Runtime receipt:
`/workspace/verification/skill-circuits-runtime-20261205/proxy.json`.
A Mac TCP probe to VM LAN port 18084 failed, as intended.

The second unchanged E2E run completed at **01:33:44 UTC**: **four passed,
zero failures, errors or skips**, Gradle successful in 2m19s. It used the stable
loopback URL, `DEFAULT_TIMEOUT=5000`, 1536 MiB, one CPU, no extra swap, a
ten-minute deadline and loopback-only network access. Each JVM retained its
256-MiB heap; tests ran one class per fork with parallel execution disabled.
Measured peak was 1,406,873,600 bytes (about 1.31 GiB), CPU 48.56 seconds, and
memory-limit/OOM/OOM-kill counters were zero. Sampled VM available RAM stayed
at least 2.32 GiB; PVE ended at 5.17 GiB with zero measured memory pressure.
Runner processes exited and source remained clean at `36d5ac3e`.

Receipts, fresh XML/HTML and logs are retained at
`/workspace/verification/skill-circuits-e2e-20261205-2/`. Unit
`codex-skills-e2e-20261205-2.service` has invocation
`f42e0edd3d5f4b3699180fb1a94f40a5`. This proves the selected branch's four active
tests against the isolated fixture, not every repository branch or integration.
Memory, timeout, proxy path and warmed fixture state changed together; the
successful rerun does not isolate a single cause of the earlier failures.
The visibility test leaves this development edition unpublished; an earlier
failed checkpoint left a test submodule, retained with the fixture.

### Development database recovery and restart

The standalone root-owned guest backup helper and optional PVE pre-snapshot
hook were installed from `44e284cd2b3b859dee5fe534ecf9e944487a6769`.
Guest helper SHA256:
`2fbf0c96b941745957621ce83593d02bbecd5dd59b1daffa81b1d7087d0193b7`;
PVE hook SHA256:
`bb9fc4e1cc4ef4da1c2ad5d3815ae4df40f9b0b16519739841813f44091ab4b8`.
Both are root-owned mode 0755; the guest imports no writable workspace code.
Its identity plan passed before the first private logical dump.

The successful dump is retained below
`/workspace/development/skill-circuits/mac-36d5-core-918e/backups/backup-20261205013450-3c41c23b`,
SHA256 `10e4eb853af78fb9d26512ac422e73316f3ad0bbb5e24bfacf026744f0c7c582`.
The original environment was stopped with its maintained helper after tests
finished. Restore used the exact MySQL image on an isolated internal network,
no published ports, 768 MiB, one CPU and no extra swap. All **95 table row counts,
checksums and recorded fixture identities matched**. Its owned stopped container
and network were removed; dump, restored data and receipts remain. The original
database was not replaced. Original/restored datadir inodes were 851559/1553478,
both UID/GID999, proving distinct retained directories.

Restore result:
`/workspace/development/skill-circuits/mac-36d5-core-918e/restore-tests/acceptance-20261205/result.json`,
SHA256 `fbbcd0774220eddf0f59188e3d6d0f5aca2b0b0dd6447e0ff8162fc76d4d70dc`.
Operation logs and enrollment/restart receipts are under
`/workspace/verification/skill-circuits-recovery-20261205/`.
The original app/database then restarted healthy. A second logical dump through
the installed single PVE hook succeeded; its table counts/checksums/roles matched
the pre-stop dump (`backup-20261205013908-aa5fc5d5` is the post-start dump).
`restart-persistence.json` SHA256 is
`d0524151ddd540bd056d201d1f7b3f22ce3e67c8d594220a3595a7c2b8d0f50f`;
`hook-enrollment.json` SHA256 is
`8d199de260c8716dbb1577468dda837a4c2b74df627f23aa04362ec3759cf692`.
The eight pre-existing hook hashes remained unchanged.
No fleet backup or PBS verification job was started. These new dumps are not
proved present in PBS until a scheduled capture; the local restore is separate
from the earlier two-file PBS restore.

At about 01:44 UTC, noVNC showed actual VM Chromium at
`http://127.0.0.1:18084/`. The pre-restart login form first returned to a fresh
login form; a stale session/CSRF token is plausible but was not diagnosed.
Submitting that fresh form succeeded: **CSE Teacher 1**, **My Courses**, **Editor**,
**Reasoning and Logic / 2025/2026 Q1**, then `/page/editions/2` with its retained
Test module and Test submodule `9b3a7edc` (zero skills) visibly rendered.
Password storage was declined. This is post-restart graphical workflow evidence
through the stable proxy, beyond HTTP/health status. Receipt:
`/workspace/verification/skill-circuits-runtime-20261205/ui-restart-loopback.json`.

Fresh capacity samples at 00:32–00:34 UTC showed 8.23–8.53 GiB available on
PVE and 5.03–5.05 GiB in VM116, no memory pressure, and 12.68 GiB free root
space. No new priority 0–3 host event appeared after 00:12:31. Earlier cgroup
OOM events belonged to CT102 FlareSolverr; boot-time disk errors concerned
vault, while the VM uses healthy rpool. This supports a bounded serial build
trial; it does not explain the earlier reboot or accept unattended reliability.

Debian Docker/CLI `26.1.5+dfsg1-9+deb13u1+b1` and Compose `2.26.1-4` were
installed for the selected E2E workflow: six new packages, no upgrades/removals,
and clean dpkg audit. Docker's API is Unix-only. No containers/images existed
at the install checkpoint; eight existing workstation/worker PIDs were unchanged.
Daemon/containerd memory was about 42 MiB; root free space 12.30 GiB and VM
available memory 4.92 GiB. Receipts:
`/workspace/verification/docker-20261205/install.json` and `verify.json`.

Automatic approval review rejected adding `codex` to the Docker group because
it grants persistent root-equivalent VM access. The account remains unchanged;
user approval is pending. Root-operated preparation/testing may proceed, but
direct Docker use by the VM agent is not configured or accepted. Do not bypass
this rejection with a socket ACL, sudo rule, wrapper or another privilege path.

## Managed execution after disconnect

Both fresh tasks used the managed app-server daemon, an isolated verification
directory, and `desktop_browser` to read Example Domain and capture browser and
desktop screenshots. Both recorded `hostname: codex-dev`, the observed page title
and body, and a completed `result.json`. UTC timestamps below fall on Dec 5 in
Amsterdam. These establish transport independence, not physical sleep/wake or
authenticated native Browser Use.

| Outcome | Exact receipt and runtime evidence |
|---|---|
| Client timeout, then successful completion | Mac receipt `/private/tmp/vm116-acceptance-20261205/disconnect.json`; thread `01a24357-3c44-7273-9ace-5fa4a6d8714c`, turn `01a24357-4185-76a0-a479-d9539ca95843`; VM directory `/workspace/verification/disconnect-2026-12-04T23-15-19-791Z` |
| Intentional command-start disconnect, then successful completion | Mac receipt `/private/tmp/vm116-acceptance-20261205/disconnect-intentional.json`; thread `01a24360-22f6-7313-81b5-5045ef351f02`, turn `01a24360-2673-7691-9554-c88eaf2258e1`; VM directory `/workspace/verification/disconnect-2026-12-04T23-25-03-242Z` |

The first request was accepted at 23:15:22.004 UTC. A provider WebSocket idle
timeout/retry occurred about 301 seconds later; the original task then wrote
`started.txt` at 23:20:28.947, `after-disconnect.txt` at 23:20:48.947, and completed
at 23:21:20.136. Its older client timed out before command start and did not record
the disconnect timestamp. Do not describe this as an intentional mid-command
disconnect. No daemon restart or replacement task was needed.

The second receipt records `disconnect_reason: command_started` at
23:25:08.515 UTC, after the command-start event. The Python process wrote its
start marker at 23:25:10.935, its second marker 20 seconds later, and completed
at 23:25:57.762. The client therefore closed before the first Python marker;
execution and later browser work continued without that client. The maintained
verifier now allows 420 seconds for startup and records `client_timeout` separately
from `command_started`. Cleanup closes the client transport only.

A later native daemon continuation also passed. `thread/resume` reopened the
same intentional-disconnect thread, followed by a new turn
`01a24373-6860-7291-b70f-7a27d2ddf50d`. Final `thread/read` reported both turns
completed with no error and the thread idle. The original Mac receipt appends
the continuation submission/completion timestamps while preserving its prior
fields. VM `continuation.json` in the same verification directory records the
original objective, `codex-dev`, the same working directory, earlier Example
Domain result and original markers. SHA-256 checks confirmed the three original
result/marker files were unchanged. No new thread or browser action was needed.
This establishes resuming this completed remote thread, not cross-host handoff
of a live Mac turn.

## Native handoff: supported contract and blocked fixture

OpenAI documents moving a chat and Git state between matching saved projects
on local and remote hosts, including the same relative subdirectory. A running
response is interrupted before transfer. This is different from a local chat
issuing SSH commands or attaching to an already-running remote task. The source
chat cannot hand itself off; another chat or the footer run-location control can
request it. [Official handoff guide](https://learn.chatgpt.com/docs/remote-connections#hand-off-a-chat-between-hosts).

Installed Mac app `26.1123.101703` code inspection adds implementation limits:
paginated history is rejected; history is imported/forked with a new chat ID;
tracked and nonignored untracked changes transfer, but ignored files and the
staged/unstaged distinction do not. The source working tree is retained. A reused
dirty destination is temporarily stashed and that stash is dropped after success,
so preserve independent destination changes before using it. File transfer alone
does not prove chat import succeeded; verify host, history, branch and files in
both directions. These are source findings, not a passed round-trip test.

The isolated local fixture is chat `01a2435b-f5e7-7f83-a960-af9ddbff6ac2`,
branch `codex/vm116-handoff-20261205`, worktree
`/Users/rafael/.codex/worktrees/10ae/skill-circuits`. Two normal native
`handoff_thread` attempts returned pending-composer preflight errors; nothing
moved. Further retries stopped. Source receipt
`/private/tmp/vm116-acceptance-20261205/mac-source.json` records the fixture's
tracked staged/unstaged changes, untracked marker and ignored marker for later
comparison; their transfer has not been exercised.

Read-only inspection of installed `webview.asar` found that this guard checks
pending pasted-text processing and the first `queuedMessages` subscription value.
Queue loading is asynchronous; an initial `undefined` value also triggers the
same error. This possible loading race does not establish that the fixture has
a real queued message or that `create_thread` created a bad draft. Omitting
`followUpPrompt` cannot change the guard. No private draft content was inspected
and no internal state was altered.

Supported chat navigation subsequently opened the fixture successfully. A fresh
handoff request was then rejected **before execution by automatic approval
review**, because the saved destination remained ambiguous and native reuse can
stash/drop destination work. No Git import or indirect transfer was used to
bypass that rejection. Read-only inspection found the old root clean and its
fixture branch absent, but the exposed API cannot force a particular isolated
destination or disable fork-based worktree reuse.

Pending manual step: select/verify the compatible isolated destination and
approve retrying the native handoff. Also let the fixture's queue load. Send or use
**Delete queued message** for any visible queued prompt, or wait for pasted-text
processing, then retry native handoff. If no pending item appears and the guard
persists, retain it as an app defect. No exposed tool clears this state. Successful
Mac → VM → Mac continuation with edits remains unverified.

Read-only Git inspection found an additional destination mismatch. The fixture
HEAD `598840270672758ae56a55cd2f466e406d16de1f` is the Mac `development` history,
not the canonical working branch `299-multiple-tracks` at `36d5ac3e`. Neither
the Mac nor VM repository is shallow, yet they share **zero commit hashes**:
2,198 commits across all Mac refs versus 1,668 across VM refs. Their root commits
are `1fe4a565519a3aad6a59f5fe9b33a03e3257adaf` and
`2cdd8a67f459c90fe31a904f530a9621d8150056`, respectively. The fixture HEAD is
absent from the existing `/workspace/repos/skill-circuits` checkout. Preserve
that Branchline checkout; native transfer needs a
separate compatible destination and successful supported-app acceptance, rather
than assuming these same-named source trees share Git identity.

Installed native-worker inspection confirms that a new destination needs the
source HEAD object, or a shared base with the source's default remote branch;
its fallback fetch must obtain that history or transfer fails. An existing
destination branch with the source branch's name must not point at a different
commit. Saved-project matching uses normalized origin identity and the same
repository-relative subdirectory. With multiple matches, the app prefers the
first Git-root basename matching the source, then the first candidate. The
exposed handoff tool cannot specify a destination path, and no exposed tool adds
a saved remote project. A compatible new clone therefore still needs unambiguous
manual project selection and verification of the displayed destination. These
are inspected implementation rules, not a passed native handoff.

A separate compatible destination was subsequently prepared at
`/workspace/repos/skill-circuits-mac`. It is clean on the actual Mac working
branch `299-multiple-tracks`, HEAD
`36d5ac3eb7e0bc795d0e14132f7bdabfb9e5755f`, with the fixture HEAD present.
Six selected refs preserve canonical, fixture, `development` and migration
branches plus the two corresponding origin tracking refs. All selected commit
IDs were verified after import. A 4,381,638-byte Git bundle has SHA-256
`7d534eb2f989a26129e1e44815f6ae0bf51f3f4fce054f5f85fc292885a3e173`.

The source's `refs/stash`, `refs/codex` and `refs/backup` were excluded because
they may capture unreviewed working state; other unselected refs remain on Mac.
No source patch, untracked fixture marker, ignored `.gradle` marker, ignored
runtime configuration, untracked credential file or build cache was copied. Mac refs and the fixture's
staged/unstaged/untracked/ignored state compared unchanged afterwards; the
existing VM Branchline checkout was also unchanged. The new checkout records
the actual GitLab origin and `ssh -F /workspace/config/git-ssh/config`; this is
configuration, not proof of GitLab authentication.

Private bundle/import receipt:
`/workspace/verification/git-history-20261205-6b4766a4adcf/receipt.json`;
local counterpart:
`/private/tmp/vm116-acceptance-20261205/git-history-5t9pdhfm/receipt.json`.
The imported histories remove the known object-availability problem only for
this new checkout. Saving/selecting an unambiguous corresponding remote project,
clearing the native app preflight, and performing the actual two-way handoff
remain pending. No saved-project state was changed through an internal API.

## SFTP file round trip

Standard `sftp -o BatchMode=yes -b - codex-dev` transferred eight explicitly
selected LinkedIn Connect files: `.gitignore`, `README.md`, `package.json`,
`package-lock.json`, the three files under `extension/`, and
`test/content.test.js`. The existing VM copy lacked `.gitignore`; neither source
directory was modified. `node_modules`, `dist`, credentials and browser state
were excluded.

The upload batch first created the new destination
`/workspace/repos/linkedin-connect-handoff-20261205-11e01b9a8ba5`, set its mode
to 0700, and copied the explicit files with `put -p`. Every SHA-256 matched the
Mac source. A labeled non-secret acceptance comment was appended only to this
copy's README. Repeating the destination `mkdir` aborted the SFTP batch with
exit1 before its following upload; the edited files remained unchanged.

The download used `get -p` into the new private local directory
`/private/tmp/vm116-acceptance-20261205/linkedin-connect-sftp-agcqti6f/returned`.
All eight return hashes matched the edited VM copy. The README edit survived;
the original Mac directory and active loaded VM extension retained their original
hashes. No service restart, source commit, UI operation or account action occurred.

| README state | SHA-256 |
|---|---|
| Original | `9c4e4ec2bedae418b115f0cdefad9f478c74856bad6f95e83109a6d4e50fac9c` |
| Returned with VM edit | `fe660a2f1b0681b260138aa5a54aebc063a3c48770a4f01abbdf240ad5a0aefa` |

Private receipt: `/workspace/verification/sftp-roundtrip-20261205-11e01b9a8ba5.json`.
The local parent of `returned` retains `receipt.json`, `upload.sftp`,
`download.sftp` and `refusal.sftp`, including exact paths and all file hashes.
These are retained acceptance copies. This proves an independent file-copy
workflow with an edit; it does not transfer Git history, live services or a chat.

## Branchline authenticated read

The installed VM CLI source was inspected before use: `status` performs
`GET /api/previews` after normal scoped-token session authentication. That
existing authenticated read passed and returned 16 ready, nine built and five
stopped records. No submit, preview, stop, limits or worker action was performed.
Receipt: `/workspace/verification/branchline-read-20261205-11e01b9a8ba5.json`.

There is **no ready preview matching VM checkout `7fbd76a`**. Its
`final-review-stack` record `7fbd76a192-16451060` is stopped. Its historical
URL, `https://bl-12000.staging.rafael.media`, is now assigned to ready
`circuit-transition` at `73f95fc57c16cffeda3698f1b70c0681a1ab50d6`.
Another ready record, `mode-controls`, is at
`https://bl-12011.staging.rafael.media`, commit
`1e6e05c04b8ee8ee857fc956cb0f0cf035534fbf`. Both ready records report
`outdated: true`. A reused URL and ready API status do not prove source parity
or fresh first-workflow browser acceptance.

## Linux tools and account boundaries

The managed daemon `0.174.0` freshly discovered all seventeen selected personal
skills enabled, with zero errors, using `skills/list` and `forceReload: true`.
All links resolved to release
`c9e1dc26e38d4d06bd2a21bd2f7e5c7ed558a183ed0b27d4d70090006b8161a2`.
A bounded ephemeral task explicitly used `ponytail-review` on a fictional
discount bug, correctly found `10` instead of `90`, and recorded its installed
skill path, VM hostname and isolated cwd. Thread
`01a2438f-bfd5-71b2-8485-04d1bc1a8b5e`, turn
`01a2438f-c1cd-7701-b7c7-af8f655489bd`, completed in about 25 seconds.
The fixture remained unchanged and the actual project remained clean.

Proof and filtered receipt are in
`/workspace/verification/skills-20261205-za4ybm51/`; the Mac copy of
`receipt.json` is `/private/tmp/vm116-skills-20261205.json`, SHA256
`25f8665606ffda69c905d380b38f343c630dd8bd6f0705c309c6a8f5228c4e5a`.
Optional `thread/read(includeTurns)` is unsupported for ephemeral threads;
that error was retained. Completion events and independent proof-file readback
establish this skill check, not durable conversation history for that thread.

VM configuration metadata showed enabled Linux `node_repl` at
`/usr/lib/chatgpt/resources/cua_node/bin/node_repl`, plus enabled `branchline`,
`desktop_browser`, and `playwright` wrappers under `/workspace/bin`. The configured
`cua_repl` command `/usr/lib/chatgpt/ChatGPT` exists as a Linux executable but is
**disabled**. These paths are not stale Mac paths. Executable/configuration checks
alone do not establish native browser functionality; the disconnect tasks proved
the separate `desktop_browser` integration.

The official Linux preview excludes general desktop Computer Use. The Browser
guide documents Linux controls and a separate built-in browser profile. Native
VM app Browser Use, authenticated sites and connector parity therefore remain
explicit acceptance gaps; Mac browser cookies or app-managed plugin caches were
not copied. [Linux limitations](https://learn.chatgpt.com/docs/linux/linux-app#compatibility-and-limitations),
[built-in browser](https://learn.chatgpt.com/docs/browser?surface=app).

## Git source access

Anonymous HTTPS `ls-remote` from the VM succeeded for public
`rafael-alani/dothomelab`; it does not prove private-repository or push permission.
The initial GitHub SSH probe stopped at missing host trust, before authentication.
Independent VM authentication remains the intended setup rather than copying a
Mac private key. [GitHub host fingerprints](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints),
[GitHub CLI web login](https://cli.github.com/manual/gh_auth_login).

GitLab origin and a dedicated VM key are prepared under
`/workspace/config/git-ssh`; the public key still needs authorization. An existing
Mac GitLab public host-trust entry was copied without copying private credentials.
Bounded probes to ports 22 and 443 time out from both Mac and VM, which resolve
the host to the same address. This is a shared reachability gap before
authentication; a different key or HTTPS transport does not currently fix it.
The timeout alone does not establish a firewall ban or its cause. Resolve
reachability and authorize the VM public key,
then verify the intended repository. [GitLab SSH setup](https://docs.gitlab.com/user/ssh/).

## Selective workspace recovery

The existing scheduled PBS snapshot `host/afa-appdata/2026-12-04T01:08:14Z`
reported verification OK. The maintained
[`verify-workspace-recovery.sh`](../../hosts/codex-dev/verify-workspace-recovery.sh)
restored only LinkedIn Connect `package.json` and `README.md` from `appdata.pxar`
into the new isolated PVE target `/var/tmp/codex-dev-recovery-mz259Tzw/restored`.
Both files matched live bytes and UID/GID/mode. No live file was replaced and no
new backup was started for this check.

The retained restore target is evidence for these two non-secret source files.
It does not establish full VM, account, browser-profile, application-database or
whole-workspace recovery. Recovery of current authenticated sessions remains
unverified; `/vault/shared` is outside the appdata backup scope.

## Monitoring and retained state

A fresh authenticated read of Pulse's resource API reports `codex-dev`, type
`vm`, online. It does not individually monitor the VM's native user services.
A read-only Homarr database query confirms **Codex desktop · SSH tunnel** on
the private Admin board in all three layouts, with its localhost viewer URL
and server-side ping disabled. No dashboard or monitoring configuration changed.

The maintained repository changes are scoped to this workstation. The new
acceptance artifacts, compatible source checkout, retained installer/skill
releases and selective restore target have named paths above. Successful test
processes exit; evidence and rollback files remain until acceptance. The
existing Branchline worker, previews and production configurations were not
changed by this task; the host reboot below interrupted their running processes.

## Unexpected host reboot and observed recovery

PVE's previous journal ends at **00:55:17 on December 5, Amsterdam time**;
the next boot begins at **00:56:59**. No agent issued a host/guest reboot or stop.
The inspected previous-boot kernel, logind, PVE and watchdog logs did not identify
an OOM kill, orderly shutdown request or reboot cause. This does not rule out
memory, hardware, power or watchdog failure. The operator was asked whether the
reboot was intentional; no answer had arrived at this checkpoint.

PVE automatically started VM116 at 01:00:35–01:00:39 and completed its guest
autostart sequence. `rpool` reported healthy. By 01:01:42, the canonical mount,
installed revision, clean Mac-history checkout, persistent Code launcher and all
nine workstation/worker user units were verified. The managed daemon returned
0.174.0. The original transient app was inactive and was not restarted.

The viewer reconnected and visibly rendered the taskbar, Firefox and the Linux
Codex app with retained verification chats. Chromium offered **Restore pages**;
clicking it restored the prior Example Domain and preview tabs, and a restored
Example Domain tab rendered correctly. This was an explicit restore action,
not automatic tab recovery. The original disconnect thread and its two completed
turns remained readable after reboot; no running turn across a host reboot is
claimed. This establishes sampled startup/data survival, not a clean rebuild.

Post-reboot PVE initially had 21 GiB available with high startup load; VM101 was
observed stopped and has no enabled `onboot` setting. It remained outside task
scope and was not started or changed. That sample is not comparable to the
pre-reboot 5–7 GiB headroom. Resolve the host-reboot cause before treating this
as dependable unattended service or running larger development stacks.

A later read-only audit found both pstore locations empty. The previous boot's
last 446 journal records after 00:45 contained no priority 0–3 record or orderly
shutdown indicator; HA reported quorum OK and fencing standby. No cause was
established. At 01:10:31 Amsterdam, PVE uptime was 13 minutes, load
1.16/12.68/12.57, RAM 50 GiB used / 11 GiB available, memory pressure average
zero and I/O some pressure average10 0.05%. VM116 used 1.9 GiB with 5.9 GiB
available; root/workspace free space remained about 13/45 GiB. VM101 remained
stopped. These samples do not resolve the reliability gap or reserve capacity.

## Guest-agent channel fault and backup rollback

Final management checks exposed a new fault: from about **01:43 UTC**, PVE guest
ping/exec timed out while `qemu-guest-agent.service` remained active/running,
PID680, no restarts, and its virtio channel still existed. Normal codex SSH,
the graphical desktop and the app/database remained usable. PVE's installed
QMP client already sends `guest-sync-delimited`; a final supported ping at
01:50:29 UTC still failed. The misleading “not running” message represents a
three-second ping failure here, not evidence that the unit stopped.

VM/PVE memory pressure was zero with 3.28/5.32 GiB available. PVE I/O pressure
was high in one sample, but that does not establish cause. The scheduled
appdata backup had completed successfully at 01:23 UTC, before the new database
dumps and before hook enrollment; no active backup explains this fault. Guest
journals/stack diagnosis requires guest-root access, and `codex` has no available
noninteractive sudo permission. No privilege, VM, desktop, network or host restart
was attempted. The specific next repair is, in an authenticated **guest-root**
session, `systemctl restart qemu-guest-agent.service`, then PVE
`qm agent 116 ping` and `qm guest exec 116 -- /usr/bin/true`. A root session has
not been established; do not treat these commands as already executed or reboot
the VM as an implicit substitute.

At **01:51:03 UTC**, only the newly installed optional VM116 prehook was changed
from root mode0755 to mode0644. The live runner explicitly skips nonexecutable
hooks. This prevents a stalled development-VM management channel from blocking
the existing fleet backup. Its checksum and eight other hooks remained unchanged;
the backup service was inactive. The hook, guest helper, dumps and restored data
were retained. Receipt:
`/workspace/verification/skill-circuits-recovery-20261205/hook-disabled-guest-agent.json`.
Fresh automatic logical dumps are therefore **not active**. The previously
verified dumps remain within appdata scope, but writes after them have no newly
verified consistent recovery point.

Final review also repaired a future restore timing race in commit
`1fde2584c93146a99858bacf1729d1a34be298c5`: the helper now waits for
`@@GLOBAL.skip_networking=0`, passing MySQL's temporary socket-only initialization
server and its shutdown before importing the dump. A regression failed against
the old probe and passed against the fix; all twenty recovery tests passed.
The earlier successful restore remains valid because its full data fingerprints
matched. Source SHA256 is
`312c75d6d360693436e9553c48102abc05e6e89bf9ea84af56e82996ea8dd896`.
The new file is staged at
`/workspace/tools/database-recovery/releases/1fde2584c93146a99858bacf1729d1a34be298c5/backup.py`,
but **not installed**: the root helper/marker remain `44e284c` while guest-agent
access is blocked. Fresh provisioning reads the corrected tracked file.

After channel repair, deploy the verified new helper with a retained copy of
the old root file, update/read back its revision marker, and run its read-only
identity plan. Run the single PVE hook explicitly while it remains disabled;
only after success restore that hook's mode0755. Do not start a fleet backup to
test this repair. A future scheduled capture and a PBS database restore remain
separate acceptance work.

## Publication and local retention

Review branch `codex/persistent-dev-pc` was published and its remote revision
verified, then retained at `/Users/rafael/Repos/dothomelab`. The deployed workstation runtime
is `c50cea4b0b92eb7c59323299df289641c588d872`, development helper is `0dd46c1`,
and database recovery helper/hook are `44e284c`; later commits record evidence
and operator instructions. Nothing was promoted to `main`.

The original canonical revision is retained as local branch
`codex/recovery-vm116-canonical-20261205` at
`df5b09260504133e9a9e2994c165d8ab130e218c`. The canonical checkout was clean
before switching; all fourteen needed ignored files retained matching bytes,
ownership and modes in place. No private contents were copied into Git or task
artifacts. To inspect the old source, use that recovery ref; preserve any new
local work before switching the canonical checkout back to it.

`/Users/rafael/.codex/worktrees/438a/dothomelab` remains an active task worktree
on `codex/persistent-dev-pc-followup` while acceptance is open. The separate
`/Users/rafael/.codex/worktrees/10ae/skill-circuits` and its disposable acceptance
chat retain the native handoff fixture. Existing other chats/worktrees were not
removed. Retire these two task-owned worktrees through Codex's archive lifecycle
only after pending acceptance/fixture work is completed or explicitly abandoned.

Verification of maintained changes passed nineteen workstation tests, eleven
skill-sync tests, 23 workflow/proxy tests, three input-export tests, eleven shared
adapter tests and twenty database-recovery tests, plus browser/client tests,
Python compilation, shell/Node syntax,
whitespace checks and the repository documentation check. Live evidence above
is separate from these local implementation checks.

## Rollback and remaining acceptance

Workstation packages/configuration and scoped skill links changed; existing
source, profile and account state was retained. Keep retained releases/config
backups; never downgrade browsers over current profiles. Closing the viewer does
not stop VM services. Backend/desktop restarts must be coordinated with active
work. The two verification directories and Mac receipts above are retained task
evidence; the local handoff worktree/chat is a pending acceptance fixture. Remove
them only after acceptance or an explicit decision to retire those checks.

Remaining acceptance includes guest-agent repair/new helper installation and
backup-hook re-enrollment, native handoff, user account interactions, private
Git access as applicable, off-LAN and physical sleep/wake checks, physical keyboard
shortcuts, agent-owned app lifecycle, and recovery beyond the two source files
and isolated local MySQL restore. The selected full app/browser journey passed;
PBS database, whole-workspace and authenticated-profile recovery remain unproven.
The unexplained host reboot is an additional reliability gap.
Runtime health is not full parity.
