import { StatusBar } from 'expo-status-bar';
import type { ComponentRef } from 'react';
import { useCallback, useMemo, useRef, useState } from 'react';
import { ActivityIndicator, Alert, Linking, Modal, Platform, Pressable, ScrollView, Share, StyleSheet, Text, View } from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import { WebView } from 'react-native-webview';
import type { ShouldStartLoadRequest, WebViewMessageEvent, WebViewNavigation, WebViewOpenWindowEvent } from 'react-native-webview/lib/WebViewTypes';
import { buildInjected } from './src/injected';
import { decideNavigation, parseTarget } from './src/policy';

// Etiqueta Viva device-test harness (QA only). It loads ONE configured URL in a WebView and reports what the page and the WebView do.
// It is not the product, it is not a PWA test (no install, no browser service-worker caching semantics) and it never decides anything about GATE-002.
// The URL comes only from EXPO_PUBLIC_TARGET_URL (inlined by Expo at bundle time); nothing is hardcoded.
const TARGET = parseTarget(process.env.EXPO_PUBLIC_TARGET_URL);
const INJECTED = buildInjected();

type WebViewHandle = ComponentRef<typeof WebView>;
interface LogEntry { readonly id: number; readonly t: string; readonly kind: string; readonly text: string }
interface Pending { readonly kind: 'external' | 'new-window'; readonly url: string; readonly reason: string; readonly epa: boolean }
interface LoadError { readonly title: string; readonly detail: string }

let sequence = 0;
const stamp = (): string => new Date().toISOString().slice(11, 23);

