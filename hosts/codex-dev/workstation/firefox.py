#!/usr/bin/env python3
"""Start the persistent Firefox profile, optionally with one development add-on."""
import os
from pathlib import Path

profile = '/workspace/browser-profiles/firefox'
selection = Path('/workspace/config/desktop/firefox-extension-project')
if selection.exists():
    project = Path(selection.read_text().strip()).resolve(strict=True)
    if not project.is_relative_to('/workspace/repos') or project.stat().st_uid != os.getuid():
        raise SystemExit('Extension project must belong to codex below /workspace/repos')
    web_ext = project / 'node_modules/web-ext/bin/web-ext.js'
    if not web_ext.is_file() or not (project / 'extension/manifest.json').is_file():
        raise SystemExit('Install the selected project dependencies and extension source first')
    os.chdir(project)
    os.execv('/usr/local/bin/node', ['node', str(web_ext), 'run', '--no-input', '--no-config-discovery',
             '--source-dir', str(project / 'extension'), '--firefox', '/usr/bin/firefox-esr',
             '--firefox-profile', profile, '--keep-profile-changes', '--no-reload',
             '--start-url', 'about:blank'])
else:
    os.execv('/usr/bin/firefox-esr', ['firefox-esr', '--no-remote', '--profile', profile, 'about:blank'])
