import http from 'node:http';
import net from 'node:net';
import { fileURLToPath } from 'node:url';

// Only this entry point joins the ingress bridge; the application stays internal.
export function createIngress({ hostname = 'skills', port = 8084 } = {}) {
  const server = http.createServer((req, res) => {
    const upstream = http.request({ hostname, port, method: req.method, path: req.url, headers: req.headers }, response => {
      res.writeHead(response.statusCode, response.headers);
      response.pipe(res);
    });
    upstream.on('error', () => {
      if (!res.headersSent) res.writeHead(502, { 'Content-Type': 'text/plain' });
      res.end('Preview application unavailable');
    });
    upstream.setTimeout(60000, () => upstream.destroy());
    req.on('aborted', () => upstream.destroy());
    req.pipe(upstream);
  });
  server.on('upgrade', (req, socket, head) => {
    const upstream = net.connect(port, hostname, () => {
      upstream.write(`${req.method} ${req.url} HTTP/${req.httpVersion}\r\n`);
      for (const [key, value] of Object.entries(req.headers)) upstream.write(`${key}: ${value}\r\n`);
      upstream.write('\r\n');
      if (head.length) upstream.write(head);
      socket.pipe(upstream).pipe(socket);
    });
    upstream.on('error', () => socket.destroy());
    socket.on('error', () => upstream.destroy());
    socket.on('close', () => upstream.destroy());
  });
  return server;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) createIngress().listen(8080, '0.0.0.0');
