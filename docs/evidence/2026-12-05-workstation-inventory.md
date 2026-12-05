# Mac and VM116 workflow inventory

Read-only inventory on **2026-12-05**, Europe/Amsterdam, during the
[persistent development PC acceptance](2026-12-05-persistent-dev-pc.md).
Homelab source at refresh: `ef757a21a2f330025721fc9f02d591c9bd3dddf1`.
This records candidates and dependencies; it does not claim that every workflow
was migrated or tested. The linked acceptance record owns completed journeys.

## Coverage and method

Inspected the Mac's `/Users/rafael/Repos` directories and their immediate child
repositories, Git branch/HEAD/status/worktree metadata, package manifests,
selected configuration filenames, installed applications, CLI versions, personal
skills, MCP configuration structure and VS Code extension identifiers. Refreshed
VM116 command availability over its existing SSH connection. No account databases,
browser cookies, private keys or credential values were printed or copied.

Coverage is **36 Git checkouts**: 26 top-level, eight Labrador repositories and
two other nested repositories. Eight top-level folders have no `.git`; Labrador
is a container for the eight repositories below. This is not a recursive audit of
every historical checkout, course folder, recovery directory or ignored file.
Dirty counts are `git status --porcelain` entries, including untracked entries;
one directory entry can represent several files. They are point-in-time counts,
not an authorization to discard or transfer those changes.

## Mac repositories

Every path in this table is relative to **`/Users/rafael/Repos/`**. `Unborn`
means the repository has no HEAD commit. Toolchains come from inspected manifests
or project documentation; “unassessed” means no runnable workflow was established.

| Path | Branch | HEAD | Dirty | Toolchain / workflow |
|---|---|---|---:|---|
| `DDPM - Denoising Diffusion Probabilistic Models` | `main` | `06fb4cf` | 1 | Python ≥3.13, uv, PyTorch, scientific/ML dependencies |
| `Labrador/frontend` | `main` | `659c4a7` | 0 | Gradle frontend modules |
| `Labrador/gitbull` | `131-schedule-archiving-routine` | `04146d9` | 1 | Java 21, Gradle, Spring |
| `Labrador/labracore` | `development` | `ea7be6c` | 1 | Java 21, Gradle, Spring; Dockerfile |
| `Labrador/labradoor` | `development` | `2fe33b7` | 0 | Java 21, Gradle |
| `Labrador/librador` | `codex/boot-4-openrewrite` | `76187ea` | 0 | Java 21, Gradle |
| `Labrador/queue` | `development` | `9d47c67b` | 1 | Java 21, Gradle; Dockerfile |
| `Labrador/skill-circuits` | `299-multiple-tracks` | `36d5ac3e` | 0 | Java 21, Gradle, Spring; separate E2E project |
| `Labrador/tam` | `development` | `9d59d1c7` | 0 | Java 21, Gradle, Spring |
| `SquirrelTranslate` | `codex/deepl-reverse-pinyin` | `9130dec` | 0 | macOS Squirrel/Rime input-method integration |
| `TBE Scripts` | `master` | `cdc02be` | 26 | No root toolchain established; nested frontend below |
| `TBE Scripts/color_assignment` | `main` | `0b56345` | 0 | npm, Svelte 5, TypeScript, Vite |
| `advent-galore` | `main` | `0d0ae7a` | 0 | Unassessed |
| `blog` | `staging` | `86e07b9` | 1 | npm, Astro, React, TypeScript, Vitest/Playwright |
| `branchline` | `codex/branchline-local-repositories` | `3a9e7bd` | 1 | Node ≥22, npm, TypeScript, Playwright; Compose |
| `brightspace-scrapper` | `main` | Unborn | 14 | Node ≥22.13, npm, Playwright; browser authentication |
| `cv` | `main` | `ea8bc8d` | 8 | Unassessed |
| `dothomelab` | `codex/branchline-migration-previews` | `df5b092` | 0 | Bash/Python operations scripts; PVE runtime |
| `dotserver` | `main` | `eee2f5f` | 0 | Unassessed |
| `ff` | `codex/canonical-worktree-cleanup` | `42ba3a14d` | 0 | pnpm **10.33.4**, TypeScript/Vite monorepo |
| `film-introspect` | `codex/library-unslop` | `b544ccd` | 0 | Bun **1.3.14**, TypeScript; Compose |
| `immich-external-library-picture-removal` | `staging` | `d2a3934` | 0 | Python requirements; Docker/Compose and application credentials |
| `labrador-skills` | `main` | `97106d7` | 0 | Skill content; executable workflow unassessed |
| `llm-subs-in-zotero` | `main` | `8b587ec` | 4 | Node ≥20, npm; Zotero integration |
| `llm-subs-in-zotero/llm-for-zotero` | `main` | `770a9ec` | 0 | npm, TypeScript; Zotero plugin build/tests |
| `lounge` | `main` | Unborn | 0 | Unassessed |
| `meta-egg` | `codex/jellyfin-episode-following` | `3bdafa7` | 0 | Node 22.13/24/26, npm **11.17.0**, TypeScript; Dockerfile |
| `n8n` | `main` | `5ac4537` | 7 | Python requirements; Docker/Compose |
| `openhands-symphony` | `codex/canonical-worktree-cleanup` | `fbbe2a8` | 0 | Python ≥3.12,<3.15, uv, FastAPI |
| `optiver-challenge` | `codex/optibook-lab` | `999a4b2` | 0 | Python ≥3.10; no declared runtime dependencies |
| `pday-cinema-bar` | `codex/party-pack` | `2a05e3d` | 0 | Unassessed |
| `personal-intelligence` | `codex/research-workflow` | `54045f6` | 11 | Python ≥3.12,<3.14, uv, Basic Memory; npm extension tools |
| `python-playground` | `main` | `836aaaa` | 10 | Python **3.13.9**, uv, PyTorch/scientific dependencies |
| `squirrel-voice` | `codex/squirreltranslate-integration` | `8438780` | 0 | macOS 13+, Swift/Xcode, Python, Lua; Git submodule |
| `style-codex` | `main` | `69a2601` | 0 | Bun **1.2.20**, React, TypeScript, Vite |
| `style-is-self-expression` | `main` | Unborn | 1 | Unassessed |

