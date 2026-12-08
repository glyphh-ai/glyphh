// The enterprise AI architecture as a 3D world: one glass slab per layer, a tile per product, light running between
// the layers. Everything drawn here comes from architecture.json (layers, zones, items, views, the traced request)
// and icons.json (the logos), so a different architecture is a different JSON file and no code.
import * as THREE from './vendor/three.bundle.js';

const qs = new URLSearchParams(location.search);
const REEL = qs.has('reel'); // ?reel: no controls, plays itself; made for recording a short
const STILL = matchMedia('(prefers-reduced-motion: reduce)').matches;
const $ = (id) => document.getElementById(id);

const PAPER = '#f3efe9';
const BRIDGE = ['#ff9f43', '#ffd9a8', '#9b8cff']; // the channel's gradient: orange, peach, purple
const CARD = { w: 2.5, h: 2.9, pitch: 3.0, rise: 1.6, back: 2.2, base: 1.9 };
const TILT = Math.atan(CARD.rise / CARD.back); // slabs lean back like stadium stands, one step per row of tiles
const LIFT = 16; // close up, the layers above the one in view rise out of the way
const CELL = { w: 192, h: 224 }; // one tile in the atlas, in pixels
const SLAB = { margin: 1.3, thick: 0.5, gap: 4.8, front: 6, band: 1.1 };
const FOV = 32;
const PITCH = { overview: 0.4, ride: 0.56 };
const YAW = { overview: -0.34, ride: -0.1 };

const S = {
  view: null, // which stack is shown: a view id from architecture.json
  mode: 'overview', // 'overview' = the whole tower, 'ride' = close on one layer
  cols: 0,
  active: -1, // the layer the camera is on in ride mode
  picked: null, // the item whose card is open
  hover: null,
  trace: null, // { steps, i } while a request is being traced
  touched: 0, // when the person last moved the camera
};

let arch, icons, layers, items, renderer, composer, scene, camera, atlas;
let dpr = 1, W = 1, H = 1, rect = { cx: 0, cy: 0, w: 1, h: 1 };
const rig = { x: 0, y: 0, z: 0, yaw: -0.34, pitch: PITCH.overview, dist: 200 };
const to = { ...rig, zoom: 1 };
const world = { h: 0, depth: 0, width: 0 };
const clock = new THREE.Timer();
const ray = new THREE.Raycaster();
let now = 0;

// ---------------------------------------------------------------- small helpers

const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const lerp = (a, b, t) => a + (b - a) * t;
const ease = (t) => 1 - Math.pow(1 - clamp(t, 0, 1), 3);
const pad2 = (n) => String(n).padStart(2, '0');
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

function mix(a, b, t) {
  const A = new THREE.Color(a), B = new THREE.Color(b);
  return '#' + A.lerp(B, t).getHexString();
}
// A layer's colour along the bridge gradient, bottom (orange) to top (purple).
function bridge(t) {
  return t < 0.5 ? mix(BRIDGE[0], BRIDGE[1], t * 2) : mix(BRIDGE[1], BRIDGE[2], (t - 0.5) * 2);
}
// A brand colour that can be read on the ink ground: dark marks (black, navy) turn to paper white.
function readable(hex) {
  const c = new THREE.Color(hex);
  const l = 0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b;
  if (l < 0.07) return PAPER;
  if (l < 0.2) return '#' + c.lerp(new THREE.Color('#ffffff'), 0.45).getHexString();
  return '#' + c.getHexString();
}
const glow = (hex, k = 2.2) => new THREE.Color(hex).multiplyScalar(k); // brighter than white: only these bloom
// A slab's rim glows as much whatever its colour: pale layers are held back, deep ones pushed.
function rimGlow(hex) {
  const c = new THREE.Color(hex);
  return c.multiplyScalar(clamp(0.72 / (0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b), 1.1, 2.4));
}

function shown(it) {
  return it.in.includes(S.view);
}
// Where a tile is right now, counting its layer's lift.
function where(it) {
  return new THREE.Vector3(it.at.x, it.at.y + (it.layer.lift || 0), it.at.z);
}

// ---------------------------------------------------------------- loading

async function boot() {
  const get = (url) => fetch(url).then((r) => { if (!r.ok) throw new Error(url + ' ' + r.status); return r.json(); });
  const fonts = Promise.race([
    Promise.all(['900 64px Montserrat', '800 26px Inter', '700 26px Inter'].map((f) => document.fonts.load(f))),
    new Promise((r) => setTimeout(r, 2500)),
  ]);
  // A host that embeds the viewer (the MCP app panel) hands it the architecture and the logos; a page fetches them.
  const given = window.GLYPHH_VIEWER;
  [arch, icons] = await Promise.all([given?.architecture || get('architecture.json'), given?.icons || get('icons.json'), fonts]);

  layers = arch.layers.map((l, i) => ({ ...l, index: i, color: l.color || bridge(i / Math.max(1, arch.layers.length - 1)) }));
  items = [];
  for (const L of layers) {
    for (const z of L.zones) {
      z.items = z.items.map((it) => {
        const icon = icons[it.icon] || null;
        const item = { ...it, in: it.in || [arch.views[0].id], layer: L, zone: z, icon, tint: readable(it.color || icon?.hex || L.color) };
        items.push(item);
        return item;
      });
    }
  }
  S.view = arch.views.some((v) => v.id === qs.get('view')) ? qs.get('view') : arch.views[0].id;

  try {
    initScene();
  } catch (err) {
    console.error(err);
    document.body.classList.add('flat');
    $('hint').textContent = 'This browser could not start the 3D view. The whole architecture is written out in the README on GitHub.';
    buildUi();
    return;
  }
  await buildAtlas();
  buildCards();
  buildUi();
  measure();
  relayout(true);
  setMode('overview', true);
  Object.assign(rig, { x: to.x, y: to.y, z: to.z, dist: to.dist * 1.5, pitch: to.pitch });
  intro();
  renderer.setAnimationLoop(frame);
  document.body.classList.add('ready');
  if (REEL) reel();
}

// ---------------------------------------------------------------- the scene

function initScene() {
  const canvas = $('world');
  renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
  dpr = Math.min(window.devicePixelRatio || 1, 2);
  renderer.setPixelRatio(dpr);
  renderer.setClearColor(0x06060b, 1);
  scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0x06060b, 0.0034);
  camera = new THREE.PerspectiveCamera(FOV, 1, 0.5, 1400);

  if (!qs.has('nobloom')) {
    composer = new THREE.EffectComposer(renderer);
    composer.addPass(new THREE.RenderPass(scene, camera));
    S.bloom = new THREE.UnrealBloomPass(new THREE.Vector2(256, 256), 1.0, 0.8, 1.02);
    composer.addPass(S.bloom);
    composer.addPass(new THREE.OutputPass());
  }
  backdrop();
  S.halo = halo();
  S.comet = comet();
  bind(canvas);
  window.addEventListener('resize', () => { measure(); relayout(false); setMode(S.mode, false); });
}

