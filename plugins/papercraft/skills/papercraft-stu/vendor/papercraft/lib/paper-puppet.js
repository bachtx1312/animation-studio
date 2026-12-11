// papercraft / lib / paper-puppet.js
// Expressive cut-out puppets for STORYBOOK scenes (paper theater mode, references/storybook.md): a character drawn as
// one character sheet of printed cards, each part on its own pin joint and its own layer, animated the way cut-out
// animation has always been animated: parts turn about their pins IN the card's plane, slide a little (pupils, a
// sliding jaw), and are REPLACED (eyes open / half / closed, mouth shapes, a croak sac), never scaled, stretched or
// faded. Everything is a pure function of time (update(t)), so a capture (restart(); step(T)) repeats exactly.
//
//   import { createPuppet } from 'papercraft/lib/paper-puppet.js';
//   const frog = createPuppet({ paper: H.paper, seed: 7, parts: [
//     { name: 'body', pts, paint, pivot: [0, 0] },                                   // the root: its pivot is the base
//     { name: 'head', pts, paint, parent: 'body', pivot: [0, 3.2] },                  // drawn in the SAME sheet coords
//     { name: 'eyeL', pts, paint, parent: 'head', pivot: [-1, 5] },
//     { name: 'pupilL', pts, paint, parent: 'eyeL', pivot: [-1, 5] },
//     { name: 'lidL', parent: 'eyeL', pivot: [-1, 5], states: { half: [pts, paint], closed: [pts, paint] }, state: null },
//     { name: 'mouth', parent: 'head', pivot: [0, 4], states: { closed: [...], small: [...], wide: [...] }, state: 'closed' },
//   ] });
//   frog.blinks({ eyes: ['lidL', 'lidR'], every: [2.4, 5] });
//   frog.talk('mouth', [[3, 5.5]], { states: ['small', 'wide', 'closed'], rate: 7 });
//   frog.rot('head', [[6, 0], [6.5, -6], [8, -6], [8.6, 0]]);  frog.hop([[12.6, 0.6, 0.35]]);
//   const h = H.popup(null, null, { node: frog.group, height: 7, x, z, yaw: 0 });
//   H.onStep((t) => frog.update(t));
//
// Layers: every part sits `layerGap` in front of its parent (or at its own `layer` index), so overlapping cards never
// cut into each other however the pins turn (in-plane turns keep every card parallel). Keep pins INSIDE the overlap
// of a part and its parent, so a turned limb never shows a gap at the joint.
import * as THREE from 'three';
import { makeCard } from './paperkit-3d.js';
import { rng, shade, fromDrawing } from './paperkit-2d.js';

const ease = (u) => u * u * (3 - 2 * u);
const DEG = Math.PI / 180;

/** Sample keys [[t, value], ...] (value a number or [x, y]) with smoothstep between keys; held before / after. */
export function sampleKeys(keys, t) {
  if (!keys || !keys.length) return null;
  if (t <= keys[0][0]) return keys[0][1];
  for (let i = 1; i < keys.length; i++) {
    const [t1, v1, e = 'smooth'] = keys[i];
    if (t <= t1) {
      const [t0, v0] = keys[i - 1], u0 = (t - t0) / Math.max(1e-6, t1 - t0), u = e === 'linear' ? u0 : e === 'out' ? 1 - (1 - u0) ** 2 : e === 'in' ? u0 * u0 : e === 'step' ? 0 : ease(u0);
      return Array.isArray(v0) ? v0.map((a, j) => a + (v1[j] - a) * u) : v0 + (v1 - v0) * u;
    }
  }
  return keys[keys.length - 1][1];
}

/** A step track: [[t, state], ...] -> the state of the last key at or before t (null before the first). */
export function stepKeys(keys, t) { let s = null; for (const [k, v] of keys || []) if (t >= k) s = v; else break; return s; }

/** Deterministic blink times: one every `every` seconds (range), each closing for ~0.13 s (half, closed, half). */
export function blinkTimes({ every = [2.4, 5.2], seed = 1, from = 0.8, until = 600 } = {}) {
  const r = rng(seed), out = []; let t = from + r() * every[1];
  while (t < until) { out.push(t); t += every[0] + r() * (every[1] - every[0]); if (r() < 0.12) out.push(t - 0.32); }   // now and then a double blink
  return out.sort((a, b) => a - b);
}

