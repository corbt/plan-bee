'use strict';
const $ = selector => document.querySelector(selector);
const all = selector => Array.from(document.querySelectorAll(selector));
const paths = {
  chat: 'M7 4h10a4 4 0 0 1 4 4v6a4 4 0 0 1-4 4H9l-5 3v-4a4 4 0 0 1-1-3V8a4 4 0 0 1 4-4Z M8 10h8M8 14h5',
  globe: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM2 12h20M12 2c-5.5 5-5.5 15 0 20 5.5-5 5.5-15 0-20Z',
  books: 'M3 4h4v16H3zM11 4v16M14 5l4-1 4 15-4 1zM4 8h2',
  map: 'm3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3Zm6-3v15m6-12v15',
  phone: 'm7.6 3 2 4.6c.3.7.1 1.3-.5 1.9l-1.6 1.6a15 15 0 0 0 5.4 5.4l1.6-1.6c.6-.6 1.2-.8 1.9-.5l4.6 2c.5.2.8.8.7 1.4-.4 2.5-2.1 4-4.6 3.8A17.5 17.5 0 0 1 2.4 6.9c-.2-2.5 1.3-4.2 3.8-4.6.6-.1 1.2.2 1.4.7Z',
  snow: 'M12 2v20m-3-17 3 3 3-3m-6 14 3-3 3 3M3.34 7l17.32 10M4.5 11l4-1-1-4m9 12-1-4 4-1M3.34 17 20.66 7M4.5 13l4 1-1 4m9-12-1 4 4 1',
  radio: 'M4 8h16a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2v-9a2 2 0 0 1 2-2Zm-1 0 16-6M12 14.5a3.5 3.5 0 1 1-7 0 3.5 3.5 0 0 1 7 0ZM15 13h4m-4 3h2',
  bucket: 'M3 8h18l-2.5 13h-13L3 8Z M6 8a6 6 0 0 1 12 0M4 12h16',
  lock: 'M5 10h14v11H5zM8 10V7a4 4 0 1 1 8 0v3m-4 4v3',
  pin: 'M20 10c0 5.5-8 12-8 12s-8-6.5-8-12a8 8 0 1 1 16 0Zm-5 0a3 3 0 1 0-6 0 3 3 0 0 0 6 0Z',
  rise: 'M5 19 18 6M7 6h11v11',
  up: 'M12 20V4m-7 7 7-7 7 7',
  down: 'M12 4v16m-7-7 7 7 7-7',
  x: 'm6 6 12 12M18 6 6 18',
  stop: 'M6 6h12v12H6z',
  plus: 'M5 12h14M12 5v14',
  external: 'M9 5H4v15h15v-5M14 4h6v6m0-6L10 14',
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6',
  printer: 'M6 9V3h12v6M6 18H3V9h18v9h-3M6 14h12v7H6zM17 12h1',
  document: 'M5 3h9l5 5v13H5zM14 3v5h5M9 12h6m-6 4h5',
  copy: 'M8 8h12v13H8zM4 16H3V3h12v1',
  retry: 'M4 10a8.5 8.5 0 1 1 2 8M4 4v6h6',
  check: 'm4 12 5 5L20 6',
  history: 'M3 12a9 9 0 1 0 3-6.7L3 8m0-5v5h5m4-1v5l3 2',
  trash: 'M4 7h16m-10 4v6m4-6v6M6 7l1 13h10l1-13M9 7V4h6v3',
  sidebar: 'M4 5h16a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1Zm5 0v14',
  sun: 'M12 3v2m0 14v2M4.93 4.93l1.41 1.41m11.32 11.32 1.41 1.41M3 12h2m14 0h2M4.93 19.07l1.41-1.41m11.32-11.32 1.41-1.41M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0Z',
  moon: 'M20 14.5A8.5 8.5 0 1 1 9.5 4a6.7 6.7 0 0 0 10.5 10.5Z',
  chevronDown: 'm6 9 6 6 6-6',
  chevronRight: 'm9 6 6 6-6 6',
  edit: 'M16.5 4.5a2.1 2.1 0 0 1 3 3L8 19l-4 1 1-4Z',
  heart: 'M12 20.5 4.6 13.2a4.8 4.8 0 0 1 6.8-6.8L12 7l.6-.6a4.8 4.8 0 0 1 6.8 6.8Z',
  bolt: 'M13 2 4 14h7l-1 8 9-12h-7l1-8Z',
  drop: 'M12 3.2C8.5 8 6 11.4 6 14.5a6 6 0 0 0 12 0C18 11.4 15.5 8 12 3.2Z',
};

function node(tag, cls, text) {
  const el = document.createElement(tag);
  if (cls) el.className = cls;
  if (text != null) el.textContent = text;
  return el;
}

function icon(name) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  svg.classList.add('icon');
  const path = document.createElementNS(svg.namespaceURI, 'path');
  path.setAttribute('d', paths[name] || paths.document);
  svg.append(path);
  return svg;
}

all('[data-icon]').forEach(i => i.replaceWith(icon(i.dataset.icon)));

function operation(name, label, handler) {
  const el = node('button', 'operation');
  el.append(icon(name));
  if (label) el.append(label);
  el.type = 'button';
  el.onclick = handler;
  return el;
}

function wait(text) {
  const el = node('p', 'status busy', text);
  el.setAttribute('role', 'status');
  return el;
}

function errorBox(text, retry) {
  const box = node('div', 'empty');
  box.append(node('p', 'warning', text));
  if (retry) box.append(operation('retry', 'Try again', retry));
  return box;
}

async function getApi(route, signal) {
  const r = await fetch('/api/' + route, { signal });
  if (!r.ok) throw new Error('Unable to load local data.');
  return r.json();
}

// Theme management (defaults to system preference, toggles light/dark cleanly).
const THEME_KEY = 'planbee.theme.v1';
const colorSchemeMQ = window.matchMedia('(prefers-color-scheme: dark)');

function effectiveTheme() {
  const explicit = document.documentElement.dataset.theme;
  if (explicit === 'light' || explicit === 'dark') return explicit;
  return colorSchemeMQ.matches ? 'dark' : 'light';
}

function syncMapTheme() {
  const frame = $('#map-frame');
  if (!frame || frame.hidden || !frame.contentWindow) return;
  try {
    frame.contentWindow.postMessage(
      { type: 'planbee-theme', theme: effectiveTheme() },
      new URL(mapBase).origin
    );
  } catch {}
}

function renderThemeButton() {
  const btn = $('#theme-toggle');
  if (!btn) return;
  const dark = effectiveTheme() === 'dark';
  btn.replaceChildren(icon(dark ? 'sun' : 'moon'));
  const label = dark ? 'Switch to light theme' : 'Switch to dark theme';
  btn.setAttribute('aria-label', label);
  btn.title = label;
  syncMapTheme();
}

$('#theme-toggle').onclick = () => {
  const next = effectiveTheme() === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem(THEME_KEY, next); } catch {}
  renderThemeButton();
};
colorSchemeMQ.addEventListener('change', () => {
  if (!document.documentElement.dataset.theme) renderThemeButton();
});