// Dust, two far orbs in the brand's colours, and the 80px grid of the channel as a floor under the stack.
function backdrop() {
  const n = 900, pos = new Float32Array(n * 3), col = new Float32Array(n * 3);
  const o = new THREE.Color(BRIDGE[0]), p = new THREE.Color(BRIDGE[2]);
  for (let i = 0; i < n; i++) {
    pos[i * 3] = (Math.random() - 0.5) * 420;
    pos[i * 3 + 1] = Math.random() * 380 - 60;
    pos[i * 3 + 2] = (Math.random() - 0.5) * 300 - 30;
    const c = (Math.random() < 0.5 ? o : p).clone().multiplyScalar(0.5 + Math.random());
    col.set([c.r, c.g, c.b], i * 3);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setAttribute('color', new THREE.BufferAttribute(col, 3));
  S.dust = new THREE.Points(g, new THREE.PointsMaterial({ size: 0.5, map: dot(), vertexColors: true, transparent: true, opacity: 0.8, depthWrite: false, blending: THREE.AdditiveBlending }));
  scene.add(S.dust);

  S.orbs = [[BRIDGE[0], -150, 0, -260, 260], [BRIDGE[2], 170, 170, -280, 300]].map(([color, x, y, z, size]) => {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: dot(), color, transparent: true, opacity: 0.2, depthWrite: false, fog: false, blending: THREE.AdditiveBlending }));
    s.position.set(x, y, z);
    s.scale.setScalar(size);
    scene.add(s);
    return s;
  });

  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const x = c.getContext('2d');
  x.strokeStyle = 'rgba(255,255,255,0.5)';
  x.lineWidth = 2;
  x.strokeRect(0, 0, 128, 128);
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(90, 90);
  t.anisotropy = 8;
  t.colorSpace = THREE.SRGBColorSpace;
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(900, 900), new THREE.MeshBasicMaterial({ map: t, transparent: true, opacity: 0.2, depthWrite: false }));
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -7;
  scene.add(floor);
}

let dotTexture;
function dot() {
  if (dotTexture) return dotTexture;
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const x = c.getContext('2d');
  const g = x.createRadialGradient(64, 64, 0, 64, 64, 64);
  g.addColorStop(0, 'rgba(255,255,255,1)');
  g.addColorStop(0.25, 'rgba(255,255,255,0.55)');
  g.addColorStop(1, 'rgba(255,255,255,0)');
  x.fillStyle = g;
  x.fillRect(0, 0, 128, 128);
  dotTexture = new THREE.CanvasTexture(c);
  dotTexture.colorSpace = THREE.SRGBColorSpace;
  return dotTexture;
}

// ---------------------------------------------------------------- tiles (one atlas for every logo)

function iconImage(icon, color) {
  if (!icon) return Promise.resolve(null);
  const svg = icon.mono ? icon.svg.replaceAll('currentColor', color) : icon.svg;
  const img = new Image();
  img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
  return img.decode().then(() => img, () => null);
}

async function buildAtlas() {
  const max = Math.min(4096, renderer.capabilities.maxTextureSize);
  const perRow = Math.floor(max / CELL.w);
  const rows = Math.ceil(items.length / perRow);
  const c = document.createElement('canvas');
  c.width = perRow * CELL.w;
  c.height = rows * CELL.h;
  const x = c.getContext('2d');
  const imgs = await Promise.all(items.map((it) => iconImage(it.icon, it.tint)));
  items.forEach((it, i) => {
    it.cell = { x: (i % perRow) * CELL.w, y: Math.floor(i / perRow) * CELL.h };
    it.img = imgs[i];
    drawTile(x, it.cell.x, it.cell.y, it);
  });
  atlas = new THREE.CanvasTexture(c);
  atlas.colorSpace = THREE.SRGBColorSpace;
  atlas.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  atlas.size = { w: c.width, h: c.height };
}

function roundRect(x, px, py, w, h, r) {
  x.beginPath();
  x.moveTo(px + r, py);
  x.arcTo(px + w, py, px + w, py + h, r);
  x.arcTo(px + w, py + h, px, py + h, r);
  x.arcTo(px, py + h, px, py, r);
  x.arcTo(px, py, px + w, py, r);
  x.closePath();
}

// The channel's glass tile: a dark tile lit from its top-left corner, glowing in the product's own colour.
function drawTile(x, ox, oy, it) {
  const { w, h } = CELL, m = 5;
  x.save();
  x.translate(ox, oy);
  roundRect(x, m, m, w - m * 2, h - m * 2, 30);
  const bg = x.createLinearGradient(0, 0, w * 0.8, h);
  bg.addColorStop(0, '#2b2a37');
  bg.addColorStop(0.55, '#0e0e16');
  bg.addColorStop(1, '#08080d');
  x.fillStyle = bg;
  x.fill();
  x.save();
  x.clip();
  const g = x.createRadialGradient(w / 2, 82, 4, w / 2, 82, 104);
  g.addColorStop(0, it.tint + '55');
  g.addColorStop(1, it.tint + '00');
  x.fillStyle = g;
  x.fillRect(0, 0, w, h);
  x.restore();
  x.lineWidth = 2.5;
  x.strokeStyle = 'rgba(255,255,255,0.3)';
  x.stroke();

  if (it.img) {
    // Square marks fill an 84px box; wide wordmarks get the tile's width.
    const r = it.icon.ratio || 1, bw = r > 1.5 ? 148 : 84, bh = 84;
    const iw = Math.min(bw, bh * r), ih = iw / r;
    x.drawImage(it.img, w / 2 - iw / 2, 82 - ih / 2, iw, ih);
  } else {
    // No logo for this one: its initials in its colour.
    const letters = it.mono || it.name.replace(/[^A-Za-z0-9 ]/g, '').split(/\s+/).map((p) => p[0]).join('').slice(0, 2).toUpperCase();
    x.fillStyle = it.tint;
    x.textAlign = 'center';
    x.textBaseline = 'middle';
    x.font = `900 ${letters.length > 2 ? 44 : 58}px Montserrat, Inter, sans-serif`;
    x.fillText(letters, w / 2, 86);
  }

  // The name: up to two lines, shrunk until it fits.
  x.fillStyle = PAPER;
  x.textAlign = 'center';
  x.textBaseline = 'middle';
  let lines, size = 27;
  for (; size >= 15; size--) {
    x.font = `700 ${size}px Inter, sans-serif`;
    lines = wrap(x, it.name, w - 26);
    if (lines.length <= 2) break;
  }
  const lh = size * 1.12, cy = 174;
  lines.slice(0, 2).forEach((line, i) => x.fillText(line, w / 2, cy + (i - (Math.min(lines.length, 2) - 1) / 2) * lh));
  x.restore();
}

function wrap(x, text, width) {
  const words = text.split(' '), lines = [];
  let line = '';
  for (const word of words) {
    const next = line ? line + ' ' + word : word;
    if (line && x.measureText(next).width > width) { lines.push(line); line = word; } else line = next;
  }
  lines.push(line);
  return lines.some((l) => x.measureText(l).width > width) ? [...lines, '', ''] : lines; // a word too wide: ask for a smaller size
}

