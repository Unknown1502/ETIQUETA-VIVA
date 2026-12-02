// JavaScript injected BEFORE the page loads (main frame only). It does not change the application's behaviour except for one deliberate
// test-environment rule: fetch/XMLHttpRequest calls to *.epa.gov are refused and reported. Everything else only observes and reports to React
// Native through window.ReactNativeWebView.postMessage. It adds window.__evHarnessCensus() for the on-device IndexedDB / service-worker census.

export function buildInjected(): string {
  return String.raw`
(function () {
  if (window.__evHarnessInstalled) return;
  window.__evHarnessInstalled = true;
  function send(type, data) { try { window.ReactNativeWebView.postMessage(JSON.stringify({ type: type, t: new Date().toISOString(), data: data })); } catch (e) {} }
  function short(v) { try { var s = typeof v === 'string' ? v : JSON.stringify(v); return s.length > 400 ? s.slice(0, 400) + '...' : s; } catch (e) { return String(v); } }
  function isEpa(u) { try { var h = new URL(String(u), location.href).hostname.toLowerCase().replace(/\.$/, ''); return h === 'epa.gov' || h.endsWith('.epa.gov'); } catch (e) { return false; } }

  ['error', 'warn'].forEach(function (level) {
    var original = console[level];
    console[level] = function () { send('console.' + level, Array.prototype.map.call(arguments, short).join(' ')); return original.apply(console, arguments); };
  });
  window.addEventListener('error', function (e) { send('window.error', short(e.message) + ' @ ' + short(e.filename) + ':' + e.lineno); });
  window.addEventListener('unhandledrejection', function (e) { send('unhandledrejection', short(e.reason && e.reason.message ? e.reason.message : e.reason)); });
  document.addEventListener('securitypolicyviolation', function (e) { send('csp-violation', e.violatedDirective + ' blocked ' + short(e.blockedURI)); });

  var originalOpen = window.open;
  window.open = function (url, target) { send('window.open', 'url=' + short(url) + ' target=' + short(target)); return originalOpen.apply(window, arguments); };
  document.addEventListener('click', function (e) {
    var a = e.target && e.target.closest ? e.target.closest('a[href]') : null;
    if (a && a.target && a.target !== '_self') send('link-click', 'target=' + a.target + ' href=' + short(a.href));
  }, true);

  var originalFetch = window.fetch;
  if (originalFetch) window.fetch = function (input) {
    var url = typeof input === 'string' ? input : (input && input.url) || '';
    if (isEpa(url)) { send('epa-blocked', 'fetch ' + short(url)); return Promise.reject(new TypeError('EPA requests are blocked by the test harness')); }
    return originalFetch.apply(window, arguments);
  };
  var originalXhrOpen = window.XMLHttpRequest && window.XMLHttpRequest.prototype.open;
  if (originalXhrOpen) window.XMLHttpRequest.prototype.open = function (method, url) {
    if (isEpa(url)) { send('epa-blocked', 'xhr ' + short(url)); throw new TypeError('EPA requests are blocked by the test harness'); }
    return originalXhrOpen.apply(this, arguments);
  };

  function environment() {
    var o = { url: location.href, origin: location.origin, isSecureContext: window.isSecureContext, userAgent: navigator.userAgent,
      serviceWorkerApi: 'serviceWorker' in navigator, cacheApi: 'caches' in window, indexedDbApi: 'indexedDB' in window,
      cryptoSubtle: !!(window.crypto && window.crypto.subtle), storagePersistApi: !!(navigator.storage && navigator.storage.persist),
      language: navigator.language, onLine: navigator.onLine, innerWidth: innerWidth, innerHeight: innerHeight, devicePixelRatio: devicePixelRatio,
      orientation: (screen.orientation && screen.orientation.type) || String(window.orientation), htmlLang: document.documentElement.lang,
      standalone: (navigator.standalone === true) || (window.matchMedia && matchMedia('(display-mode: standalone)').matches) };
    return o;
  }
  window.addEventListener('DOMContentLoaded', function () { send('environment', environment()); setTimeout(function () { send('environment', environment()); }, 1500); });
  window.addEventListener('orientationchange', function () { setTimeout(function () { send('orientation', environment()); }, 300); });
  window.addEventListener('online', function () { send('network', 'online'); });
  window.addEventListener('offline', function () { send('network', 'offline'); });

  // On-device census: what is actually stored for this origin (counts only; nothing is modified).
  window.__evHarnessCensus = async function () {
    var out = { env: environment(), databases: [], stores: {}, serviceWorker: null, caches: {}, localStorageKeys: [], storage: null };
    try { out.localStorageKeys = Object.keys(localStorage); } catch (e) { out.localStorageKeys = ['(unavailable: ' + e.message + ')']; }
    try {
      var dbs = indexedDB.databases ? await indexedDB.databases() : [];
      out.databases = dbs.map(function (d) { return d.name + ' v' + d.version; });
      var name = (dbs.find(function (d) { return d.name === 'etiqueta-viva'; }) || {}).name;
      if (name) {
        var db = await new Promise(function (res, rej) { var q = indexedDB.open(name); q.onsuccess = function () { res(q.result); }; q.onerror = function () { rej(q.error); }; });
        for (var i = 0; i < db.objectStoreNames.length; i++) {
          var s = db.objectStoreNames[i];
          out.stores[s] = await new Promise(function (res) { var c = db.transaction(s).objectStore(s).count(); c.onsuccess = function () { res(c.result); }; c.onerror = function () { res('error'); }; });
        }
        db.close();
      }
    } catch (e) { out.indexedDbError = String(e && e.message ? e.message : e); }
    try {
      if ('serviceWorker' in navigator) {
        var reg = await navigator.serviceWorker.getRegistration();
        out.serviceWorker = reg ? { scope: reg.scope, active: !!reg.active, state: reg.active && reg.active.state } : 'none registered';
      } else out.serviceWorker = 'API not available';
    } catch (e) { out.serviceWorker = 'error: ' + e.message; }
    try {
      if ('caches' in window) { for (var k of await caches.keys()) out.caches[k] = (await (await caches.open(k)).keys()).length; }
    } catch (e) { out.caches = { error: e.message }; }
    try { if (navigator.storage && navigator.storage.estimate) { var est = await navigator.storage.estimate(); out.storage = { usage: est.usage, quota: est.quota }; } } catch (e) {}
    send('census', out);
  };
  window.__evHarnessClearSiteData = async function () {
    try { localStorage.clear(); sessionStorage.clear(); } catch (e) {}
    try { var dbs = indexedDB.databases ? await indexedDB.databases() : []; for (var d of dbs) indexedDB.deleteDatabase(d.name); } catch (e) {}
    try { if ('caches' in window) for (var k of await caches.keys()) await caches.delete(k); } catch (e) {}
    try { if ('serviceWorker' in navigator) for (var r of await navigator.serviceWorker.getRegistrations()) await r.unregister(); } catch (e) {}
    send('site-data-cleared', 'localStorage, sessionStorage, IndexedDB, Cache Storage and service-worker registrations of this origin');
  };
  send('injected', 'harness script installed');
})();
true;
`;
}
