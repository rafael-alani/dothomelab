# dothomelab

Git-managed configuration and recovery for Rafael's Proxmox homelab: media,
books, music, photos, documents, home automation, private tools, and staging.
The repository declares six LXCs and HAOS VM104 on PVE node `afa`; VM101 is
unmanaged. Start with the [user manual](USER_DOC.md) to use the services, or
the [documentation map](docs/README.md) to work on the homelab.

## Back up before migration

Recovery needs this repository, production `/root/.env`, current
`/srv/appdata/docker`, and `/vault/shared`. Appdata includes application
databases, native identities, and the HAOS recovery image. Keep the PBS
encryption key off-host. The encrypted daily appdata backup **excludes shared
media**; the scoped Proton path is not protection until authenticated and
restore-tested. See [backup coverage and recovery](docs/operations.md#backup-and-recovery)
before changing durable data.

## Bootup / restore

After providing clean PVE 9, importable `vault`, the recovery inputs, declared
hardware, and the unchanged router:

```bash
git clone --branch codex/agent-workstation \
  https://github.com/rafael-alani/dothomelab.git /root/dothomelab
cd /root/dothomelab
./bootstrap.sh --dry-run
./bootstrap.sh
```

Run these on PVE. Read the [rebuild contract](docs/rebuild.md) for prerequisites,
`--appdata-source`, `--restore-latest`, staging-only deployment, and failure
behavior. A destructive clean-host rebuild has not been demonstrated.
The retained review branch includes the November 5 maintenance baseline and the
November 20 Branchline configuration and December 3 independent Codex workstation;
default `main` does not contain this
recovery baseline. See the [maintenance recovery gaps](docs/evidence/2026-11-05-maintenance.md#reproducibility-and-update-limits)
and [Branchline acceptance limits](docs/evidence/2026-11-20-branchline-capacity-cleanup.md)
before running bootstrap.

| I want to… | Start here |
|---|---|
| Use a service or understand what is available | [User manual](USER_DOC.md) |
| See what is verified and what remains unfinished | [Dated status](docs/status.md) |
| Understand placement, storage, and boundaries | [Architecture](docs/architecture.md) |
| Deploy, diagnose, update, or recover | [Operations](docs/operations.md) |
| Make and validate a change | [Contributing](CONTRIBUTING.md), [development](docs/development.md) |
| Find a service runbook or historical evidence | [Documentation map](docs/README.md) |