export function createPuppet({ paper, parts, seed = 1, thickness = 0.06, layerGap = 0.13, pxPerUnit = 64, edgeWidth = 0.07, rimLight = [-0.55, 0.83], name = 'puppet' } = {}) {
  if (!paper) throw new Error('paper-puppet: pass { paper: H.paper }');
  const group = new THREE.Group(); group.name = name;
  const root = new THREE.Group(); group.add(root);           // the root carries hops, leans and the flip
  const P = {};
  let layerN = 0;
  const card = (pts, paint, i, isRoot) => {
    const m = makeCard(pts, { paint, paper, thickness, edgeWidth, pxPerUnit, seed: seed * 101 + i * 7, back: 'mirror', folds: isRoot ? ['bottom'] : [], contact: isRoot ? { amount: 0.1, height: 0.35 } : null, rimLight });
    m.name = `${name}:${parts[i].name}`;
    return m;
  };
  parts.forEach((p, i) => {
    const parent = p.parent ? P[p.parent] : null;
    if (p.parent && !parent) throw new Error(`paper-puppet: part "${p.name}" names parent "${p.parent}" before it is defined`);
    const [px, py] = p.pivot || [0, 0], [qx, qy] = parent ? parent.pivotAt : [0, 0];
    const layer = p.layer ?? (parent ? parent.layer + 1 : 0);
    layerN = Math.max(layerN, layer);
    const pivot = new THREE.Group();
    pivot.position.set(px - qx, py - qy, (layer - (parent ? parent.layer : 0)) * layerGap);
    (parent ? parent.pivot : root).add(pivot);
    const holder = new THREE.Group(); holder.position.set(-px, -py, 0); pivot.add(holder);   // cards in sheet coords
    const cards = {};
    if (p.states) for (const [s, v] of Object.entries(p.states)) { if (!v) { cards[s] = null; continue; } const m = card(v[0], v[1], i, !parent); m.visible = false; holder.add(m); cards[s] = m; }
    if (p.pts) { const m = card(p.pts, p.paint, i, !parent); holder.add(m); cards.__base = m; }
    P[p.name] = { name: p.name, pivot, holder, cards, base: pivot.position.clone(), pivotAt: [px, py], layer, state: p.state ?? null, rest: p.rest || 0, def: p.state ?? null };
  });
  const showState = (part, s) => { for (const [k, m] of Object.entries(part.cards)) if (m && k !== '__base') m.visible = k === s; part.state = s; };
  for (const part of Object.values(P)) showState(part, part.def);

  // tracks (all pure functions of time)
  const rots = [], moves = [], states = [], talks = [], blinkSets = [], hops = [], waves = [], leans = [];
  let turnKeys = null, breath = null, poseKeys = null;
  const poseDefs = {};
  const addPose = (def, w) => { if (!def || w <= 0) return; for (const [n, d] of Object.entries(def.rot || {})) if (P[n]) P[n].pivot.rotation.z += d * DEG * w; for (const [n, v] of Object.entries(def.move || {})) if (P[n]) { P[n].pivot.position.x += v[0] * w; P[n].pivot.position.y += v[1] * w; } };
  const api = {
    group, root, parts: P, layers: layerN + 1,
    /** in-plane turn of a part about its pin: keys [[t, deg, ease?], ...] (ease 'smooth' | 'linear' | 'in' | 'out' | 'step') */
    rot(part, keys) { rots.push([P[part], keys]); return api; },
    /** slide a part in its plane (pupils looking, a jaw): keys [[t, [dx, dy]], ...] in sheet units */
    move(part, keys) { moves.push([P[part], keys]); return api; },
    /** replacement: keys [[t, stateName | null], ...] */
    states(part, keys) { states.push([P[part], keys]); return api; },
    /** talking: within each [t0, t1] the mouth part cycles its states at ~rate per second (a seeded, syllable-like order) */
    talk(part, spans, { states: ss = ['small', 'wide', 'closed'], rate = 7, rest = 'closed', seed: s2 = 3 } = {}) { talks.push({ part: P[part], spans, ss, rate, rest, seed: s2 }); return api; },
    /** blinks: lid parts with states { half, closed } (open = null) */
    blinks({ eyes, every = [2.4, 5.2], seed: s2 = seed, from = 0.8, half = 'half', closed = 'closed', open = null, except = [] } = {}) { blinkSets.push({ eyes: eyes.map((e) => P[e]), times: blinkTimes({ every, seed: s2, from }), half, closed, open, except }); return api; },
    /** hops: [[t, height, duration], ...] the root leaves the page on an arc and lands (a small tip forward on take-off) */
    hop(list) { hops.push(...list); return api; },
    /** root lean (deg, in-plane about the base): keys */
    lean(keys) { leans.push(keys); return api; },
    /** breathing: a slow rock of `part` about its pin (deg amplitude) */
    breathe({ part = parts[0].name, amp = 0.8, hz = 0.32 } = {}) { breath = { part: P[part], amp, hz }; return api; },
    /** a wave / wiggle: part swings sinusoidally between t0 and t1 (deg amplitude, hz), eased in and out */
    wave(part, t0, t1, { amp = 12, hz = 2.2, offset = 0 } = {}) { waves.push({ part: P[part], t0, t1, amp, hz, offset }); return api; },
    /** turn to face left / right: keys [[t, +1 | -1], ...]; the paper flip (|scale.x| jumps across 0.3, never edge-on) */
    turns(keys) { turnKeys = keys; return api; },
    setState(part, s) { showState(P[part], s); return api; },
    /** named poses, shared by the character sheet and the film: { name: { rot: { part: deg }, move: { part: [dx, dy] },
     *  states: { part: state }, lean: deg, lift: units } }. 'neutral' is the rest pose (an empty pose is fine). */
    definePoses(defs) { Object.assign(poseDefs, defs); return api; },
    poseNames() { return Object.keys(poseDefs); },
    /** a pose track: [[t, poseName, blend = 0.25], ...]: turns and slides blend over `blend` s, states switch half way */
    pose(keys) { poseKeys = keys; return api; },
    /** show one pose now, without the clock (the character sheet): resets every part, applies the pose, its states */
    showPose(name, { t = 0 } = {}) {
      const def = poseDefs[name] || {};
      for (const part of Object.values(P)) { part.pivot.position.copy(part.base); part.pivot.rotation.z = part.rest * DEG; showState(part, part.def); }
      addPose(def, 1);
      for (const [n, st] of Object.entries(def.states || {})) if (P[n]) showState(P[n], st);
      root.position.y = def.lift || 0; root.rotation.z = (def.lean || 0) * DEG; root.scale.x = def.face || 1;
      if (typeof def.cycle === 'function') { const c = def.cycle(api, t, 1) || {}; root.position.y += c.lift || 0; root.rotation.z += (c.lean || 0) * DEG; }   // a motion pose (walk, run): parts as a function of t; it may return { lift, lean }
      return api;
    },
    update(t) {
      for (const part of Object.values(P)) { part.pivot.position.copy(part.base); part.pivot.rotation.z = part.rest * DEG; }
      if (breath) breath.part.pivot.rotation.z += breath.amp * DEG * (0.62 * Math.sin(t * breath.hz * 6.283) + 0.38 * Math.sin(t * breath.hz * 6.283 * 1.63 + 1.1));
      let poseLean = 0, poseLift = 0, poseStates = null;
      if (poseKeys && poseKeys.length && t >= poseKeys[0][0]) {
        let i = 0; while (i + 1 < poseKeys.length && t >= poseKeys[i + 1][0]) i++;
        const [tk, name, blend = 0.25] = poseKeys[i], cur = poseDefs[name] || {}, prev = i ? (poseDefs[poseKeys[i - 1][1]] || {}) : {};
        const w = blend > 0 ? ease(Math.min(1, (t - tk) / blend)) : 1;
        addPose(prev, 1 - w); addPose(cur, w);
        poseLean = (prev.lean || 0) * (1 - w) + (cur.lean || 0) * w; poseLift = (prev.lift || 0) * (1 - w) + (cur.lift || 0) * w;
        poseStates = w >= 0.5 ? cur.states : prev.states;
        if (typeof cur.cycle === 'function') { const c = cur.cycle(api, t - tk, w) || {}; poseLift += (c.lift || 0) * w; poseLean += (c.lean || 0) * w; }
      }
      if (poseStates) for (const [n, st] of Object.entries(poseStates)) if (P[n]) showState(P[n], st);
      for (const [part, keys] of rots) part.pivot.rotation.z += (sampleKeys(keys, t) || 0) * DEG;
      for (const w of waves) { if (t < w.t0 || t > w.t1) continue; const k = Math.min(1, (t - w.t0) / 0.3, (w.t1 - t) / 0.3); w.part.pivot.rotation.z += (w.offset + w.amp * Math.sin((t - w.t0) * w.hz * 6.283)) * DEG * ease(Math.max(0, k)); }
      for (const [part, keys] of moves) { const v = sampleKeys(keys, t); if (v) { part.pivot.position.x += v[0]; part.pivot.position.y += v[1]; } }
      // replacement states: explicit keys, then talking, then blinks (a blink wins over everything on its lids)
      for (const [part, keys] of states) { const s = stepKeys(keys, t); if (keys.length && t >= keys[0][0]) showState(part, s); }
      for (const T of talks) {
        const span = T.spans.find(([a, b]) => t >= a && t < b);
        if (span) { const n = Math.floor((t - span[0]) * T.rate), r = rng(T.seed * 977 + n * 131 + Math.round(span[0] * 10)); r(); showState(T.part, T.ss[Math.floor(r() * T.ss.length)]); }
        else if (T.spans.some(([a, b]) => t >= b && t < b + 0.2)) showState(T.part, T.rest);
      }
      for (const B of blinkSets) {
        let s = undefined;
        for (const bt of B.times) { const d = t - bt; if (d < 0) break; if (d < 0.045) s = B.half; else if (d < 0.11) s = B.closed; else if (d < 0.16) s = B.half; }
        if (s !== undefined && !B.except.some(([a, b]) => t >= a && t < b)) for (const e of B.eyes) showState(e, s);
        else if (s === undefined) for (const e of B.eyes) if (e.state === B.half || e.state === B.closed) { if (!states.some(([p]) => p === e)) showState(e, B.open); }
      }
      // root: hops (an arc, a tip forward on take-off, a tip back on landing), lean keys, the flip
      let y = 0, tip = 0;
      for (const [h0, ht, dur] of hops) { const u = (t - h0) / dur; if (u >= 0 && u <= 1) { y += ht * 4 * u * (1 - u); tip += -4 * Math.sin(u * Math.PI * 2) * Math.min(1, ht); } }
      for (const keys of leans) tip += sampleKeys(keys, t) || 0;
      root.position.y = y + poseLift; root.rotation.z = (tip + poseLean) * DEG;
      if (turnKeys) {
        let f = turnKeys[0][1], tk = -1e9, prev = f;
        for (const [k, v] of turnKeys) if (t >= k) { prev = f; f = v; tk = k; }
        let s = f + (prev - f) * Math.exp(-11 * (t - tk));
        if (Math.abs(s) < 0.3) s = f * 0.3;
        root.scale.x = s;
      }
      return api;
    },
  };
  return api;
}

