// Pure navigation policy for the Etiqueta Viva device harness. No React Native imports, so it can be unit-tested with plain Node.
// Rules: the harness loads ONE configured origin. Same-origin pages (and blob: URLs minted by that origin, e.g. the derived PDF) are allowed;
// every other destination is blocked and only reported, so the WebView never navigates to an unrelated domain by itself. EPA hosts are
// blocked outright (the test environment must not depend on live EPA requests).

export type Decision =
  | { readonly action: 'allow'; readonly reason: string }
  | { readonly action: 'block-epa'; readonly reason: string }
  | { readonly action: 'block-external'; readonly reason: string }
  | { readonly action: 'block-invalid'; readonly reason: string };

export type Target =
  | { readonly ok: true; readonly url: string; readonly origin: string; readonly host: string; readonly secure: boolean }
  | { readonly ok: false; readonly reason: string };

export function parseTarget(raw: string | undefined): Target {
  const value = (raw ?? '').trim();
  if (value === '') return { ok: false, reason: 'EXPO_PUBLIC_TARGET_URL is not set. Copy .env.example to .env and set it to the Etiqueta Viva URL you want to test.' };
  let url: URL;
  try { url = new URL(value); } catch { return { ok: false, reason: `EXPO_PUBLIC_TARGET_URL is not a valid URL: ${value}` }; }
  if (url.protocol !== 'http:' && url.protocol !== 'https:') return { ok: false, reason: `EXPO_PUBLIC_TARGET_URL must start with http:// or https:// (got ${url.protocol}).` };
  if (isEpaHost(url.hostname)) return { ok: false, reason: 'EXPO_PUBLIC_TARGET_URL points at an EPA host; the harness must test the Etiqueta Viva application, not EPA.' };
  return { ok: true, url: url.href, origin: url.origin, host: url.host, secure: url.protocol === 'https:' };
}

export function isEpaHost(hostname: string): boolean {
  const host = hostname.toLowerCase().replace(/\.$/u, '');
  return host === 'epa.gov' || host.endsWith('.epa.gov');
}

export function decideNavigation(targetOrigin: string, rawUrl: string): Decision {
  if (rawUrl === 'about:blank') return { action: 'allow', reason: 'initial blank document' };
  let url: URL;
  try { url = new URL(rawUrl); } catch { return { action: 'block-invalid', reason: 'not a parseable URL' }; }
  if (url.protocol === 'blob:') {
    const inner = rawUrl.slice('blob:'.length);
    let origin = '';
    try { origin = new URL(inner).origin; } catch { return { action: 'block-invalid', reason: 'blob: URL without an origin' }; }
    return origin === targetOrigin ? { action: 'allow', reason: 'blob: URL created by the application origin' } : { action: 'block-external', reason: `blob: URL of another origin (${origin})` };
  }
  if (url.protocol !== 'http:' && url.protocol !== 'https:') return { action: 'block-invalid', reason: `scheme ${url.protocol} is not allowed` };
  if (isEpaHost(url.hostname)) return { action: 'block-epa', reason: 'EPA hosts are blocked in the test environment' };
  if (url.origin === targetOrigin) return { action: 'allow', reason: 'same origin as the configured application' };
  return { action: 'block-external', reason: `different origin (${url.origin})` };
}
