// papercraft-stu / engine / character-builder.js: build a papercraft puppet from a COMPILED character spec
// (scripts/studio_characters.py turns library/characters/<id>.yaml into it). The puppet is the papercraft skill's own
// createPuppet(), so every acting track (rot, move, states, talk, blinks, hop, lean, breathe, wave, turns, pose) works
// on it exactly as on a hand-written one.
//
//   import { buildCharacter, loadCustoms } from 'studio/character-builder.js';
//   const customs = await loadCustoms(spec.custom);
//   const puppet = buildCharacter(H, spec, { customs });
import * as P2 from 'papercraft/lib/paperkit-2d.js';
import * as THREE from 'three';
import { makeCard } from 'papercraft/lib/paperkit-3d.js';
import { createPuppet, eyeParts, mouthParts, skinPrint, coarse, capsule, ellPts, capPts } from 'papercraft/lib/paper-puppet.js';
import { cycleFor } from './motions.js';

const TAU = Math.PI * 2;

/** "#hex" | "name" | "name:-0.2" | "#hex:0.3" -> #hex (k < 0 darker toward warm umber, k > 0 lighter) */
export function colorOf(colors, ref, fallback = null, depth = 0) {
  if (ref === null || ref === undefined || ref === '') {
    if (fallback === null) throw new Error('a colour is missing (no default: name it in the YAML)');
    return fallback;
  }
  const [name, k] = String(ref).split(':');
  let base = name.startsWith('#') ? name : colors[name];
  if (!base) throw new Error(`colour "${ref}" is not defined`);
  if (!base.startsWith('#')) { if (depth > 8) throw new Error(`colour "${ref}" refers to itself`); base = colorOf(colors, base, null, depth + 1); }   // derived colours
  return k !== undefined ? P2.shade(base, parseFloat(k)) : base;
}

function pathThrough(g, pts) {
  g.beginPath(); g.moveTo(pts[0][0], pts[0][1]);
  if (pts.length === 2) { g.lineTo(pts[1][0], pts[1][1]); return; }
  for (let i = 1; i < pts.length - 1; i++) {
    const mx = (pts[i][0] + pts[i + 1][0]) / 2, my = (pts[i][1] + pts[i + 1][1]) / 2;
    g.quadraticCurveTo(pts[i][0], pts[i][1], i === pts.length - 2 ? pts[i + 1][0] : mx, i === pts.length - 2 ? pts[i + 1][1] : my);
  }
}

/** fill one primitive on a 2D context (units, y up) */
export function drawPrim(g, prim) {
  const [kind, v] = Object.entries(prim)[0];
  if (kind === 'ellipse') { g.beginPath(); g.ellipse(v[0], v[1], v[2], v[3], v[4] || 0, 0, TAU); g.fill(); }
  else if (kind === 'circle') { g.beginPath(); g.arc(v[0], v[1], v[2], 0, TAU); g.fill(); }
  else if (kind === 'capsule') capsule(g, v[0], v[1], v[2], v[3], v[4]);
  else if (kind === 'rect') P2.draw2.rect(g, v[0], v[1], v[2], v[3], v[4] || 0);
  else if (kind === 'poly') P2.draw2.poly(g, v);
  else if (kind === 'curve') {
    g.save(); g.strokeStyle = g.fillStyle; g.lineWidth = v.width; g.lineCap = 'round'; g.lineJoin = 'round';
    pathThrough(g, v.points); g.stroke(); g.restore();
  } else throw new Error(`unknown shape primitive "${kind}"`);
}

function extent(shape) {
  let ax = 0, ay = 0;
  const add = (x, y) => { ax = Math.max(ax, Math.abs(x)); ay = Math.max(ay, y); };
  for (const prim of shape) {
    const [kind, v] = Object.entries(prim)[0];
    if (kind === 'ellipse') { const m = v[4] ? Math.max(v[2], v[3]) : null; add(Math.abs(v[0]) + (m ?? v[2]), v[1] + (m ?? v[3])); }
    else if (kind === 'circle') { add(Math.abs(v[0]) + v[2], v[1] + v[2]); }
    else if (kind === 'capsule') { add(Math.abs(v[0]) + v[4] / 2, v[1] + v[4] / 2); add(Math.abs(v[2]) + v[4] / 2, v[3] + v[4] / 2); }
    else if (kind === 'rect') { add(v[0], v[1] + v[3]); add(v[0] + v[2], v[1] + v[3]); }
    else if (kind === 'poly') for (const [x, y] of v) add(x, y);
    else if (kind === 'curve') for (const [x, y] of v.points) add(Math.abs(x) + v.width / 2, y + v.width / 2);
  }
  return { w: 2 * ax + 0.6, h: ay + 0.5 };
}

