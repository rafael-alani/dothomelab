#!/usr/bin/env bash
# The normal CLI wrapper owns Electron startup; use the VM's durable profile.
set -Eeuo pipefail
unset ELECTRON_RUN_AS_NODE VSCODE_IPC_HOOK_CLI VSCODE_IPC_HOOK
export DISPLAY=:1 XAUTHORITY=/workspace/config/desktop/Xauthority
exec /usr/bin/code --ozone-platform=x11 \
  --user-data-dir=/workspace/editor/vscode/data \
  --extensions-dir=/workspace/editor/vscode/extensions "$@"
