#!/usr/bin/env python3
"""Operate the dedicated VM desktop. Screenshot first; act on observed controls."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile
import time


def main():
    os.umask(0o077)
    os.environ.update(DISPLAY=':1', XAUTHORITY='/workspace/config/desktop/Xauthority')
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('wait')
    commands.add_parser('screenshot')
    commands.add_parser('type', help='Type text from stdin without putting it in process arguments')
    key = commands.add_parser('key'); key.add_argument('keys', nargs='+')
    click = commands.add_parser('click'); click.add_argument('x', type=int); click.add_argument('y', type=int)
    args = parser.parse_args()
    if args.command == 'wait':
        for _ in range(100):
            if subprocess.run(['xdotool', 'getdisplaygeometry'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
                return
            time.sleep(0.1)
        raise SystemExit('Desktop did not become ready')
    if args.command == 'screenshot':
        fd, filename = tempfile.mkstemp(prefix='desktop-', suffix='.png', dir='/workspace/browser-artifacts')
        os.close(fd)
        subprocess.run(['scrot', '--overwrite', filename], check=True)
        print(filename)
    elif args.command == 'type':
        subprocess.run(['xdotool', 'type', '--clearmodifiers', '--file', '-'], check=True)
    elif args.command == 'key':
        subprocess.run(['xdotool', 'key', '--clearmodifiers', *args.keys], check=True)
    elif args.command == 'click':
        subprocess.run(['xdotool', 'mousemove', '--sync', str(args.x), str(args.y), 'click', '1'], check=True)


if __name__ == '__main__':
    main()
