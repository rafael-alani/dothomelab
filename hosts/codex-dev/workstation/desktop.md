# Persistent browser work on codex-dev

For ordinary preview tests use `playwright`: each session has an isolated browser.
For signed-in websites use `desktop_browser`: it attaches to the visible Chromium
service and retains tabs and the profile when the agent disconnects. The user can
view that same desktop through the SSH viewer. Only one agent may control this
shared desktop at a time; use isolated browsers for concurrent work.

Firefox and browser-extension UI are available through `/workspace/bin/desktop`.
Run `desktop screenshot`, then inspect its returned path with the image tool.
Use `desktop click X Y`, `desktop key ctrl+l`, and `printf '%s' 'text' | desktop type`
against observed controls. Take a new screenshot after actions before deciding
what to do next. Chromium DOM tools do not control Firefox.

Ask the user to sign in or solve account challenges through the desktop viewer.
Keep passwords, cookies, browser profiles, and Codex account files out of tool
output and Git. A request to test an extension does not authorize sending LinkedIn
invitations, messages, posts, or other account changes. Test opening and cancelling
dialogs unless the user specifically authorizes an external action.

The Firefox service can load one development add-on at each startup through
Mozilla's `web-ext`, retaining the same browser profile. Its selected project
is in `/workspace/config/desktop/firefox-extension-project`. Source lives in that
project's `extension` directory. Coordinate a Firefox service restart to load
updated source; this closes its current windows. Keep the existing profile.

The two persistent profiles are private appdata under `/workspace/browser-profiles`.
Keep them intact when updating code or closing a test. Service restarts interrupt
open browser actions; coordinate with the user and active agents first. Closing
the viewer or an MCP connection leaves the desktop services running.
