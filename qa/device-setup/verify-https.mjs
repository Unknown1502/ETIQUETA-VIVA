// PC-side verification of the HTTPS test setup: connects with ONLY the temporary test CA as the trust anchor and checks the TLS chain, the
// Subject Alternative Name, the headers and the application shell. Run it while serve-https.mjs is running.
//   node verify-https.mjs --ip 172.20.10.12 --port 8443
import { request } from 'node:https';
import { readFileSync } from 'node:fs';
import { checkServerIdentity } from 'node:tls';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const args = Object.fromEntries(process.argv.slice(2).reduce((out, value, index, all) => (value.startsWith('--') ? [...out, [value.slice(2), all[index + 1] ?? 'true']] : out), []));
const ip = args.ip; const port = Number(args.port ?? 8443);
if (!ip) { console.error('--ip is required'); process.exit(2); }
const ca = readFileSync(join(here, 'public', 'ev-qa-test-ca.pem'));
const get = (path) => new Promise((resolve, reject) => {
  const req = request({ host: ip, port, path, ca, servername: undefined, checkServerIdentity: (host, cert) => checkServerIdentity(host, cert) }, (res) => {
    const tls = { cert: res.socket.getPeerCertificate(), authorized: res.socket.authorized, protocol: res.socket.getProtocol() };   // read before the socket is released
    const chunks = []; res.on('data', (c) => chunks.push(c)); res.on('end', () => resolve({ status: res.statusCode, headers: res.headers, body: Buffer.concat(chunks), ...tls }));
  });
  req.on('error', reject); req.end();
});
const results = [];
const check = (name, ok, detail) => { results.push({ name, ok: Boolean(ok), detail }); console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${ok || detail === undefined ? '' : `  -> ${JSON.stringify(detail)}`}`); };
const home = await get('/');
check('TLS handshake succeeds with only the temporary CA trusted', home.authorized === true, home.authorized);
check('TLS protocol is 1.2 or 1.3', ['TLSv1.2', 'TLSv1.3'].includes(home.protocol), home.protocol);
check('server certificate SAN contains the LAN IP address', String(home.cert.subjectaltname ?? '').includes(`IP Address:${ip}`), home.cert.subjectaltname);
check('certificate is not a CA and is within its validity window', home.cert.ca !== true && new Date(home.cert.valid_to) > new Date() && new Date(home.cert.valid_from) <= new Date(), [home.cert.valid_from, home.cert.valid_to]);
check('GET / returns the application shell', home.status === 200 && /text\/html/u.test(home.headers['content-type'] ?? '') && home.body.toString('utf8').includes('<link rel="manifest"'), home.status);
check('production headers applied (CSP with frame-ancestors none, nosniff, no-referrer)', /frame-ancestors 'none'/u.test(home.headers['content-security-policy'] ?? '') && home.headers['x-content-type-options'] === 'nosniff' && home.headers['referrer-policy'] === 'no-referrer', home.headers['content-security-policy']);
const html = home.body.toString('utf8');
const manifestHref = /<link rel="manifest" href="([^"]+)"/u.exec(html)?.[1];
const manifest = await get(`/${manifestHref.replace(/^\.\//u, '')}`);
check('manifest is served as application/manifest+json', manifest.status === 200 && /manifest\+json/u.test(manifest.headers['content-type'] ?? ''), manifest.headers['content-type']);
const icon = await get('/icons/icon.svg');
check('icon is served as an image', icon.status === 200 && /^image\//u.test(icon.headers['content-type'] ?? ''), icon.headers['content-type']);
const sw = await get('/service-worker.js');
check('service worker script is served as JavaScript', sw.status === 200 && /javascript/u.test(sw.headers['content-type'] ?? ''), sw.headers['content-type']);
const pdf = await get('/data/labels/087290-00035-20220824-main-p01-40.pdf');
check('derived PDF is served as application/pdf (724,611 bytes)', pdf.status === 200 && /application\/pdf/u.test(pdf.headers['content-type'] ?? '') && pdf.body.length === 724611, [pdf.status, pdf.body.length]);
const failed = results.filter((r) => !r.ok);
console.log(`\n${results.length - failed.length}/${results.length} checks passed`);
process.exit(failed.length === 0 ? 0 : 1);
