#!/usr/bin/env python3
"""Install VM116's private persistent desktop as its development account."""
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

WORKSPACE = Path('/workspace')
POINTER = 'For signed-in browser or Firefox extension work, read /workspace/config/desktop.md.'
OPENBOX_NS = 'http://openbox.org/3.4/rc'
APPS = (
    ('terminal', 'VM116 Terminal', '/usr/share/pixmaps/xterm-color_48x48.xpm'),
    ('files', 'VM116 Files', '/usr/share/icons/hicolor/48x48/apps/org.xfce.thunar.png'),
    ('editor', 'VM116 VS Code', '/usr/share/code/resources/app/resources/linux/code.png'),
    ('text-editor', 'VM116 Text Editor', 'accessories-text-editor'),
    ('chromium', 'VM116 Chromium', 'chromium'),
    ('firefox', 'VM116 Firefox', 'firefox-esr'),
    ('codex', 'VM116 Codex', 'chatgpt'),
)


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


def desktop_controls(source, home, defaults=Path('/etc/xdg/openbox/rc.xml')):
    """Keep user preferences, adding only unclaimed workstation shortcuts."""
    directory = WORKSPACE / 'config/desktop'
    target = directory / 'openbox.xml'
    original = home / '.config/openbox/rc.xml'
    existing = target if target.exists() else original if original.exists() else defaults
    tree = ET.fromstring(existing.read_text(), parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
    tag = lambda name: f'{{{OPENBOX_NS}}}{name}'
    ET.register_namespace('', OPENBOX_NS)
    menus = tree.find(tag('menu'))
    if menus is None:
        menus = ET.SubElement(tree, tag('menu'))
    menu_path = str(directory / 'workstation-menu.xml')
    if not any(item.text == menu_path for item in menus.findall(tag('file'))):
        ET.SubElement(menus, tag('file')).text = menu_path
    keyboard = tree.find(tag('keyboard'))
    if keyboard is None:
        keyboard = ET.SubElement(tree, tag('keyboard'))
    for key, app in (('C-A-t', 'terminal'), ('C-A-e', 'editor'), ('W-e', 'files'), ('C-A-space', None)):
        if any(binding.get('key', '').lower() == key.lower() for binding in keyboard.findall(tag('keybind'))):
            continue
        binding = ET.SubElement(keyboard, tag('keybind'), key=key)
        action = ET.SubElement(binding, tag('action'), name='Execute' if app else 'ShowMenu')
        ET.SubElement(action, tag('command') if app else tag('menu')).text = (
            f'/workspace/bin/workstation {app}' if app else 'vm116-menu')
    if not original.exists() and not target.exists():
        # A fresh desktop gets the useful menu on right-click; retain a user's bindings.
        for context in tree.findall(f"{tag('mouse')}/{tag('context')}[@name='Root']"):
            for action in context.findall(f"{tag('mousebind')}/{tag('action')}[@name='ShowMenu']/{tag('menu')}"):
                if action.text == 'root-menu':
                    action.text = 'vm116-menu'
    write(target, ET.tostring(tree, encoding='unicode') + '\n')
    menu = directory / 'workstation-menu.xml'
    if not menu.exists():
        write(menu, (source / 'workstation-menu.xml').read_text())
    panel = directory / 'tint2.conf'
    if not panel.exists():
        write(panel, (source / 'tint2.conf').read_text())
    for app, name, icon in APPS:
        write(directory / 'applications' / f'{app}.desktop', f'''[Desktop Entry]
Type=Application
Name={name}
Comment=Open on codex-dev (VM116)
Exec=/workspace/bin/workstation {app}
Icon={icon}
Terminal=false
''')
    write(WORKSPACE / 'bin/workstation', (source / 'launch.py').read_text(), 0o700)
    write(WORKSPACE / 'bin/code', (source / 'editor.sh').read_text(), 0o700)
    settings = WORKSPACE / 'editor/vscode/data/User/settings.json'
    if not settings.exists():
        write(settings, '''{
  "window.title": "VM116 · ${dirty}${activeEditorShort}${separator}${rootName}${separator}${appName}",
  "window.restoreWindows": "all"
}
''')


def persistent_gradle(home):
    target = WORKSPACE / 'cache/gradle'
    link = home / '.gradle'
    if link.is_symlink() and link.resolve() == target.resolve():
        return
    if link.exists() or link.is_symlink():
        raise RuntimeError(f'Preserve existing Gradle state; inspect before linking: {link}')
    link.symlink_to(target, target_is_directory=True)


def svelte_support():
    """Install the first-cohort language support; leave any user-selected version alone."""
    code = '/usr/local/bin/code'
    extension = 'svelte.svelte-vscode'
    expected = extension + '@110.3.4'
    listing = [code, '--list-extensions', '--show-versions']
    installed = subprocess.check_output(listing, text=True, timeout=30).splitlines()
    existing = next((line.strip() for line in installed
                     if line.strip().partition('@')[0].lower() == extension), None)
    if existing:
        print(f'Preserving installed {existing}; this installer does not update extensions.')
        return existing
    subprocess.run([code, '--install-extension', expected], check=True,
                   stdin=subprocess.DEVNULL, timeout=180)
    installed = subprocess.check_output(listing, text=True, timeout=30).splitlines()
    if expected not in [line.strip().lower() for line in installed]:
        raise RuntimeError(f'VS Code did not report {expected}; inspect the retained extension state')
    return expected


def install(source):
    if os.getuid() != 1000 or not os.path.ismount(WORKSPACE):
        raise RuntimeError('Run as codex with the canonical /workspace mount present')
    for binary in ('Xtigervnc', 'openbox', 'websockify', 'firefox-esr', 'chromium', 'xdotool',
                   'scrot', 'xauth', 'chatgpt', 'xterm', 'tint2', 'thunar', 'mousepad', 'code'):
        if not shutil.which(binary):
            raise RuntimeError(f'Missing desktop package: {binary}')
    os.umask(0o077)
    if subprocess.run(['/usr/local/bin/codex', 'app-server', 'daemon', 'version'],
                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
        subprocess.run(['/usr/local/bin/codex', 'app-server', 'daemon', 'bootstrap'], check=True)
    for name in ('config/desktop', 'browser-profiles/chromium', 'browser-profiles/firefox', 'browser-artifacts',
                 'desktop-app/config', 'desktop-app/data', 'desktop-user/config', 'desktop-user/data',
                 'desktop-user/state', 'editor/vscode/data', 'editor/vscode/extensions', 'cache/gradle'):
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
    desktop_controls(source, Path.home())
    persistent_gradle(Path.home())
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
    svelte_support()
    print('Installed persistent desktop and browser MCP; existing profiles and agent state retained.')


if __name__ == '__main__':
    install(Path(__file__).resolve().parent)
