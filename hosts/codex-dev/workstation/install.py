#!/usr/bin/env python3
"""Install VM116's private persistent desktop as its development account."""
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile

WORKSPACE = Path('/workspace')
POINTER = 'For signed-in browser or Firefox extension work, read /workspace/config/desktop.md.'


def write(target, content, mode=0o600):
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if target.is_symlink() or (target.exists() and (not target.is_file() or target.stat().st_uid != os.getuid())):
        raise RuntimeError(f'Preserve unexpected destination: {target}')
    if target.exists() and target.read_text() != content:
        fd, backup = tempfile.mkstemp(prefix=target.name + '.before-', dir=WORKSPACE / 'config/desktop')
        with os.fdopen(fd, 'wb') as stream:
            stream.write(target.read_bytes())
    fd, temporary = tempfile.mkstemp(prefix='.' + target.name, dir=target.parent)
    with os.fdopen(fd, 'w') as stream:
        os.fchmod(stream.fileno(), mode)
        stream.write(content)
    os.replace(temporary, target)


def install(source):
    if os.getuid() != 1000 or not os.path.ismount(WORKSPACE):
        raise RuntimeError('Run as codex with the canonical /workspace mount present')
    for binary in ('Xtigervnc', 'openbox', 'websockify', 'firefox-esr', 'chromium', 'xdotool', 'scrot', 'xauth', 'chatgpt'):
        if not shutil.which(binary):
            raise RuntimeError(f'Missing desktop package: {binary}')
    os.umask(0o077)
    if subprocess.run(['/usr/local/bin/codex', 'app-server', 'daemon', 'version'],
                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
        subprocess.run(['/usr/local/bin/codex', 'app-server', 'daemon', 'bootstrap'], check=True)
    for name in ('config/desktop', 'browser-profiles/chromium', 'browser-profiles/firefox', 'browser-artifacts',
                 'desktop-app/config', 'desktop-app/data'):
        directory = WORKSPACE / name
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        if directory.is_symlink() or directory.stat().st_uid != os.getuid():
            raise RuntimeError(f'Preserve unexpected directory: {directory}')
    authority = WORKSPACE / 'config/desktop/Xauthority'
    if not authority.exists():
        authority.touch(mode=0o600)
        subprocess.run(['xauth', '-f', str(authority), 'source', '-'],
                       input=f'add :1 . {secrets.token_hex(16)}\n', text=True, check=True)
    write(WORKSPACE / 'bin/desktop', (source / 'desktop.py').read_text(), 0o700)
    write(WORKSPACE / 'bin/desktop-firefox', (source / 'firefox.py').read_text(), 0o700)
    write(WORKSPACE / 'config/desktop.md', (source / 'desktop.md').read_text())
    units = Path.home() / '.config/systemd/user'
    for unit in source.glob('*.service'):
        write(units / unit.name, unit.read_text())
    # Attach to the independently managed browser; ending MCP leaves its tabs alive.
    import json
    servers = json.loads(subprocess.check_output(['/usr/local/bin/codex', 'mcp', 'list', '--json'], text=True))
    existing = next((s for s in servers if s['name'] == 'desktop_browser'), None)
    launcher = WORKSPACE / 'bin/codex-desktop-browser'
    if existing and existing['transport'].get('command') != str(launcher):
        raise RuntimeError('Preserve the unrelated desktop_browser MCP entry')
    import re
    accepted = re.search(r'/workspace/tools/playwright-mcp/[0-9a-f]{16}/node_modules/@playwright/mcp/cli\.js',
                         (WORKSPACE / 'bin/codex-browser').read_text())
    if not accepted or not Path(accepted[0]).is_file():
        raise RuntimeError('Install the accepted isolated Playwright integration first')
    write(launcher, f'''#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
artifacts=$(mktemp -d /workspace/browser-artifacts/desktop-XXXXXXXX)
exec /usr/local/bin/node {accepted[0]} --cdp-endpoint http://127.0.0.1:9222 --caps vision --output-dir "$artifacts"
''', 0o700)
    if not existing:
        config = Path.home() / '.codex/config.toml'
        if config.exists():
            fd, backup = tempfile.mkstemp(prefix='codex-config.before-', dir=WORKSPACE / 'config/desktop')
            with os.fdopen(fd, 'wb') as stream:
                stream.write(config.read_bytes())
        subprocess.run(['/usr/local/bin/codex', 'mcp', 'add', 'desktop_browser', '--', str(launcher)], check=True)
    instructions = Path.home() / '.codex/AGENTS.md'
    content = instructions.read_text() if instructions.exists() else ''
    if POINTER not in content.splitlines():
        write(instructions, content.rstrip() + '\n' + POINTER + '\n')
    subprocess.run(['systemctl', '--user', 'daemon-reload'], check=True)
    services = [p.name for p in source.glob('*.service')]
    subprocess.run(['systemctl', '--user', 'enable', '--now', *services], check=True)
    print('Installed persistent desktop and browser MCP; existing profiles and agent state retained.')


if __name__ == '__main__':
    install(Path(__file__).resolve().parent)
