// Serves ONE public file, the temporary test CA certificate, over plain HTTP so a phone on the same Wi-Fi can download it. Run it only while the
// device owner installs the certificate, then stop it (Ctrl+C). The certificate is public; compare its SHA-256 fingerprint with
// public/fingerprints.txt on the phone before trusting it. No other path is served and no private key is ever read.
//   node serve-ca.mjs --host 0.0.0.0 --port 8090
import { createServer } from 'node:http';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const args = Object.fromEntries(process.argv.slice(2).reduce((out, value, index, all) => (value.startsWith('--') ? [...out, [value.slice(2), all[index + 1] ?? 'true']] : out), []));
const cert = readFileSync(join(here, 'public', 'ev-qa-test-ca.crt'));
const fingerprint = createHash('sha256').update(cert).digest('hex').toUpperCase().match(/../g).join(':');
const page = `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>EV QA test CA</title><h1>Etiqueta Viva QA temporary test CA</h1>
<p>Download <a href="/ev-qa-test-ca.crt">ev-qa-test-ca.crt</a>. SHA-256 fingerprint of the file's certificate:</p><p style="word-break:break-all"><code>${fingerprint}</code></p>
<p>Compare it with the fingerprint your tester gave you before installing. Remove the profile when testing is finished.</p>`;
createServer((req, res) => {
  if (req.url === '/ev-qa-test-ca.crt') { res.writeHead(200, { 'content-type': 'application/x-x509-ca-cert', 'content-disposition': 'attachment; filename="ev-qa-test-ca.crt"', 'content-length': cert.length }); res.end(cert); }
  else if (req.url === '/' || req.url === '/index.html') { res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }); res.end(page); }
  else { res.writeHead(404); res.end('not found'); }
  console.log(`${new Date().toISOString().slice(11, 23)} ${req.socket.remoteAddress} ${req.method} ${req.url}`);
}).listen(Number(args.port ?? 8090), args.host ?? '0.0.0.0', () => console.log(`serving only /ev-qa-test-ca.crt on ${args.host ?? '0.0.0.0'}:${args.port ?? 8090}\nfingerprint ${fingerprint}\nStop with Ctrl+C when the certificate is installed.`));
