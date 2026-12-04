#!/usr/bin/env node
// Operator acceptance test: Node >=22, SSH alias codex-dev; start/resume consumes one turn.
import { spawn, execFileSync } from 'node:child_process';
import { createServer } from 'node:net';
import { once } from 'node:events';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';

process.umask(0o077);
const [action, receiptPath] = process.argv.slice(2);
if (!['start', 'read', 'resume'].includes(action) || !receiptPath) {
  throw new Error('Usage: node verify-disconnect.mjs start|read|resume /absolute/receipt.json');
}
if (action === 'start' && existsSync(receiptPath)) throw new Error('Preserve the existing receipt');
let ssh, socket, ws, receipt, continuationReceipt;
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
    if (continuationReceipt) {
      continuationReceipt.continuation.client_timeout_at = Date.now() / 1000;
      writeFileSync(receiptPath, JSON.stringify(continuationReceipt, null, 2) + '\n');
    }
  } finally {
    console.error('Acceptance client timed out');
    cleanup();
    process.exitCode = 1;
  }
}, action === 'read' ? 180000 : 420000);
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
      continuation: receipt.continuation ?? null,
      turns: thread.turns.map(t => ({
      id: t.id, status: t.status, error: t.error, messages: t.items.filter(i => i.type === 'agentMessage').map(i => i.text)
    })) }, null, 2));
  } else if (action === 'resume') {
    const saved = JSON.parse(readFileSync(receiptPath));
    if (saved.continuation) throw new Error('Preserve the existing continuation; use read');
    const { thread } = await call('thread/read', { threadId: saved.thread, includeTurns: true });
    if (thread.turns.find(t => t.id === saved.turn)?.status !== 'completed') {
      throw new Error('The original verification turn must be completed before resuming');
    }
    if (thread.turns.some(t => t.status === 'inProgress')) throw new Error('The thread is already running');
    const resumed = await call('thread/resume', { threadId: saved.thread });
    if (resumed.thread.id !== saved.thread || resumed.cwd !== saved.workspace) {
      throw new Error('Resumed thread identity or working directory differs from the receipt');
    }
    if (resumed.thread.turns.some(t => t.status === 'inProgress')) throw new Error('The thread is already running');
    const prompt = `Continue this same verification chat. Recall the prior task objective from its
conversation history and read result.json, started.txt and after-disconnect.txt in the current
directory. Verify the current hostname and working directory with a shell command. Create only
continuation.json, using exclusive creation so any existing proof is preserved. Record
objective_from_history, hostname, cwd, prior_result_title, prior_completed_at, started_at,
after_disconnect_at and completed_at (time.time()). Report the observed results. Do not modify
the previous files, change browsers, sign in, or perform external account actions.`;
    const { turn } = await call('turn/start', { threadId: saved.thread, input: [{ type: 'text', text: prompt }] });
    continuationReceipt = { ...saved, continuation: { turn: turn.id, status: turn.status, submitted_at: Date.now() / 1000 } };
    writeFileSync(receiptPath, JSON.stringify(continuationReceipt, null, 2) + '\n');
    while (true) {
      const event = await receive();
      if (event.method !== 'turn/completed' || event.params.threadId !== saved.thread || event.params.turn.id !== turn.id) continue;
      continuationReceipt.continuation.status = event.params.turn.status;
      continuationReceipt.continuation.completed_at = Date.now() / 1000;
      writeFileSync(receiptPath, JSON.stringify(continuationReceipt, null, 2) + '\n');
      console.log(JSON.stringify(continuationReceipt, null, 2));
      if (event.params.turn.status !== 'completed') throw new Error('Continuation did not complete successfully; use read');
      break;
    }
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