export default function App() {
  const webview = useRef<WebViewHandle>(null);
  const [log, setLog] = useState<readonly LogEntry[]>([]);
  const [showLog, setShowLog] = useState(false);
  const [progress, setProgress] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<LoadError | null>(null);
  const [pending, setPending] = useState<Pending | null>(null);
  const [canGoBack, setCanGoBack] = useState(false);
  const [generation, setGeneration] = useState(0);          // bumping it remounts the WebView: a guaranteed fresh load after a failure
  const current = useRef('');

  const note = useCallback((kind: string, text: string): void => {
    sequence += 1;
    setLog((previous) => [...previous.slice(-399), { id: sequence, t: stamp(), kind, text }]);
  }, []);

  const origin = TARGET.ok ? TARGET.origin : '';
  const injectedScript = useMemo(() => INJECTED, []);

  if (!TARGET.ok) {
    return (
      <SafeAreaProvider><SafeAreaView style={styles.fill}>
        <View style={styles.center}>
          <Text style={styles.h1}>Harness not configured</Text>
          <Text style={styles.body}>{TARGET.reason}</Text>
          <Text style={styles.body}>No URL is built in on purpose. Set it in qa/expo-device-harness/.env (see .env.example), then restart Expo with a cleared cache: npx expo start --clear</Text>
        </View><StatusBar style="auto" />
      </SafeAreaView></SafeAreaProvider>
    );
  }

  const onShouldStart = (request: ShouldStartLoadRequest): boolean => {
    const decision = decideNavigation(origin, request.url);
    if (decision.action === 'allow') return true;
    note('navigation-blocked', `${decision.action}: ${request.url} (${decision.reason}; top frame: ${String(request.isTopFrame)})`);
    if (request.isTopFrame) setPending({ kind: 'external', url: request.url, reason: decision.reason, epa: decision.action === 'block-epa' });
    return false;
  };

  const onOpenWindow = (event: WebViewOpenWindowEvent): void => {
    const url = event.nativeEvent.targetUrl;
    const decision = decideNavigation(origin, url);
    note('open-window', `page asked for a new window: ${url} (policy: ${decision.action}, ${decision.reason})`);
    setPending({ kind: 'new-window', url, reason: decision.reason, epa: decision.action === 'block-epa' });
  };

  const onMessage = (event: WebViewMessageEvent): void => {
    try {
      const message = JSON.parse(event.nativeEvent.data) as { type: string; data: unknown };
      const text = typeof message.data === 'string' ? message.data : JSON.stringify(message.data, null, 1);
      note(message.type, text);
    } catch { note('message', event.nativeEvent.data.slice(0, 400)); }
  };

  const onNavigation = (state: WebViewNavigation): void => {
    current.current = state.url;
    setCanGoBack(state.canGoBack);
  };

  const retry = (): void => { setError(null); setLoading(true); setProgress(0); setGeneration((value) => value + 1); note('retry', 'user pressed Retry: WebView remounted'); };
  const reload = (): void => { note('reload', 'user pressed Reload'); webview.current?.reload(); };
  const census = (): void => { note('census', 'requested'); webview.current?.injectJavaScript('window.__evHarnessCensus && window.__evHarnessCensus(); true;'); };
  const clearSiteData = (): void => {
    Alert.alert('Clear this origin\'s site data?', 'Deletes localStorage, IndexedDB, Cache Storage and service-worker registrations of the tested origin on THIS device. Test data only.', [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Clear', style: 'destructive', onPress: () => webview.current?.injectJavaScript('window.__evHarnessClearSiteData && window.__evHarnessClearSiteData(); true;') },
    ]);
  };
  const share = async (): Promise<void> => {
    const header = `Etiqueta Viva device harness log\nplatform=${Platform.OS} ${String(Platform.Version)}\ntarget=${TARGET.url}\ntime=${new Date().toISOString()}\n`;
    await Share.share({ message: header + log.map((entry) => `${entry.t} [${entry.kind}] ${entry.text}`).join('\n') });
  };

  return (
    <SafeAreaProvider>
      <SafeAreaView style={styles.fill} edges={['top', 'left', 'right', 'bottom']}>
        <View style={styles.bar}>
          <Text style={styles.host} numberOfLines={1}>{TARGET.host} · {Platform.OS} {String(Platform.Version)}</Text>
          <View style={styles.row}>
            <Button label="Back" onPress={() => webview.current?.goBack()} disabled={!canGoBack} />
            <Button label="Reload" onPress={reload} />
            <Button label="IDB census" onPress={census} />
            <Button label={`Log (${log.length})`} onPress={() => setShowLog(true)} />
            <Button label="Clear data" onPress={clearSiteData} />
          </View>
        </View>
        {!TARGET.secure && (
          <View style={[styles.banner, styles.warn]}>
            <Text style={styles.bannerText}>HTTP origin: not a secure context. The service worker, the Cache API and crypto.subtle (needed for verified downloads) are unavailable, so this run can only test layout and navigation.</Text>
          </View>
        )}
        {loading && !error && <View style={styles.progressTrack}><View style={[styles.progressFill, { width: `${Math.round(progress * 100)}%` }]} /></View>}

        <View style={styles.fill}>
          <WebView
            key={generation}
            ref={webview}
            source={{ uri: TARGET.url }}
            style={styles.fill}
            javaScriptEnabled
            domStorageEnabled
            cacheEnabled
            incognito={false}
            sharedCookiesEnabled={false}
            allowFileAccess={false}
            mixedContentMode="never"
            setSupportMultipleWindows
            javaScriptCanOpenWindowsAutomatically
            webviewDebuggingEnabled
            allowsBackForwardNavigationGestures
            allowsInlineMediaPlayback
            injectedJavaScriptBeforeContentLoaded={injectedScript}
            injectedJavaScriptBeforeContentLoadedForMainFrameOnly
            onShouldStartLoadWithRequest={onShouldStart}
            onOpenWindow={onOpenWindow}
            onMessage={onMessage}
            onNavigationStateChange={onNavigation}
            onLoadStart={() => { setLoading(true); setError(null); }}
            onLoadProgress={(event) => setProgress(event.nativeEvent.progress)}
            onLoadEnd={() => { setLoading(false); note('load-end', current.current || TARGET.url); }}
            onError={(event) => { const e = event.nativeEvent; note('load-error', `${e.code} ${e.description} (${e.url})`); setError({ title: 'The page could not be loaded', detail: `${e.description || 'network error'} (code ${String(e.code)})` }); }}
            onHttpError={(event) => { const e = event.nativeEvent; note('http-error', `${e.statusCode} ${e.url}`); if (e.url === TARGET.url || e.url === current.current) setError({ title: `The server answered ${e.statusCode}`, detail: e.url }); }}
            onRenderProcessGone={() => { note('render-process-gone', 'Android WebView renderer crashed or was killed'); setError({ title: 'The WebView renderer stopped', detail: 'Press Retry to load the page again.' }); }}
            onContentProcessDidTerminate={() => { note('content-process-terminated', 'iOS web content process terminated'); setError({ title: 'The web content process stopped', detail: 'Press Retry to load the page again.' }); }}
            onFileDownload={(event) => note('file-download', event.nativeEvent.downloadUrl)}
            renderLoading={() => <View style={styles.center}><ActivityIndicator size="large" /><Text style={styles.body}>Loading {TARGET.host} …</Text></View>}
            startInLoadingState
          />
          {error && (
            <View style={[StyleSheet.absoluteFill, styles.errorCover]}>
              <Text style={styles.h1}>{error.title}</Text>
              <Text style={styles.body}>{error.detail}</Text>
              <Text style={styles.body}>Target: {TARGET.url}</Text>
              <Text style={styles.body}>Check that the device can reach this address (same Wi-Fi, server running, no VPN or firewall in the way).</Text>
              <Button label="Retry" onPress={retry} primary />
            </View>
          )}
        </View>

        {pending && (
          <View style={[styles.banner, pending.epa ? styles.bad : styles.info]}>
            <Text style={styles.bannerText}>
              {pending.kind === 'new-window' ? 'The page asked to open a new window: ' : 'Navigation to another site was blocked: '}
              {pending.url.length > 160 ? `${pending.url.slice(0, 160)}…` : pending.url}
              {'\n'}Policy: {pending.reason}.{pending.epa ? ' EPA requests are disabled in this test.' : ''}
            </Text>
            <View style={styles.row}>
              {pending.kind === 'new-window' && !pending.epa && decideNavigation(origin, pending.url).action === 'allow' && (
                <Button label="Load in this view" onPress={() => { note('load-here', pending.url); webview.current?.injectJavaScript(`window.location.href = ${JSON.stringify(pending.url)}; true;`); setPending(null); }} />
              )}
              {!pending.epa && /^https?:/u.test(pending.url) && decideNavigation(origin, pending.url).action !== 'allow' && (
                <Button label="Open in system browser" onPress={() => { note('system-browser', pending.url); void Linking.openURL(pending.url); setPending(null); }} />
              )}
              <Button label="Dismiss" onPress={() => setPending(null)} />
            </View>
          </View>
        )}

        <Modal visible={showLog} animationType="slide" onRequestClose={() => setShowLog(false)}>
          <SafeAreaProvider><SafeAreaView style={styles.fill}>
            <View style={styles.bar}>
              <Text style={styles.h2}>Diagnostics ({log.length})</Text>
              <View style={styles.row}>
                <Button label="Share" onPress={() => void share()} />
                <Button label="Clear" onPress={() => setLog([])} />
                <Button label="Close" onPress={() => setShowLog(false)} primary />
              </View>
            </View>
            <ScrollView style={styles.fill} contentContainerStyle={styles.logBody}>
              {log.length === 0 ? <Text style={styles.body}>No events yet.</Text> : [...log].reverse().map((entry) => (
                <Text key={entry.id} style={styles.logLine} selectable>{entry.t} [{entry.kind}] {entry.text}</Text>
              ))}
            </ScrollView>
          </SafeAreaView></SafeAreaProvider>
        </Modal>
        <StatusBar style="auto" />
      </SafeAreaView>
    </SafeAreaProvider>
  );
}

