import * as maplibregl from './lib/maplibre-gl.mjs';

const $ = (id) => document.getElementById(id);
const base = location.origin;

let HOME = { center: [-122.1923, 47.6144], zoom: 12 };
try {
  const site = await (await fetch('./site.json')).json();
  if (site?.center?.lon != null && site?.center?.lat != null) {
    HOME = { center: [Number(site.center.lon), Number(site.center.lat)], zoom: Number(site.center.zoom) || 12 };
  }
  if (site?.home_label && $('home-btn')) $('home-btn').textContent = site.home_label;
} catch {}

const qs = new URLSearchParams(location.search);
const PRINT = qs.get('print');          // ?print=Title  -> clean layout for PDF export
const SHOW = qs.get('show') ? new Set(qs.get('show').split(',')) : null; // overlay types to show
const esc = (t) => String(t).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const formatType = (t) => String(t ?? '').replace(/_/g, ' ');
if (PRINT) { document.body.classList.add('printmode'); $('print-title').innerHTML = esc(PRINT) + (qs.get('sub') ? `<small>${esc(qs.get('sub'))}</small>` : ''); }
if (qs.get('contours') === '1') $('contours').checked = true;
if (qs.get('hillshade') === '0') $('hillshade').checked = false;
const tilesets = await (await fetch('/api/tilesets')).json();
const hasTerrain = !!tilesets.terrain;
const basemap = tilesets.basemap;

// ---------- terrain (hillshade + contours) ----------
let demSource = null;
if (hasTerrain) {
  demSource = new mlcontour.DemSource({
    url: base + tilesets.terrain.tiles,
    encoding: 'terrarium',
    maxzoom: tilesets.terrain.maxzoom,
    worker: true,
    cacheSize: 200,
  });
  demSource.setupMaplibre(maplibregl);
}

function buildStyle(flavorName) {
  const flavor = basemaps.namedFlavor(flavorName);
  const style = {
    version: 8,
    glyphs: base + '/fonts/{fontstack}/{range}.pbf',
    sprite: base + '/sprites/' + flavorName,
    sources: {
      protomaps: {
        type: 'vector',
        tiles: [base + basemap.tiles],
        minzoom: 0,
        maxzoom: basemap.maxzoom,
        attribution: '© OpenStreetMap contributors · Protomaps',
      },
    },
    layers: basemaps.layers('protomaps', flavor, { lang: 'en' }),
  };
  if (hasTerrain) {
    style.sources.dem = {
      type: 'raster-dem', encoding: 'terrarium', tileSize: 512,
      tiles: [base + tilesets.terrain.tiles], maxzoom: tilesets.terrain.maxzoom,
      attribution: '© Mapterhorn',
    };
    style.sources.contours = {
      type: 'vector', maxzoom: 15,
      tiles: [demSource.contourProtocolUrl({
        multiplier: 3.28084,
        thresholds: { 9: [500, 2500], 10: [200, 1000], 11: [200, 1000], 12: [100, 500], 13: [50, 250], 14: [20, 100], 15: [10, 50] },
        contourLayer: 'contours', elevationKey: 'ele', levelKey: 'level', extent: 4096, buffer: 1,
      })],
    };
    // insert hillshade just above landcover/water so labels and roads stay crisp
    const idx = style.layers.findIndex((l) => l.id.startsWith('roads') || l.id.startsWith('buildings'));
    const dark = flavorName === 'dark';
    const terrainLayers = [
      { id: 'hillshade', type: 'hillshade', source: 'dem',
        layout: { visibility: $('hillshade').checked ? 'visible' : 'none' },
        paint: { 'hillshade-exaggeration': 0.45,
          'hillshade-shadow-color': dark ? '#000' : '#473B24',
          'hillshade-highlight-color': dark ? '#333' : '#fff' } },
      { id: 'contour-lines', type: 'line', source: 'contours', 'source-layer': 'contours',
        layout: { visibility: $('contours').checked ? 'visible' : 'none' },
        paint: { 'line-color': dark ? 'rgba(255,220,160,.45)' : 'rgba(120,80,30,.55)',
          'line-width': ['match', ['get', 'level'], 1, 1.1, 0.5] } },
      { id: 'contour-labels', type: 'symbol', source: 'contours', 'source-layer': 'contours',
        filter: ['>', ['get', 'level'], 0],
        layout: { visibility: $('contours').checked ? 'visible' : 'none',
          'symbol-placement': 'line', 'text-size': 10,
          'text-field': ['concat', ['number-format', ['get', 'ele'], {}], ' ft'],
          'text-font': ['Noto Sans Regular'] },
        paint: { 'text-color': dark ? '#e8d3a8' : '#6b4a1e', 'text-halo-color': dark ? '#000' : '#fff', 'text-halo-width': 1 } },
    ];
    style.layers.splice(idx < 0 ? style.layers.length : idx, 0, ...terrainLayers);
  }
  return style;
}