// A model response is untrusted text. Only the kit's documents, local encyclopedia
// and offline map may become links. Markdown images and raw HTML are disabled.
function offlineURL(value) {
  if (!value) return null;
  let u;
  try { u = new URL(value, location.href); } catch { return null; }
  if (u.username || u.password) return null;
  if (u.protocol === 'http:' && ['localhost', '127.0.0.1'].includes(u.hostname)) {
    u.protocol = location.protocol;
    u.hostname = location.hostname;
  } else if (u.protocol !== location.protocol || u.hostname !== location.hostname) return null;
  const map = u.port === '8081' && u.pathname === '/';
  const book = u.port === '8080' && u.pathname.startsWith('/content/');
  const local = u.port === location.port && (/^\/files\/(library|maps|docs)\//.test(u.pathname) || (u.pathname === '/' && u.searchParams.has('map')));
  return map || book || local ? u : null;
}

function coordinates(value) {
  const url = offlineURL(value);
  if (!url) return null;
  const p = url.searchParams;
  const pair = p.has('map') ? p.get('map').split(',') : [p.get('lat'), p.get('lon')];
  if (pair.length !== 2 || !pair.every(v => v && Number.isFinite(Number(v)))) return null;
  const [lat, lon] = pair.map(Number);
  if (Math.abs(lat) > 90 || Math.abs(lon) > 180) return null;
  return { lat, lon };
}

function setLink(el, value) {
  if (typeof value === 'string' && /^#chat\/[A-Za-z0-9_-]{8,64}$/.test(value)) {
    el.href = value;
    el.dataset.chat = 'true';
    return true;
  }
  const url = offlineURL(value);
  if (!url) return false;
  const pos = coordinates(url);
  if (pos) {
    el.href = '#maps/' + pos.lat + ',' + pos.lon;
    el.dataset.map = 'true';
  } else {
    el.href = url.href;
    el.target = '_blank';
    el.rel = 'noopener noreferrer';
    if (url.port === '8080' || /\.pdf$/i.test(url.pathname)) el.dataset.reader = 'true';
  }
  return true;
}

const md = window.markdownit({ html: false, linkify: true, breaks: true }).disable('image');
md.validateLink = href => Boolean(offlineURL(href));

function renderAnswer(target, text) {
  target.innerHTML = md.render(text);
  for (const link of target.querySelectorAll('a')) {
    if (!setLink(link, link.getAttribute('href'))) link.replaceWith(link.textContent);
    else if (/^(https?:|\/files\/|\/\?map=)/i.test(link.textContent)) {
      link.textContent = link.dataset.map ? 'View on map' : link.href.includes(':8080/') ? 'Read article' : 'Open guide';
    }
  }
}

const scrollPositions = {};
let page = '', status = null;
const mapBase = location.protocol + '//' + location.hostname + ':8081/';

function showPage() {
  if (page) scrollPositions[page] = $('#primary').scrollTop;
  const route = location.hash.slice(1).split('/');
  const rawPage = route[0];
  if (rawPage === 'search' || rawPage === 'wikipedia') {
    if (rawPage === 'search') focusSearch = true;
    if (rawPage === 'wikipedia') category = 'Offline collections';
    history.replaceState(null, '', '#library');
  }
  page = ['chat', 'library', 'maps'].includes(rawPage) ? rawPage : (rawPage === 'search' || rawPage === 'wikipedia') ? 'library' : 'chat';
  const active = page === 'chat' ? 'Chat' : page[0].toUpperCase() + page.slice(1);
  document.title = active + ' · Plan Bee';
  all('#primary > section').forEach(s => s.hidden = s.id !== page);
  all('nav a').forEach(a => {
    if (a.hash === '#' + page) a.setAttribute('aria-current', 'page');
    else a.removeAttribute('aria-current');
  });
  if (page === 'library') {
    loadLibrary();
    wikiStatus();
    if (status && !status.wiki_url) readStatus();
  }
  if (page === 'maps') {
    const pos = route[1] ? coordinates('/?map=' + encodeURIComponent(route[1])) : null;
    showMap(pos);
  }
  if (page === 'chat') {
    const requestedChat = route[1] && /^[A-Za-z0-9_-]{8,64}$/.test(route[1]) ? route[1] : '';
    if (requestedChat && requestedChat !== sessionId && !pending) openDiskChat(requestedChat);
    resizeInput();
    if (follow) scrollLatest();
  } else if (narrowRail()) {
    setRailOpen(false);
  }
  if (page !== 'chat') input.blur();
  else if (context && !pending) input.focus();
  $('#primary').scrollTop = scrollPositions[page] || 0;
  if (page === 'library' && focusSearch) focusFindInput();
}

const MODEL_KEY = 'planbee.model.v1';

async function readStatus() {
  try {
    status = await getApi('status');
    const selector = $('#model');
    let savedModel = '';
    try { savedModel = localStorage.getItem(MODEL_KEY) || ''; } catch {}
    const available = status.models || [];
    const chosen = (selector.value && available.includes(selector.value))
      ? selector.value
      : (savedModel && available.includes(savedModel) ? savedModel : status.model);
    const infoMap = new Map((status.model_info || []).map(m => [m.id, m.label]));
    selector.replaceChildren();
    for (const value of available) {
      const label = infoMap.get(value) || (value.startsWith('qwen4') ? 'Qwen4 · 35B' : value.startsWith('qwen3.5') ? 'Qwen3.5 · 9B' : value);
      const option = node('option', null, label);
      option.value = value;
      option.selected = value === chosen;
      selector.append(option);
    }
    selector.onchange = () => {
      try { localStorage.setItem(MODEL_KEY, selector.value); } catch {}
    };
    $('#model-picker').hidden = selector.options.length < 2;
    $('#no-model').hidden = selector.options.length > 0;
    $('#ask').hidden = !selector.options.length;
    $('#examples').hidden = Boolean(context) || !selector.options.length;
    const badgeText = $('#home-badge span:last-child');
    if (badgeText && status.pdfs) {
      const parts = ['Offline & ready', status.pdfs + ' guides'];
      if (status.books) parts.push(status.books + ' collections');
      badgeText.textContent = parts.join(' · ');
    }
    wikiStatus();
    return status;
  } catch { return null; }
}

function wikiStatus() {
  if (!status) return;
  const wikiLink = $('#wiki-home');
  if (!wikiLink) return;
  wikiLink.hidden = !setLink(wikiLink, status.wiki_url);
}

all('#numbers a[data-location]').forEach(a => {
  a.append(icon('pin'));
  a.onclick = () => $('#numbers').close();
});
all('[data-contact]').forEach(button => button.onclick = () => $('#numbers').showModal());
all('[data-close]').forEach(button => button.onclick = () => button.closest('dialog').close());
all('dialog').forEach(dialog => dialog.addEventListener('click', e => {
  if (e.target !== dialog) return;
  const r = dialog.getBoundingClientRect();
  if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) dialog.close();
}));
$('.skip').onclick = e => { e.preventDefault(); $('#primary').focus(); };

// Disk-backed chat persistence (/api/chats -> SQLite FTS5 on the drive).
const input = $('#prompt'), exchange = $('#exchange'), exchangeInner = $('#exchange-inner');
let historyTurns = [], pending = null, follow = true, context = null;
let sessionId = newSessionId(), currentChatSaved = false;
let railSearchTimer = 0, railRequest = null, railUserToggled = false;
const narrowRailMQ = window.matchMedia('(max-width: 1040px)');
const narrowRail = () => narrowRailMQ.matches;

function newSessionId() {
  if (crypto?.randomUUID) return crypto.randomUUID().replace(/-/g, '');
  return 's' + Date.now().toString(36) + Math.random().toString(36).slice(2, 12);
}

function setRailOpen(open) {
  $('#chat').classList.toggle('rail-open', Boolean(open));
  $('#rail-backdrop').hidden = !(open && narrowRail());
}

narrowRailMQ.addEventListener('change', e => {
  if (e.matches) {
    // Transitioning to narrow layout: close any open drawer so it never blocks navigation.
    setRailOpen(false);
  } else {
    $('#rail-backdrop').hidden = true;
  }
});