// ---------------------------------------------------------------------------------------------------------------------
// Face and body helpers (references/characters.md): part specs for createPuppet, drawn in sheet coordinates (y up).
// They give every character the same well-tested face machinery; the design (sizes, colours, places) stays yours.
// ---------------------------------------------------------------------------------------------------------------------
export const ellPts = (cx, cy, rx, ry, n = 40) => Array.from({ length: n }, (_, i) => [cx + Math.cos(i / n * 6.2832) * rx, cy + Math.sin(i / n * 6.2832) * ry]);
/** the top `frac` of a circle (an eyelid), its lower edge a gentle curve */
export function capPts(cx, cy, r, frac, n = 28) {
  if (frac >= 0.99) return ellPts(cx, cy, r, r, n);
  const y0 = cy + r - 2 * r * frac, a0 = Math.asin(Math.max(-1, Math.min(1, (y0 - cy) / r))), out = [];
  for (let i = 0; i <= n; i++) { const a = a0 + (Math.PI - 2 * a0) * i / n; out.push([cx + Math.cos(a) * r, cy + Math.sin(a) * r]); }
  for (let i = 1; i < 10; i++) { const x = cx - Math.cos(a0) * r + 2 * Math.cos(a0) * r * i / 10; out.push([x, y0 - 0.06 * r * Math.sin(Math.PI * i / 10)]); }
  return out.reverse();
}
/** fill a capsule (a limb, an ear, a stalk) from (x0, y0) to (x1, y1), w wide, on a 2D context */
export function capsule(g, x0, y0, x1, y1, w) {
  const a = Math.atan2(y1 - y0, x1 - x0), px = -Math.sin(a) * w / 2, py = Math.cos(a) * w / 2;
  g.beginPath(); g.moveTo(x0 + px, y0 + py); g.lineTo(x1 + px, y1 + py); g.arc(x1, y1, w / 2, a + Math.PI / 2, a - Math.PI / 2, true);
  g.lineTo(x0 - px, y0 - py); g.arc(x0, y0, w / 2, a - Math.PI / 2, a + Math.PI / 2, true); g.closePath(); g.fill();
}
/** the print finish of the storybook stock: full mottle + a two-tone speckle */
export const coarse = (P, base) => { P.felt(1); P.marks('dot', { color: shade(base, -0.4), alpha: 0.28, size: 0.03, density: 0.9 }); P.marks('dot', { color: '#fbf6e8', alpha: 0.24, size: 0.025, density: 0.7 }); };
/** a skin print: a lit two-tone base, the coarse finish, optional spots, a soft inner shade */
export const skinPrint = (base, { spots = 0, spot = null, seed = 1, angle = 0.5 } = {}) => (P) => {
  const { box } = P, r = rng(seed);
  P.gradient(shade(base, 0.1), shade(base, -0.1), angle); coarse(P, base);
  if (spots) P.layer((g) => { g.fillStyle = spot || shade(base, -0.25); for (let i = 0; i < spots; i++) { g.beginPath(); g.ellipse(box.x0 + r() * box.w, box.y0 + r() * box.h, (0.06 + r() * 0.08) * Math.max(1, box.w / 3), (0.05 + r() * 0.06) * Math.max(1, box.w / 3), r() * 3, 0, 7); g.fill(); } }, spot || base, { lip: 0.5, shadow: 0.5 });
  P.innerShade(shade(base, -0.55), { alpha: 0.32, blurPx: 12 });
};
/**
 * One eye as three parts: `${id}W` (the white), `${id}P` (iris + pupil + two highlights: slide it to look) and `${id}L`
 * (the lid: states half, sleepy, closed, happy (an upturned arc), and null = open). r = the eye's radius. Characters
 * read as friendly with OPEN eyes by default (lid null) and big pupils (pupil 0.5-0.62 of r) with a highlight up-left.
 */