function buildCards() {
  const { w: aw, h: ah } = atlas.size;
  for (const it of items) {
    const g = new THREE.PlaneGeometry(CARD.w, CARD.h);
    const u0 = it.cell.x / aw, u1 = (it.cell.x + CELL.w) / aw, v1 = 1 - it.cell.y / ah, v0 = 1 - (it.cell.y + CELL.h) / ah;
    g.setAttribute('uv', new THREE.Float32BufferAttribute([u0, v1, u1, v1, u0, v0, u1, v0], 2));
    const m = new THREE.MeshBasicMaterial({ map: atlas, transparent: true, depthWrite: false });
    it.mesh = new THREE.Mesh(g, m);
    it.mesh.userData.item = it;
    it.mesh.visible = false;
    it.at = new THREE.Vector3();
    it.goal = new THREE.Vector3();
    it.size = 0;
    it.lit = 1;
    it.on = false;
    it.showAt = 0;
    scene.add(it.mesh);
  }
}

// ---------------------------------------------------------------- layout

// Where every tile stands for this view and this many columns. Wide screens put a layer's zones side by side;
// narrow ones stack them front to back. Rows step up and back, so a row never hides the one behind it.
function plan(cols) {
  let y = 0, depthMax = 0;
  const out = [];
  for (const L of layers) {
    const zones = L.zones.map((z) => ({ zone: z, items: z.items.filter(shown) })).filter((q) => q.items.length);
    if (!zones.length) { out.push(null); continue; }
    const side = cols >= zones.length * 3;
    const gap = 0.5;
    let rows = 0;
    const blocks = [];
    if (side) {
      const room = Math.floor(cols - gap * (zones.length - 1));
      const c = zones.map((q) => Math.min(q.items.length, 2));
      for (;;) {
        if (c.reduce((a, b) => a + b, 0) >= room) break;
        let best = -1, worst = 1;
        zones.forEach((q, i) => {
          const r = Math.ceil(q.items.length / c[i]);
          if (c[i] < q.items.length && (r > worst || (r === worst && best >= 0 && q.items.length > zones[best].items.length))) { worst = r; best = i; }
        });
        if (best < 0) break;
        c[best]++;
      }
      const total = c.reduce((a, b) => a + b, 0) + gap * (zones.length - 1);
      let x = -total / 2;
      zones.forEach((q, i) => {
        blocks.push({ ...q, x, cols: c[i], row: 0, band: 0 });
        x += c[i] + gap;
        rows = Math.max(rows, Math.ceil(q.items.length / c[i]));
      });
    } else {
      zones.forEach((q, i) => {
        const c = Math.min(cols, Math.max(q.items.length, 1));
        blocks.push({ ...q, x: -cols / 2, cols: cols, row: rows, band: i, used: c });
        rows += Math.ceil(q.items.length / cols);
      });
    }
    const bands = side ? 0 : zones.length - 1;
    const h = CARD.base + (rows - 1) * CARD.rise + bands * SLAB.band + CARD.h;
    const depth = rows * CARD.back + 3.2 + bands * 0.5;
    out.push({ L, y, h, rows, depth, blocks, side });
    depthMax = Math.max(depthMax, depth);
    y += h + SLAB.gap;
  }
  return { layers: out, h: y - SLAB.gap, depth: depthMax, width: cols * CARD.pitch + SLAB.margin * 2, cols };
}

// How many columns make the whole tower fill the free part of the screen best.
function bestCols() {
  let best = 4, score = 0;
  for (let c = 3; c <= 18; c++) {
    const p = plan(c);
    const ph = p.h * Math.cos(PITCH.overview) + p.depth * Math.sin(PITCH.overview) + 4;
    const s = Math.min(rect.w / (p.width * 1.12), rect.h / (ph * 1.06));
    if (s > score) { score = s; best = c; }
  }
  return best;
}
// Close up, tiles must be large enough to read: fewer columns on a phone.
function rideCols() {
  return clamp(Math.floor(rect.w / (W < 700 ? 118 : 104)), 3, 12);
}

function relayout(first) {
  const cols = S.mode === 'ride' ? Math.min(rideCols(), bestCols()) : bestCols();
  S.cols = cols;
  const p = plan(cols);
  Object.assign(world, { h: p.h, depth: p.depth, width: p.width });
  if (S.scenery) { scene.remove(S.scenery); dispose(S.scenery); }
  S.scenery = new THREE.Group();
  scene.add(S.scenery);
  const seen = new Set();
  p.layers.forEach((q, i) => {
    const L = layers[i];
    L.plan = q;
    if (!q) { L.group = null; return; }
    const rowY = (r, band) => CARD.base + r * CARD.rise + band * SLAB.band + CARD.h / 2;
    const rowZ = (r) => SLAB.front - 1.3 - r * CARD.back;
    q.rowY = rowY; q.rowZ = rowZ;
    for (const b of q.blocks) {
      b.items.forEach((it, k) => {
        const r = b.row + Math.floor(k / b.cols), c = k % b.cols;
        it.goal.set((b.x + c + 0.5) * CARD.pitch, q.y + rowY(r, b.band), rowZ(r));
        it.row = r;
        if (!it.on) { it.at.copy(it.goal); it.at.y -= 1.5; it.showAt = first ? Infinity : now + 0.05 * i + 0.012 * k; }
        it.on = true;
        seen.add(it);
      });
    }
    L.group = scenery(L, q);
    S.scenery.add(L.group);
  });
  for (const it of items) if (!seen.has(it)) it.on = false;
  streams(p);
  if (S.picked && !S.picked.on) pick(null);
  syncUi();
}

function dispose(group) {
  group.traverse((o) => {
    o.geometry?.dispose();
    if (o.material) { o.material.map?.dispose(); o.material.dispose(); }
  });
}