/** the outline of a part: the union of its primitives, traced into one die-cut polygon */
export function outlineOf(shape, name) {
  const { w, h } = extent(shape);
  const res = Math.max(w, h) < 1.5 ? 140 : 90;
  return P2.fromDrawing((g) => shape.forEach((q) => drawPrim(g, q)), { w, h, res, name });
}

/** the print of a part: base finish, cut-paper layers, marks, printed lines and dots, an inner shade, a custom hook */
export function makePaint(pr, colors, seed, customs = {}) {
  return (P) => {
    const base = colorOf(colors, pr.base);
    const fin = pr.finish || 'skin';
    if (fin === 'skin') skinPrint(base, { spots: pr.spots?.count || 0, spot: pr.spots ? colorOf(colors, pr.spots.color, null) : null, seed, angle: pr.angle ?? 0.5 })(P);
    else if (fin === 'gradient') { P.gradient(P2.shade(base, 0.1), P2.shade(base, -0.1), pr.angle ?? 0.3); coarse(P, base); }
    else P.fill(base);
    for (const L of pr.layers || []) P.layer((g) => L.shape.forEach((q) => drawPrim(g, q)), colorOf(colors, L.color), { lip: L.lip ?? 0.7, shadow: L.shadow ?? 0.7, rim: L.rim ?? 0 });
    for (const M of pr.marks || []) P.marks(M.kind, { color: colorOf(colors, M.color, P2.shade(base, -0.4)), alpha: M.alpha ?? 0.5, size: M.size ?? 0.06, density: M.density ?? 1, angle: M.angle ?? 0 });
    if (pr.lines?.length) P.draw((g) => {
      for (const L of pr.lines) { g.globalAlpha = L.alpha ?? 1; g.strokeStyle = colorOf(colors, L.color, P2.shade(base, -0.7)); g.lineWidth = L.width ?? 0.04; g.lineCap = 'round'; g.lineJoin = 'round'; pathThrough(g, L.points); g.stroke(); }
      g.globalAlpha = 1;
    });
    if (pr.dots?.length) P.draw((g) => {
      for (const D of pr.dots) { g.fillStyle = colorOf(colors, D.color, P2.shade(base, -0.7)); for (const [x, y] of D.at) { g.beginPath(); g.arc(x, y, D.r, 0, TAU); g.fill(); } }
    });
    if (pr.shade) P.innerShade(P2.shade(base, -0.55), { alpha: pr.shade, blurPx: 10 });
    if (pr.custom) {
      const m = customs[pr.custom], fn = m?.print || m?.default;
      if (typeof fn !== 'function') throw new Error(`print custom "${pr.custom}": library/custom/${pr.custom}.js must export print(P, ctx)`);
      fn(P, { colors, base, params: pr.params || {}, P2, colorOf: (r, f) => colorOf(colors, r, f) });
    }
  };
}

/** import library/custom/<name>.js for every custom hook the spec names */
export async function loadCustoms(names = []) {
  const out = {};
  for (const n of names) out[n] = await import(`library/custom/${n}.js`);
  return out;
}

