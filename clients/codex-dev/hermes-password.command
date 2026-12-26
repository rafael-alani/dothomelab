#!/bin/bash
# Keep the password out of Terminal, chat, logs, process arguments and files on the Mac.
set -euo pipefail
export LC_ALL=C
/usr/bin/ssh -o BatchMode=yes -o StrictHostKeyChecking=yes root@192.168.0.250 -- 'cat /root/.config/hermes116/app-password' | /usr/bin/pbcopy
echo 'Hermes password copied. Sign in as rafael at https://hermes.rafael.media and replace the clipboard after pasting.'