No remote was configured for DDPM, TBE Scripts, cv, labrador-skills, n8n,
optiver-challenge, pday-cinema-bar, personal-intelligence, python-playground or
style-codex. A clone-only workflow cannot preserve these histories by itself.
An origin exists for the unborn repositories but does not supply their local
uncommitted source. GitHub authentication does not establish access to the
Labrador GitLab repositories or their package registries.

Registered worktree counts at refresh: dothomelab 40, gitbull eight, Skill
Circuits four, labracore/labradoor/librador two each; the other listed checkouts
each reported one. The deeper worktrees were not all status-audited here.
Important distinct Skill Circuits identities are:

| Absolute worktree path | Branch / revision |
|---|---|
| `/Users/rafael/Repos/Labrador/skill-circuits` | `299-multiple-tracks` / `36d5ac3e` |
| `/Users/rafael/Repos/Labrador/migrations/2026-11-30-branchline/skills` | `codex/boot4-branchline-integration` / `cb68b312` |
| `/Users/rafael/Repos/Labrador/verification/review-298-20261115/source` | Detached / `7babec10` |
| `/Users/rafael/.codex/worktrees/10ae/skill-circuits` | Task handoff fixture `codex/vm116-handoff-20261205` / `59884027` |

The VM's tested Skill Circuits checkout is a different branch/revision; see the
acceptance record. The migration branch's retained local Maven artifacts and
Mac-specific Gradle init paths require deliberate adaptation before Linux use.

## Folders without Git and ignored inputs

`linkedin-connect` is an unversioned project, version 0.2.1: npm `test`, `lint`
and `build`, jsdom fixtures and Mozilla `web-ext`. Git bundles cannot carry it.
The remaining no-`.git` top-level folders are `Courses`, `Labrador`, `blender-room`,
`jump-zotero`, `obsidian-cloud-retrieval copy`, `robotics-playground` and
`style-claude`. Except for Labrador's children, their contents/workflows were not
inventoried deeply and were not selected for migration by this pass.