function formatChatTime(ts) {
  if (!ts) return '';
  try {
    const diff = Date.now() - ts;
    if (diff < 60000) return 'Just now';
    const d = new Date(ts), now = new Date();
    if (d.toDateString() === now.toDateString())
      return d.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' });
    return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
  } catch { return ''; }
}

function updateTitleControls() {
  const titleEl = $('#chat-title');
  const renameBtn = $('#rename-chat');
  const editable = currentChatSaved && !pending;
  titleEl.classList.toggle('editable', editable);
  renameBtn.hidden = !editable;
}

function startRenameChat() {
  if (!currentChatSaved || pending) return;
  const titleEl = $('#chat-title');
  const renameBtn = $('#rename-chat');
  if (titleEl.hidden) return;
  const original = titleEl.textContent;
  const edit = node('input', 'rename-input');
  edit.type = 'text';
  edit.maxLength = 120;
  edit.value = original;
  edit.setAttribute('aria-label', 'Chat title');
  titleEl.hidden = true;
  renameBtn.hidden = true;
  titleEl.after(edit);
  edit.focus();
  edit.select();

  let done = false;
  async function finish(save) {
    if (done) return;
    done = true;
    const next = edit.value.trim();
    edit.remove();
    titleEl.hidden = false;
    if (save && next && next !== original) {
      titleEl.textContent = next;
      try {
        const res = await fetch('/api/chats/' + encodeURIComponent(sessionId), {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ title: next }),
        });
        if (res.ok) {
          const data = await res.json();
          if (data.title) titleEl.textContent = data.title;
          refreshChatList($('#chat-search').value.trim());
        } else {
          titleEl.textContent = original;
        }
      } catch {
        titleEl.textContent = original;
      }
    }
    updateTitleControls();
  }

  edit.onkeydown = e => {
    if (e.key === 'Enter') { e.preventDefault(); finish(true); }
    else if (e.key === 'Escape') { e.preventDefault(); finish(false); }
  };
  edit.onblur = () => finish(true);
}

$('#rename-chat').onclick = startRenameChat;
$('#chat-title').onclick = startRenameChat;

function appendRenderedExchange(item) {
  const questionEl = node('div', 'question', item.question);
  if (item.selection) {
    const link = contextLink(item.selection);
    if (link) questionEl.prepend(link);
  }
  const reply = node('div', 'reply'), content = node('div', 'answer');
  renderAnswer(content, item.answer || '');
  reply.append(content);
  const srcList = Array.isArray(item.sources) ? item.sources : [];
  if (srcList.length) {
    const details = node('details', 'sources');
    details.append(node('summary', '', srcList.length === 1 ? '1 source consulted' : srcList.length + ' sources consulted'));
    for (const [url, title] of srcList) {
      const a = node('a');
      if (setLink(a, url)) {
        a.append(icon(a.dataset.map ? 'pin' : 'document'), title);
        details.append(a);
      }
    }
    reply.append(details);
  }
  const actions = node('div', 'actions');
  const copy = operation('copy', 'Copy', () => copyReply(copy, item.answer || '', content));
  actions.append(copy, operation('printer', 'Print', () => window.print()));
  const metaParts = [];
  if (item.model_label) metaParts.push(item.model_label);
  if (item.elapsed_s) metaParts.push(Math.round(item.elapsed_s) + 's');
  if (metaParts.length) actions.append(node('span', 'reply-meta', metaParts.join(' · ')));
  reply.append(actions);
  exchangeInner.append(questionEl, reply);
}

function resetToNewChat(updateHash = true) {
  if (pending) return;
  exchangeInner.replaceChildren();
  historyTurns = [];
  sessionId = newSessionId();
  currentChatSaved = false;
  follow = true;
  $('#chat-title').textContent = 'Chat';
  updateTitleControls();
  input.value = '';
  input.placeholder = 'Ask a question…';
  $('#chat').classList.remove('active');
  selectContext(null);
  $('#jump').hidden = true;
  $('#send').setAttribute('aria-label', 'Ask');
  if (narrowRail()) setRailOpen(false);
  if (updateHash && location.hash.startsWith('#chat/')) history.replaceState(null, '', '#chat');
  refreshChatList($('#chat-search').value.trim());
  resizeInput();
  input.focus();
}

async function openDiskChat(chatId) {
  if (pending) return false;
  try {
    const data = await getApi('chats/' + encodeURIComponent(chatId));
    if (!data || !Array.isArray(data.turns) || !data.turns.length) return false;
    sessionId = data.id;
    currentChatSaved = true;
    historyTurns = [];
    exchangeInner.replaceChildren();
    for (const t of data.turns) {
      historyTurns.push({ role: 'user', content: t.question }, { role: 'assistant', content: t.answer });
      appendRenderedExchange(t);
    }
    $('#chat-title').textContent = data.title || 'Chat';
    updateTitleControls();
    $('#chat').classList.add('active');
    input.placeholder = 'Ask a follow-up…';
    $('#send').setAttribute('aria-label', 'Send follow-up');
    if (narrowRail()) setRailOpen(false);
    if (location.hash !== '#chat/' + data.id) history.replaceState(null, '', '#chat/' + data.id);
    markCurrentChatInRail();
    // Show the beginning of the conversation (or start of the latest question) instead of slicing off the top.
    requestAnimationFrame(() => {
      if (data.turns.length === 1) {
        exchange.scrollTop = 0;
      } else {
        const questions = exchangeInner.querySelectorAll('.question');
        const lastQ = questions[questions.length - 1];
        if (lastQ) lastQ.scrollIntoView({ block: 'start' });
      }
      follow = exchange.scrollHeight - exchange.scrollTop - exchange.clientHeight < 70;
      $('#jump').hidden = follow;
    });
    return true;
  } catch { return false; }
}

function markCurrentChatInRail() {
  for (const el of all('#rail-list .rail-item')) {
    el.classList.toggle('current', currentChatSaved && el.dataset.id === sessionId);
  }
}

async function refreshChatList(query = '') {
  railRequest?.abort();
  const controller = new AbortController();
  railRequest = controller;
  const list = $('#rail-list');
  try {
    const qs = query ? '?q=' + encodeURIComponent(query) : '';
    const data = await getApi('chats' + qs, controller.signal);
    if (controller.signal.aborted) return;
    const chats = data.chats || [];
    if (!query) {
      const badge = $('#chat-count');
      badge.textContent = chats.length ? String(chats.length) : '';
      badge.hidden = !chats.length;
      $('#rail-clear').hidden = chats.length < 2;
      $('#rail-section-label').textContent = chats.length ? 'Saved chats · ' + chats.length : 'Saved on this drive';
      if (!railUserToggled && !narrowRail() && chats.length) setRailOpen(true);
    } else {
      $('#rail-section-label').textContent = chats.length ? chats.length + (chats.length === 1 ? ' match' : ' matches') : 'Search results';
    }
    list.replaceChildren();
    if (!chats.length) {
      list.append(node('p', 'rail-empty', query ? 'No saved chats match “' + query + '”.' : 'No saved chats yet. Your questions and replies are saved automatically on this drive.'));
      return;
    }
    for (const chat of chats) {
      const row = node('div', 'rail-item' + (currentChatSaved && chat.id === sessionId ? ' current' : ''));
      row.dataset.id = chat.id;
      row.setAttribute('role', 'listitem');
      const open = node('button', 'rail-open-btn');
      open.type = 'button';
      open.append(node('strong', null, chat.title || 'Untitled chat'));
      const meta = [formatChatTime(chat.updated_at), chat.turn_count === 1 ? '1 reply' : chat.turn_count + ' replies'].filter(Boolean).join(' · ');
      open.append(node('small', null, meta));
      if (query && chat.snippet) open.append(node('span', 'rail-snip', chat.snippet));
      open.onclick = () => openDiskChat(chat.id);
      const del = node('button', 'circle rail-del');
      del.type = 'button';
      del.setAttribute('aria-label', 'Delete chat');
      del.title = 'Delete chat';
      del.append(icon('trash'));
      del.onclick = async e => {
        e.stopPropagation();
        if (pending) return;
        await fetch('/api/chats/' + encodeURIComponent(chat.id), { method: 'DELETE' }).catch(() => {});
        if (currentChatSaved && chat.id === sessionId) resetToNewChat(true);
        else refreshChatList($('#chat-search').value.trim());
      };
      row.append(open, del);
      list.append(row);
    }
  } catch {}
}