const map = new maplibregl.Map({
  container: 'map',
  style: buildStyle(qs.get('flavor') || 'light'),
  center: HOME.center,
  zoom: HOME.zoom,
  hash: true,
  attributionControl: { compact: true },
  maxZoom: 19,
  canvasContextAttributes: { preserveDrawingBuffer: true }, // needed for printing
});
if (!PRINT) map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), 'top-right');
map.addControl(new maplibregl.ScaleControl({ unit: 'imperial', maxWidth: 140 }), 'bottom-left');
map.addControl(new maplibregl.ScaleControl({ unit: 'metric', maxWidth: 140 }), 'bottom-left');
if (!PRINT) map.addControl(new maplibregl.FullscreenControl(), 'top-right');
window.map = map;
window.mapReady = new Promise((res) => map.once('idle', () => setTimeout(res, 500)));

if (!hasTerrain) { $('hillshade').disabled = true; $('contours').disabled = true; }

// ---------- overlays (GeoJSON files in maps/overlays/) ----------
const PALETTE = {
  hospital: '#d7191c', urgent_care: '#e7298a', clinic: '#fdae61', pharmacy: '#c994c7',
  fire_station: '#ff7f00', police: '#2b5fd9', emergency_management: '#000000', emergency_assembly_point: '#1a9850',
  info_center: '#6a3d9a', social_shelter: '#66a61e', community_centre: '#a6761d', social_food_bank: '#8c510a',
  school: '#ffd92f', library: '#80b1d3', townhall: '#666666',
  drinking_water: '#00bfff', walking_corridor: '#e6007e', walk_route_A: '#d7191c', walk_route_B: '#7b3294', walk_route_C: '#008837', water_tap: '#0080ff', water_utility: '#004d99', spring: '#00ced1',
};
const FALLBACK = ['#e41a1c', '#377eb8', '#4daf4a', '#984ea3', '#ff7f00', '#a65628', '#f781bf', '#999999'];
const overlays = Object.create(null); // file -> {data, types:string[], enabled, hidden:Set}

function colorFor(t, i) { return Object.hasOwn(PALETTE, t) ? PALETTE[t] : FALLBACK[i % FALLBACK.length]; }

async function loadOverlays() {
  const files = await (await fetch('/api/overlays')).json();
  const list = $('overlay-list');
  list.innerHTML = files.length ? '' : '<em>No overlays found.</em>';
  for (const f of files) {
    const data = await (await fetch('/overlays/' + encodeURIComponent(f))).json();
    const counts = Object.create(null);
    for (const ft of data.features || []) {
      const props = (ft.properties && typeof ft.properties === 'object') ? ft.properties : (ft.properties = {});
      const t = String(props.type || props.kind || 'other');
      props._t = t;
      counts[t] = (counts[t] || 0) + 1;
    }
    const types = Object.keys(counts).sort((a, b) => counts[b] - counts[a]);
    const defaultOn = SHOW ? types.some((t) => SHOW.has(t)) : /facilit/i.test(f);
    const hidden = SHOW ? new Set(types.filter((t) => !SHOW.has(t)))
      : new Set(['school', 'drinking_water', 'water_tap'].filter((t) => types.length > 3 && types.includes(t)));
    overlays[f] = { data, types, counts, enabled: defaultOn, hidden };
    const div = document.createElement('div');
    const rawTitle = f.replace(/\.geojson$/, '').replace(/[-_]/g, ' ');
    const title = rawTitle
      .replace(/^wa or id /i, 'WA / OR / ID ')
      .replace(/^\w/, (c) => c.toUpperCase());
    const headerLabel = document.createElement('label');
    const cb = document.createElement('input');
    cb.type = 'checkbox';
    cb.checked = defaultOn;
    cb.onchange = () => { overlays[f].enabled = cb.checked; applyOverlay(f); };
    const titleEl = document.createElement('b');
    titleEl.textContent = title;
    const countEl = document.createElement('span');
    countEl.className = 'small';
    countEl.textContent = `(${(data.features || []).length})`;
    headerLabel.append(cb, ' ', titleEl, ' ', countEl);
    const tdiv = document.createElement('div');
    tdiv.className = 'ov-types';
    types.forEach((t, i) => {
      const l = document.createElement('label');
      const typeCb = document.createElement('input');
      typeCb.type = 'checkbox';
      typeCb.checked = !overlays[f].hidden.has(t);
      typeCb.onchange = (e) => { e.target.checked ? overlays[f].hidden.delete(t) : overlays[f].hidden.add(t); applyOverlay(f); };
      const swatch = document.createElement('span');
      swatch.className = 'swatch';
      swatch.style.background = colorFor(t, i);
      l.append(typeCb, ' ', swatch, `${formatType(t)} (${counts[t]})`);
      tdiv.appendChild(l);
    });
    div.append(headerLabel, tdiv);
    list.appendChild(div);
    addOverlayLayers(f);
  }
  updateLegend();
}

