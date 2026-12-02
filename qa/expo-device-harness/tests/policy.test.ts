import assert from 'node:assert/strict';
import { test } from 'node:test';
import vm from 'node:vm';
import { buildInjected } from '../src/injected.ts';
import { decideNavigation, isEpaHost, parseTarget } from '../src/policy.ts';

const ORIGIN = 'http://192.168.1.50:4173';

test('parseTarget refuses a missing, malformed, non-http or EPA URL and never invents one', () => {
  for (const raw of [undefined, '', '   ', 'not a url', 'ftp://host/', 'javascript:alert(1)', 'https://www3.epa.gov/pesticides/', 'https://EPA.gov']) assert.equal(parseTarget(raw).ok, false, String(raw));
});

test('parseTarget accepts http and https and reports whether the origin is secure', () => {
  const http = parseTarget('http://192.168.1.50:4173/');
  assert.deepEqual(http.ok && [http.origin, http.secure], [ORIGIN, false]);
  const https = parseTarget(' https://example.org/etiqueta-viva/ ');
  assert.deepEqual(https.ok && [https.origin, https.secure], ['https://example.org', true]);
});

test('EPA host detection covers subdomains and trailing dots, not look-alikes', () => {
  assert.equal(isEpaHost('www3.epa.gov'), true);
  assert.equal(isEpaHost('EPA.GOV.'), true);
  assert.equal(isEpaHost('notepa.gov'), false);
  assert.equal(isEpaHost('epa.gov.example.org'), false);
});

test('decideNavigation allows only the configured origin and its own blob: URLs', () => {
  assert.equal(decideNavigation(ORIGIN, `${ORIGIN}/#/r/87290-35/x`).action, 'allow');
  assert.equal(decideNavigation(ORIGIN, 'about:blank').action, 'allow');
  assert.equal(decideNavigation(ORIGIN, `blob:${ORIGIN}/0b2a9c0e-1111-2222-3333-444455556666`).action, 'allow');
  assert.equal(decideNavigation(ORIGIN, 'blob:https://evil.example/abc').action, 'block-external');
  assert.equal(decideNavigation(ORIGIN, 'http://192.168.1.50:9999/').action, 'block-external');       // another port is another origin
  assert.equal(decideNavigation(ORIGIN, 'https://example.org/').action, 'block-external');
});

test('decideNavigation blocks EPA hosts and non-web schemes without opening anything', () => {
  assert.equal(decideNavigation(ORIGIN, 'https://www3.epa.gov/pesticides/chem_search/ppls/061842-00055-20250729.pdf').action, 'block-epa');
  for (const url of ['tel:+15555550100', 'mailto:a@b.c', 'intent://x#Intent;end', 'javascript:alert(1)', 'data:text/html,<p>x</p>', 'file:///etc/passwd', 'garbage']) assert.equal(decideNavigation(ORIGIN, url).action, 'block-invalid', url);
});

test('the injected script is valid JavaScript, installs once, reports, and refuses EPA fetch and XHR while passing other requests through', async () => {
  const sent: { type: string; data: unknown }[] = [];
  const calls: string[] = [];
  const listeners: Record<string, (() => void)[]> = {};
  const sandbox: Record<string, unknown> = {
    console: { error() {}, warn() {} }, URL, JSON, Promise, TypeError, Object, Array, String, Date, Error,
    location: { href: `${ORIGIN}/`, origin: ORIGIN },
    navigator: { userAgent: 'test', language: 'es', onLine: true, serviceWorker: {}, storage: {} },
    document: { documentElement: { lang: 'es' }, addEventListener() {} },
    screen: { orientation: { type: 'portrait-primary' } }, innerWidth: 390, innerHeight: 844, devicePixelRatio: 3, indexedDB: {}, localStorage: {}, sessionStorage: {},
    addEventListener(name: string, fn: () => void) { (listeners[name] ??= []).push(fn); },
    isSecureContext: false, crypto: {}, caches: {}, matchMedia: () => ({ matches: false }),
    ReactNativeWebView: { postMessage: (raw: string) => sent.push(JSON.parse(raw)) },
    fetch: async (input: string) => { calls.push(String(input)); return 'real-response'; },
    open: () => null,
    XMLHttpRequest: Object.assign(function XMLHttpRequestStub() {}, { prototype: { open(_m: string, url: string) { calls.push(`xhr ${url}`); } } }),
  };
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(buildInjected(), sandbox);
  vm.runInContext(buildInjected(), sandbox);                                          // second run must be a no-op
  assert.equal(sent.filter((m) => m.type === 'injected').length, 1);
  const fetch = sandbox.fetch as (u: string) => Promise<unknown>;
  await assert.rejects(() => fetch('https://www3.epa.gov/x.pdf'), /EPA requests are blocked/u);
  assert.equal(await fetch(`${ORIGIN}/data/index.json`), 'real-response');
  assert.deepEqual(calls, [`${ORIGIN}/data/index.json`]);                              // the EPA call never reached the real fetch
  const proto = (sandbox.XMLHttpRequest as { prototype: { open: (m: string, u: string) => void } }).prototype;
  assert.throws(() => proto.open('GET', 'https://epa.gov/a'), /EPA requests are blocked/u);
  proto.open('GET', `${ORIGIN}/x`);
  assert.ok(calls.includes(`xhr ${ORIGIN}/x`));
  assert.equal(sent.filter((m) => m.type === 'epa-blocked').length, 2);
  assert.equal(typeof sandbox.__evHarnessCensus, 'function');
});
