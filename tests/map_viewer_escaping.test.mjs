import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import { registerHooks } from 'node:module';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '..');
const MAKE_OVERLAY = path.join(REPO_ROOT, 'apps/maps/src/make_overlay.py');
const APP_JS = path.join(REPO_ROOT, 'maps/viewer/app.js');

const VOID_TAGS = new Set(['br', 'hr', 'img', 'input', 'link', 'meta']);

function decodeEntities(text) {
  return text.replace(/&(amp|lt|gt|quot|#39);/g, (_, ent) => (
    { amp: '&', lt: '<', gt: '>', quot: '"', '#39': "'" }[ent]
  ));
}

class MockTextNode {
  constructor(text) {
    this.nodeType = 3;
    this.data = String(text);
    this.parentNode = null;
  }
  get textContent() {
    return this.data;
  }
  set textContent(v) {
    this.data = String(v ?? '');
  }
}

class MockContainer {
  constructor(nodeType) {
    this.nodeType = nodeType;
    this.childNodes = [];
    this.parentNode = null;
  }
  get children() {
    return this.childNodes.filter((n) => n.nodeType === 1);
  }
  get textContent() {
    return this.childNodes.map((n) => n.textContent).join('');
  }
  set textContent(v) {
    this.childNodes = v === '' || v == null ? [] : [new MockTextNode(String(v))];
    for (const c of this.childNodes) c.parentNode = this;
  }
  appendChild(node) {
    if (node.nodeType === 11) {
      for (const child of [...node.childNodes]) this.appendChild(child);
      node.childNodes = [];
      return node;
    }
    if (node.parentNode) {
      const idx = node.parentNode.childNodes.indexOf(node);
      if (idx >= 0) node.parentNode.childNodes.splice(idx, 1);
    }
    node.parentNode = this;
    this.childNodes.push(node);
    return node;
  }
  append(...items) {
    for (const item of items) {
      if (typeof item === 'string') {
        this.appendChild(new MockTextNode(item));
      } else if (item) {
        this.appendChild(item);
      }
    }
  }
  replaceChildren(...items) {
    for (const c of this.childNodes) c.parentNode = null;
    this.childNodes = [];
    this.append(...items);
  }
  querySelectorAll(selector) {
    const matches = [];
    const visit = (node) => {
      for (const child of node.children) {
        if (matchesSelector(child, selector)) matches.push(child);
        visit(child);
      }
    };
    visit(this);
    return matches;
  }
  querySelector(selector) {
    return this.querySelectorAll(selector)[0] || null;
  }
}

class MockDocumentFragment extends MockContainer {
  constructor() {
    super(11);
  }
}

class MockElement extends MockContainer {
  constructor(tagName) {
    super(1);
    this.tagName = String(tagName).toUpperCase();
    this.attributes = new Map();
    this.style = {};
    this.dataset = {};
    this.className = '';
    this.id = '';
    this.type = '';
    this.value = '';
    this.checked = false;
    this.disabled = false;
    this.hidden = false;
    this.listeners = new Map();
    this.classList = {
      _set: new Set(),
      add: (...cls) => cls.forEach((c) => this.classList._set.add(c)),
      remove: (...cls) => cls.forEach((c) => this.classList._set.delete(c)),
      toggle: (c, force) => {
        const on = force ?? !this.classList._set.has(c);
        on ? this.classList._set.add(c) : this.classList._set.delete(c);
        return on;
      },
      contains: (c) => this.classList._set.has(c),
    };
  }
  setAttribute(name, val) {
    const k = name.toLowerCase();
    const s = String(val);
    this.attributes.set(k, s);
    if (k === 'class') this.className = s;
    if (k === 'id') this.id = s;
    if (k === 'type') this.type = s;
    if (k === 'checked') this.checked = true;
    if (k.startsWith('data-')) {
      const prop = k.slice(5).replace(/-([a-z])/g, (_, c) => c.toUpperCase());
      this.dataset[prop] = s;
    }
  }
  getAttribute(name) {
    return this.attributes.get(name.toLowerCase()) ?? null;
  }
  addEventListener(type, fn) {
    const list = this.listeners.get(type) || [];
    list.push(fn);
    this.listeners.set(type, list);
  }
  get innerHTML() {
    return serializeChildren(this);
  }
  set innerHTML(html) {
    this.replaceChildren();
    parseHTMLInto(String(html), this);
  }
}