$('#rail-toggle').onclick = () => { railUserToggled = true; setRailOpen(true); };
$('#head-rail-toggle').onclick = () => { railUserToggled = true; setRailOpen(true); };
$('#rail-close').onclick = () => { railUserToggled = true; setRailOpen(false); };
$('#rail-backdrop').onclick = () => { railUserToggled = true; setRailOpen(false); };
$('#rail-new').onclick = () => resetToNewChat(true);
$('#head-new').onclick = () => $('#reset').showModal();
$('#rail-clear').onclick = () => $('#clear-chats-dialog').showModal();
$('#confirm-clear-chats').onclick = async () => {
  $('#clear-chats-dialog').close();
  if (pending) return;
  await fetch('/api/chats', { method: 'DELETE' }).catch(() => {});
  $('#chat-search').value = '';
  resetToNewChat(true);
};
$('#chat-search').oninput = e => {
  clearTimeout(railSearchTimer);
  const q = e.target.value.trim();
  railSearchTimer = setTimeout(() => refreshChatList(q), 140);
};

function contextLink(selection) {
  const a = node('a', 'context-link');
  if (!setLink(a, selection.url)) return null;
  const label = selection.title || (a.dataset.map ? 'Selected place' : 'Selected guide');
  a.append(icon(a.dataset.map ? 'pin' : a.href.includes(':8080/') ? 'globe' : 'document'), node('span', null, label));
  a.title = label;
  return a;
}

function selectContext(selection) {
  context = selection;
  const chip = $('#context');
  chip.replaceChildren();
  chip.hidden = !context;
  if (context) {
    const remove = operation('x', '', () => { selectContext(null); input.focus(); });
    remove.setAttribute('aria-label', 'Remove selected source');
    remove.title = 'Remove selected source';
    chip.append(contextLink(context), remove);
  }
  const active = $('#chat').classList.contains('active');
  input.placeholder = active ? 'Ask a follow-up…' : context ? 'Ask about the selection…' : 'Ask a question…';
  $('#examples').hidden = Boolean(context) || $('#ask').hidden;
  $('#chat').classList.toggle('focused', Boolean(context));
  $('#greeting h1').textContent = context ? 'What would you like to know?' : 'How can I help?';
  $('.greeting-sub').textContent = context
    ? 'Your selection is included with each question until you remove it.'
    : 'Ask about nearby places, emergency guides, or anything in your offline library.';
}

function askAbout(url, title) {
  const source = offlineURL(url);
  if (!source) return;
  source.protocol = 'http:';
  source.hostname = '127.0.0.1';
  for (const dialog of all('dialog[open]').reverse()) dialog.close();
  selectContext({ url: source.href, title: title.slice(0, 180) });
  if (page !== 'chat') location.hash = 'chat';
  else { input.focus(); resizeInput(); }
}

function resizeInput() {
  input.style.height = 'auto';
  if (input.scrollHeight) input.style.height = input.scrollHeight + 'px';
}

function scrollLatest() {
  if (page !== 'chat' || !follow) return;
  exchange.scrollTop = exchange.scrollHeight;
}

function setBusy(value) {
  $('#stop').hidden = !value;
  $('#send').hidden = value;
  $('#model').disabled = value;
  $('#head-new').disabled = value;
  $('#rail-new').disabled = value;
  $('#send').setAttribute('aria-label', historyTurns.length ? 'Send follow-up' : 'Ask');
  updateTitleControls();
}

exchange.onscroll = () => {
  follow = exchange.scrollHeight - exchange.scrollTop - exchange.clientHeight < 70;
  $('#jump').hidden = follow;
};
$('#jump').onclick = () => { follow = true; scrollLatest(); };
input.oninput = resizeInput;
input.onkeydown = e => {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && !window.matchMedia('(pointer:coarse)').matches) {
    e.preventDefault();
    if (!pending) $('#ask').requestSubmit();
  }
};
$('#stop').onclick = () => pending?.abort();
$('#new').onclick = () => $('#reset').showModal();
$('#confirm').onclick = () => {
  $('#reset').close();
  resetToNewChat(true);
};
all('[data-example]').forEach(button => button.onclick = () => {
  input.value = button.querySelector('span').textContent;
  resizeInput();
  input.focus();
  input.setSelectionRange(input.value.length, input.value.length);
});
$('#ask').onsubmit = event => {
  event.preventDefault();
  const question = input.value.trim();
  if (!question || pending) return;
  input.value = '';
  answer(question);
};

async function stream(data, signal, onEvent) {
  const response = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
    signal,
  });
  if (!response.ok) throw new Error('Could not start the assistant. Check that the kit window is open.');
  const reader = response.body.getReader(), decoder = new TextDecoder();
  let partial = '';
  for (;;) {
    const { value, done } = await reader.read();
    partial += decoder.decode(value, { stream: !done });
    const lines = partial.split('\n');
    partial = done ? '' : lines.pop();
    for (const line of lines) {
      if (!line.trim()) continue;
      const item = JSON.parse(line);
      if (item.type === 'error') throw new Error(item.text || 'The assistant could not answer.');
      if (item.type === 'done') return;
      onEvent(item);
    }
    if (done) throw new Error('The reply was interrupted. Check the kit window and try again.');
  }
}

async function copyReply(button, text, content) {
  try {
    await navigator.clipboard.writeText(text);
    button.replaceChildren(icon('check'), 'Copied');
    setTimeout(() => button.replaceChildren(icon('copy'), 'Copy'), 2000);
  } catch {
    window.getSelection().selectAllChildren(content);
    button.textContent = 'Use Copy to finish';
  }
}