function addOverlayLayers(f) {
  const o = overlays[f];
  if (!o || map.getSource('ov-' + f)) return;
  map.addSource('ov-' + f, { type: 'geojson', data: o.data });
  const match = ['match', ['get', '_t']];
  o.types.forEach((t, i) => match.push(t, colorFor(t, i)));
  match.push('#888');
  const colorExpr = o.types.length ? match : '#888';
  map.addLayer({ id: 'ov-' + f + '-line', type: 'line', source: 'ov-' + f,
    filter: ['==', ['geometry-type'], 'LineString'],
    paint: { 'line-color': colorExpr, 'line-width': ['interpolate', ['linear'], ['zoom'], 8, 3, 14, 6], 'line-opacity': 0.75 } });
  map.addLayer({ id: 'ov-' + f, type: 'circle', source: 'ov-' + f, filter: ['==', ['geometry-type'], 'Point'],
    paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 8, 3, 12, 6, 16, 9],
      'circle-color': colorExpr, 'circle-stroke-color': '#fff', 'circle-stroke-width': 1.5 } });
  map.addLayer({ id: 'ov-' + f + '-label', type: 'symbol', source: 'ov-' + f, minzoom: 12,
    layout: { 'text-field': ['get', 'name'], 'text-font': ['Noto Sans Medium'], 'text-size': 11,
      'text-offset': [0, 1.1], 'text-anchor': 'top', 'text-optional': true },
    paint: { 'text-color': '#222', 'text-halo-color': '#fff', 'text-halo-width': 1.5 } });
  map.on('click', 'ov-' + f + '-line', (e) => {
    const p = e.features[0].properties || {};
    const frag = document.createDocumentFragment();
    const nameEl = document.createElement('b');
    nameEl.textContent = String(p.name || '');
    frag.append(nameEl);
    if (p.note) frag.append(document.createElement('br'), String(p.note));
    new maplibregl.Popup().setLngLat(e.lngLat).setDOMContent(frag).addTo(map);
    e.preventDefault();
  });
  map.on('click', 'ov-' + f, (e) => {
    const p = e.features[0].properties || {};
    const [x, y] = e.features[0].geometry.coordinates;
    selectPlace(x, y, p.name);
    const skip = new Set(['_t', 'name', 'type', 'lat', 'lon']);
    const frag = document.createDocumentFragment();
    const nameEl = document.createElement('b');
    nameEl.textContent = String(p.name || '(unnamed)');
    const typeEl = document.createElement('i');
    typeEl.textContent = formatType(p.type || '');
    frag.append(nameEl, document.createElement('br'), typeEl);
    for (const [k, v] of Object.entries(p)) {
      if (!skip.has(k) && v !== '' && v != null) {
        const keyEl = document.createElement('b');
        keyEl.textContent = `${k}:`;
        frag.append(document.createElement('br'), keyEl, ` ${v}`);
      }
    }
    new maplibregl.Popup().setLngLat(e.lngLat).setDOMContent(frag).addTo(map);
    e.preventDefault();
  });
  map.on('mouseenter', 'ov-' + f, () => (map.getCanvas().style.cursor = 'pointer'));
  map.on('mouseleave', 'ov-' + f, () => (map.getCanvas().style.cursor = ''));
  applyOverlay(f);
}

