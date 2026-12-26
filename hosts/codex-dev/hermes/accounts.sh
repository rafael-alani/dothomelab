#!/bin/bash
# Run only from the owner's authenticated Webapp terminal.
set -euo pipefail
test -t 0 && test -t 1 && test "$(id -un)" = hermes || { echo 'Open the VM116 Hermes Webapp terminal first.'; exit 1; }
umask 077
cd /opt/data/work
export HOME=/opt/data HERMES_HOME=/opt/data
echo 'VM116 · ChatGPT and Google AI Pro'
echo 'Sign in only in the provider browser window. Never paste authorization codes into chat.'
read -rp 'Add your ChatGPT subscription to this gateway? [y/N] ' choice
if [[ "$choice" =~ ^[Yy]$ ]]; then
    hermes auth add openai-codex --type oauth || echo 'Sign-in incomplete. Retry in Settings → Providers.'
fi
read -rp 'Add your Google subscription via Antigravity? [y/N] ' choice
if [[ "$choice" =~ ^[Yy]$ ]]; then
    agy login --no-browser || echo 'Sign-in incomplete. Retry with agy login --no-browser.'
fi
echo 'Optional spare research sends a board question and evidence to the selected subscription. A job may overshoot the reserve.'
echo 'Leave off if your plan can charge for overages, uses more than one login or cannot show its usage limits.'
mkdir -p /opt/data/burn
for provider in codex gemini; do
    file="/opt/data/burn/$provider.included"
    read -rp "Allow $provider research (pre-reset, plus owner-requested sessions for Codex) with a 20% reserve, confirming one login and paid overages off? [y/N] " choice
    if [[ "$choice" =~ ^[Yy]$ ]]; then
        printf 'included-only\n' >"$file"
    else
        printf 'off\n' >"$file"
    fi
done
echo 'Use /model daily for Codex or /gemini followed by a task in chat. Track spare runs on the Research board.'