async function answer(question, selection = context) {
  if (pending) return;
  pending = new AbortController();
  follow = true;
  $('#chat').classList.add('active');
  setBusy(true);
  resizeInput();
  input.placeholder = 'Ask a follow-up…';
  const questionEl = node('div', 'question', question);
  if (selection) questionEl.prepend(contextLink(selection));
  const reply = node('div', 'reply'), content = node('div', 'answer');
  const progress = wait('Opening the assistant…');
  const earlyLinks = node('div', 'early-links');
  earlyLinks.hidden = true;
  reply.append(earlyLinks, content, progress);
  exchangeInner.append(questionEl, reply);
  scrollLatest();
  const messages = [...historyTurns.slice(-14), { role: 'user', content: question }];
  const sources = new Map();
  let text = '', paint = 0, success = false, metaText = '';

  function draw() {
    paint = 0;
    renderAnswer(content, text);
    scrollLatest();
  }

  try {
    await stream({ messages, model: $('#model').value, session_id: sessionId, context: selection || undefined }, pending.signal, item => {
      if (item.type === 'delta') {
        text += item.text;
        progress.hidden = true;
        if (!paint) paint = requestAnimationFrame(draw);
      }
      if (item.type === 'reset') {
        text = '';
        progress.hidden = false;
        if (!paint) paint = requestAnimationFrame(draw);
      }
      if (item.type === 'replace') {
        text = item.text || '';
        if (!paint) paint = requestAnimationFrame(draw);
      }
      if (item.type === 'meta') {
        if (item.session_id) sessionId = item.session_id;
        if (item.title) $('#chat-title').textContent = item.title;
        const parts = [];
        if (item.label) parts.push(item.label);
        if (typeof item.elapsed_s === 'number') parts.push(Math.round(item.elapsed_s) + 's');
        metaText = parts.join(' · ');
      }
      if (item.type === 'status' && (!text || !item.text.startsWith('Working offline'))) {
        progress.hidden = false;
        progress.textContent = item.text;
        scrollLatest();
      }
      if (item.type === 'source' && offlineURL(item.url) && !sources.has(item.url)) {
        sources.set(item.url, item.text);
        if (coordinates(item.url) || (!selection && sources.size <= 3)) {
          const link = contextLink({ url: item.url, title: item.text });
          earlyLinks.hidden = false;
          earlyLinks.append(link);
          scrollLatest();
        }
      }
    });
    if (!text.trim()) throw new Error('No reply arrived. Try a shorter question.');
    historyTurns.push({ role: 'user', content: question }, { role: 'assistant', content: text });
    currentChatSaved = true;
    if (location.hash !== '#chat/' + sessionId) history.replaceState(null, '', '#chat/' + sessionId);
    refreshChatList($('#chat-search').value.trim());
    progress.remove();
    success = true;
  } catch (err) {
    progress.hidden = false;
    progress.classList.remove('busy');
    if (err.name === 'AbortError') progress.textContent = text ? 'Stopped. This answer is incomplete.' : 'Stopped.';
    else {
      progress.classList.add('warning');
      progress.textContent = err instanceof TypeError ? 'Lost contact with the kit. Check that its window is still open.' : err.message;
    }
  } finally {
    if (success) earlyLinks.remove();
    if (paint) cancelAnimationFrame(paint);
    draw();
    if (sources.size) {
      const details = node('details', 'sources');
      details.append(node('summary', '', sources.size === 1 ? '1 source consulted' : sources.size + ' sources consulted'));
      for (const [url, title] of sources) {
        const a = node('a');
        if (setLink(a, url)) {
          a.append(icon(a.dataset.map ? 'pin' : 'document'), title);
          details.append(a);
        }
      }
      reply.append(details);
    }
    const actions = node('div', 'actions');
    if (success) {
      const copy = operation('copy', 'Copy', () => copyReply(copy, text, content));
      actions.append(copy, operation('printer', 'Print', () => window.print()));
      if (metaText) actions.append(node('span', 'reply-meta', metaText));
    } else {
      actions.append(operation('retry', 'Try again', () => {
        if (pending) return;
        questionEl.remove();
        reply.remove();
        answer(question, selection);
      }));
    }
    reply.append(actions);
    pending = null;
    setBusy(false);
    if (page === 'chat' && document.activeElement === $('#stop')) input.focus();
    scrollLatest();
  }
}

// Reader modal
const reader = node('dialog');
reader.id = 'reader';
const bar = node('div', 'reader-head'), heading = node('h2');
heading.id = 'reader-heading';
reader.setAttribute('aria-labelledby', 'reader-heading');
const back = operation('x', 'Close', () => reader.close());
const openFull = node('a', 'pill-btn');
openFull.target = '_blank';
openFull.rel = 'noopener noreferrer';
openFull.append('New tab', icon('external'));
const askReader = operation('chat', 'Ask about this', () => {
  const url = new URL(openFull.href);
  const pageNumber = reader.querySelector('input[type=number]')?.value;
  const articleName = heading.textContent.replace(/\s*\(page \d+\)$/i, '').trim();
  if (pageNumber) url.hash = 'page=' + pageNumber;
  const ref = new URLSearchParams(url.hash.slice(1)).get('page');
  askAbout(url.href, articleName + (ref ? ' · p. ' + ref : ''));
});
askReader.classList.add('ask-reader');
bar.append(back, heading, askReader, openFull);
reader.append(bar);
document.body.append(reader);

document.addEventListener('click', e => {
  if (e.defaultPrevented || e.button || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
  const a = e.target.closest('a[data-reader]');
  if (!a || !offlineURL(a.href)) return;
  e.preventDefault();
  const path = new URL(a.href).pathname;
  askReader.hidden = path.startsWith('/files/maps/') || path.endsWith('/') || reader.open;
  heading.textContent = a.querySelector('strong')?.textContent || a.textContent;
  if (/^(Open guide|Read article)$/i.test(heading.textContent))
    heading.textContent = path.split('/').pop().replace(/[+_-]/g, ' ').replace(/\.pdf$/i, '');
  heading.title = heading.textContent;
  openFull.href = a.href;
  openFull.hidden = false;
  if (/\.pdf(?:$|#)/i.test(a.href) && (!navigator.pdfViewerEnabled || matchMedia('(pointer:coarse)').matches)) {
    const doc = node('div', 'pdf-fallback'), controller = new AbortController();
    doc.append(wait('Opening the PDF…'));
    reader.append(doc);
    reader.showModal();
    reader.onclose = () => { controller.abort(); doc.remove(); };
    import('./pdf-reader.mjs').then(module => module.openPDF(doc, a.href, controller.signal)).catch(() => {
      if (!controller.signal.aborted) doc.replaceChildren(errorBox('This PDF could not be displayed. Open it in a new tab.'));
    });
    return;
  }
  const frame = node('iframe');
  frame.title = heading.textContent;
  let initial = true;
  frame.onload = () => {
    if (!initial && path.startsWith('/content/')) {
      askReader.hidden = true;
      heading.textContent = 'Offline collection';
      openFull.hidden = true;
    }
    initial = false;
  };
  frame.src = a.href;
  reader.append(frame);
  reader.showModal();
  reader.onclose = () => frame.remove();
});

function mapTitle(item) {
  if (item.category === 'Topographic maps') {
    const m = item.title.match(/^([A-Z]{2}) (.+?) [0-9]{8} TM geo$/i);
    if (m) return m[2] + ' · ' + m[1];
  }
  return item.title;
}

function result(item, image, subtext) {
  const el = node('a', 'result');
  if (!setLink(el, item.url)) return document.createDocumentFragment();
  const badgeCls = image === 'map' || image === 'pin' ? 'result-badge is-map'
    : image === 'globe' ? 'result-badge is-wiki'
    : image === 'chat' ? 'result-badge is-chat'
    : 'result-badge';
  const badge = node('span', badgeCls);
  badge.append(icon(image));
  const body = node('span');
  body.append(node('strong', null, mapTitle(item)));
  if (subtext) body.append(node('small', null, subtext));
  const trailing = el.dataset.reader || el.dataset.map || el.dataset.chat ? 'chevronRight' : 'external';
  el.append(badge, body, icon(trailing));
  return el;
}

function listing(root, items, fn, limit = 16) {
  let count = 0;
  function appendItems() {
    more.remove();
    const fragment = document.createDocumentFragment();
    for (const item of items.slice(count, count + limit)) fragment.append(fn(item));
    count += limit;
    if (count < items.length) fragment.append(more);
    root.append(fragment);
  }
  const more = operation('down', 'Show more', appendItems);
  more.classList.add('more');
  appendItems();
}

// Unified Library search + topic catalog.
const findInput = $('#find-input'), findButtons = all('#find-filters button');
const findIcons = { guides: 'document', wikipedia: 'globe', collections: 'books', places: 'pin', chats: 'chat' };
let findBatch = null, findScope = 'all', focusSearch = false;
if (/Mac|iPhone|iPad/.test(navigator.platform)) $('nav kbd').textContent = '⌘K';

function focusFindInput() {
  focusSearch = false;
  $('#primary').scrollTop = 0;
  findInput.focus();
  findInput.select();
}

document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && narrowRail() && $('#chat').classList.contains('rail-open') && !$('dialog[open]')) {
    setRailOpen(false);
    return;
  }
  if (!(e.ctrlKey || e.metaKey) || e.shiftKey || e.altKey || e.isComposing || e.key.toLowerCase() !== 'k' || $('dialog[open]')) return;
  e.preventDefault();
  if (page === 'library') focusFindInput();
  else { focusSearch = true; location.hash = 'library'; }
});

