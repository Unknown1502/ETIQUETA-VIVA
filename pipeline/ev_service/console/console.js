/* Reviewer console. All server data is inserted as text nodes (textContent), never parsed as markup. Unsafe requests carry the CSRF token. */
'use strict';
const $ = (id) => document.getElementById(id);
const state = { csrf: null, user: null, roles: [], tab: 'dashboard', label: null };

function el(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === 'class') e.className = v;
    else if (k === 'text') e.textContent = v;
    else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v);
  }
  for (const kid of kids.flat()) if (kid != null) e.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  return e;
}

async function api(method, path, body, raw) {
  const opt = { method, credentials: 'same-origin', headers: {} };
  if (method !== 'GET') opt.headers['X-CSRF-Token'] = state.csrf || '';
  if (body !== undefined) { opt.headers['Content-Type'] = 'application/json'; opt.body = JSON.stringify(body); }
  const r = await fetch(path, opt);
  if (raw && r.ok) return r;
  let data = {};
  try { data = await r.json(); } catch { /* non-JSON error body */ }
  if (!r.ok) { const e = new Error(data.error || ('HTTP ' + r.status)); e.status = r.status; e.data = data; throw e; }
  return data;
}

function say(text, bad) { const m = $('msg'); m.textContent = text || ''; m.className = bad ? 'err' : 'ok'; }
const has = (...rs) => rs.some((r) => state.roles.includes(r)); // no implicit administrator pass (D-07): the server refuses it anyway
const badge = (s) => el('span', { class: 'badge s-' + s, text: s });
async function act(fn, okMsg) { try { await fn(); say(okMsg || 'Done.'); } catch (e) { say(e.message + (e.data && e.data.problems ? ': ' + [].concat(e.data.problems).join(' | ') : ''), true); } }

function showApp(info) {
  state.csrf = info.csrf; state.user = info.username; state.roles = info.roles;
  // The dashboard is not readable by a translator-only account (docs/12 §6): start on the statements tab instead.
  if (!has('admin', 'approver', 'adjudicator', 'publisher', 'guide_reviewer', 'auditor')) state.tab = 'statements';
  $('loginView').hidden = true; $('appView').hidden = false; $('who').hidden = false;
  $('whoName').textContent = info.username + ' (' + info.roles.join(', ') + ')';
  render();
}

$('loginForm').addEventListener('submit', async (ev) => {
  ev.preventDefault();
  $('loginErr').textContent = '';
  try { showApp(await api('POST', '/api/login', { username: $('u').value, password: $('p').value })); $('p').value = ''; }
  catch (e) { $('loginErr').textContent = e.message; }
});
$('logout').addEventListener('click', async () => { await act(() => api('POST', '/api/logout')); location.reload(); });
$('tabs').addEventListener('click', (ev) => { const t = ev.target.dataset && ev.target.dataset.tab; if (t) { state.tab = t; render(); } });

async function render() {
  for (const b of $('tabs').children) b.className = b.dataset.tab === state.tab ? 'on' : '';
  const p = $('panel'); p.replaceChildren(el('p', { class: 'muted', text: 'Loading...' }));
  try { p.replaceChildren(await views[state.tab]()); } catch (e) { p.replaceChildren(el('p', { class: 'err', text: e.message })); }
}