// One layer's fixed parts: the slab (two slabs when the layer is split), its glowing rim, its sign, its zone names.
function scenery(L, q) {
  const g = new THREE.Group();
  g.position.y = q.y;
  const wide = world.width;
  const pieces = L.split && q.side
    ? q.blocks.map((b) => ({ x0: b.x * CARD.pitch - SLAB.margin + 0.25, x1: (b.x + b.cols) * CARD.pitch + SLAB.margin - 0.25, name: b.zone.name }))
    : [{ x0: -wide / 2, x1: wide / 2, name: L.name }];
  if (L.split && q.side) {
    // Two slabs share the layer's width between them.
    pieces[0].x0 = Math.min(pieces[0].x0, -wide / 2);
    pieces[pieces.length - 1].x1 = Math.max(pieces[pieces.length - 1].x1, wide / 2);
  }
  const deck = new THREE.Group();
  deck.position.z = SLAB.front;
  deck.rotation.x = TILT;
  g.add(deck);
  pieces.forEach((pc, i) => {
    const w = pc.x1 - pc.x0, d = q.depth / Math.cos(TILT), cx = (pc.x0 + pc.x1) / 2, cz = -d / 2;
    const shape = rounded(w, d, 0.9);
    const slab = new THREE.Mesh(new THREE.ExtrudeGeometry(shape, { depth: SLAB.thick, bevelEnabled: false, curveSegments: 6 }),
      new THREE.MeshBasicMaterial({ color: 0x11111b }));
    slab.rotation.x = -Math.PI / 2;
    slab.position.set(cx, -SLAB.thick, cz);
    slab.userData.layer = L;
    deck.add(slab);
    // Slab and rim are solid, so they hide what is behind them; tiles and words are drawn over them back to front.
    const rimShape = rounded(w, d, 0.9);
    rimShape.holes.push(rounded(w - 0.5, d - 0.5, 0.68));
    const rim = new THREE.Mesh(new THREE.ShapeGeometry(rimShape, 6), new THREE.MeshBasicMaterial({ color: rimGlow(L.color) }));
    rim.rotation.x = -Math.PI / 2;
    rim.position.set(cx, 0.02, cz);
    deck.add(rim);
    const sign = label([{ text: pad2(L.index + 1), color: L.color }, { text: (i === 0 || pc.name !== L.name ? pc.name : '').toUpperCase(), color: PAPER }], { font: '900 78px Montserrat, Inter, sans-serif', height: 1.6, track: -1 });
    sign.scale.setScalar(Math.min(1, (pc.x1 - pc.x0 - 1) / sign.userData.width)); // a long name on a narrow slab
    sign.position.set(pc.x0 + 0.5, -SLAB.thick - 0.25 - 0.8, SLAB.front + 0.02);
    sign.userData.layer = L;
    g.add(sign);
  });
  // Zone names stand under the first row of their tiles. A split layer already names its zones on its signs.
  if (!(L.split && q.side)) {
    for (const b of q.blocks) {
      if (q.blocks.length === 1 && b.zone.name === L.name) continue;
      const z = label([{ text: b.zone.name.toUpperCase(), color: '#c9c4d6' }], { font: '700 40px Inter, sans-serif', height: 0.52, track: 5 });
      z.position.set(b.x * CARD.pitch + 0.28, q.rowY(b.row, b.band) - CARD.h / 2 - 0.5, q.rowZ(b.row) + 0.3);
      g.add(z);
    }
  }
  // A thin beam from the slab up to every tile, as if the slab projects them.
  const pts = [];
  for (const b of q.blocks) b.items.forEach((it) => pts.push(it.goal.x, (SLAB.front - it.goal.z) * Math.tan(TILT) + 0.03, it.goal.z, it.goal.x, it.goal.y - q.y - CARD.h / 2 + 0.1, it.goal.z));
  const beams = new THREE.LineSegments(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(pts, 3)),
    new THREE.LineBasicMaterial({ color: L.color, transparent: true, opacity: 0.28, depthWrite: false }));
  g.add(beams);
  g.userData.shown = 0;
  return g;
}

function rounded(w, d, r) {
  const s = new THREE.Shape(), x = -w / 2, y = -d / 2;
  s.moveTo(x + r, y);
  s.lineTo(x + w - r, y);
  s.quadraticCurveTo(x + w, y, x + w, y + r);
  s.lineTo(x + w, y + d - r);
  s.quadraticCurveTo(x + w, y + d, x + w - r, y + d);
  s.lineTo(x + r, y + d);
  s.quadraticCurveTo(x, y + d, x, y + d - r);
  s.lineTo(x, y + r);
  s.quadraticCurveTo(x, y, x + r, y);
  return s;
}

// Text as a flat plane, left edge at its origin.
function label(parts, { font, height, track = 0 }) {
  const c = document.createElement('canvas');
  const x = c.getContext('2d');
  const px = parseInt(font.match(/(\d+)px/)[1], 10);
  const set = () => { x.font = font; if ('letterSpacing' in x) x.letterSpacing = track + 'px'; x.textBaseline = 'middle'; };
  set();
  const gap = px * 0.42;
  const widths = parts.map((p) => (p.text ? x.measureText(p.text).width : 0));
  c.width = Math.ceil(widths.reduce((a, b) => a + b + (b ? gap : 0), 0)) + 8;
  c.height = Math.ceil(px * 1.3);
  set();
  let cx = 2;
  parts.forEach((p, i) => { if (!p.text) return; x.fillStyle = p.color; x.fillText(p.text, cx, c.height / 2 + px * 0.04); cx += widths[i] + gap; });
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  const w = (c.width / c.height) * height;
  const g = new THREE.PlaneGeometry(w, height);
  g.translate(w / 2, 0, 0);
  const m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ map: t, transparent: true, depthWrite: false, side: THREE.DoubleSide }));
  m.userData.width = w;
  return m;
}

// Light between the layers: orange runs down (what is asked), purple runs up (what comes back).
function streams(p) {
  if (S.streams) { scene.remove(S.streams.group); dispose(S.streams.group); }
  const group = new THREE.Group();
  const live = p.layers.filter(Boolean);
  const runs = [];
  const down = glow(BRIDGE[0], 2.4), up = glow(BRIDGE[2], 2.6);
  for (let i = 0; i < live.length - 1; i++) {
    const a = live[i], b = live[i + 1];
    const n = clamp(Math.round(p.cols * 1.3), 5, 16);
    for (let k = 0; k < n; k++) {
      const x = (Math.random() - 0.5) * (p.width - 3), run = 0.6 + Math.random() * Math.min(a.depth, b.depth) * 0.85;
      const y0 = a.y + run * Math.tan(TILT) + 0.05, y1 = b.y + run * Math.tan(TILT) - SLAB.thick;
      const dir = k % 2 ? 1 : -1;
      runs.push({ x, z: SLAB.front - run, y0, y1, a: a.L, b: b.L, dir, speed: 0.1 + Math.random() * 0.16, phase: Math.random(), color: dir > 0 ? up : down });
    }
  }
  const pos = new Float32Array(runs.length * 3), col = new Float32Array(runs.length * 3);
  runs.forEach((r, i) => col.set([r.color.r, r.color.g, r.color.b], i * 3));
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setAttribute('color', new THREE.BufferAttribute(col, 3));
  const points = new THREE.Points(g, new THREE.PointsMaterial({ size: 1.1, map: dot(), vertexColors: true, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
  points.frustumCulled = false;
  group.add(points);
  scene.add(group);
  S.streams = { group, points, runs };
}

function halo() {
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: dot(), color: glow(BRIDGE[0], 1.6), transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending }));
  s.renderOrder = 4;
  scene.add(s);
  return s;
}

// The request being traced: a bright head, a fading tail, and the path it has taken so far.
function comet() {
  const head = new THREE.Sprite(new THREE.SpriteMaterial({ map: dot(), color: glow('#ffe2bd', 3.2), transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending }));
  head.scale.setScalar(2.6);
  head.visible = false;
  head.renderOrder = 6;
  const n = 36;
  const tg = new THREE.BufferGeometry();
  tg.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 3), 3));
  const tail = new THREE.Points(tg, new THREE.PointsMaterial({ size: 0.9, map: dot(), color: glow(BRIDGE[0], 2.2), transparent: true, opacity: 0.7, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending }));
  tail.frustumCulled = false;
  tail.visible = false;
  const path = new THREE.Line(new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(new Float32Array(64 * 3), 3)), new THREE.LineBasicMaterial({ color: glow(BRIDGE[0], 1.5), transparent: true, opacity: 0.85, depthWrite: false, depthTest: false }));
  path.frustumCulled = false;
  path.visible = false;
  scene.add(head, tail, path);
  return { head, tail, path, n, from: null, t0: 0 };
}

