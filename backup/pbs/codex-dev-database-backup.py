#!/usr/bin/env python3
"""PVE pre-snapshot hook for the explicitly enrolled VM116 development database."""
import json
from pathlib import Path
import subprocess
import sys

HELPER = '/usr/local/lib/codex-dev/skill-circuits-backup.py'


def main():
    if not Path('/etc/pve/qemu-server/116.conf').is_file():
        print('VM116 is not provisioned; retained workspace files remain in the normal appdata scope.')
        return
    if subprocess.check_output(['qm', 'status', '116'], text=True).strip() != 'status: running':
        print('VM116 is stopped; canonical cold workspace and previous logical dumps remain in scope.')
        return
    response = json.loads(subprocess.check_output(
        ['qm', 'guest', 'exec', '116', '--timeout', '900', '--', 'python3', '-I', HELPER, 'backup', '--scheduled'],
        text=True, timeout=930))
    if response.get('exited') != 1 or response.get('exitcode') != 0:
        raise RuntimeError('VM116 logical backup did not complete successfully; retain previous dump and inspect privately')
    # Never relay arbitrary guest stdout/stderr into the fleet backup journal.
    print('VM116 development-database backup hook completed; private receipt retained on the VM.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        print('VM116 backup hook failed; inspect the guest helper privately.', file=sys.stderr)
        raise SystemExit(1)
