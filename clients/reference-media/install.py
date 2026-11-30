#!/usr/bin/env python3
"""Install a committed, private awake-only desktop collector release."""
import argparse
import fcntl
import json
import os
import plistlib
import shutil
import subprocess
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--vault', type=Path)
    p.add_argument('--host')
    p.add_argument('--instagram-saved-url')
    p.add_argument('--yaay-share-url', help='Existing Yaay board share link; enables partial public-profile fallback.')
    p.add_argument('--enable', action='store_true')
    a = p.parse_args()
    os.umask(0o077)
    source = Path(__file__).resolve().parent
    revision = subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip()
    dirty = subprocess.check_output(['git', '-C', str(source), 'status', '--porcelain', '--', '.'], text=True)
    if dirty:
        raise SystemExit('Commit the collector before installing its release.')
    support = Path.home() / 'Library/Application Support/dothomelab-references'
    config = support / 'config.json'
    existing = json.loads(config.read_text()) if config.exists() else {}
    a.vault = a.vault or (Path(existing['vault']) if existing.get('vault') else None)
    a.host = a.host or existing.get('host')
    a.instagram_saved_url = a.instagram_saved_url or existing.get('instagram_saved_url')
    if not all((a.vault, a.host, a.instagram_saved_url)):
        p.error('First installation requires --vault, --host and --instagram-saved-url.')
    if not (a.vault / '.obsidian').is_dir() or a.vault.is_symlink():
        raise SystemExit('Use an existing local vault.')
    support.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not (support / 'ingest-key').exists():
        raise SystemExit('Enroll the scoped ingestion key first; see the runbook.')
    # Refuse to replace a running collector; release files and launchd change
    # together while the same nonblocking lock excludes scheduled starts.
    install_lock = (support / 'worker.lock').open('a')
    try:
        fcntl.flock(install_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        install_lock.close()
        raise SystemExit('Collector is busy; retry installation when this run finishes.')
    release = support / 'releases' / revision
    release.mkdir(parents=True, exist_ok=True)
    for file in source.glob('*.py'):
        shutil.copyfile(file, release / file.name)
    shutil.copyfile(source / 'requirements.txt', release / 'requirements.txt')
    (release / 'DEPLOYED_COMMIT').write_text(revision + '\n')
    python = support / 'venv/bin/python'
    if not python.exists():
        subprocess.run(['python3', '-m', 'venv', str(support / 'venv')], check=True)
    check = 'import importlib.metadata as m; import sys; from pathlib import Path; assert all(m.version(n)==v for n,v in (line.split("==") for line in Path(sys.argv[1]).read_text().splitlines() if line and not line.startswith("#")))'
    ready = subprocess.run([str(python), '-c', check, str(release / 'requirements.txt')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if ready.returncode:
        subprocess.run([str(python), '-m', 'ensurepip', '--upgrade'], check=True, stdout=subprocess.DEVNULL)
        subprocess.run([str(python), '-m', 'pip', 'install', '--disable-pip-version-check', '-r', str(release / 'requirements.txt')], check=True, stdout=subprocess.DEVNULL)
    if config.exists():
        shutil.copyfile(config, support / ('config.before-' + revision[:12] + '.json'))
    settings = {'host': a.host, 'vault': str(a.vault.resolve()), 'instagram_saved_url': a.instagram_saved_url}
    if a.yaay_share_url or existing.get('yaay_share_url'):
        settings['yaay_share_url'] = a.yaay_share_url or existing['yaay_share_url']
    config.write_text(json.dumps(settings))
    previous_release = (support / 'DEPLOYED_COMMIT').read_text().strip() if (support / 'DEPLOYED_COMMIT').exists() else None
    if settings.get('yaay_share_url') and (settings.get('yaay_share_url') != existing.get('yaay_share_url') or previous_release != revision):
        (support / 'yaay-share-updated').touch()
    plist = Path.home() / 'Library/LaunchAgents/media.rafael.reference-collector.plist'
    plist.parent.mkdir(parents=True, exist_ok=True)
    label = 'media.rafael.reference-collector'
    service = f'gui/{os.getuid()}/{label}'
    if plist.exists():
        shutil.copyfile(plist, support / ('agent.before-' + revision[:12] + '.plist'))
    subprocess.run(['launchctl', 'bootout', service], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with plist.open('wb') as file:
        plistlib.dump({'Label': label, 'ProgramArguments': [str(python), str(release / 'worker.py'), '--support', str(support)],
                      'StartInterval': 60, 'RunAtLoad': True, 'ProcessType': 'Background', 'LimitLoadToSessionType': 'Aqua',
                      'StandardOutPath': str(support / 'worker.log'), 'StandardErrorPath': str(support / 'worker.log')}, file)
    (support / 'DEPLOYED_COMMIT').write_text(revision + '\n')
    if a.enable:
        subprocess.run(['launchctl', 'enable', service], check=True)
        subprocess.run(['launchctl', 'bootstrap', f'gui/{os.getuid()}', str(plist)], check=True)
    install_lock.close()
    print('Installed collector', revision, 'enabled' if a.enable else 'not started')


if __name__ == '__main__':
    main()