export function eyeParts({ id, cx, cy, r, parent, layer, skin, iris = '#6a4a2a', pupil = '#1f1a14', white = '#f6f1dc', lid = null, irisR = 0.68, pupilR = 0.46, lash = null }) {
  const lashCol = lash || shade(skin, -0.65), lw = Math.max(0.035, r * 0.16);
  const lidPaint = (P) => { const { box } = P; P.gradient(shade(skin, 0.1), shade(skin, -0.06), 0.3); coarse(P, skin); P.draw((g) => { g.strokeStyle = lashCol; g.lineWidth = lw; g.lineCap = 'round'; g.beginPath(); g.moveTo(box.x0 + lw, box.y0 + lw * 0.6); g.quadraticCurveTo((box.x0 + box.x1) / 2, box.y0 - lw * 0.2, box.x1 - lw, box.y0 + lw * 0.6); g.stroke(); }); };
  const arcPaint = (up) => (P) => { P.gradient(shade(skin, 0.1), shade(skin, -0.06), 0.3); coarse(P, skin); P.draw((g) => { g.strokeStyle = lashCol; g.lineWidth = lw * 1.1; g.lineCap = 'round'; g.beginPath(); g.moveTo(cx - r * 0.72, cy - r * 0.05 * (up ? -1 : 1)); g.quadraticCurveTo(cx, up ? cy + r * 0.55 : cy - r * 0.5, cx + r * 0.72, cy - r * 0.05 * (up ? -1 : 1)); g.stroke(); }); };
  return [
    { name: id + 'W', parent, pivot: [cx, cy], layer, pts: ellPts(cx, cy, r, r * 1.04), paint: (P) => { P.gradient('#fffaee', shade(white, -0.06), 0.6); coarse(P, white); P.innerShade('#6a6040', { alpha: 0.28, blurPx: 6 }); } },
    { name: id + 'P', parent: id + 'W', pivot: [cx, cy], layer: layer + 1, pts: ellPts(cx, cy, r * irisR, r * irisR * 1.05),
      paint: (P) => { P.gradient(shade(iris, 0.18), shade(iris, -0.12), 0); P.layer(ellPts(cx, cy - r * 0.02, r * pupilR, r * pupilR * 1.05), pupil, { lip: 0.3, shadow: 0.4 }); P.draw((g) => { g.fillStyle = '#fffcf0'; g.beginPath(); g.arc(cx - r * 0.2, cy + r * 0.22, r * 0.17, 0, 7); g.fill(); g.beginPath(); g.arc(cx + r * 0.18, cy - r * 0.18, r * 0.07, 0, 7); g.fill(); }); } },
    { name: id + 'L', parent: id + 'W', pivot: [cx, cy], layer: layer + 2, state: lid,
      states: { half: [capPts(cx, cy, r * 1.08, 0.55), lidPaint], sleepy: [capPts(cx, cy, r * 1.08, 0.72), lidPaint], closed: [ellPts(cx, cy, r * 1.08, r * 1.1), arcPaint(false)], happy: [ellPts(cx, cy, r * 1.08, r * 1.1), arcPaint(true)] } },
  ];
}
/**
 * A mouth as one part `${id}` with replacement states: closed (a gentle smile line), smile (a wider grin, open),
 * talk (small open), open (bigger, with a tongue), o (surprised), frown. cx, cy = the mouth's centre; w = its width.
 * Mouths read best a little BELOW the eyes' gap and about the eyes' span wide.
 */
