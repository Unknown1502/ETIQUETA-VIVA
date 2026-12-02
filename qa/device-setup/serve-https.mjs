// Local HTTPS static server for the built Etiqueta Viva app (QA only). Serves app/dist with the same response headers as app/dist/_headers
// (the `/*` rule: CSP, nosniff, no-referrer) and a single-page-app fallback. The private key is read from OUTSIDE the repository.
//   node serve-https.mjs --host 0.0.0.0 --port 8443
// Defaults: dist = ../../app/dist, chain = ./public/ev-qa-server-chain.pem, key = %USERPROFILE%/.etiqueta-viva-qa-tls/ev-qa-server.key.pem
import { createServer } from 'node:https';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { homedir } from 'node:os';
import { dirname, extname, join, normalize, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const args = Object.fromEntries(process.argv.slice(2).reduce((out, value, index, all) => (value.startsWith('--') ? [...out, [value.slice(2), all[index + 1] ?? 'true']] : out), []));
const host = args.host ?? '0.0.0.0';
const port = Number(args.port ?? 8443);
const dist = resolve(args.dist ?? join(here, '..', '..', 'app', 'dist'));
const chain = resolve(args.chain ?? join(here, 'public', 'ev-qa-server-chain.pem'));
const keyPath = resolve(args.key ?? join(process.env.USERPROFILE ?? homedir(), '.etiqueta-viva-qa-tls', 'ev-qa-server.key.pem'));
if (keyPath.startsWith(resolve(here, '..', '..') + sep)) { console.error('refusing to read a private key from inside the repository'); process.exit(2); }
for (const [label, path] of [['dist', join(dist, 'index.html')], ['server chain', chain], ['private key', keyPath]]) {
  if (!existsSync(path)) { console.error(`missing ${label}: ${path}`); process.exit(2); }
}
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.json': 'application/json', '.webmanifest': 'application/manifest+json',
  '.svg': 'image/svg+xml', '.png': 'image/png', '.pdf': 'application/pdf', '.map': 'application/json', '.txt': 'text/plain; charset=utf-8' };

// The `/*` block of dist/_headers, the production header file; the page therefore runs under the production CSP.
const headerFile = join(dist, '_headers');
const staticHeaders = {};
if (existsSync(headerFile)) {
  let inRule = false;
  for (const line of readFileSync(headerFile, 'utf8').split(/\r?\n/u)) {
    if (line.trim() === '' || line.trim().startsWith('#')) continue;
    if (!/^\s/u.test(line)) { inRule = line.trim() === '/*'; continue; }
    if (inRule) { const at = line.indexOf(':'); staticHeaders[line.slice(0, at).trim()] = line.slice(at + 1).trim(); }
  }
}

const server = createServer({ key: readFileSync(keyPath), cert: readFileSync(chain) }, (req, res) => {
  const path = decodeURIComponent((req.url ?? '/').split('?')[0]);
  const file = normalize(join(dist, path));
  const inside = (file === dist || file.startsWith(dist + sep)) && existsSync(file) && statSync(file).isFile();
  const served = inside ? file : join(dist, 'index.html');                 // unknown paths return the HTML shell, as a single-page-app host does
  const body = readFileSync(served);
  res.writeHead(200, { 'content-type': MIME[extname(served)] ?? 'application/octet-stream', 'content-length': body.length, 'cache-control': 'no-cache', ...staticHeaders });
  res.end(req.method === 'HEAD' ? undefined : body);
  console.log(`${new Date().toISOString().slice(11, 23)} ${req.socket.remoteAddress} ${req.method} ${path} -> ${inside ? 200 : '200 (shell fallback)'}`);
});
server.on('tlsClientError', (error, socket) => console.log(`${new Date().toISOString().slice(11, 23)} TLS handshake failed from ${socket.remoteAddress}: ${error.message}`));
server.listen(port, host, () => console.log(`HTTPS ${host}:${port} serving ${dist}\nchain ${chain}\nheaders from _headers: ${Object.keys(staticHeaders).join(', ') || '(none)'}\nStop with Ctrl+C.`));