function applyOverlay(f) {
  const o = overlays[f];
  const typeFilter = ['!', ['in', ['get', '_t'], ['literal', [...o.hidden]]]];
  const filters = { ['ov-' + f]: ['all', ['==', ['geometry-type'], 'Point'], typeFilter],
    ['ov-' + f + '-line']: ['all', ['==', ['geometry-type'], 'LineString'], typeFilter],
    ['ov-' + f + '-label']: ['all', ['==', ['geometry-type'], 'Point'], typeFilter] };
  for (const [id, flt] of Object.entries(filters)) {
    if (!map.getLayer(id)) continue;
    map.setLayoutProperty(id, 'visibility', o.enabled ? 'visible' : 'none');
    map.setFilter(id, flt);
  }
  updateLegend();
}

function updateLegend() {
  const nodes = [], seenT = new Set();
  for (const o of Object.values(overlays)) {
    if (!o.enabled) continue;
    o.types.forEach((t, i) => {
      if (!o.hidden.has(t) && !seenT.has(t) && nodes.length < 18) {
        seenT.add(t);
        const row = document.createElement('div');
        const swatch = document.createElement('span');
        swatch.className = 'swatch';
        swatch.style.background = colorFor(t, i);
        row.append(swatch, formatType(t));
        nodes.push(row);
      }
    });
  }
  $('legend').replaceChildren(...nodes);
}

map.on('load', loadOverlays);

// ---------- style switching ----------
document.querySelectorAll('input[name=flavor]').forEach((r) => r.addEventListener('change', () => {
  map.setStyle(buildStyle(r.value));
  map.once('styledata', () => { for (const f of Object.keys(overlays)) addOverlayLayers(f); restoreMarker(); });
}));
function setVis(ids, on) { for (const id of ids) if (map.getLayer(id)) map.setLayoutProperty(id, 'visibility', on ? 'visible' : 'none'); }
$('hillshade').onchange = (e) => setVis(['hillshade'], e.target.checked);
$('contours').onchange = (e) => setVis(['contour-lines', 'contour-labels'], e.target.checked);
$('menu-btn').onclick = () => {
  const next = !$('layers').hidden;
  $('layers').hidden = next;
  $('menu-btn').setAttribute('aria-expanded', String(!next));
};
$('home-btn').onclick = () => map.flyTo(HOME);
$('print-btn').onclick = () => {
  const c = map.getCenter();
  $('print-title').textContent = `Map centered ${c.lat.toFixed(4)}, ${c.lng.toFixed(4)} · zoom ${map.getZoom().toFixed(1)} · north is up`;
  setTimeout(() => window.print(), 300);
};

// Sync UI theme from parent Plan Bee window when embedded.
window.addEventListener('message', (e) => {
  const expectedOrigin = location.protocol + '//' + location.hostname + ':8095';
  if (e.origin !== expectedOrigin || e.data?.type !== 'planbee-theme') return;
  if (e.data.theme === 'light' || e.data.theme === 'dark') {
    document.documentElement.dataset.theme = e.data.theme;
  }
});

function setInfo(html) {
  const box = $('info');
  if (!html) { box.hidden = true; box.innerHTML = ''; return; }
  box.innerHTML = `<button type="button" class="info-close" aria-label="Close">×</button>${html}`;
  box.querySelector('.info-close').onclick = () => setInfo('');
  box.hidden = false;
}

// ---------- search ----------
let marker = null, markerLngLat = null, timer = null, results = [], active = -1;
function restoreMarker() { if (markerLngLat) setMarker(markerLngLat); }
function setMarker(ll) { markerLngLat = ll; if (marker) marker.remove(); marker = new maplibregl.Marker({ color: '#d00' }).setLngLat(ll).addTo(map); }
function selectPlace(lon, lat, title) {
  setMarker([lon, lat]);
  if (window.parent !== window) {
    const message = { type: 'map-selection', lat, lon, title: title || 'Map pin' };
    // Send map selections only to the guide on this same host.
    window.parent.postMessage(message, location.protocol+'//'+location.hostname+':8095');
  }
}
function showResult(r) {
  $('results').innerHTML = '';
  selectPlace(r.lon, r.lat, r.name);
  map.flyTo({ center: [r.lon, r.lat], zoom: Math.max(r.zoom || 15, 10) });
  setInfo(`<b>${esc(r.name)}</b> · ${esc(r.kind)}<br>${esc(r.detail || '')}<br>${r.lat.toFixed(5)}, ${r.lon.toFixed(5)}`);
}
async function doSearch() {
  const q = $('q').value.trim();
  if (q.length < 2) { $('results').innerHTML = ''; return; }
  const c = map.getCenter();
  try {
    results = await (await fetch(`/api/search?q=${encodeURIComponent(q)}&lat=${c.lat}&lon=${c.lng}`)).json();
  } catch { results = []; }
  active = -1;
  $('results').innerHTML = results.length ? results.map((r, i) =>
    `<div class="res" data-i="${i}"><span class="k">${esc(r.kind)}</span><div class="n">${esc(r.name)}</div><div class="d">${esc(r.detail || '')}</div></div>`).join('')
    : '<div class="res"><div class="d">No matches. Try fewer words, or a nearby town name.</div></div>';
  $('results').querySelectorAll('.res[data-i]').forEach((el) => el.onclick = () => showResult(results[+el.dataset.i]));
}
$('q').addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(doSearch, 200); });
$('q').addEventListener('focus', () => { if ($('q').value.trim().length >= 2 && !$('results').innerHTML) doSearch(); });
$('q').addEventListener('keydown', (e) => {
  const els = $('results').querySelectorAll('.res[data-i]');
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    e.preventDefault();
    active = Math.max(0, Math.min(els.length - 1, active + (e.key === 'ArrowDown' ? 1 : -1)));
    els.forEach((el, i) => el.classList.toggle('active', i === active));
  } else if (e.key === 'Enter') {
    if (results.length) showResult(results[active >= 0 ? active : 0]);
  } else if (e.key === 'Escape') { $('results').innerHTML = ''; }
});