// ---------------------------------------------------------------- the camera

function measure() {
  W = window.innerWidth; H = window.innerHeight;
  renderer.setSize(W, H, false);
  composer?.setSize(W, H);
  // The part of the screen the words do not cover: the stack is framed inside it.
  const head = $('head').getBoundingClientRect(), dock = $('dock').getBoundingClientRect(), bar = $('bar').getBoundingClientRect();
  let left = 0, top = bar.bottom, right = W, bottom = H;
  const ride = S.mode === 'ride';
  if (REEL) { top = head.bottom + 8; bottom = H - 170; }
  else if (W > 900) { left = head.right + 24; if (ride) right = W - 428; }
  else { top = head.bottom + 4; bottom = dock.top - (ride ? 124 : 6); }
  rect = { cx: (left + right) / 2, cy: (top + bottom) / 2, w: Math.max(120, right - left), h: Math.max(160, bottom - top) };
  camera.aspect = W / H;
  camera.setViewOffset(W, H, W / 2 - rect.cx, H / 2 - rect.cy, W, H);
  camera.updateProjectionMatrix();
}

const TAN = Math.tan((FOV * Math.PI) / 360);
const fit = (w, h) => Math.max(w / (2 * TAN * (rect.w / H)), h / (2 * TAN * (rect.h / H)));
const seenHeight = () => 2 * to.dist * TAN * (rect.h / H);

// Along a layer the rows step back as they step up; the camera's aim follows that slope.
function aimZ(y) {
  const live = layers.filter((L) => L.plan);
  if (!live.length) return 0;
  let prev = null;
  for (const L of live) {
    const q = L.plan, top = q.y + q.h;
    const zAt = (yy) => q.rowZ(clamp((yy - q.y - CARD.base - CARD.h / 2) / CARD.rise, 0, q.rows - 1));
    if (y <= top) {
      if (y >= q.y - 1 || !prev) return zAt(y);
      const pq = prev.plan, t = (y - (pq.y + pq.h)) / (q.y - 1 - (pq.y + pq.h));
      return lerp(pq.rowZ(pq.rows - 1), zAt(q.y), clamp(t, 0, 1));
    }
    prev = L;
  }
  return prev.plan.rowZ(prev.plan.rows - 1);
}

function setMode(mode, snap) {
  const changed = S.mode !== mode;
  S.mode = mode;
  document.body.dataset.mode = mode;
  if (changed) {
    // Close up, the card takes part of the screen and the tiles must be readable: the layout is made again.
    measure();
    relayout(false);
    to.yaw = mode === 'overview' ? YAW.overview : YAW.ride;
  }
  if (mode === 'overview') {
    S.active = -1;
    to.pitch = PITCH.overview;
    to.zoom = 1;
    frameAll();
  } else {
    to.pitch = PITCH.ride;
    to.x = 0;
    to.dist = fit(world.width * 1.06, 1) * to.zoom;
  }
  if (snap) Object.assign(rig, { x: to.x, y: to.y, z: to.z, dist: to.dist, pitch: to.pitch });
  syncUi();
}

// Aim and distance that put the whole tower inside the free part of the screen, whatever the angle: project the
// tower's box, then move and pull back until it fits.
function frameAll() {
  const cam = new THREE.PerspectiveCamera(FOV, W / H, 0.5, 4000);
  const x = world.width / 2, y0 = -3, y1 = world.h + 0.6, z0 = SLAB.front - world.depth, z1 = SLAB.front + 0.6;
  const corners = [];
  for (const cx of [-x, x]) for (const cy of [y0, y1]) for (const cz of [z0, z1]) corners.push(new THREE.Vector3(cx, cy, cz));
  const aim = new THREE.Vector3(0, world.h / 2, SLAB.front - world.depth / 2);
  let dist = fit(world.width * 1.2, world.h * 1.1);
  const cp = Math.cos(to.pitch), dir = new THREE.Vector3(Math.sin(to.yaw) * cp, Math.sin(to.pitch), Math.cos(to.yaw) * cp);
  for (let i = 0; i < 8; i++) {
    cam.position.copy(aim).addScaledVector(dir, dist);
    cam.lookAt(aim);
    cam.updateMatrixWorld();
    let l = Infinity, r = -Infinity, t = Infinity, b = -Infinity;
    for (const c of corners) {
      const p = c.clone().project(cam), px = (p.x * 0.5 + 0.5) * W, py = (1 - (p.y * 0.5 + 0.5)) * H;
      l = Math.min(l, px); r = Math.max(r, px); t = Math.min(t, py); b = Math.max(b, py);
    }
    const u = (2 * dist * TAN) / H;
    aim.addScaledVector(new THREE.Vector3(1, 0, 0).applyQuaternion(cam.quaternion), ((l + r) / 2 - W / 2) * u);
    aim.addScaledVector(new THREE.Vector3(0, 1, 0).applyQuaternion(cam.quaternion), -((t + b) / 2 - H / 2) * u);
    dist *= Math.max((r - l) / (rect.w * 0.93), (b - t) / (rect.h * 0.93));
  }
  Object.assign(to, { x: aim.x, y: aim.y, z: aim.z, dist });
}

// The height the camera aims at to show layer L: the whole layer when it fits, else its front rows.
function layerY(L) {
  const q = L.plan, sh = seenHeight(), cp = Math.cos(PITCH.ride), sp = Math.sin(PITCH.ride);
  const zOf = (y) => q.rowZ(clamp((y - q.y - CARD.base - CARD.h / 2) / CARD.rise, 0, q.rows - 1));
  // How far above the middle of the screen a point is drawn when the camera aims at height y on this layer.
  const off = (y, py, pz) => (py - y) * cp + (zOf(y) - pz) * sp;
  const low = (y) => off(y, q.y - (W < 700 ? 1.5 : 2.5), SLAB.front), high = (y) => off(y, q.y + q.h + 0.3, q.rowZ(q.rows - 1));
  const fits = high(q.y) - low(q.y) <= sh - 1;
  const miss = (y) => (fits ? high(y) + low(y) : low(y) + sh / 2 - 0.5);
  let a = q.y - 4, b = q.y + q.h + 4;
  for (let i = 0; i < 24; i++) { const m = (a + b) / 2; if (miss(m) > 0) a = m; else b = m; }
  return (a + b) / 2;
}

function goLayer(i, keepPick) {
  const L = layers[clamp(i, 0, layers.length - 1)];
  if (!L.plan) return;
  if (!keepPick) pick(null, true);
  if (S.mode !== 'ride') setMode('ride');
  S.active = L.index;
  to.y = layerY(L);
  S.touched = now;
  syncUi();
}

function nearestLayer(y) {
  let best = -1, d = Infinity;
  for (const L of layers) {
    if (!L.plan) continue;
    const c = L.plan.y + L.plan.h / 2, dd = Math.abs(c - y);
    if (dd < d) { d = dd; best = L.index; }
  }
  return best;
}

// ---------------------------------------------------------------- input