function scopeLabel(button) {
  return button.querySelector('span')?.textContent || button.textContent;
}

function selectScope(button) {
  findScope = button.dataset.scope;
  for (const b of findButtons) b.setAttribute('aria-pressed', String(b === button));
  button.focus({ preventScroll: true });
  $('#primary').scrollTop = 0;
  if (!findBatch) return;
  for (const group of findBatch.groups) renderMatches(group);
  updateSearchStatus();
}
for (const button of findButtons) button.onclick = () => selectScope(button);

function matchPattern(query) {
  const words = query.match(/[\p{L}\p{N}]+/gu);
  return words ? new RegExp('(' + words.sort((a, b) => b.length - a.length).join('|') + ')', 'giu') : null;
}

function findRow(item, scope) {
  const row = result(item, findIcons[scope], item.snippet);
  const body = row.children[1];
  if (!body) return row;
  const small = body.querySelector('small');
  if (small && findBatch.pattern) {
    const parts = small.textContent.split(findBatch.pattern);
    small.replaceChildren(...parts.map((part, i) => i % 2 ? node('mark', null, part) : part));
  }
  if (item.source && (scope === 'collections' || scope === 'guides')) {
    const source = scope === 'guides' && Object.hasOwn(groups, item.source) ? groups[item.source] : item.source;
    body.append(node('span', 'find-source', source));
  }
  return row;
}

function updateFilterBadges() {
  if (!findBatch) return;
  let total = 0, anyMore = false, anyLoading = false;
  for (const g of findBatch.groups) {
    const badge = g.button.querySelector('.tab-count');
    if (g.loading) {
      anyLoading = true;
      badge.hidden = true;
      g.button.classList.remove('is-empty');
    } else {
      const n = g.rows.length;
      total += n;
      if (g.more) anyMore = true;
      badge.textContent = n + (g.more ? '+' : '');
      badge.hidden = false;
      g.button.classList.toggle('is-empty', n === 0 && !g.failed);
    }
  }
  const allBadge = findButtons[0].querySelector('.tab-count');
  if (anyLoading && total === 0) {
    allBadge.hidden = true;
  } else {
    allBadge.textContent = total + (anyMore ? '+' : '');
    allBadge.hidden = false;
  }
}

function updateSearchStatus() {
  updateFilterBadges();
  const list = findBatch.groups.filter(g => findScope === 'all' || g.scope === findScope);
  const pendingSearch = list.some(g => g.loading);
  const matched = list.filter(g => g.rows.length).map(g => scopeLabel(g.button));
  const failed = list.filter(g => g.failed);
  const statusEl = $('#find-status');
  const empty = !matched.length && !pendingSearch && failed.length < list.length;
  statusEl.className = empty ? 'empty' : 'visually-hidden';
  if (empty) statusEl.textContent = 'No matches for “' + findBatch.query + '”' + (findScope === 'all' ? '' : ' in ' + scopeLabel(list[0].button)) + '. Try a shorter search or check the spelling.';
  else if (pendingSearch) statusEl.textContent = 'Searching the library…';
  else statusEl.textContent = (matched.length ? 'Matches in ' + matched.join(', ') + '. ' : '') + failed.map(g => scopeLabel(g.button) + ' unavailable.').join(' ');
}

function previewMatches(rows, scope) {
  if (scope !== 'guides') return rows.slice(0, 2);
  const seen = new Map();
  for (const row of rows) {
    const key = row.url.split('#')[0];
    if (!seen.has(key)) seen.set(key, row);
    if (seen.size === 2) break;
  }
  return [...seen.values()];
}

function renderMatches(group) {
  const { root, rows, scope, button, loading, warning, failed, more } = group;
  const overall = findScope === 'all';
  root.hidden = (!overall && findScope !== scope) || (!rows.length && !loading && !warning && !failed);
  if (root.hidden) return;
  const label = scopeLabel(button);
  const header = node('div', 'find-heading');
  header.append(node('h2', null, label));
  const visible = overall ? previewMatches(rows, scope) : rows;
  if (overall && (more || rows.length > visible.length)) {
    const view = node('button', 'text-button', 'View all');
    view.type = 'button';
    view.setAttribute('aria-label', 'View all ' + label + ' results');
    view.onclick = () => selectScope(button);
    header.append(view);
  }
  const card = node('div', 'find-card');
  if (warning) card.append(node('p', 'warning', warning));
  for (const item of visible) card.append(findRow(item, scope));
  if (loading) card.append(wait('Searching ' + label + '…'));
  else if (failed) card.append(errorBox('Couldn’t load ' + label + ' results.', () => fetchMatches(group)));
  else if (!overall && more) {
    const next = operation('down', 'Show more', () => fetchMatches(group));
    next.classList.add('more');
    card.append(next);
  }
  root.replaceChildren(header, card);
}

async function fetchMatches(group) {
  const { controller, query } = findBatch;
  const offset = group.rows.length;
  group.loading = true;
  group.failed = false;
  renderMatches(group);
  updateSearchStatus();
  try {
    const params = new URLSearchParams({ q: query, scope: group.scope, offset });
    const data = await getApi('find?' + params, controller.signal);
    if (controller.signal.aborted) return;
    group.rows.push(...data.results);
    group.more = data.more && data.results.length > 0;
    group.warning = data.warning;
  } catch {
    if (controller.signal.aborted) return;
    group.failed = true;
  }
  group.loading = false;
  renderMatches(group);
  updateSearchStatus();
  if (offset && page === 'library' && findScope === group.scope && document.activeElement === document.body) {
    group.root.querySelectorAll('.result')[offset]?.focus({ preventScroll: true });
  }
}

function searchKit() {
  const query = findInput.value.trim();
  $('#find-reset-input').hidden = !findInput.value.length;
  findBatch?.controller.abort();
  findBatch = null;
  $('#find-results').replaceChildren();
  $('#find-status').textContent = '';
  for (const b of findButtons) {
    b.classList.remove('is-empty');
    const c = b.querySelector('.tab-count');
    if (c) c.hidden = true;
  }
  const searching = Boolean(query);
  $('#library').classList.toggle('has-query', searching);
  $('#library-search-pane').hidden = !searching;
  $('#library-browse-pane').hidden = searching;
  $('#primary').scrollTop = 0;
  if (!searching) return;
  const groupsList = findButtons.slice(1).map(button => {
    const root = node('section', 'find-group');
    root.setAttribute('aria-label', scopeLabel(button) + ' results');
    $('#find-results').append(root);
    return { button, root, scope: button.dataset.scope, rows: [], loading: true };
  });
  findBatch = { query, groups: groupsList, controller: new AbortController(), pattern: matchPattern(query) };
  groupsList.forEach(fetchMatches);
}

$('#find-form').onsubmit = e => { e.preventDefault(); searchKit(); };
findInput.oninput = () => {
  $('#find-reset-input').hidden = !findInput.value.length;
  if (!findInput.value.trim()) searchKit();
};
findInput.onkeydown = e => {
  if (e.key === 'Escape' && findInput.value) {
    e.preventDefault();
    findInput.value = '';
    searchKit();
  }
};
$('#find-reset-input').onclick = () => { findInput.value = ''; searchKit(); findInput.focus(); };
$('#find-clear').onclick = () => { findInput.value = ''; searchKit(); findInput.focus(); };