function Button({ label, onPress, disabled, primary }: { readonly label: string; readonly onPress: () => void; readonly disabled?: boolean; readonly primary?: boolean }) {
  return (
    <Pressable onPress={onPress} disabled={disabled} accessibilityRole="button" accessibilityLabel={label}
      style={({ pressed }) => [styles.button, primary && styles.buttonPrimary, disabled && styles.buttonDisabled, pressed && styles.buttonPressed]}>
      <Text style={[styles.buttonText, primary && styles.buttonTextPrimary]}>{label}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  fill: { flex: 1, backgroundColor: '#ffffff' },
  center: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24, gap: 12 },
  bar: { paddingHorizontal: 8, paddingVertical: 6, backgroundColor: '#1f3d2b', gap: 6 },
  host: { color: '#ffffff', fontSize: 12 },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  button: { minHeight: 44, minWidth: 44, paddingHorizontal: 12, justifyContent: 'center', backgroundColor: '#ffffff', borderRadius: 6, borderWidth: 1, borderColor: '#9aa' },
  buttonPrimary: { backgroundColor: '#1f3d2b', borderColor: '#ffffff' },
  buttonDisabled: { opacity: 0.4 },
  buttonPressed: { opacity: 0.7 },
  buttonText: { fontSize: 14, color: '#102418' },
  buttonTextPrimary: { color: '#ffffff' },
  banner: { padding: 8, gap: 6 },
  bannerText: { fontSize: 12, color: '#111111' },
  warn: { backgroundColor: '#fff4d6' },
  info: { backgroundColor: '#eaf1fb' },
  bad: { backgroundColor: '#fde8e8' },
  progressTrack: { height: 3, backgroundColor: '#dfe7e2' },
  progressFill: { height: 3, backgroundColor: '#1f7a4d' },
  errorCover: { backgroundColor: '#ffffff', padding: 24, justifyContent: 'center', gap: 12 },
  h1: { fontSize: 20, fontWeight: '700', color: '#111111' },
  h2: { fontSize: 16, fontWeight: '700', color: '#ffffff' },
  body: { fontSize: 14, color: '#222222' },
  logBody: { padding: 8, gap: 6 },
  logLine: { fontSize: 11, color: '#111111', fontFamily: Platform.select({ ios: 'Menlo', android: 'monospace' }) },
});
