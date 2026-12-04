#!/usr/bin/env python3
"""Launch workstation apps on VM116; retain the managed browser sessions."""
import argparse
import os
import subprocess


COMMANDS = {
    'terminal': ['/usr/bin/xterm', '-title', 'VM116 | codex-dev | Terminal',
                 '-fa', 'DejaVu Sans Mono', '-fs', '12', '-sl', '10000',
                 '-e', '/bin/bash', '-l'],
    'files': ['/usr/bin/thunar', '/workspace/repos'],
    'editor': ['/workspace/bin/code', '/workspace/repos'],
    'text-editor': ['/usr/bin/mousepad'],
}
SERVICES = {
    'chromium': ('codex-chromium.service', 'chromium'),
    'firefox': ('codex-firefox.service', 'firefox'),
    'codex': ('codex-desktop-app.service', 'chatgpt|codex'),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('app', choices=(*COMMANDS, *SERVICES))
    args = parser.parse_args()
    os.umask(0o077)
    os.environ.update(DISPLAY=':1', XAUTHORITY='/workspace/config/desktop/Xauthority',
                      XDG_CONFIG_HOME='/workspace/desktop-user/config',
                      XDG_DATA_HOME='/workspace/desktop-user/data',
                      XDG_STATE_HOME='/workspace/desktop-user/state',
                      GSETTINGS_BACKEND='keyfile')
    os.chdir('/workspace/repos')
    if args.app in COMMANDS:
        command = COMMANDS[args.app]
        os.execvpe(command[0], command, os.environ)
    service, window_class = SERVICES[args.app]
    subprocess.run(['systemctl', '--user', 'start', service], check=True)
    windows = subprocess.run(['xdotool', 'search', '--onlyvisible', '--class', window_class],
                             text=True, capture_output=True)
    if windows.returncode == 0 and windows.stdout.splitlines():
        subprocess.run(['xdotool', 'windowactivate', '--sync', windows.stdout.splitlines()[-1]], check=True)


if __name__ == '__main__':
    main()