function bind(canvas) {
  const ptrs = new Map();
  let moved = 0, pinch = 0, start = null;
  canvas.addEventListener('pointerdown', (e) => {
    canvas.setPointerCapture(e.pointerId);
    ptrs.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (ptrs.size === 1) { moved = 0; start = { x: e.clientX, y: e.clientY }; }
    if (ptrs.size === 2) { const [a, b] = [...ptrs.values()]; pinch = Math.hypot(a.x - b.x, a.y - b.y); moved = 99; }
  });
  canvas.addEventListener('pointermove', (e) => {
    const p = ptrs.get(e.pointerId);
    if (!p) { hover(e); return; }
    const dx = e.clientX - p.x, dy = e.clientY - p.y;
    p.x = e.clientX; p.y = e.clientY;
    S.touched = now;
    if (ptrs.size === 2) {
      const [a, b] = [...ptrs.values()], d = Math.hypot(a.x - b.x, a.y - b.y);
      zoom(pinch / Math.max(1, d), (a.y + b.y) / 2);
      pinch = d;
      return;
    }
    moved += Math.abs(dx) + Math.abs(dy);
    to.yaw = clamp(to.yaw - dx * 0.0045, -0.95, 0.95);
    if (S.mode === 'ride') travel(dy * (2 * rig.dist * TAN) / H);
    else to.pitch = clamp(to.pitch + dy * 0.002, 0.15, 0.75);
    if (S.mode === 'overview') frameAll();
  });
  const up = (e) => {
    const had = ptrs.delete(e.pointerId);
    if (had && ptrs.size === 0 && moved < 8 && start) tap(start.x, start.y);
  };
  canvas.addEventListener('pointerup', up);
  canvas.addEventListener('pointercancel', (e) => ptrs.delete(e.pointerId));
  canvas.addEventListener('wheel', (e) => {
    e.preventDefault();
    S.touched = now;
    if (e.ctrlKey) { zoom(Math.exp(e.deltaY * 0.01), e.clientY); return; }
    if (S.mode === 'overview') { if (Math.abs(e.deltaY) > 4) goLayer(e.deltaY > 0 ? topLayer() : bottomLayer()); return; }
    travel(-e.deltaY * 0.035);
  }, { passive: false });
  window.addEventListener('keydown', (e) => {
    if (e.target.closest?.('input, textarea')) return;
    if (e.key === 'Escape') { if (S.trace) endTrace(); else if (S.picked) pick(null); else setMode('overview'); }
    if (e.key === 'ArrowUp' || e.key === 'ArrowDown') {
      e.preventDefault();
      const step = e.key === 'ArrowUp' ? 1 : -1;
      let i = S.mode === 'ride' ? S.active + step : (step > 0 ? bottomLayer() : topLayer());
      while (layers[i] && !layers[i].plan) i += step;
      if (layers[i]) goLayer(i);
    }
  });
}

const topLayer = () => [...layers].reverse().find((L) => L.plan).index;
const bottomLayer = () => layers.find((L) => L.plan).index;

function travel(dy) {
  const first = layers[bottomLayer()].plan, last = layers[topLayer()].plan;
  to.y = clamp(to.y + dy, first.y - 2, last.y + last.h);
  const i = nearestLayer(to.y);
  if (i !== S.active) { S.active = i; if (!S.trace) pick(null, true); syncUi(); }
}

function zoom(k, sy) {
  if (S.mode === 'overview') {
    if (k < 0.97) { const hit = cast(rect.cx, sy); goLayer(hit?.layer?.index ?? nearestLayer(to.y)); }
    return;
  }
  to.zoom = clamp(to.zoom * k, 0.45, 1.7);
  if (to.zoom >= 1.7) { setMode('overview'); return; }
  to.dist = fit(world.width * 1.06, 1) * to.zoom;
}

function cast(x, y) {
  // The view is shifted to sit beside the words, so screen points are shifted the same way before casting.
  const nx = ((x - (rect.cx - W / 2)) / W) * 2 - 1, ny = -(((y - (rect.cy - H / 2)) / H) * 2 - 1);
  camera.clearViewOffset();
  camera.updateProjectionMatrix();
  ray.setFromCamera(new THREE.Vector2(nx, ny), camera);
  camera.setViewOffset(W, H, W / 2 - rect.cx, H / 2 - rect.cy, W, H);
  camera.updateProjectionMatrix();
  const tiles = items.filter((it) => it.mesh.visible).map((it) => it.mesh);
  const hit = ray.intersectObjects(tiles, false)[0];
  if (hit) return { item: hit.object.userData.item, layer: hit.object.userData.item.layer };
  const flat = [];
  for (const L of layers) L.group?.children.forEach((o) => o.userData.layer && flat.push(o));
  const slab = ray.intersectObjects(flat, false)[0];
  return slab ? { layer: slab.object.userData.layer } : null;
}

function tap(x, y) {
  if (REEL) return;
  const hit = cast(x, y);
  S.touched = now;
  if (!hit) { if (S.picked) pick(null); return; }
  if (S.mode === 'overview') { goLayer(hit.layer.index); return; }
  if (hit.item) { if (hit.layer.index !== S.active) goLayer(hit.layer.index, true); pick(hit.item); }
  else goLayer(hit.layer.index);
}

function hover(e) {
  if (e.pointerType !== 'mouse' || REEL) return;
  const hit = cast(e.clientX, e.clientY);
  S.hover = S.mode === 'ride' ? hit?.item || null : null;
  $('world').style.cursor = hit ? 'pointer' : 'grab';
}

// ---------------------------------------------------------------- picking and tracing

function pick(it, quiet) {
  S.picked = it;
  if (!quiet) syncUi();
}

function traceSteps() {
  return arch.trace.map((s) => {
    const L = layers.find((l) => l.id === s.layer);
    if (!L?.plan) return null;
    const live = L.zones.flatMap((z) => (!s.zone || z.id === s.zone ? z.items.filter(shown) : []));
    const named = (s.items || []).map((id) => live.find((it) => it.id === id)).find(Boolean);
    const item = named || live[0] || L.zones.flatMap((z) => z.items.filter(shown))[0];
    return item ? { ...s, item } : null;
  }).filter(Boolean);
}

function startTrace() {
  const steps = traceSteps();
  if (!steps.length) return;
  S.trace = { steps, i: -1, auto: true, nextAt: 0 };
  document.body.classList.add('tracing');
  stepTrace(0);
}

function stepTrace(i) {
  const tr = S.trace;
  if (!tr) return;
  if (i >= tr.steps.length) { if (REEL) { endTrace(); return; } i = tr.steps.length - 1; tr.auto = false; }
  i = clamp(i, 0, tr.steps.length - 1);
  const from = tr.steps[tr.i]?.item, st = tr.steps[i];
  tr.i = i;
  tr.nextAt = now + (STILL ? 7 : 5.2);
  if (S.mode !== 'ride') setMode('ride');
  S.active = st.item.layer.index;
  pick(st.item, true);
  const q = st.item.layer.plan;
  to.y = clamp(st.item.goal.y + seenHeight() * 0.08, q.y - 2, q.y + q.h);
  S.comet.from = from && from !== st.item && !STILL ? from : null;
  S.comet.t0 = now;
  syncUi();
}