export function mouthParts({ id = 'mouth', cx, cy, w, parent, layer, ink = '#3a2420', inside = '#4a2324', tongue = '#e07f86', state = 'closed', teeth = false }) {
  const h = w * 0.5, lw = Math.max(0.04, w * 0.07);
  const line = (bend) => fromDrawing((g) => { g.lineWidth = lw; g.lineCap = 'round'; g.strokeStyle = '#000'; g.beginPath(); g.moveTo(cx - w / 2, cy); g.quadraticCurveTo(cx, cy - bend, cx + w / 2, cy); g.stroke(); }, { w: Math.abs(cx) * 2 + w * 2 + 1, h: Math.abs(cy) + w * 2 + 1, res: 90, name: id + ' line' });
  const shape = (topBend, botBend, wk = 1) => fromDrawing((g) => { g.beginPath(); g.moveTo(cx - w * wk / 2, cy); g.quadraticCurveTo(cx, cy - topBend, cx + w * wk / 2, cy); g.quadraticCurveTo(cx, cy - botBend, cx - w * wk / 2, cy); g.closePath(); g.fill(); }, { w: Math.abs(cx) * 2 + w * 2 + 1, h: Math.abs(cy) + w * 2 + 1, res: 90, name: id + ' open' });
  const darkPaint = (withTongue) => (P) => { const { box } = P; P.fill(inside); if (withTongue) P.layer(ellPts(cx, box.y0 + box.h * 0.28, w * 0.24, box.h * 0.22), tongue, { lip: 0.5 }); if (teeth) P.layer([[cx - w * 0.12, box.y1 + 0.01], [cx + w * 0.12, box.y1 + 0.01], [cx + w * 0.12, box.y1 - box.h * 0.32], [cx - w * 0.12, box.y1 - box.h * 0.32]], '#fbf6ea', { lip: 0.4 }); P.innerShade('#100808', { alpha: 0.45, blurPx: 5 }); };
  return { name: id, parent, pivot: [cx, cy], layer, state, states: {
    closed: [line(h * 0.45), (P) => P.fill(ink)], frown: [line(-h * 0.35), (P) => P.fill(ink)],
    smile: [shape(h * 0.15, h * 1.0), darkPaint(true)], talk: [shape(h * 0.05, h * 0.55, 0.6), darkPaint(false)],
    open: [shape(h * 0.1, h * 1.15, 0.8), darkPaint(true)], o: [ellPts(cx, cy - h * 0.3, w * 0.16, h * 0.42), darkPaint(false)] } };
}