// ---- face styles beyond the kit's cartoon eyes (objects, elements, masks) ----------------------------------------------
// Same part names and states as the kit (eLW / eLP / eLL, mouth), so poses, blinks, looks and talk work unchanged.
const lidPaintOf = (skin, ink, r) => (P) => { const { box } = P; P.fill(skin); P.draw((g) => { g.strokeStyle = ink; g.lineWidth = Math.max(0.04, r * 0.18); g.lineCap = 'round'; g.beginPath(); g.moveTo(box.x0 + r * 0.15, box.y0 + r * 0.1); g.quadraticCurveTo((box.x0 + box.x1) / 2, box.y0 - r * 0.05, box.x1 - r * 0.15, box.y0 + r * 0.1); g.stroke(); }); };
const arcCard = (cx, cy, r, up, name) => P2.fromDrawing((g) => { g.lineWidth = Math.max(0.06, r * 0.28); g.lineCap = 'round'; g.strokeStyle = '#000'; g.beginPath(); g.moveTo(cx - r * 0.8, cy); g.quadraticCurveTo(cx, up ? cy + r * 0.75 : cy - r * 0.6, cx + r * 0.8, cy); g.stroke(); }, { w: Math.abs(cx) * 2 + r * 4 + 1, h: Math.abs(cy) + r * 3 + 1, res: 120, name });
/** almond eye outline (corners sharp), turned by `rot` deg about its centre; frac < 1: only the top `frac` (a lid) */
function almondPts(cx, cy, r, rot, frac = 1, n = 36) {
  const wa = r * 1.25, hu = r * 0.72, hd = r * 0.5, pts = [];
  for (let i = 0; i <= n; i++) { const a = Math.PI * i / n; pts.push([cx + Math.cos(a) * wa, cy + Math.pow(Math.sin(a), 0.75) * hu]); }
  if (frac >= 1) for (let i = 1; i < n; i++) { const a = Math.PI + Math.PI * i / n; pts.push([cx + Math.cos(a) * wa, cy + Math.pow(Math.abs(Math.sin(a)), 0.8) * -hd]); }
  else { const yc = cy + hu - (hu + hd) * frac; const top = pts.filter(([, y]) => y >= yc); pts.length = 0; pts.push(...top); for (let i = 1; i < 8; i++) pts.push([cx - wa * 0.9 + (wa * 1.8) * i / 8, yc - r * 0.06 * Math.sin(Math.PI * i / 8)]); pts.reverse(); }
  const c = Math.cos(rot * Math.PI / 180), s = Math.sin(rot * Math.PI / 180);
  return pts.map(([x, y]) => [cx + (x - cx) * c - (y - cy) * s, cy + (x - cx) * s + (y - cy) * c]);
}
function almondEyeParts({ id, cx, cy, r, parent, layer, skin, ink, iris, white, tilt, side }) {
  const rot = side * (tilt ?? 6), open = almondPts(cx, cy, r, rot);
  const lashLine = (g) => { g.strokeStyle = ink; g.lineWidth = Math.max(0.04, r * 0.16); g.lineCap = 'round'; g.lineJoin = 'round'; g.beginPath(); open.slice(0, 37).forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.stroke(); };
  const lid = (P) => { P.gradient(P2.shade(skin, 0.06), P2.shade(skin, -0.08), 0.3); coarse(P, skin); const { box } = P; P.draw((g) => { g.strokeStyle = ink; g.lineWidth = Math.max(0.04, r * 0.16); g.lineCap = 'round'; g.beginPath(); g.moveTo(box.x0 + r * 0.1, box.y0 + r * 0.04); g.lineTo(box.x1 - r * 0.1, box.y0 + r * 0.04); g.stroke(); }); };
  const flat = (P) => P.fill(ink);
  return [
    { name: id + 'W', parent, pivot: [cx, cy], layer, pts: open, paint: (P) => { P.gradient(P2.shade(white, 0.05), P2.shade(white, -0.12), 0.5); P.innerShade(P2.shade(skin, -0.6), { alpha: 0.35, blurPx: 5 }); P.draw(lashLine); } },
    { name: id + 'P', parent: id + 'W', pivot: [cx, cy], layer: layer + 1, pts: ellPts(cx, cy - r * 0.02, r * 0.46, r * 0.46),
      paint: (P) => { P.gradient(P2.shade(iris, 0.15), P2.shade(iris, -0.15), 0); P.layer(ellPts(cx, cy - r * 0.02, r * 0.22, r * 0.22), P2.shade(iris, -0.75), { lip: 0.2, shadow: 0.3 }); P.draw((g) => { g.fillStyle = P2.shade(white, 0.4); g.beginPath(); g.arc(cx - r * 0.14, cy + r * 0.14, r * 0.08, 0, Math.PI * 2); g.fill(); }); } },
    { name: id + 'L', parent: id + 'W', pivot: [cx, cy], layer: layer + 2, state: null,
      states: { half: [almondPts(cx, cy, r * 1.06, rot, 0.5), lid], sleepy: [almondPts(cx, cy, r * 1.06, rot, 0.72), lid],
        closed: [arcCard(cx, cy - r * 0.05, r * 1.1, false, id + ' closed'), flat], happy: [arcCard(cx, cy, r * 1.05, true, id + ' happy'), flat] } },
  ];
}
function styledEyeParts({ id, cx, cy, r, parent, layer, skin, ink, style, shine, iris, white, tilt, side }) {
  if (style === 'almond') return almondEyeParts({ id, cx, cy, r, parent, layer, skin, ink, iris, white, tilt, side });
  const carved = style === 'carved';
  const pupil = carved ? ellPts(cx, cy, r * 0.95, r * 0.55) : ellPts(cx, cy, r * 0.62, r * 0.78);
  const pupilPaint = carved
    ? (P) => { P.gradient(P2.shade(skin, -0.5), P2.shade(skin, -0.68), 0); P.innerShade('#000000', { alpha: 0.45, blurPx: 6, dy: 0.06 }); }
    : (P) => { P.fill(ink); if (shine) P.draw((g) => { g.fillStyle = P2.shade(skin, 0.75); g.beginPath(); g.arc(cx - r * 0.2, cy + r * 0.25, r * 0.16, 0, Math.PI * 2); g.fill(); }); };
  const lid = lidPaintOf(skin, ink, r), flat = (P) => P.fill(ink);
  return [
    { name: id + 'W', parent, pivot: [cx, cy], layer, pts: ellPts(cx, cy, r * 0.5, r * 0.5), paint: (P) => P.fill(skin), hidden: true },
    { name: id + 'P', parent: id + 'W', pivot: [cx, cy], layer: layer + 1, pts: pupil, paint: pupilPaint },
    { name: id + 'L', parent: id + 'W', pivot: [cx, cy], layer: layer + 2, state: null,
      states: { half: [capPts(cx, cy, r * 1.05, 0.55), lid], sleepy: [capPts(cx, cy, r * 1.05, 0.72), lid],
        closed: [arcCard(cx, cy, r, false, id + ' closed'), flat], happy: [arcCard(cx, cy, r, true, id + ' happy'), flat] } },
  ];
}
/** pursed lips (blowing, whistling, a kiss): a small rounded card with a dark opening, pushed toward `facing` */
function puckerState(cx, cy, w, ink, lip, facing = 0, off = null) {
  const px = cx + (off ? off[0] : facing * w * 0.3), py = cy + (off ? off[1] : -w * 0.15), rx = w * 0.34, ry = w * 0.23;
  const oct = (x, y, a, b) => [[x - a, y], [x - a * 0.68, y + b * 0.8], [x, y + b], [x + a * 0.68, y + b * 0.8], [x + a, y], [x + a * 0.68, y - b * 0.8], [x, y - b], [x - a * 0.68, y - b * 0.8]];
  const hx = px + facing * rx * 0.35;
  return [oct(px, py, rx, ry), (P) => {
    P.gradient(P2.shade(lip, 0.08), P2.shade(lip, -0.1), 0.3); coarse(P, lip);
    P.layer([[px - rx * 0.8, py], [px - rx * 0.5, py + ry * 0.66], [px, py + ry * 0.8], [px + rx * 0.55, py + ry * 0.6], [px + rx * 0.2, py]], P2.shade(lip, 0.16), { lip: 0.3, shadow: 0.2 });
    P.layer(oct(hx, py, rx * 0.42, ry * 0.5), ink, { lip: 0.1, shadow: 0.2 });
  }];
}
function printedMouthParts({ cx, cy, w, parent, layer, ink, lip, facing, pucker, state = 'closed' }) {
  const h = w * 0.5, lw = Math.max(0.05, w * 0.09), box = { w: Math.abs(cx) * 2 + w * 2 + 1, h: Math.abs(cy) + w * 2 + 1, res: 110 };
  const line = (bend, name) => P2.fromDrawing((g) => { g.lineWidth = lw; g.lineCap = 'round'; g.strokeStyle = '#000'; g.beginPath(); g.moveTo(cx - w / 2, cy); g.quadraticCurveTo(cx, cy - bend, cx + w / 2, cy); g.stroke(); }, { ...box, name });
  const fill = (P) => P.fill(ink);
  return { name: 'mouth', parent, pivot: [cx, cy], layer, state, states: {
    closed: [line(h * 0.3, 'mouth closed'), fill], smile: [line(h * 0.9, 'mouth smile'), fill], frown: [line(-h * 0.5, 'mouth frown'), fill],
    talk: [ellPts(cx, cy - h * 0.15, w * 0.2, h * 0.3), fill], open: [ellPts(cx, cy - h * 0.25, w * 0.3, h * 0.5), fill], o: [ellPts(cx, cy - h * 0.2, w * 0.14, h * 0.32), fill],
    pucker: puckerState(cx, cy, w, ink, lip, facing, pucker) } };
}