function endTrace() {
  S.trace = null;
  S.comet.head.visible = S.comet.tail.visible = S.comet.path.visible = false;
  document.body.classList.remove('tracing');
  pick(null);
}

// ---------------------------------------------------------------- the words around the scene

function buildUi() {
  $('views').innerHTML = arch.views.map((v) => `<button type="button" data-view="${esc(v.id)}" title="${esc(v.about || '')}">${esc(v.name)}</button>`).join('');
  $('views').addEventListener('click', (e) => {
    const b = e.target.closest('button');
    if (!b || b.dataset.view === S.view) return;
    S.view = b.dataset.view;
    if (S.trace) endTrace();
    const at = S.active;
    relayout(false);
    setMode(S.mode, false);
    if (S.mode === 'ride') goLayer(layers[at]?.plan ? at : bottomLayer());
    if (!window.GLYPHH_VIEWER) history.replaceState(null, '', S.view === arch.views[0].id ? location.pathname : '?view=' + S.view);
  });
  $('layers').innerHTML = [...layers].reverse().map((L) =>
    `<li><button type="button" data-layer="${L.index}" style="--c:${L.color}"><span class="num">${pad2(L.index + 1)}</span><span class="nm">${esc(L.name)}</span></button></li>`).join('');
  $('layers').addEventListener('click', (e) => {
    const b = e.target.closest('button');
    if (!b) return;
    if (S.trace) endTrace();
    goLayer(+b.dataset.layer);
  });
  $('trace-go').addEventListener('click', () => (S.trace ? endTrace() : startTrace()));
  $('whole').addEventListener('click', () => { if (S.trace) endTrace(); pick(null, true); setMode('overview'); });
  $('card').addEventListener('click', (e) => {
    const b = e.target.closest('[data-item], [data-back], [data-more], [data-step], [data-close]');
    if (!b) return;
    if (b.dataset.item) { const it = items.find((x) => x.id === b.dataset.item); if (it) { pick(it); to.y = clamp(it.goal.y, it.layer.plan.y - 2, it.layer.plan.y + it.layer.plan.h); } }
    else if ('back' in b.dataset) pick(null);
    else if ('more' in b.dataset) { $('card').classList.toggle('open'); }
    else if ('close' in b.dataset) endTrace();
    else if (b.dataset.step) { S.trace.auto = false; stepTrace(S.trace.i + +b.dataset.step); }
  });
  if (document.body.classList.contains('flat')) flat();
}

function iconHtml(it) {
  if (!it.icon) return `<span class="tile mono" style="--c:${it.tint}">${esc(it.mono || it.name.slice(0, 1))}</span>`;
  const svg = it.icon.mono ? it.icon.svg.replaceAll('currentColor', it.tint) : it.icon.svg;
  return `<span class="tile" style="--c:${it.tint}"><img alt="" src="data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}"></span>`;
}

let drawn = '';
function syncUi() {
  if (!arch || !$('views').children.length) return;
  for (const b of $('views').children) b.setAttribute('aria-pressed', b.dataset.view === S.view);
  for (const b of $('layers').querySelectorAll('button')) {
    const L = layers[+b.dataset.layer];
    b.classList.toggle('on', S.mode === 'ride' && L.index === S.active);
    b.disabled = !L.plan && !document.body.classList.contains('flat');
  }
  $('trace-go').textContent = S.trace ? 'Stop the trace' : 'Trace a request';
  $('whole').hidden = S.mode === 'overview';
  const card = $('card');
  let html = '', key = '';
  if (S.trace) {
    const st = S.trace.steps[S.trace.i], it = st.item;
    key = 't' + S.trace.i + S.view;
    html = `<p class="label" style="--c:${it.layer.color}">Step ${S.trace.i + 1} of ${S.trace.steps.length} · ${esc(it.layer.name)}</p>
      <div class="who">${iconHtml(it)}<div><h2>${esc(st.title)}</h2><p class="by">${esc(it.name)}</p></div></div>
      <p class="say">${esc(st.say)}</p>
      <div class="steps"><button type="button" class="btn ghost small" data-step="-1" ${S.trace.i === 0 ? 'disabled' : ''}>Back</button>
      <button type="button" class="btn primary small" data-step="1" ${S.trace.i === S.trace.steps.length - 1 ? 'disabled' : ''}>Next</button>
      <button type="button" class="btn ghost small" data-close>Done</button></div>`;
  } else if (S.picked) {
    const it = S.picked;
    key = 'i' + it.id;
    html = `<button type="button" class="back" data-back style="--c:${it.layer.color}">${pad2(it.layer.index + 1)} ${esc(it.layer.name)} · ${esc(it.zone.name)}</button>
      <div class="who">${iconHtml(it)}<div><h2>${esc(it.name)}</h2><p class="by">${esc(it.by || '')}</p></div></div>
      <p class="say">${esc(it.about || '')}</p>
      ${it.url ? `<a class="btn ghost small ext" href="${esc(it.url)}" target="_blank" rel="noopener">${esc(new URL(it.url).hostname.replace(/^www\./, ''))}</a>` : ''}`;
  } else if (S.mode === 'ride' && layers[S.active]?.plan) {
    const L = layers[S.active];
    key = 'l' + L.id + S.view;
    html = `<p class="label" style="--c:${L.color}">Layer ${pad2(L.index + 1)} of ${pad2(layers.length)}</p>
      <h2>${esc(L.name)}</h2><p class="tag">${esc(L.tagline || '')}</p>
      <button type="button" class="more" data-more aria-label="More about this layer"></button>
      <div class="deep"><p class="say">${esc(L.about || '')}</p>
      ${L.plan.blocks.map((b) => `<p class="zone">${esc(b.zone.name)}</p><div class="chips">${b.items.map((it) => `<button type="button" data-item="${esc(it.id)}">${esc(it.name)}</button>`).join('')}</div>`).join('')}</div>`;
  }
  if (key !== drawn) {
    drawn = key;
    card.innerHTML = html;
    card.hidden = !html;
    card.classList.toggle('open', W > 900 || !!S.trace || !!S.picked);
    card.dataset.kind = key[0] || '';
    card.scrollTop = 0;
  }
  $('hint').hidden = S.mode !== 'overview' || !!S.trace || REEL;
}

// Without WebGL the same architecture is still on the page, as plain lists.
function flat() {
  const card = $('card');
  card.hidden = false;
  card.classList.add('open');
  card.innerHTML = [...layers].reverse().map((L) => `<h2>${pad2(L.index + 1)} ${esc(L.name)}</h2><p class="say">${esc(L.about || '')}</p>` +
    L.zones.map((z) => `<p class="zone">${esc(z.name)}</p><p class="say">${z.items.filter(shown).map((it) => esc(it.name)).join(' · ')}</p>`).join('')).join('');
}

// ---------------------------------------------------------------- time

// The stack builds itself from the data up.
function intro() {
  const t0 = STILL ? -99 : 0.5;
  for (const L of layers) {
    if (!L.plan) continue;
    L.plan.t = t0 + L.index * 0.42;
    for (const b of L.plan.blocks) b.items.forEach((it, k) => { it.showAt = L.plan.t + 0.15 + (it.row * b.cols + (k % b.cols)) * 0.016; });
  }
  S.introEnd = t0 + layers.length * 0.42 + 1;
}