| Input class | Observed examples | Handling / acceptance need |
|---|---|---|
| Ignored runtime configuration | Skill Circuits `src/main/resources/application.yaml`; LabraCore `src/main/resources/application.yml`; DDPM `.env` | Potential account/integration configuration. Inspect names and purpose, choose scoped development values; do not blanket-copy. Skill Circuits mail/API/SAML keys are noted in the acceptance record. |
| Tracked development fixtures/templates | Labrador `src/test/resources/application*`, application templates, `gradle.properties`; `.env.example` in DDPM, Branchline, film-introspect, meta-egg and n8n | Retain with source. They are inputs to review, not authority to connect development to production. |
| Local dependency artifacts | Migration worktree's local Maven artifacts; Gradle/npm/Bun/uv dependency stores | Reconstruct from pinned inputs where possible. Inventory indispensable unpublished artifacts separately. |
| Disposable generated output | `node_modules`, `.venv`, `build`, `.gradle`, generated `bin/main`/`bin/test` application copies | Do not blindly transfer across OS/architecture. Rebuild/test on VM. |
| IDE/tool state | Eclipse metadata, `.factorypath`, `kls_database.db`, editor settings | Preserve on Mac; select needed settings individually. These are not equivalent to application secrets or source. |
| Private application data | Personal Intelligence's Obsidian vault, Basic Memory state and machine-specific `PI_CONFIG`; browser profiles and account state | Requires its own scoped configuration, sign-in and data-ownership decision. No account databases/cookies copied. |

The metadata scan excluded dependency/build directories and searched selected
projects to depth six. “No matching file found” does not prove a project has no
secret, ignored input or external dependency. No global Mac
`~/.gradle/gradle.properties` or `~/.m2/settings.xml` existed during inspection.
Selected candidate root `.gitattributes` contained no LFS filter; a complete
submodule/LFS audit remains a per-project transfer step.

## Tools and application differences

| Tool | Mac observation | VM116 read-only observation |
|---|---|---|
| Git / rsync | Git 2.55.0 | Git 2.47.3; rsync available |
| Node / npm | 26.9.0 / 11.19.1 | 24.22.3 / 11.19.1 |
| Bun / pnpm | Bun 1.3.14; PATH pnpm 11.25.0, unlike ff's pin | Neither available in inspected PATH |
| Python / uv | Default Python 3.14.7; uv 0.11.29 | Python 3.13.5; uv and pip3 absent from inspected PATH |
| Java | Temurin 21.0.11 installed in user Java directory | Java/Javac 21.0.13.1; use project Gradle wrapper, global Gradle absent |
| VS Code / Cursor | 1.149.0 / 3.22.12 | VS Code installed and UI accepted separately; Cursor not inventoried on VM |
| Codex CLI | 0.143.0 | 0.171.0; managed daemon revision is separate |
| Rust / CMake / Go | Rust/Cargo 1.98.1, CMake 4.3.4; Go absent from PATH | CMake absent; Rust/Go were not checked in this VM pass |
| Docker / gh / Git LFS | Docker CLI 29.6.1; gh 2.96.0; daemon/LFS not established here | Initially absent; Docker/CLI 26.1.5 and Compose 2.26.1 subsequently installed for Skill Circuits, currently root-operated; gh/git-lfs remain absent |
| Search utilities | Not refreshed on Mac | Initially absent; subsequently verified packages: ripgrep **14.1.1-1+b4**, jq **1.7.1-6+deb13u4** (`jq --version` prints `jq-1.7`) |
| Build utilities | Not refreshed on Mac | `make`, `gcc`, `g++`, `cc`, `ninja`, `pkg-config`, `autoconf`, `automake`, `libtool` absent from inspected PATH |

VM results used a noninteractive SSH PATH; they describe that execution context,
not every installed file. A later installation can supersede this snapshot.
The search-tool gap was repaired in this task. Missing build tools remain
configuration gaps for workflows that need them. Large language/ML,
Docker and creative toolchains require an actual selected workflow and capacity
check; availability of a package is not acceptance of its workflow.