const views = {
  async dashboard() {
    const d = await api('GET', '/api/dashboard');
    const rows = d.labels.map((l) => el('tr', {}, el('td', { text: l.labelFileId + (l.synthetic ? ' (synthetic)' : '') }), el('td', { text: l.productName }),
      ...['VERIFIED_GUIDE_EXACT', 'VERIFIED_OFFICIAL_LABEL', 'HUMAN_REVIEWED', 'PENDING_REVIEW', 'AMBIGUOUS', 'UNAVAILABLE', 'REJECTED', 'STALE_VERSION'].map((s) => el('td', { text: l.statusCounts[s] }))));
    return el('div', {},
      el('p', { text: d.note, class: 'muted' }),
      el('p', {}, 'EPA benchmark gate (G1): ', el('b', { text: String((d.g1 && d.g1.gateStatus) || 'unknown') }), ' - ', (d.g1 && d.g1.humanDependentMetrics) || ''),
      el('p', {}, 'Guide entries: ', d.guideEntries.total, ' (', Object.entries(d.guideEntries.byStatus).map(([k, v]) => k + ' ' + v).join(', '), ')'),
      el('p', {}, 'Approval queue: ', Object.entries(d.submissionQueue).map(([k, v]) => k + ' ' + v).join(', ')),
      el('p', { class: d.auditChainProblems.length ? 'err' : 'ok', text: d.auditChainProblems.length ? 'AUDIT CHAIN PROBLEMS: ' + d.auditChainProblems.join('; ') : 'Audit chain verified.' }),
      el('table', {}, el('thead', {}, el('tr', {}, ...['Label', 'Product', 'Guide exact', 'Label source', 'Human', 'Awaiting', 'Ambiguous', 'Untranslated', 'Rejected', 'Stale'].map((h) => el('th', { text: h })))), el('tbody', {}, rows)));
  },

  async statements() {
    const labels = await api('GET', '/api/labels');
    if (!labels.length) return el('p', { text: 'No labels ingested yet.' });
    state.label = state.label || labels[0].labelFileId;
    const sel = el('select', { 'aria-label': 'Label', onchange: (e) => { state.label = e.target.value; render(); } }, labels.map((l) => el('option', { value: l.labelFileId, text: l.labelFileId + ' - ' + l.productName })));
    sel.value = state.label;
    const data = await api('GET', '/api/labels/' + encodeURIComponent(state.label) + '/statements');
    const wrap = el('div', {}, sel);
    if (!data.complete) wrap.append(el('p', { class: 'err', text: 'Pages without a readable text layer: ' + data.unreadablePages.join(', ') + '. Their text is NOT in this list; a person must transcribe it.' }));
    for (const s of data.statements) wrap.append(statementCard(s));
    return wrap;
  },

  async queue() {
    const subs = await api('GET', '/api/submissions?state=SUBMITTED');
    if (!subs.length) return el('p', { text: 'Nothing awaiting approval.' });
    return el('div', {}, subs.map((s) => {
      const note = el('input', { 'aria-label': 'Note', placeholder: 'Note (required to acknowledge warnings)' });
      const ack = el('input', { type: 'checkbox', id: 'ack-' + s.submissionId });
      return el('div', { class: 'card' },
        el('p', {}, el('b', { text: 'EN: ' }), s.en), el('p', {}, el('b', { text: 'Proposed ES: ' }), s.es), el('p', { class: 'muted', text: 'Author: ' + s.author + ' - ' + s.createdAt }),
        el('p', { class: s.problems.length ? 'err' : 'ok', text: s.problems.length ? 'Checks: ' + s.problems.map((x) => x.severity + ' ' + x.code + ' (' + x.detail + ')').join('; ') : 'Automatic checks passed.' }),
        el('label', {}, ack, ' I acknowledge the warnings above'), note,
        has('approver') ? el('p', {}, el('button', { class: 'primary', type: 'button', onclick: () => act(async () => { await api('POST', '/api/submissions/' + s.submissionId + '/decision', { decision: 'approve', acknowledgeWarnings: ack.checked, note: note.value }); render(); }, 'Approved.') }, 'Approve'),
          ' ', el('button', { type: 'button', onclick: () => act(async () => { await api('POST', '/api/submissions/' + s.submissionId + '/decision', { decision: 'reject', reason: note.value }); render(); }, 'Rejected.') }, 'Reject (note = reason)')) : el('p', { class: 'muted', text: 'Only approvers can decide. You cannot approve your own translation.' }));
    }));
  },

  async official() {
    const labels = await api('GET', '/api/labels');
    const out = el('div', {});
    for (const l of labels) {
      const pairs = await api('GET', '/api/labels/' + encodeURIComponent(l.labelFileId) + '/official-pairs');
      if (!pairs.length) continue;
      out.append(el('h3', { text: l.labelFileId }));
      for (const p of pairs) {
        out.append(el('div', { class: 'card' }, el('p', {}, el('b', { text: 'EN: ' }), p.en), el('div', { class: 'cand' }, el('b', { text: 'Printed Spanish (page ' + p.esPage + ', ' + p.alignment + '): ' }), p.es),
          el('p', { class: p.problems.length ? 'err' : 'ok', text: p.problems.length ? p.problems.map((x) => x.severity + ' ' + x.code).join(', ') : 'Automatic checks passed.' }),
          p.confirmed ? el('p', { class: 'ok', text: 'Confirmed.' }) : (p.offerable && has('approver') ? el('button', { class: 'primary', type: 'button', onclick: () => act(async () => { await api('POST', '/api/labels/' + encodeURIComponent(l.labelFileId) + '/official-pairs/' + p.pairId + '/confirm', {}); render(); }, 'Pairing confirmed.') }, 'Confirm this Spanish is the counterpart') : el('p', { class: 'muted', text: p.offerable ? 'Approvers only.' : 'Could not be aligned; pair manually.' }))));
      }
    }
    return out.children.length ? out : el('p', { text: 'No bilingual label text found.' });
  },

  async sourcepacket() {
    const label = '087290-00035-20220824';
    const out = el('div', {}, el('p', { class: 'banner', text: 'Restricted reviewer evidence. Spanish below is verbatim source material, not approved worker content.' }));
    let data;
    try { data = await api('GET', '/api/source-candidates/' + label); }
    catch (e) {
      if (e.status === 404 || e.status === 403) throw e;
      data = { candidates: [], documents: [] };
    }
    if (!data.candidates.length && has('admin')) {
      out.append(el('button', { type: 'button', onclick: () => act(async () => { await api('POST', '/api/source-candidates/import-accepted'); render(); }, 'Imported 35 pending associations.') }, 'Import accepted evidence packet'));
    }
    for (const d of data.documents) {
      out.append(el('div', { class: 'card' }, el('h3', { text: d.kind }), el('p', { text: d.document_date + ' · pages ' + d.page_start + '–' + d.page_end }),
        d.approval_notation_date ? el('p', { text: 'Approval notation: ' + d.approval_notation_date }) : null,
        el('p', { class: 'muted', text: 'SHA-256 ' + d.sha256 }), el('p', { text: d.provenance_note })));
    }
    out.append(el('p', { class: 'muted', text: data.candidates.length + ' associations. Pending: ' + (data.pending || 0) }));
    for (const c of data.candidates) {
      const q = el('input', { placeholder: 'Qualification ID', 'aria-label': 'Qualification ID' });
      const note = el('input', { placeholder: 'Review note', 'aria-label': 'Review note' });
      const card = el('div', { class: 'card' }, el('p', {}, badge(c.status)), el('p', { class: 'muted', text: c.pairId + ' · page ' + c.page + ' · table ' + c.table + ' row ' + c.row }),
        el('p', { lang: 'en' }, el('b', { text: 'English source: ' }), c.enTextVerbatim),
        el('div', { class: 'cand', lang: 'es' }, el('b', { text: 'Spanish source material — NOT APPROVED: ' }), c.esTextVerbatim),
        el('p', {}, el('a', { href: '/api/source-candidates/' + label + '/pages/' + c.page + '.png', target: '_blank', rel: 'noreferrer', text: 'Open authoritative page image' })),
        el('p', { class: 'muted', text: 'First review: ' + JSON.stringify(c.firstReview) + ' · independent review: ' + JSON.stringify(c.independentReview) + ' · adjudication: ' + JSON.stringify(c.adjudication) }));
      if (has('approver') && !c.workerDisplayEligible) card.append(q, note,
        el('button', { type: 'button', onclick: () => act(async () => { await api('POST', '/api/source-candidates/' + c.pairId + '/review', { decision: 'APPROVE', qualificationId: q.value, note: note.value }); render(); }, 'Review recorded.') }, 'Record review: association agrees'),
        ' ', el('button', { type: 'button', onclick: () => act(async () => { await api('POST', '/api/source-candidates/' + c.pairId + '/review', { decision: 'DISCUSS', qualificationId: q.value, note: note.value }); render(); }, 'Disagreement recorded.') }, 'Needs discussion'));
      out.append(card);
    }
    return out;
  },

  async guide() {
    const d = await api('GET', '/api/guide/entries?status=NEEDS_MANUAL&limit=20');
    return el('div', {}, el('p', { class: 'muted', text: d.total + ' entries need a human decision (showing 20). Verification is a recorded human act under your role.' }), d.entries.map((e) => {
      const role = el('select', { 'aria-label': 'Review role' }, ['ES-reviewer', 'SAF-reviewer'].map((r) => el('option', { value: r, text: r })));
      const over = el('input', { type: 'checkbox' });
      return el('div', { class: 'card' }, el('p', { class: 'muted', text: e.entryId + ' (guide page ' + e.page + ', ' + e.section + ', pairing ' + e.pairing + ')' }), el('p', {}, el('b', { text: 'EN: ' }), e.en), el('p', {}, el('b', { text: 'ES (guide): ' }), e.es),
        has('guide_reviewer') ? el('p', {}, role, el('label', {}, over, ' I checked the pairing against the PDF (override)'), el('button', { class: 'primary', type: 'button', onclick: () => act(async () => { await api('POST', '/api/guide/verify', { entryId: e.entryId, status: 'VERIFIED', reviewRole: role.value, seenEnSha256: e.enSha256, seenEsSha256: e.esSha256, pairingOverride: over.checked }); render(); }, 'Verified.') }, 'Verify'),
          ' ', el('button', { type: 'button', onclick: () => act(async () => { await api('POST', '/api/guide/verify', { entryId: e.entryId, status: 'REJECTED', reviewRole: role.value, seenEnSha256: e.enSha256, seenEsSha256: e.esSha256 }); render(); }, 'Rejected.') }, 'Reject')) : el('p', { class: 'muted', text: 'Guide reviewers only.' }));
    }));
  },

  async packages() {
    const [labels, pk] = await Promise.all([api('GET', '/api/labels'), api('GET', '/api/packages')]);
    return el('div', {}, el('h3', { text: 'Build' }), labels.map((l) => el('p', {}, l.labelFileId + ' ', has('publisher') ? el('button', { type: 'button', onclick: () => act(async () => { const r = await api('POST', '/api/labels/' + encodeURIComponent(l.labelFileId) + '/package'); say('Built ' + r.contentHash.slice(0, 12) + ' (validated).'); render(); }) }, 'Build and validate') : '')),
      el('h3', { text: 'Packages' }), el('table', {}, el('thead', {}, el('tr', {}, ...['Hash', 'Label', 'State', 'Built', ''].map((h) => el('th', { text: h })))),
        el('tbody', {}, pk.map((p) => el('tr', {}, el('td', { text: p.contentHash.slice(0, 16) }), el('td', { text: p.labelFileId }), el('td', {}, badge(p.state === 'PUBLISHED' ? 'HUMAN_REVIEWED' : 'PENDING_REVIEW'), ' ' + p.state), el('td', { text: p.builtAt }),
          el('td', {}, p.state === 'BUILT' && has('publisher') ? el('button', { type: 'button', onclick: () => act(async () => { await api('POST', '/api/packages/' + p.contentHash + '/publish'); render(); }, 'Published.') }, 'Publish') : ''))))));
  },

  async audit() {
    const d = await api('GET', '/api/audit?limit=200');
    return el('div', {}, el('p', { class: d.chainProblems.length ? 'err' : 'ok', text: d.chainProblems.length ? d.chainProblems.join('; ') : 'Audit chain verified.' }),
      el('table', {}, el('thead', {}, el('tr', {}, ...['#', 'Time', 'Actor', 'Action', 'Subject'].map((h) => el('th', { text: h })))), el('tbody', {}, d.rows.slice().reverse().map((r) => el('tr', {}, el('td', { text: r.seq }), el('td', { text: r.ts }), el('td', { text: r.actor }), el('td', { text: r.action }), el('td', { text: r.subject }))))));
  },
};