// ?reel: ride from the data to the frontier, trace a request, show the whole stack, again.
function reel() {
  document.body.classList.add('reel');
  const live = () => layers.filter((L) => L.plan);
  let t = (S.introEnd || 0) + 1.6;
  const at = (dt, fn) => { t += dt; setTimeout(fn, t * 1000); };
  const loop = () => {
    t = 0;
    for (const L of live()) at(L.index === 0 ? 0.2 : 3.4, () => goLayer(L.index));
    at(3.6, () => startTrace());
    at(arch.trace.length * 5.2 + 1.5, () => { if (S.trace) endTrace(); setMode('overview'); });
    at(5, loop);
  };
  setTimeout(loop, t * 1000);
}

function frame() {
  clock.update();
  const dt = Math.min(clock.getDelta(), 0.1);
  now += dt;
  const k = 1 - Math.exp(-dt * 5), kf = 1 - Math.exp(-dt * 10);

  // Camera: glide to where it was sent, and sway a little when nobody is steering.
  const idle = now - S.touched > 4 && !STILL;
  const sway = idle ? Math.sin(now * 0.28) * (S.mode === 'overview' ? 0.16 : 0.05) : 0;
  if (S.mode === 'ride') to.z = aimZ(to.y);
  rig.x += (to.x - rig.x) * k;
  rig.y += (to.y - rig.y) * k;
  rig.z += (to.z - rig.z) * k;
  rig.dist += (to.dist - rig.dist) * k;
  rig.pitch += (to.pitch - rig.pitch) * k;
  rig.yaw += (to.yaw + sway - rig.yaw) * k;
  const cp = Math.cos(rig.pitch);
  camera.position.set(rig.x + Math.sin(rig.yaw) * cp * rig.dist, rig.y + Math.sin(rig.pitch) * rig.dist, rig.z + Math.cos(rig.yaw) * cp * rig.dist);
  camera.lookAt(rig.x, rig.y, rig.z);

  // Layers rise into place.
  for (const L of layers) {
    L.lift = (L.lift || 0) + ((S.mode === 'ride' && S.active >= 0 && L.index > S.active ? LIFT : 0) - (L.lift || 0)) * k;
    if (!L.group) continue;
    const q = L.plan, e = ease((now - (q.t ?? -99)) / 0.7);
    L.group.position.y = q.y + L.lift - (1 - e) * 5;
    L.group.scale.setScalar(0.001 + e * 0.999);
    L.group.visible = e > 0;
  }

  // Tiles: fly to their place, face the camera, dim when a trace is not about them.
  const tr = S.trace;
  const lit = tr ? new Set(tr.steps.slice(0, tr.i + 1).map((s) => s.item)) : null;
  for (const it of items) {
    const on = it.on && now >= it.showAt;
    const big = it === S.picked || it === S.hover;
    it.size += ((on ? (big ? 1.16 : 1) : 0) - it.size) * kf;
    const m = it.mesh;
    m.visible = it.size > 0.01;
    if (!m.visible) continue;
    it.at.lerp(it.goal, k);
    m.position.copy(it.at);
    m.position.y += it.layer.lift;
    if (big) m.position.z += 0.5;
    m.rotation.y = rig.yaw;
    m.scale.setScalar(it.size);
    m.renderOrder = big ? 5 : 0;
    const want = tr ? (it === S.picked ? 1 : lit.has(it) ? 0.8 : 0.2) : 1;
    it.lit += (want - it.lit) * k;
    m.material.color.setScalar(it.lit);
  }

  // The ring of light behind the picked tile.
  const h = S.halo, p = S.picked;
  h.material.opacity += ((p && p.on ? 0.55 + Math.sin(now * 4) * 0.15 : 0) - h.material.opacity) * kf;
  if (p) { h.position.copy(where(p)); h.position.z -= 0.3; h.scale.setScalar(6.5); h.material.color.copy(glow(p.layer.color, 1.5)); }

  // Light between the layers.
  if (S.streams) {
    const a = S.streams.points.geometry.attributes.position;
    S.streams.runs.forEach((r, i) => {
      const f = STILL ? r.phase : (r.phase + now * r.speed) % 1, t = r.dir > 0 ? f : 1 - f;
      a.setXYZ(i, r.x, lerp(r.y0 + r.a.lift, r.y1 + r.b.lift, t), r.z);
    });
    a.needsUpdate = true;
    S.streams.group.visible = now > (S.introEnd || 0) - 0.8;
  }

  // The traced request.
  if (tr) {
    const c = S.comet;
    let headAt = where(tr.steps[tr.i].item);
    let done = 1;
    if (c.from) {
      // An arc from the last tile to this one, bowed toward the camera so it is seen.
      done = clamp((now - c.t0) / 1.25, 0, 1);
      const a = where(c.from), mid = a.clone().lerp(headAt, 0.5);
      mid.z += 5 + a.distanceTo(headAt) * 0.12;
      headAt = new THREE.QuadraticBezierCurve3(a, mid, headAt).getPoint(ease(done));
      if (done >= 1) c.from = null;
    }
    headAt.z += 0.45;
    c.tail.visible = true;
    c.head.visible = done < 1; // parked on a tile, the ring of light behind it is enough
    c.head.position.copy(headAt);
    c.head.scale.setScalar(1.5 + Math.sin(now * 9) * 0.2);
    const tp = c.tail.geometry.attributes.position;
    for (let i = c.n - 1; i > 0; i--) tp.setXYZ(i, tp.getX(i - 1), tp.getY(i - 1), tp.getZ(i - 1));
    tp.setXYZ(0, headAt.x, headAt.y, headAt.z - (done < 1 ? 0 : 0.9));
    tp.needsUpdate = true;
    const pts = tr.steps.slice(0, tr.i + (done >= 1 ? 1 : 0)).map((s) => { const p = where(s.item); p.z += 0.4; return p; });
    if (done < 1) pts.push(headAt.clone());
    c.path.visible = pts.length > 1;
    const pp = c.path.geometry.attributes.position;
    pts.slice(0, pp.count).forEach((p, i) => pp.setXYZ(i, p.x, p.y, p.z));
    pp.needsUpdate = true;
    c.path.geometry.setDrawRange(0, Math.min(pts.length, pp.count));
    if (tr.auto && now > tr.nextAt) stepTrace(tr.i + 1);
  }

  if (S.dust && !STILL) S.dust.rotation.y = now * 0.006;
  // Up close a glowing rim fills the screen: less bloom there, so the tiles stay crisp.
  if (S.bloom) S.bloom.strength += ((S.mode === 'ride' ? 0.3 : 1) - S.bloom.strength) * k;
  if (composer) composer.render(dt); else renderer.render(scene, camera);
}

boot().catch((err) => {
  console.error(err);
  document.body.classList.add('flat', 'ready');
  $('hint').hidden = false;
  $('hint').textContent = 'The architecture could not load. It is written out in full in the README on GitHub.';
});