// The catalog is grouped by need so each shelf is useful, even on a phone.
let localShelfLabel = 'Local resources';
let priorityDocs = [
  'Emergency-contacts.pdf', 'Household-Inventory.md', 'Food-after-a-power-outage.pdf',
  'RedCross-Power-Outage-Safety-Checklist.pdf', 'CDC-Make-Water-Safe-During-an-Emergency.pdf',
  'RDPO-Emergency-Toilet-Guidebook-2025.pdf', 'Hesperian-Where-There-Is-No-Doctor-2025.pdf',
];
const groups = {
  'Household & equipment': 'Household & equipment',
  'Local resources': localShelfLabel, 'Printable maps': 'Maps', 'Topographic maps': 'Maps',
  'Chemistry household': 'Home & repairs', 'House safety': 'Home & repairs', 'Repair tools skills': 'Home & repairs',
  'Childbirth pediatrics': 'Children & family', 'Family ops': 'Children & family', 'Mental health kids': 'Children & family',
  'Death and dying': 'Health & first aid', 'Dental': 'Health & first aid', 'Medical': 'Health & first aid',
  'Infection control': 'Health & first aid', 'First aid wilderness': 'Health & first aid',
  'Food cooking': 'Food & nutrition', 'Food preservation': 'Food & nutrition', 'Food storage': 'Food & nutrition', 'Nutrition': 'Food & nutrition',
  'Gardening foraging pnw': 'Garden & foraging', 'Law wa': 'Community & records', 'Money paperwork': 'Community & records',
  'Security community barter': 'Community & records', 'Local hazards': 'Natural hazards', 'Wildfire smoke heat': 'Natural hazards',
  'Navigation knots': 'Travel & navigation', 'Vehicles': 'Travel & navigation', 'Pets livestock': 'Animals',
  'Radio comms': 'Radio & phones', 'Shelter heating energy': 'Shelter & power',
  'Water sanitation': 'Water & sanitation', 'Espanol': 'Español',
};
let shelfNames = ['All guides', 'Household & equipment', localShelfLabel, 'Health & first aid', 'Water & sanitation', 'Food & nutrition', 'Shelter & power', 'Natural hazards', 'Maps', 'Offline collections', 'Children & family', 'Home & repairs', 'Radio & phones', 'Travel & navigation', 'Animals', 'Garden & foraging', 'Community & records', 'Español'];
const docs = $('#documents');
let category = localShelfLabel, catalog = [], loaded = false, loading = null, papers = null;
let siteConfig = null;

function wireExampleButtons() {
  all('[data-example]').forEach(button => button.onclick = () => {
    input.value = button.querySelector('span').textContent;
    resizeInput();
    input.focus();
    input.setSelectionRange(input.value.length, input.value.length);
  });
}

function applySiteConfig(cfg) {
  if (!cfg || typeof cfg !== 'object') return;
  siteConfig = cfg;
  const loc = cfg.location || {};
  const contacts = cfg.contacts || {};
  if (loc.region_label) {
    const prevLocal = localShelfLabel;
    localShelfLabel = loc.region_label;
    groups['Local resources'] = localShelfLabel;
    shelfNames = shelfNames.map(s => s === prevLocal ? localShelfLabel : s);
    if (category === prevLocal) category = localShelfLabel;
  }
  if (Array.isArray(cfg.priority_docs) && cfg.priority_docs.length) {
    priorityDocs = cfg.priority_docs;
  }
  const badgeText = $('#home-badge span:last-child');
  if (badgeText && !status?.pdfs && loc.city) {
    badgeText.textContent = 'Offline & ready · ' + loc.city;
  }
  if (Array.isArray(cfg.examples) && cfg.examples.length) {
    const grid = $('#example-grid');
    if (grid) {
      grid.replaceChildren();
      for (const ex of cfg.examples) {
        const btn = node('button');
        btn.setAttribute('data-example', '');
        btn.append(icon(ex.icon || 'document'), node('span', null, ex.prompt || ''), icon('rise'));
        grid.append(btn);
      }
      wireExampleButtons();
    }
  }
  if (Array.isArray(cfg.quick_links)) {
    const bar = $('#shortcuts');
    const wikiLink = $('#wiki-home');
    if (bar && wikiLink) {
      const label = bar.querySelector('.shortcuts-label') || node('span', 'shortcuts-label', 'Quick access');
      bar.replaceChildren(label);
      for (const ql of cfg.quick_links) {
        const a = node('a');
        a.append(icon(ql.icon || 'document'), ql.label || '');
        if (setLink(a, ql.url)) bar.append(a);
      }
      bar.append(wikiLink);
    }
  }
  if ($('#numbers-eyebrow') && loc.region_label) $('#numbers-eyebrow').textContent = loc.region_label;
  if ($('#emergency-num') && contacts.emergency_number) $('#emergency-num').textContent = contacts.emergency_number;
  if ($('#emergency-headline') && contacts.emergency_headline) $('#emergency-headline').textContent = contacts.emergency_headline;
  if ($('#emergency-note') && contacts.emergency_note) $('#emergency-note').textContent = contacts.emergency_note;
  if (Array.isArray(contacts.directory) && $('#contact-directory')) {
    const dl = $('#contact-directory');
    dl.replaceChildren();
    for (const item of contacts.directory) {
      const row = node('div');
      const dt = node('dt', null, item.label || '');
      if (item.short_note) dt.append(node('small', null, item.short_note));
      const dd = node('dd');
      const a = node('a', 'phone-link', item.phone || '');
      a.href = 'tel:' + String(item.phone || '').replace(/[^0-9+]/g, '');
      dd.append(a);
      row.append(dt, dd);
      dl.append(row);
    }
  }
  if (Array.isArray(contacts.hospitals) && $('#hospital-directory')) {
    const dl = $('#hospital-directory');
    dl.replaceChildren();
    $('#hospitals-heading').hidden = !contacts.hospitals.length;
    dl.hidden = !contacts.hospitals.length;
    for (const h of contacts.hospitals) {
      const row = node('div');
      const dt = node('dt');
      const locA = node('a', null, h.name || '');
      locA.setAttribute('data-location', '');
      locA.href = '#maps/' + h.lat + ',' + h.lon;
      locA.setAttribute('aria-label', (h.name || 'Hospital') + ' on the map');
      locA.append(icon('pin'));
      locA.onclick = () => $('#numbers').close();
      dt.append(locA);
      if (h.address) dt.append(node('small', null, h.address));
      const dd = node('dd');
      if (h.phone) {
        const ph = node('a', 'phone-link', h.phone);
        ph.href = 'tel:' + String(h.phone).replace(/[^0-9+]/g, '');
        dd.append(ph);
      }
      row.append(dt, dd);
      dl.append(row);
    }
  }
  if (Array.isArray(contacts.radio) && $('#radio-directory')) {
    const strip = $('#radio-directory');
    strip.replaceChildren();
    $('#radio-heading').hidden = !contacts.radio.length;
    strip.hidden = !contacts.radio.length;
    for (const r of contacts.radio) {
      const box = node('div');
      box.append(node('strong', null, r.station || ''), node('span', null, r.frequency || ''));
      strip.append(box);
    }
  }
  const sheet = $('#contact-sheet-link');
  if (sheet && contacts.sheet_filename) {
    setLink(sheet, '/files/library/local/' + encodeURIComponent(contacts.sheet_filename));
  }
}

async function loadSiteConfig() {
  try {
    const cfg = await getApi('config');
    applySiteConfig(cfg);
  } catch {}
}

function itemShelf(item) { return groups[item.category] || item.category; }