function serializeChildren(container) {
  return container.childNodes.map((n) => {
    if (n.nodeType === 3) {
      return n.data.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
    }
    const tag = n.tagName.toLowerCase();
    if (VOID_TAGS.has(tag)) return `<${tag}>`;
    return `<${tag}>${serializeChildren(n)}</${tag}>`;
  }).join('');
}

function parseAttributes(attrText, el) {
  const re = /([a-zA-Z0-9_:-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?/g;
  let m;
  while ((m = re.exec(attrText)) !== null) {
    const [, name, dq, sq, bare] = m;
    const rawVal = dq ?? sq ?? bare ?? '';
    el.setAttribute(name, decodeEntities(rawVal));
    if (name.toLowerCase() === 'style') {
      for (const decl of rawVal.split(';')) {
        const idx = decl.indexOf(':');
        if (idx > 0) {
          const prop = decl.slice(0, idx).trim();
          const val = decl.slice(idx + 1).trim();
          el.style[prop] = val;
        }
      }
    }
  }
}

function parseHTMLInto(html, root) {
  const stack = [root];
  const tagRe = /<\/?([a-zA-Z][a-zA-Z0-9-]*)([^>]*)>/g;
  let lastIndex = 0;
  let m;
  while ((m = tagRe.exec(html)) !== null) {
    if (m.index > lastIndex) {
      stack[stack.length - 1].appendChild(new MockTextNode(decodeEntities(html.slice(lastIndex, m.index))));
    }
    const full = m[0];
    const tag = m[1].toLowerCase();
    const attrs = m[2] || '';
    if (full.startsWith('</')) {
      for (let i = stack.length - 1; i > 0; i--) {
        if (stack[i].tagName.toLowerCase() === tag) {
          stack.length = i;
          break;
        }
      }
    } else {
      const el = new MockElement(tag);
      parseAttributes(attrs, el);
      stack[stack.length - 1].appendChild(el);
      if (!VOID_TAGS.has(tag) && !full.endsWith('/>')) {
        stack.push(el);
      }
    }
    lastIndex = tagRe.lastIndex;
  }
  if (lastIndex < html.length) {
    stack[stack.length - 1].appendChild(new MockTextNode(decodeEntities(html.slice(lastIndex))));
  }
}

function matchesSelector(el, selector) {
  if (selector.startsWith('.')) {
    const [cls, attrPart] = selector.slice(1).split('[');
    const hasCls = (el.className || '').split(/\s+/).includes(cls);
    if (!hasCls) return false;
    if (!attrPart) return true;
    const attrName = attrPart.replace(/\]$/, '');
    return el.attributes.has(attrName.toLowerCase());
  }
  if (selector.startsWith('[')) {
    const inner = selector.slice(1, -1);
    const eq = inner.indexOf('=');
    if (eq < 0) return el.attributes.has(inner.toLowerCase());
    const k = inner.slice(0, eq).toLowerCase();
    const v = inner.slice(eq + 1).replace(/^["']|["']$/g, '');
    return el.attributes.get(k) === v;
  }
  return el.tagName.toLowerCase() === selector.toLowerCase();
}

const popups = [];
let latestMap = null;

registerHooks({
  resolve(specifier, context, nextResolve) {
    if (specifier === './lib/maplibre-gl.mjs') {
      return { url: 'planbee-test:maplibre-mock', shortCircuit: true };
    }
    return nextResolve(specifier, context);
  },
  load(url, context, nextLoad) {
    if (url === 'planbee-test:maplibre-mock') {
      return {
        format: 'module',
        shortCircuit: true,
        source: `
          export class Map {
            constructor(opts) {
              this.opts = opts;
              this.sources = new globalThis.Map();
              this.layers = new globalThis.Map();
              this.handlers = new globalThis.Map();
              this.layerHandlers = new globalThis.Map();
              this._canvas = { style: {} };
              globalThis.__setLatestMap(this);
            }
            addControl() {}
            getCanvas() { return this._canvas; }
            getCenter() { return { lat: 47.6144, lng: -122.1923 }; }
            getZoom() { return 12; }
            flyTo() {}
            jumpTo() {}
            setStyle() {}
            getSource(id) { return this.sources.get(id); }
            addSource(id, src) { this.sources.set(id, src); }
            getLayer(id) { return this.layers.get(id); }
            addLayer(layer) { this.layers.set(layer.id, { ...layer, layout: { ...(layer.layout || {}) } }); }
            setLayoutProperty(id, k, v) { const l = this.layers.get(id); if (l) l.layout[k] = v; }
            setFilter(id, flt) { const l = this.layers.get(id); if (l) l.filter = flt; }
            on(event, layerOrFn, maybeFn) {
              if (typeof layerOrFn === 'function') {
                const list = this.handlers.get(event) || [];
                list.push(layerOrFn);
                this.handlers.set(event, list);
              } else {
                const key = event + ':' + layerOrFn;
                const list = this.layerHandlers.get(key) || [];
                list.push(maybeFn);
                this.layerHandlers.set(key, list);
              }
            }
            once(event, fn) { this.on(event, fn); }
            async emitLoad() {
              for (const fn of this.handlers.get('load') || []) await fn();
            }
            emitLayerClick(layerId, feature) {
              const key = 'click:' + layerId;
              for (const fn of this.layerHandlers.get(key) || []) {
                fn({
                  features: [feature],
                  lngLat: { lng: feature.geometry.coordinates[0], lat: feature.geometry.coordinates[1] },
                  preventDefault() {},
                });
              }
            }
          }
          export class NavigationControl {}
          export class ScaleControl {}
          export class FullscreenControl {}
          export class Marker {
            setLngLat() { return this; }
            addTo() { return this; }
            remove() {}
          }
          export class Popup {
            constructor() {
              this.content = globalThis.document.createElement('div');
              this.content.className = 'maplibregl-popup-content';
            }
            setLngLat(ll) { this.lngLat = ll; return this; }
            setHTML(html) {
              this.content.innerHTML = html;
              return this;
            }
            setDOMContent(node) {
              this.content.replaceChildren(node);
              return this;
            }
            addTo() {
              globalThis.__recordPopup(this);
              return this;
            }
          }
        `,
      };
    }
    return nextLoad(url, context);
  },
});

test('maps/viewer/app.js renders crafted properties.type as literal text across checkbox, popup, and legend', async () => {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'planbee-overlay-test-'));
  try {
    const seqPath = path.join(tmpDir, 'input.geojsonseq');
    const outPath = path.join(tmpDir, 'local-facilities.geojson');

    const craftedType = 'clinic_<em data-probe="type">tag</em>';
    const expectedTypeLabel = 'clinic <em data-probe="type">tag</em>';

    const seqRecords = [
      {
        type: 'Feature',
        geometry: { type: 'Point', coordinates: [-122.19, 47.61] },
        properties: {
          amenity: craftedType,
          name: 'Harbor <b data-probe="name">Clinic</b>',
          'addr:housenumber': '100',
          'addr:street': 'Main <i data-probe="addr">St</i>',
          operator: 'City & <span data-probe="op">County</span>',
        },
      },
      {
        type: 'Feature',
        geometry: { type: 'Point', coordinates: [-122.20, 47.62] },
        properties: {
          emergency: 'ambulance_station',
          name: 'Aid Unit 1',
        },
      },
    ];
    fs.writeFileSync(
      seqPath,
      seqRecords.map((r) => '\x1e' + JSON.stringify(r)).join('\n') + '\n',
      'utf8',
    );

    execFileSync('python3', [MAKE_OVERLAY, outPath, seqPath], { stdio: 'pipe' });
    const overlayData = JSON.parse(fs.readFileSync(outPath, 'utf8'));

    // Verify make_overlay.py data expectations: raw unescaped strings in FeatureCollection
    assert.equal(overlayData.type, 'FeatureCollection');
    assert.equal(overlayData.features.length, 2);
    assert.equal(overlayData.features[0].properties.type, craftedType);
    assert.equal(overlayData.features[1].properties.type, 'ambulance_station');

    // Also include a prototype-key type ("toString"), a properties.kind fallback,
    // a LineString with markup, and an RFC 7946 null-properties feature
    overlayData.features.push(
      {
        type: 'Feature',
        geometry: { type: 'Point', coordinates: [-122.21, 47.63] },
        properties: { type: 'toString', name: 'Proto Check' },
      },
      {
        type: 'Feature',
        geometry: { type: 'Point', coordinates: [-122.215, 47.635] },
        properties: { kind: 'shelter_<u data-probe="kind">B</u>', name: 'Kind Fallback' },
      },
      {
        type: 'Feature',
        geometry: { type: 'LineString', coordinates: [[-122.19, 47.61], [-122.20, 47.62]] },
        properties: {
          type: 'walk_route_A',
          name: 'Corridor <b data-probe="line-name">North</b>',
          note: 'Watch <i data-probe="line-note">bridge</i>',
        },
      },
      {
        type: 'Feature',
        geometry: { type: 'Point', coordinates: [-122.22, 47.64] },
        properties: null,
      },
    );

    const elements = new Map();
    const getEl = (id) => {
      if (!elements.has(id)) {
        const el = new MockElement('div');
        el.id = id;
        if (id === 'hillshade') el.checked = true;
        elements.set(id, el);
      }
      return elements.get(id);
    };

    globalThis.__setLatestMap = (m) => { latestMap = m; };
    globalThis.__recordPopup = (p) => { popups.push(p); };

    globalThis.location = {
      origin: 'http://127.0.0.1:8081',
      search: '',
      protocol: 'http:',
      hostname: '127.0.0.1',
    };
    globalThis.document = {
      body: new MockElement('body'),
      documentElement: new MockElement('html'),
      getElementById: getEl,
      createElement: (tag) => new MockElement(tag),
      createTextNode: (t) => new MockTextNode(t),
      createDocumentFragment: () => new MockDocumentFragment(),
      querySelectorAll: () => [],
    };
    globalThis.window = {
      parent: null,
      addEventListener() {},
      print() {},
    };
    globalThis.window.parent = globalThis.window;
    globalThis.basemaps = { namedFlavor: () => ({}), layers: () => [] };
    globalThis.mlcontour = {
      DemSource: class {
        setupMaplibre() {}
        contourProtocolUrl() { return 'contour://{z}/{x}/{y}'; }
      },
    };
    globalThis.fetch = async (url) => {
      if (url === './site.json') {
        return { status: 200, json: async () => ({ center: { lon: -122.1923, lat: 47.6144, zoom: 12 } }) };
      }
      if (url === '/api/tilesets') {
        return { status: 200, json: async () => ({ basemap: { tiles: '/tiles/basemap/{z}/{x}/{y}.mvt', maxzoom: 15 } }) };
      }
      if (url === '/api/overlays') {
        return { status: 200, json: async () => ['local-facilities.geojson'] };
      }
      if (url === '/overlays/local-facilities.geojson') {
        return { status: 200, json: async () => structuredClone(overlayData) };
      }
      throw new Error(`Unexpected fetch URL in test: ${url}`);
    };

    await import(pathToFileURL(APP_JS).href);
    assert.ok(latestMap, 'expected Map instance to be created');
    await latestMap.emitLoad();

    // 1. Overlay checkbox list: no injected [data-probe] element, literal text preserved
    const overlayList = getEl('overlay-list');
    assert.equal(
      overlayList.querySelector('[data-probe]'),
      null,
      'crafted properties.type must not become markup inside #overlay-list',
    );
    const typeLabels = overlayList.querySelector('.ov-types').querySelectorAll('label');
    const craftedCheckboxLabel = typeLabels.find((l) => l.textContent.includes(expectedTypeLabel));
    assert.ok(craftedCheckboxLabel, 'expected checkbox label containing literal formatted crafted type');
    assert.match(craftedCheckboxLabel.textContent, /clinic <em data-probe="type">tag<\/em> \(1\)/);

    // Prototype-collision type ("toString") gets a real hex swatch color and count (1)
    const protoLabel = typeLabels.find((l) => l.textContent.includes('toString (1)'));
    assert.ok(protoLabel, 'expected prototype-named type to count cleanly');
    assert.match(protoLabel.querySelector('.swatch').style.background, /^#[0-9a-fA-F]{6}$/);

    // 2. Legend: no injected [data-probe] element, literal text preserved
    const legend = getEl('legend');
    assert.equal(
      legend.querySelector('[data-probe]'),
      null,
      'crafted properties.type must not become markup inside #legend',
    );
    const legendRows = legend.children;
    const craftedLegendRow = legendRows.find((r) => r.textContent === expectedTypeLabel);
    assert.ok(craftedLegendRow, 'expected legend item with literal formatted crafted type');

    // 3. Point feature popup: no injected [data-probe] element, literal text preserved
    const storedGeoJSON = latestMap.getSource('ov-local-facilities.geojson').data;
    const craftedFeature = storedGeoJSON.features[0];
    latestMap.emitLayerClick('ov-local-facilities.geojson', craftedFeature);
    assert.equal(popups.length, 1);
    const popupEl = popups[0].content;
    assert.equal(
      popupEl.querySelector('[data-probe]'),
      null,
      'crafted properties must not become markup inside map popup',
    );
    const italicType = popupEl.querySelector('i');
    assert.ok(italicType);
    assert.equal(italicType.children.length, 0);
    assert.equal(italicType.textContent, expectedTypeLabel);
    assert.ok(popupEl.textContent.includes('Harbor <b data-probe="name">Clinic</b>'));
    assert.ok(popupEl.textContent.includes('100 Main <i data-probe="addr">St</i>'));
    assert.ok(popupEl.textContent.includes('City & <span data-probe="op">County</span>'));

    // 4. Line feature popup & kind-fallback point popup also keep markup literal
    const lineFeature = storedGeoJSON.features.find((ft) => ft.geometry.type === 'LineString');
    latestMap.emitLayerClick('ov-local-facilities.geojson-line', lineFeature);
    assert.equal(popups.length, 2);
    const linePopupEl = popups[1].content;
    assert.equal(linePopupEl.querySelector('[data-probe]'), null);
    assert.ok(linePopupEl.textContent.includes('Corridor <b data-probe="line-name">North</b>'));
    assert.ok(linePopupEl.textContent.includes('Watch <i data-probe="line-note">bridge</i>'));

    const kindFeature = storedGeoJSON.features.find((ft) => ft.properties.name === 'Kind Fallback');
    latestMap.emitLayerClick('ov-local-facilities.geojson', kindFeature);
    assert.equal(popups.length, 3);
    assert.equal(popups[2].content.querySelector('[data-probe]'), null);
    assert.ok(popups[2].content.textContent.includes('shelter_<u data-probe="kind">B</u>'));

    // 5. Checkbox toggling updates legend and preserves #legend:empty when disabled
    const craftedCheckboxInput = craftedCheckboxLabel.querySelector('input');
    craftedCheckboxInput.checked = false;
    craftedCheckboxInput.onchange({ target: craftedCheckboxInput });
    assert.equal(legend.children.some((r) => r.textContent === expectedTypeLabel), false);

    craftedCheckboxInput.checked = true;
    craftedCheckboxInput.onchange({ target: craftedCheckboxInput });
    assert.equal(legend.querySelector('[data-probe]'), null);
    assert.equal(legend.children.some((r) => r.textContent === expectedTypeLabel), true);

    const groupCheckbox = overlayList.querySelector('input');
    groupCheckbox.checked = false;
    groupCheckbox.onchange({ target: groupCheckbox });
    assert.equal(legend.childNodes.length, 0, 'disabled overlay must leave #legend completely empty for CSS :empty');
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
});