function statementCard(s) {
  const body = el('div', { class: 'card' }, el('p', {}, badge(s.status), ' ', el('span', { class: 'muted', text: s.section + ' - page ' + s.page })), el('p', {}, el('b', { text: 'EN: ' }), s.en));
  if (s.es) body.append(el('p', {}, el('b', { text: 'ES (published, ' + s.source.kind + '): ' }), s.es));
  if (s.candidate) body.append(el('div', { class: 'cand' }, el('b', { text: 'CANDIDATE, NOT PUBLISHED: ' }), s.candidate.es_text || ('guide entry ' + (s.candidate.entryRefs || []).join(', ') + ' (unverified)')));
  if (s.reasons && s.reasons.length) body.append(el('p', { class: 'muted', text: s.reasons.join('; ') }));
  const evid = el('div', {});
  body.append(el('p', {}, el('button', { type: 'button', onclick: async () => { const r = await api('GET', '/api/labels/' + encodeURIComponent(state.label) + '/pages/' + s.page + '.png?bbox=' + s.bbox.join(','), undefined, true); evid.replaceChildren(el('img', { class: 'evidence', alt: 'Label page ' + s.page + ' with the statement outlined', src: URL.createObjectURL(await r.blob()) })); } }, 'Show evidence (page ' + s.page + ')')), evid);
  if (has('translator') && !['VERIFIED_GUIDE_EXACT', 'VERIFIED_OFFICIAL_LABEL'].includes(s.status)) {
    const ta = el('textarea', { rows: '3', maxlength: '4000', 'aria-label': 'Spanish translation written by a person' });
    body.append(el('details', {}, el('summary', { text: 'Propose a human translation' }), ta, el('button', { type: 'button', onclick: () => act(async () => { await api('POST', '/api/submissions', { labelFileId: state.label, statementId: s.id, esText: ta.value }); render(); }, 'Submitted for approval.') }, 'Submit')));
  }
  return body;
}

(async () => { try { showApp(await api('GET', '/api/me')); } catch { /* not signed in */ } })();