/** a hanging thread (from the top of the character up out of the frame) or a rod (from its bottom down to the floor) */
function mountProp(H, spec, C) {
  const g = new THREE.Group(), base = colorOf(C, spec.parts[0].print.base);
  const card = (w, h, col) => makeCard(P2.shape.rect(w, h), { paper: H.paper, seed: spec.seed + 3, thickness: 0.03, edgeWidth: 0.02, pxPerUnit: 30, back: 'mirror', effects: 0, paint: (P) => { P.fill(col); P.felt(0.6); } });
  if (spec.mount === 'hang' && spec.thread !== false) {
    for (const dx of spec.width > 3 ? [-spec.width * 0.22, spec.width * 0.22] : [0]) { const m = card(0.05, 60, P2.shade(base, -0.72)); m.position.set(dx, spec.y1 - 0.3, -0.06); g.add(m); }
  } else if (spec.mount === 'rod' && spec.rod !== false) {
    const m = card(0.16, 60, P2.shade(base, -0.55)); m.position.set(0, spec.y0 + 0.3 - 60, -0.06); g.add(m);
  }
  return g;
}

export function buildCharacter(H, spec, { customs = {}, pxPerUnit = 80 } = {}) {
  const C = spec.colors || {};
  const parts = spec.parts.map((p, i) => {
    const pts = outlineOf(p.shape, `${spec.id}:${p.name}`), paint = makePaint(p.print || {}, C, spec.seed + i * 3, customs);
    const q = { name: p.name, parent: p.parent, pivot: p.pivot || [0, 0], layer: p.layer, rest: p.rest || 0 };
    // switchable (hidden at rest, or a toggle shown at rest): no base card, only an 'on' state that poses switch
    return (p.hidden || p.toggle) ? { ...q, state: p.hidden ? null : 'on', states: { on: [pts, paint] } } : { ...q, pts, paint };
  });
  if (spec.eyes && (spec.eyes.style || 'kit') !== 'kit') {
    const e = spec.eyes;
    for (const s of [-1, 1]) parts.push(...styledEyeParts({ id: s < 0 ? 'eL' : 'eR', cx: e.at[0] + s * e.gap / 2, cy: e.at[1], r: e.r, parent: e.parent, layer: e.layer,
      skin: colorOf(C, e.skin), ink: colorOf(C, e.ink), style: e.style, shine: !!e.shine,
      iris: colorOf(C, e.iris), white: colorOf(C, e.white, '#f2ead8'), tilt: e.tilt, side: s }));
  } else if (spec.eyes) {
    const e = spec.eyes;
    for (const s of [-1, 1]) parts.push(...eyeParts({
      id: s < 0 ? 'eL' : 'eR', cx: e.at[0] + s * e.gap / 2, cy: e.at[1], r: e.r, parent: e.parent, layer: e.layer,
      skin: colorOf(C, e.skin), iris: colorOf(C, e.iris), white: colorOf(C, e.white, '#f6f1dc'),   // cream, never pure white (papercraft law) lid: e.lid ?? null,
    }));
  }
  if (spec.mouth && spec.mouth.style === 'printed') {
    const m = spec.mouth;
    parts.push(printedMouthParts({ cx: m.at[0], cy: m.at[1], w: m.w, parent: m.parent, layer: m.layer, ink: colorOf(C, m.ink), lip: colorOf(C, m.lip, colorOf(C, m.ink)), facing: m.facing || 0, pucker: m.pucker || null, state: m.state || 'closed' }));
  } else if (spec.mouth) {
    const m = spec.mouth;
    const kit = mouthParts({ cx: m.at[0], cy: m.at[1], w: m.w, parent: m.parent, layer: m.layer, teeth: !!m.teeth, ink: colorOf(C, m.ink), state: m.state || 'closed' });
    kit.states.pucker = puckerState(m.at[0], m.at[1], m.w, colorOf(C, m.ink), colorOf(C, m.lip, colorOf(C, m.ink)), m.facing || 0, m.pucker || null);
    parts.push(kit);
  }
  // not standing: a hidden mount part becomes the puppet's root, so the character's own root has no floor fold and no
  // contact shadow (those belong to a card standing on the page)
  const floating = spec.mount && spec.mount !== 'stand';
  if (floating) {
    parts[0] = { ...parts[0], parent: '__mount' };
    parts.unshift({ name: '__mount', pivot: [0, 0], layer: (spec.parts[0].layer ?? 0) - 1, pts: ellPts(0, 0, 0.05, 0.05), paint: (P) => P.fill('#000000'), hidden: true });
  }
  const puppet = createPuppet({ paper: H.paper, seed: spec.seed, parts, name: spec.id, pxPerUnit });
  for (const p of parts) if (p.hidden && puppet.parts[p.name]?.cards.__base) puppet.parts[p.name].cards.__base.visible = false;
  if (floating) puppet.root.add(mountProp(H, spec, C));
  const defs = {};
  for (const [name, d] of Object.entries(spec.poses || {})) {
    const def = { ...d };
    if (d.cycle) {
      if (d.cycle.preset === 'wave' && d.cycle.base) def.rot = { ...(def.rot || {}), [d.cycle.part]: (def.rot?.[d.cycle.part] || 0) + d.cycle.base };
      def.cycle = cycleFor(d.cycle, customs);
    }
    defs[name] = def;
  }
  puppet.definePoses(defs);
  puppet.spec = spec;
  return puppet;
}
