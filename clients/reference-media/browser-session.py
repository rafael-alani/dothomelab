#!/usr/bin/env python3
"""Open the collector's private browser profile for human sign-in/renewal."""
import argparse
import fcntl
import os
import time
import subprocess
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from yaay_login import Login


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', type=Path, required=True)
    parser.add_argument('--source', choices=('instagram', 'yaay'), action='append')
    args = parser.parse_args()
    os.umask(0o077)
    args.profile.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock = (args.profile.parent / 'worker.lock').open('a')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit('Collector is currently working. Retry sign-in when it is idle.')
    with sync_playwright() as p:
        # Use Chrome's normal macOS Keychain integration, not Playwright's
        # default mock keychain/basic password store. Never export storageState.
        context = p.chromium.launch_persistent_context(str(args.profile), channel='chrome', headless=False,
            ignore_default_args=['--use-mock-keychain', '--password-store=basic'])
        login = None
        urls = {'instagram': 'https://www.instagram.com/accounts/login/'}
        for source in args.source or ('instagram', 'yaay'):
            if source == 'yaay':
                login = Login(context)
                urls['yaay'] = login.origin
            page = context.new_page()
            page.goto(urls[source], wait_until='domcontentloaded', timeout=60000)
        print('Sign in to ' + ' and '.join(args.source or ('Instagram', 'Yaay')) + ' in the collector browser; close that browser when finished.', flush=True)
        try:
            while context.pages:
                if login:
                    login.pump()
                context.pages[0].wait_for_timeout(100)
        except Exception:
            pass  # Closing the browser is the successful human handoff.
        finally:
            if login:
                login.shutdown()
                login.server_close()
            context.close()
    (args.profile.parent / 'session-renewed').touch()
    lock.close()
    subprocess.run(['launchctl', 'kickstart', f'gui/{os.getuid()}/media.rafael.reference-collector'],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('Browser closed; the automatic collector will recheck both sources.', flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print('Sign-in helper failed: ' + type(error).__name__, flush=True)
        sys.exit(1)
