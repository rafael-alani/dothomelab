import assert from 'node:assert/strict';
import http from 'node:http';
import net from 'node:net';
import { once } from 'node:events';
import { test } from 'node:test';
import { createIngress } from './ingress.mjs';

const listen = async server => { server.listen(0, '127.0.0.1'); await once(server, 'listening'); return server; };
const close = server => new Promise(resolve => { server.close(resolve); server.closeAllConnections(); });

test('ingress forwards request method, path, cookie and body to its fixed upstream', async t => {
  const upstream = await listen(http.createServer((req, res) => {
    let body = ''; req.on('data', chunk => body += chunk);
    req.on('end', () => {
      res.writeHead(201, { 'Set-Cookie': 'fixture=accepted; HttpOnly' });
      res.end(JSON.stringify({ method: req.method, path: req.url, host: req.headers.host,
        protocol: req.headers['x-forwarded-proto'], cookie: req.headers.cookie, body }));
    });
  }));
  const ingress = await listen(createIngress({ hostname: '127.0.0.1', port: upstream.address().port }));
  t.after(async () => { await close(ingress); await close(upstream); });
  const response = await new Promise((resolve, reject) => {
    const req = http.request({ hostname: '127.0.0.1', port: ingress.address().port, method: 'POST', path: '/api/fixture?year=2026',
      headers: { Host: 'private-preview.example', Cookie: 'fixture=session', 'X-Forwarded-Proto': 'https' } }, res => {
      let body = ''; res.on('data', chunk => body += chunk);
      res.on('end', () => resolve({ status: res.statusCode, cookie: res.headers['set-cookie'], body: JSON.parse(body) }));
    });
    req.on('error', reject); req.end('fixture request');
  });
  assert.equal(response.status, 201);
  assert.deepEqual(response.cookie, ['fixture=accepted; HttpOnly']);
  assert.deepEqual(response.body, { method: 'POST', path: '/api/fixture?year=2026', host: 'private-preview.example', protocol: 'https', cookie: 'fixture=session', body: 'fixture request' });
});

test('ingress preserves an upgraded connection and its initial data', async t => {
  const upstream = await listen(http.createServer());
  let destination;
  upstream.on('upgrade', (req, socket, head) => {
    destination = req.url;
    socket.write('HTTP/1.1 101 Switching Protocols\r\nConnection: Upgrade\r\nUpgrade: fixture\r\n\r\n');
    if (head.length) socket.write(head);
    socket.pipe(socket);
  });
  const ingress = await listen(createIngress({ hostname: '127.0.0.1', port: upstream.address().port }));
  const socket = net.connect(ingress.address().port, '127.0.0.1');
  t.after(async () => { socket.destroy(); await close(ingress); await close(upstream); });
  await once(socket, 'connect');
  const response = new Promise((resolve, reject) => {
    let text = '';
    socket.on('error', reject);
    socket.on('data', chunk => { text += chunk; if (text.endsWith('fixture-data')) resolve(text); });
    socket.setTimeout(3000, () => { socket.destroy(); reject(new Error('Upgrade did not complete')); });
  });
  socket.write('GET /socket?fixture=1 HTTP/1.1\r\nHost: private-preview.example\r\nConnection: Upgrade\r\nUpgrade: fixture\r\n\r\nfixture-data');
  assert.match(await response, /^HTTP\/1\.1 101/);
  assert.equal(destination, '/socket?fixture=1');
  socket.destroy();
});
