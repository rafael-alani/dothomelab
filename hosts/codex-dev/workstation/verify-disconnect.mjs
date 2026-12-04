#!/usr/bin/env node
// Operator acceptance test: Node >=22, SSH alias codex-dev; consumes one agent turn.
import { spawn, execFileSync } from 'node:child_process';
import { createServer } from 'node:net';
import { once } from 'node:events';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';

process.umask(0o077);
const [action, receiptPath] = process.argv.slice(2);
if (!['start', 'read'].includes(action) || !receiptPath) {
  throw new Error('Usage: node verify-disconnect.mjs start|read /absolute/receipt.json');
}
if (action === 'start' && existsSync(receiptPath)) throw new Error('Preserve the existing receipt');
let ssh, socket, ws, receipt;
// The daemon control socket speaks WebSocket. Proxy bytes without inventing framing.
const bridge = createServer(connection => {
  socket = connection;
  bridge.close(); // Exactly one connection; never expose a persistent listener.
  ssh = spawn('ssh', ['-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10', 'codex-dev',
    '/usr/local/bin/codex app-server proxy'], { stdio: ['pipe', 'pipe', 'inherit'] });
  socket.pipe(ssh.stdin);
  ssh.stdout.pipe(socket);
  ssh.on('exit', () => socket.destroy());
  ssh.stdin.on('error', () => socket.destroy());
});
// The provider can retry an idle WebSocket after five minutes before a command starts.
const deadline = setTimeout(() => {
  try {
    if (receipt) {
      receipt.disconnected_at = Date.now() / 1000;
      receipt.disconnect_reason = 'client_timeout';
      writeFileSync(receiptPath, JSON.stringify(receipt, null, 2) + '\n');
    }
  } finally {
    console.error('Acceptance client timed out');
    cleanup();
    process.exitCode = 1;
  }
}, action === 'start' ? 420000 : 180000);
function cleanup() {
  clearTimeout(deadline);
  ws?.close();
  socket?.destroy();
  bridge.close();
  ssh?.kill(); // Transport only: never send turn/interrupt or stop the daemon.
}
let sequence = 0;
const pending = new Map();
const notifications = [];
let wake;
function receive() {
  return notifications.length ? Promise.resolve(notifications.shift()) : new Promise(resolve => { wake = resolve; });
}
function call(method, params) {
  const id = ++sequence;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });
}
try {
  bridge.listen(0, '127.0.0.1');
  await once(bridge, 'listening');
  ws = new WebSocket(`ws://127.0.0.1:${bridge.address().port}`);
  ws.addEventListener('message', event => {
    const message = JSON.parse(event.data);
    if (pending.has(message.id)) {
      const request = pending.get(message.id);
      pending.delete(message.id);
      message.error ? request.reject(new Error(JSON.stringify(message.error))) : request.resolve(message.result);
    } else if (wake) { const resolve = wake; wake = null; resolve(message); }
    else notifications.push(message);
  });
  await once(ws, 'open');
  await call('initialize', { clientInfo: { name: 'dothomelab_verifier', version: '1' }, capabilities: { experimentalApi: true } });
  ws.send(JSON.stringify({ method: 'initialized', params: {} }));
  if (action === 'read') {
    const receipt = JSON.parse(readFileSync(receiptPath));
    const { thread } = await call('thread/read', { threadId: receipt.thread, includeTurns: true });
    console.log(JSON.stringify({ thread: thread.id, status: thread.status,
      disconnected_at: receipt.disconnected_at ?? null, disconnect_reason: receipt.disconnect_reason ?? null,
      turns: thread.turns.map(t => ({
      status: t.status, error: t.error, messages: t.items.filter(i => i.type === 'agentMessage').map(i => i.text)
    })) }, null, 2));
  } else {
    const workspace = '/workspace/verification/disconnect-' + new Date().toISOString().replace(/[:.]/g, '-');
    execFileSync('ssh', ['-o', 'BatchMode=yes', 'codex-dev', 'umask 077; mkdir -p ' + workspace]);
    const { thread } = await call('thread/start', { cwd: workspace, approvalPolicy: 'on-request',
      approvalsReviewer: 'auto_review', sandbox: 'workspace-write', serviceName: 'dothomelab-workstation-acceptance' });
    const prompt = `Verify this remote workstation in this isolated directory. First run a Python shell
command which writes started.txt with time.time(), waits 20 seconds, then writes
after-disconnect.txt with time.time(). The test client will disconnect during this command;
continue normally. Then use desktop_browser MCP to open a NEW tab at https://example.com,
verify its actual title and rendered body and capture a screenshot. Do not assume it has a heading. Leave existing tabs and Firefox
untouched. Run /workspace/bin/desktop screenshot and inspect that image to establish the
visible desktop renders. Do not sign in or perform external account actions. Write result.json
in this directory with the observed title and page text, browser screenshot path, desktop screenshot path,
hostname, and completed_at from time.time(). Report any real failure; do not claim a check
without doing it. Keep browser profiles and existing tabs intact. This is the entire task.`;
    const { turn } = await call('turn/start', { threadId: thread.id, input: [{ type: 'text', text: prompt }] });
    receipt = { thread: thread.id, turn: turn.id, workspace, submitted_at: Date.now() / 1000 };
    writeFileSync(receiptPath, JSON.stringify(receipt, null, 2) + '\n', { flag: 'wx' });
    while (true) {
      const event = await receive();
      if (event.method === 'item/started' && event.params.item.type === 'commandExecution') {
        receipt.disconnected_at = Date.now() / 1000;
        receipt.disconnect_reason = 'command_started';
        writeFileSync(receiptPath, JSON.stringify(receipt, null, 2) + '\n');
        console.log(JSON.stringify(receipt, null, 2));
        break;
      }
      if (event.method === 'turn/completed') throw new Error('Turn finished before disconnect checkpoint');
    }
  }
} finally { cleanup(); }