Mac applications include VS Code, Cursor, Antigravity, ChatGPT, Claude, Chrome,
Firefox, Brave, Safari, Obsidian, Zotero, Blender, DaVinci Resolve, Krita, OBS,
Anaconda Navigator, Anki, TeX, Tailscale, Proton apps, and several terminal apps
(cmux, iTerm, kitty). Installed-app presence alone does not measure frequency of
use or signed-in state. The Tailscale app existed without a CLI in PATH; the
chosen away-access route is documented in the main acceptance record.

SquirrelVoice/SquirrelTranslate depend on macOS, AppKit/native speech/dictionary,
Squirrel/Rime and Xcode; their Linux parity is **unsupported**. Mac-specific
Raycast/AeroSpace/Karabiner/Safari/native automation behavior is also not supplied
by Debian. Blender/Resolve/ML workflows have no demonstrated VM runtime, GPU,
resource or integration parity. No silent replacement is implied.

Mac VS Code extension metadata listed **21** identifiers: `deerawan.vscode-dash`,
`ms-toolsai.jupyter-keymap`, `ms-toolsai.vscode-jupyter-slideshow`,
`ms-toolsai.vscode-jupyter-cell-tags`, `ms-toolsai.jupyter`,
`ms-toolsai.jupyter-renderers`, `mechatroner.rainbow-csv`,
`ms-vsliveshare.vsliveshare`, `tecosaur.latex-utilities`, `tomoki1207.pdf`,
`ms-python.debugpy`, `mblode.zotero`, `ms-python.vscode-pylance`, `google.colab`,
`ms-python.python`, `ms-azuretools.vscode-containers`,
`ms-python.vscode-python-envs`, `ms-vscode-remote.remote-containers`,
`james-yu.latex-workshop`, `shd101wyy.markdown-preview-enhanced`,
`svelte.svelte-vscode`. This list is inventory, not evidence that these extensions
or their external runtimes/accounts are active on VM116.

## Skills, MCP and human dependencies

The Mac has **60 personal skill directories, 389 files, 4,301,433 bytes**.
Most absolute Mac path references were provenance in `SOURCE.md`; actual runtime
paths still need review. The main acceptance record identifies the selected
portable release already installed. Do not copy the whole `.codex` directory:
authentication, browser state, chat databases, locks and app-managed runtime are
different data classes. Stale homelab skill inventories remain subordinate to
repository instructions and live state.

| Integration/configuration observed on Mac | VM parity or pending decision |
|---|---|
| `node_repl`, `computer-use` | Mac ChatGPT.app/native Sky paths; not portable Linux configurations. VM-native browser tools need their own accepted route. |
| `branchline` | Homebrew Node, scoped token-file reference and service URL. Existing VM integration/worker is preserved; read-only status acceptance is recorded separately. |
| `personal-intelligence` | Mac `.venv/bin/python`, `PI_CONFIG`, Obsidian vault, Basic Memory, Sheets mirror and Firefox native capture. Requires explicit data/configuration and account setup. |
| `blender` | `uvx` launcher and Blender bridge host/port names. Application/bridge availability on VM unverified. |
| `davinci-resolve` | `npx` launcher. Resolve application, scripting integration and resources on VM unverified. |
| Cached app plugins | Canva, Figma, GitHub, Google Drive, Pages, Sites, Work Pets and artifact runtimes were present. Cache presence does not establish connected-account access or remote-host availability. |
| Browser/application accounts | User elected to leave sign-ins pending. Use supported VM sign-in flows; do not manufacture sessions by copying cookies. |
| Git authentication | Verify each selected remote and required permission separately; no blanket Mac credential transfer. Local-only/unborn repos need explicit history/source preservation. |
| Physical laptop sleep and away access | Human/off-LAN acceptance remains pending; transport disconnect results do not prove these journeys. |

Further migration should name the repository/worktree, indispensable ignored
inputs, required accounts and representative test/application journey first.
This inventory added no new repository copies, external actions or credentials.