function formatDocument(item) {
  const isWiki = item.kind === 'book' && /wikipedia/i.test(item.title);
  const iconName = isWiki ? 'globe' : item.kind === 'book' ? 'books' : item.shelf === 'Maps' ? 'map' : 'document';
  let sub;
  if (isWiki) sub = 'Offline encyclopedia';
  else if (item.kind === 'book') sub = 'Offline collection';
  else if (item.category === 'Topographic maps') sub = 'USGS topographic map · PDF';
  else if (category === shelfNames[0]) sub = item.shelf + ' · PDF';
  else sub = item.category === 'Printable maps' ? 'Printable map · PDF' : 'PDF guide';
  return result(item, iconName, sub);
}

function renderDocs() {
  const visible = catalog.filter(item => category === shelfNames[0] || item.shelf === category);
  const head = $('#shelf-head');
  head.replaceChildren(
    node('h2', null, category),
    node('span', 'shelf-count', visible.length + (visible.length === 1 ? ' item' : ' items'))
  );
  docs.replaceChildren();
  all('#categories button').forEach(btn => btn.setAttribute('aria-pressed', String(btn.dataset.name === category)));
  $('#filter').value = category;
  if (visible.length) listing(docs, visible, formatDocument, 18);
}

function chooseShelf(name) {
  category = name;
  renderDocs();
  const container = $('.catalog');
  if (container.getBoundingClientRect().top < $('#mast').offsetHeight)
    container.scrollIntoView({ block: 'start' });
}

function prepareShelves() {
  const counts = new Map([[shelfNames[0], catalog.length]]);
  for (const item of catalog) counts.set(item.shelf, (counts.get(item.shelf) || 0) + 1);
  const labels = [...new Set([...shelfNames, ...counts.keys()])].filter(name => counts.has(name));
  const filter = $('#filter'), categories = $('#categories');
  filter.replaceChildren();
  categories.replaceChildren();
  for (const name of labels) {
    const button = node('button', null, name);
    button.type = 'button';
    button.append(node('small', null, counts.get(name)));
    button.dataset.name = name;
    button.onclick = () => chooseShelf(name);
    categories.append(button);
    const opt = node('option', null, name + ' (' + counts.get(name) + ')');
    opt.value = name;
    filter.append(opt);
  }
  filter.onchange = () => chooseShelf(filter.value);
  if (!labels.includes(category)) category = shelfNames[0];
}

async function loadLibrary() {
  if (loaded) return;
  if (loading) return loading;
  docs.replaceChildren(wait('Opening the library…'));
  loading = (async () => {
    try {
      papers = papers || await getApi('references');
      const rank = item => {
        const n = priorityDocs.findIndex(name => item.url.endsWith('/' + name));
        return n < 0 ? priorityDocs.length : n;
      };
      catalog = papers.items.map(item => ({ ...item, shelf: itemShelf(item) })).sort((a, b) => rank(a) - rank(b));
      const books = await getApi('books').catch(() => ({ items: [] }));
      const sortedBooks = books.items.slice().sort((a, b) => Number(/wikipedia/i.test(b.title)) - Number(/wikipedia/i.test(a.title)));
      catalog.push(...sortedBooks.map(item => ({ ...item, kind: 'book', shelf: 'Offline collections' })));
      $('#catalog-info').textContent = papers.items.length + ' guides and maps' + (books.items.length ? ' · ' + books.items.length + ' offline collection' + (books.items.length === 1 ? '' : 's') + ' including Wikipedia' : '') + '. Search everything below or browse by topic.';
      prepareShelves();
      renderDocs();
      loaded = books.items.length > 0;
    } catch {
      docs.replaceChildren(errorBox('Could not load the catalog. Check the drive connection.', loadLibrary));
    } finally { loading = null; }
  })();
  return loading;
}

all('#shortcuts a, #numbers a[href$=".pdf"]').forEach(a => { if (a.getAttribute('href')) setLink(a, a.href); });

let mapSelection = null;
function selectPlace(pos, title) {
  const button = $('#ask-place');
  button.hidden = !pos;
  if (!pos) { mapSelection = null; return; }
  const url = mapBase + '?lat=' + pos.lat + '&lon=' + pos.lon + '&zoom=15';
  const label = (title && title !== 'Map pin') ? title : 'Map pin · ' + pos.lat.toFixed(5) + ', ' + pos.lon.toFixed(5);
  mapSelection = { url, title: label };
  button.title = 'Ask about ' + label;
  $('#wide-map').href = url;
}
$('#ask-place').onclick = () => {
  if (mapSelection) askAbout(mapSelection.url, mapSelection.title);
};

window.addEventListener('message', e => {
  if (e.origin !== new URL(mapBase).origin || e.source !== $('#map-frame').contentWindow ||
      e.data?.type !== 'map-selection') return;
  const { lat, lon, title } = e.data;
  const pos = coordinates(mapBase + '?lat=' + encodeURIComponent(lat) + '&lon=' + encodeURIComponent(lon));
  if (pos) selectPlace(pos, typeof title === 'string' ? title.slice(0, 160) : '');
});

$('#map-frame').addEventListener('load', syncMapTheme);

async function showMap(pos) {
  const frame = $('#map-frame'), message = $('#map-message');
  const url = pos ? mapBase + '?lat=' + pos.lat + '&lon=' + pos.lon + '&zoom=15' : mapBase;
  if (frame.src !== url) {
    $('#wide-map').href = url;
    const anchor = pos && all('a[href^="#maps/"]').find(a => a.hash === location.hash && a.closest('#numbers'));
    selectPlace(pos, anchor?.textContent);
  }
  if (!status?.maps) {
    frame.hidden = true;
    message.hidden = false;
    message.replaceChildren(wait('Opening the map…'));
    await readStatus();
    if (!status?.maps) {
      message.replaceChildren(errorBox('The interactive map is unavailable. You can still open the printable maps.', () => showMap(pos)));
      return;
    }
  }
  message.hidden = true;
  frame.hidden = false;
  if (frame.src !== url) frame.src = url;
  else syncMapTheme();
}

async function listMaps() {
  const list = $('#paper-list');
  list.replaceChildren(wait('Opening maps…'));
  try {
    papers = papers || await getApi('references');
    const maps = papers.items.filter(item => item.category === 'Printable maps');
    const topo = papers.items.filter(item => item.category === 'Topographic maps');
    const city = (siteConfig?.location?.city || '').toLowerCase();
    if (city) maps.sort((a, b) => Number(b.title.toLowerCase().includes(city)) - Number(a.title.toLowerCase().includes(city)));
    list.replaceChildren();
    const card = node('div', 'find-card');
    for (const item of maps) card.append(result(item, 'map', 'Printable map · PDF'));
    list.append(card);
    if (topo.length) {
      const details = node('details', 'sources');
      details.append(node('summary', null, 'USGS topographic maps (' + topo.length + ')'));
      for (const item of topo) details.append(result(item, 'map', 'USGS topographic map · PDF'));
      list.append(details);
    }
  } catch {
    list.replaceChildren(errorBox('Could not open printable maps.', listMaps));
  }
}

$('#paper').onclick = () => { $('#paper-maps').showModal(); listMaps(); };
if (new URL(location.href).searchParams.has('map')) {
  const pos = coordinates(location.href);
  if (pos) history.replaceState(null, '', location.pathname + '#maps/' + pos.lat + ',' + pos.lon);
}

window.addEventListener('hashchange', showPage);
window.addEventListener('resize', () => {
  resizeInput();
  scrollLatest();
  if (!narrowRail()) $('#rail-backdrop').hidden = true;
});

renderThemeButton();
loadSiteConfig();
refreshChatList();
readStatus();
showPage();