// ---------- click: coordinates, elevation, distance ----------
let lastClick = null;
function lon2tile(lon, z) { return ((lon + 180) / 360) * 2 ** z; }
function lat2tile(lat, z) { const r = (lat * Math.PI) / 180; return ((1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2) * 2 ** z; }
async function elevationAt(lng, lat) {
  if (!hasTerrain) return null;
  for (let z = tilesets.terrain.maxzoom; z >= 0; z--) {
    const fx = lon2tile(lng, z), fy = lat2tile(lat, z);
    const x = Math.floor(fx), y = Math.floor(fy);
    const res = await fetch(`/tiles/terrain/${z}/${x}/${y}.webp`);
    if (res.status !== 200) continue;
    const bmp = await createImageBitmap(await res.blob());
    const cv = new OffscreenCanvas(bmp.width, bmp.height);
    const ctx = cv.getContext('2d');
    ctx.drawImage(bmp, 0, 0);
    const px = Math.min(bmp.width - 1, Math.floor((fx - x) * bmp.width));
    const py = Math.min(bmp.height - 1, Math.floor((fy - y) * bmp.height));
    const [r, g, b] = ctx.getImageData(px, py, 1, 1).data;
    return r * 256 + g + b / 256 - 32768;
  }
  return null;
}
function haversine(a, b) {
  const R = 6371, toR = Math.PI / 180;
  const dLat = (b[1] - a[1]) * toR, dLon = (b[0] - a[0]) * toR;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a[1] * toR) * Math.cos(b[1] * toR) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}
function dms(v, pos, neg) { const a = Math.abs(v), d = Math.floor(a), m = (a - d) * 60; return `${d}°${m.toFixed(3)}' ${v >= 0 ? pos : neg}`; }
map.on('click', async (e) => {
  if (e.defaultPrevented || map.queryRenderedFeatures(e.point).some(f => f.layer.id.startsWith('ov-') && f.geometry.type === 'Point' && f.layer.type === 'circle')) return;
  const { lng, lat } = e.lngLat;
  selectPlace(lng, lat, 'Map pin');
  let html = `<b>${lat.toFixed(5)}, ${lng.toFixed(5)}</b><br>${dms(lat, 'N', 'S')}  ${dms(lng, 'E', 'W')}`;
  if (lastClick) { const km = haversine(lastClick, [lng, lat]); html += `<br>Distance from previous click: ${(km * 0.621371).toFixed(2)} mi (${km.toFixed(2)} km)`; }
  lastClick = [lng, lat];
  setInfo(html + '<br><span class="small">elevation…</span>');
  const el = await elevationAt(lng, lat);
  setInfo(html + (el == null ? '' : `<br>Elevation ≈ ${Math.round(el * 3.28084)} ft (${Math.round(el)} m)`));
});

if (qs.has('lat') && qs.has('lon')) {
  const y = Number(qs.get('lat')), x = Number(qs.get('lon'));
  if (Math.abs(y) <= 85 && Math.abs(x) <= 180) {
    map.jumpTo({center:[x,y], zoom:Math.max(3,Math.min(18,Number(qs.get('zoom'))||15))});
    setMarker([x,y]);
  }
}
