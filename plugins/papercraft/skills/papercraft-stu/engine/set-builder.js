// papercraft-stu / engine / set-builder.js: a storybook set (references/craft.md section 4) from
// data. greybox(H, contract): plain cards at the contract's sizes with the marks printed on the floor (step 5).
// buildSet(H, spec): the real set from library/sets/<id>.yaml elements (step 6). Both return { handles, extras }:
// handles rise on cue (H.fold), and the film toggles `visible` on every group per scene.
import * as THREE from 'three';
import * as P2 from 'papercraft/lib/paperkit-2d.js';
import { makeCard } from 'papercraft/lib/paperkit-3d.js';
import { coarse } from 'papercraft/lib/paper-puppet.js';
import { colorOf as colorOfC, outlineOf, makePaint } from './character-builder.js';

const TAU = Math.PI * 2;

/** a card lying on the stage floor (the printed page under the set): local y runs away from the camera */
function floorCard(H, { x0, x1, zNear, zFar, paint, res = 6 }) {
  const pts = [[x0, 0], [x1, 0], [x1, zNear - zFar], [x0, zNear - zFar]];
  const m = makeCard(pts, { paint, paper: H.paper, seed: 7, thickness: 0.03, edgeWidth: 0, pxPerUnit: res, effects: 0, back: false });
  m.rotation.x = -Math.PI / 2; m.position.set(0, 0.025, zNear);
  H.scene.add(m);
  return m;
}

const label = (g, text, x, y, size, color) => { g.save(); g.translate(x, y); g.scale(1, -1); g.font = `${size}px sans-serif`; g.fillStyle = color; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(text, 0, 0); g.restore(); };

// ---- greybox --------------------------------------------------------------------------------------------------------
export function greybox(H, c) {
  const W = c.width, back = c.back ?? -6, front = c.front ?? 6, HH = c.height ?? 20, fl = c.floor || '#cdc4b2';
  const handles = [], extras = [], statics = [];
  const zNear = front + 6, zFar = back - 4;
  extras.push(floorCard(H, { x0: -W / 2 - 12, x1: W / 2 + 12, zNear, zFar, res: 14, paint: (P) => {
    P.gradient(P2.shade(fl, 0.06), P2.shade(fl, -0.06), 0); P.felt(0.6);
    P.draw((g) => {
      g.strokeStyle = 'rgba(80,70,60,0.18)'; g.lineWidth = 0.04;
      for (let x = -W / 2; x <= W / 2 + 0.01; x += 2) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, zNear - zFar); g.stroke(); }
      for (let z = Math.ceil(zFar); z <= zNear; z += 2) { g.beginPath(); g.moveTo(-W / 2 - 12, zNear - z); g.lineTo(W / 2 + 12, zNear - z); g.stroke(); }
      for (const [name, [mx, mz, my = 0]] of Object.entries(c.marks)) {
        if (my > 0.05) continue;                       // marks in the air are drawn on the back drop
        g.fillStyle = 'rgba(170,60,40,0.55)'; g.beginPath(); g.ellipse(mx, zNear - mz, 0.9, 0.9, 0, 0, TAU); g.fill();
        label(g, name, mx, zNear - mz - 1.6, 0.9, 'rgba(90,40,30,0.85)');
      }
    }); } }));
  const card = (w, h, col, x, z, opts = {}) => handles.push(H.popup(P2.shape.rect(w, h), (P) => {
    P.gradient(P2.shade(col, 0.08), P2.shade(col, -0.08), 0); P.felt(0.7);
    if (opts.grid) P.draw((g) => { g.strokeStyle = 'rgba(70,60,50,0.12)'; g.lineWidth = 0.05; for (let y = 0; y < h; y += 2) { g.beginPath(); g.moveTo(-w / 2, y); g.lineTo(w / 2, y); g.stroke(); } for (let xx = -w / 2; xx < w / 2; xx += 2) { g.beginPath(); g.moveTo(xx, 0); g.lineTo(xx, h); g.stroke(); } });
    if (opts.text) P.draw((g) => label(g, opts.text, 0, h - 1.4, 1.1, 'rgba(70,60,50,0.5)'));
    if (opts.sky) P.draw((g) => { for (const [name, [mx, , my = 0]] of Object.entries(c.marks)) { if (my <= 0.05) continue;
      g.strokeStyle = 'rgba(60,90,150,0.6)'; g.lineWidth = 0.12; g.beginPath(); g.ellipse(mx, my, 1.0, 1.0, 0, 0, TAU); g.stroke(); label(g, name, mx, my - 1.7, 0.9, 'rgba(50,70,120,0.85)'); } });
  }, { x, z, yaw: 0, level: true, res: opts.res ?? 0.5, edge: 0.06 }));
  card(W + 14, HH, '#b9b2a4', 0, back, { grid: true, sky: true, text: `${c.id} · greybox`, res: 0.35 }); statics.push(handles[handles.length - 1]);
  for (const s of [-1, 1]) { card(3.2, HH * 0.8, '#8f887c', s * (W / 2 + 0.6), front - 1.5, { res: 0.5 }); statics.push(handles[handles.length - 1]); }
  card(W + 14, 0.9, '#a39c8f', 0, front - 1, { res: 0.5 });
  card(W + 14, 0.6, '#938c80', 0, front, { res: 0.5 });
  return { handles, extras, statics };
}

// ---- real sets ------------------------------------------------------------------------------------------------------
export function buildSet(H, spec, { customs = {} } = {}) {
  const C = spec.colors || {};
  const col = (ref, fb = null) => colorOfC(C, ref, fb);   // no silent default colours: the YAML names them
  const cols = (v, fb) => { const list = Array.isArray(v) ? v : v ? [v] : fb; if (!list || !list.length) throw new Error('set element: colours missing (no default)'); return list.map((r) => col(r)); };
  const W = spec.width, back = spec.back ?? -6, front = spec.front ?? 6, HH = spec.height ?? 20;
  const r = P2.rng(spec.seed || 1);
  const handles = [], extras = [], statics = [];
  const put = (pts, paint, o) => { const h = H.popup(pts, paint, { yaw: 0, ...o }); handles.push(h); return h; };
  const still = (h) => { statics.push(h); return h; };   // stands from the first frame: the set always closes the frame
  const shift = (pts, dx = 0, dy = 0) => pts.map(([x, y]) => [x + dx, y + dy]);

  const B = {
    ground(el) {
      const base = col(el.color), washes = (el.colors || []).map((r) => col(r));   // optional soft washes
      extras.push(floorCard(H, { x0: -W / 2 - 14, x1: W / 2 + 14, zNear: front + 8, zFar: back - 4, res: 10, paint: (P) => {
        P.gradient(P2.shade(base, 0.05), P2.shade(base, -0.06), 0); coarse(P, base);
        const { box } = P, rr = P2.rng(spec.seed + 3);
        if (washes.length) P.layer((g) => { for (let i = 0; i < 26; i++) { g.fillStyle = washes[i % washes.length]; g.beginPath(); g.ellipse(box.x0 + rr() * box.w, box.y0 + rr() * box.h, 2 + rr() * 4, 0.8 + rr() * 1.6, 0, 0, TAU); g.fill(); } }, washes[0], { lip: 0.4, shadow: 0.3 });
        for (const M of el.marks || []) P.marks(M.kind, { color: col(M.color, P2.shade(base, -0.3)), alpha: M.alpha ?? 0.4, size: M.size ?? 0.02, density: M.density ?? 0.6 });
      } }));
    },
    backdrop(el) {
      const w = el.width ?? W + 16, h = el.height ?? HH, z = el.z ?? back, base = col(el.color), shades = cols(el.colors, [base]);
      const g = new THREE.Group();
      g.add(makeCard(P2.shape.rect(w, h), { paper: H.paper, seed: 11, thickness: 0.08, edgeWidth: 0, pxPerUnit: 12, back: false, effects: 0,
        paint: (P) => { P.gradient(P2.shade(base, 0.08), P2.shade(base, -0.12), 0); coarse(P, base); } }));
      const rl = el.relief;
      if (rl && rl.kind !== 'none') {
        const rc = cols(rl.colors, shades), [sw, sh] = rl.size || ({ stones: [2.2, 1.5], bricks: [2.0, 0.9], planks: [1.2, h * 0.9], leaves: [1.8, 1.2], blocks: [2.4, 2.4] }[rl.kind] || [2, 1.4]);
        const variants = [];
        for (let i = 0; i < 7; i++) {
          const vw = sw * (0.85 + r() * 0.35), vh = sh * (0.85 + r() * 0.3), c0 = rc[i % rc.length];
          let pts;
          if (rl.kind === 'leaves') pts = P2.shape.radial(r, { rx: vw / 2, ry: vh / 2, lobes: 5 + (i % 3), depth: 0.2 });
          else if (rl.kind === 'stones') pts = P2.roughen(P2.shape.roundedRect(vw, vh, Math.min(vw, vh) * 0.28), r, { amp: 0.02, keepBase: false }).map(([x, y]) => [x, y - vh / 2]);
          else pts = P2.shape.roundedRect(vw, vh, Math.min(vw, vh) * 0.08).map(([x, y]) => [x, y - vh / 2]);
          const paint = (P) => { P.gradient(P2.shade(c0, 0.14), P2.shade(c0, -0.12), 0.7); coarse(P, c0);
            if (rl.kind === 'planks') P.marks('hatch', { color: P2.shade(c0, -0.35), alpha: 0.25, size: 0.3, angle: 1.5 });
            else if (rl.kind !== 'leaves') P.layer(P2.shape.roundedRect(vw * 0.72, vh * 0.6, Math.min(vw, vh) * 0.2).map(([x, y]) => [x - 0.05, y - vh / 2 + vh * 0.25]), P2.shade(c0, 0.1), { lip: 0.9, shadow: 0.6 });
            P.innerShade(P2.shade(c0, -0.6), { alpha: 0.4, blurPx: 9 }); };
          variants.push({ pts, mat: H.printed(pts, paint, { res: 0.8 }), w: vw, h: vh });
        }
        const gap = rl.gap ?? 0.14, proud = rl.proud ?? 0.35;
        if (rl.kind === 'planks') {
          // columns of planks, stacked up the whole wall however tall it is (a staggered joint every course)
          for (let x = -w / 2 + sw / 2, col = 0; x < w / 2; x += sw + gap, col++) {
            for (let y = (col % 2 ? sh * 0.5 : sh * 0.15); y < h + sh / 2; y += sh + gap) {
              const v = variants[Math.floor(r() * variants.length)], m = makeCard(v.pts, { materials: v.mat, thickness: 0.1 });
              m.position.set(x, Math.min(y, h - v.h / 2), 0.1 + r() * proud * 0.4); g.add(m);
            }
          }
        } else {
          let row = 0;
          for (let y = sh * 0.7; y < h - sh * 0.4; y += sh + gap, row++) {
            let x = -w / 2 + (row % 2 ? sw * 0.5 : 0) - r() * sw * 0.3;
            while (x < w / 2) {
              const v = variants[Math.floor(r() * variants.length)], m = makeCard(v.pts, { materials: v.mat, thickness: 0.1 });
              m.position.set(x + v.w / 2, y + (r() - 0.5) * 0.12, 0.1 + r() * proud); m.rotation.z = (r() - 0.5) * 0.08; g.add(m);
              x += v.w + gap * (0.6 + r());
            }
          }
        }
      }
      handles.push(still(H.popup(null, null, { node: g, height: h, x: 0, z, yaw: 0, level: true })));
    },
    hills(el) {
      const cs = cols(el.colors), n = cs.length, z0 = el.z ?? back + 1.5, step = el.step ?? 1.2, h0 = el.height ?? HH * 0.45, w = el.width ?? W + 16;
      cs.forEach((c0, i) => {
        const pts = P2.shape.hill(r, { w, h: h0 * (1 - i * (0.55 / Math.max(1, n))), bumps: el.bumps ?? 3 });
        still(put(pts, (P) => { P.gradient(P2.shade(c0, 0.1), P2.shade(c0, -0.1), 0); coarse(P, c0); P.marks('tick', { color: P2.shade(c0, -0.25), alpha: 0.3, size: 0.012, density: 0.5 }); P.innerShade(P2.shade(c0, -0.5), { alpha: 0.3, blurPx: 12 }); },
          { x: 0, z: z0 + i * step, sway: el.sway ?? 0, res: 0.45, level: true }));
      });
    },
    flat(el) {
      const pts = outlineOf(el.shape, el.name || 'flat');
      put(pts, makePaint(el.print || {}, C, spec.seed + handles.length, customs), { x: el.x, z: el.z, yaw: el.yaw ?? 0, sway: el.sway ?? 0, scale: el.scale ?? 1 });
    },
    tree(el) {
      const h = el.height, w = el.width ?? h * 0.62, trunk = col(el.trunk), crown = cols(el.crown);
      const kind = el.kind || 'round', rr = P2.rng(spec.seed + Math.round(el.x * 13 + el.z * 7));
      const lobes = [];
      if (kind === 'pine') for (let i = 0; i < 4; i++) { const y = h * (0.22 + i * 0.18), tw = w * (0.5 - i * 0.09); lobes.push({ poly: [[-tw, y], [tw, y], [0, y + h * 0.3]] }); }
      else for (let i = 0; i < 7; i++) { const a = (i / 7) * TAU, rad = w * (0.2 + rr() * 0.08); lobes.push({ circle: [Math.cos(a) * w * 0.24, h * 0.66 + Math.sin(a) * h * 0.13, rad] }); }
      if (kind !== 'pine') lobes.push({ circle: [0, h * 0.68, w * 0.3] });
      const stem = { capsule: [0, 0.05, 0, h * (kind === 'pine' ? 0.3 : 0.55), Math.max(0.35, h * 0.08)] };
      const pts = outlineOf([stem, ...lobes, { rect: [-h * 0.06, 0, h * 0.12, 0.3] }], 'tree');
      put(pts, (P) => {
        P.fill(crown[0]); coarse(P, crown[0]);
        P.layer((g) => { g.save(); g.lineWidth = Math.max(0.35, h * 0.08); g.lineCap = 'round'; g.strokeStyle = trunk; g.beginPath(); g.moveTo(0, 0.05); g.lineTo(0, h * 0.5); g.stroke(); g.restore(); }, trunk, { lip: 0.6, shadow: 0.6 });
        P.layer((g) => { for (const l of lobes) { g.fillStyle = crown[0]; if (l.circle) { g.beginPath(); g.arc(l.circle[0], l.circle[1], l.circle[2], 0, TAU); g.fill(); } else P2.draw2.poly(g, l.poly); } }, crown[0], { lip: 0.8, shadow: 0.8 });
        P.layer((g) => { for (const l of lobes) { g.fillStyle = crown[1] || crown[0]; if (l.circle) { g.beginPath(); g.arc(l.circle[0] - l.circle[2] * 0.2, l.circle[1] + l.circle[2] * 0.25, l.circle[2] * 0.55, 0, TAU); g.fill(); } else { const [[x0, y0], [x1], [, y2]] = l.poly; P2.draw2.poly(g, [[x0 * 0.6, y0 + 0.2], [x1 * 0.6, y0 + 0.2], [0, y2 - 0.4]]); } } }, crown[1] || crown[0], { lip: 0.7, shadow: 0.5 });
        if (crown[2]) P.marks('leaf', { color: crown[2], alpha: 0.55, size: 0.07, density: 0.6, region: { x0: -w / 2, x1: w / 2, y0: h * 0.4, y1: h } });
        P.innerShade(P2.shade(crown[0], -0.6), { alpha: 0.35, blurPx: 10 });
      }, { x: el.x, z: el.z, sway: el.sway ?? 0.3, res: 0.7 });
    },
    bush(el) {
      const w = el.width, h = el.height ?? w * 0.55, cs = cols(el.colors);
      const pts = P2.shape.mound(r, { w, h, lobes: 5 + Math.floor(r() * 3), depth: 0.2 });
      put(pts, (P) => { const { box } = P; P.gradient(P2.shade(cs[0], 0.1), P2.shade(cs[0], -0.12), 0.3); coarse(P, cs[0]);
        P.layer((g) => { for (let i = 0; i < 6; i++) { g.fillStyle = cs[1] || cs[0]; g.beginPath(); g.ellipse(box.x0 + (0.15 + 0.7 * r()) * box.w, box.y0 + (0.35 + 0.45 * r()) * box.h, w * 0.16, h * 0.18, 0, 0, TAU); g.fill(); } }, cs[1] || cs[0], { lip: 0.8 });
        if (cs[2]) P.marks('dot', { color: cs[2], alpha: 0.7, size: 0.06, density: 0.35 });
        P.innerShade(P2.shade(cs[0], -0.6), { alpha: 0.35, blurPx: 8 }); }, { x: el.x, z: el.z, sway: el.sway ?? 0.15, res: 0.8 });
    },
    rock(el) {
      const w = el.width, h = el.height ?? w * 0.6, c0 = col(el.color || (el.colors && el.colors[0]));
      const pts = P2.roughen(P2.shape.roundedRect(w, h, h * 0.42), r, { amp: 0.03 }).map(([x, y]) => [x, y]);
      put(pts, (P) => { P.gradient(P2.shade(c0, 0.14), P2.shade(c0, -0.14), 0.6); coarse(P, c0);
        P.layer(P2.shape.roundedRect(w * 0.6, h * 0.45, h * 0.2).map(([x, y]) => [x - w * 0.08, y + h * 0.42]), P2.shade(c0, 0.12), { lip: 0.9, shadow: 0.5 });
        P.innerShade(P2.shade(c0, -0.6), { alpha: 0.4, blurPx: 9 }); }, { x: el.x, z: el.z, res: 0.9 });
    },
    flower(el) {
      const h = el.height ?? 1.2, pc = col(el.petal), cc = col(el.center), sc = col(el.stem), pr = h * 0.16;
      const petals = Array.from({ length: 6 }, (_, i) => ({ circle: [Math.cos(i / 6 * TAU) * pr, h + Math.sin(i / 6 * TAU) * pr, pr * 0.75] }));
      const pts = outlineOf([{ capsule: [0, 0.05, 0, h, Math.max(0.12, h * 0.08)] }, { ellipse: [h * 0.12, h * 0.35, h * 0.14, h * 0.06, 0.5] }, ...petals], 'flower');
      put(pts, (P) => { P.fill(sc); coarse(P, sc);
        P.layer((g) => petals.forEach((q) => { g.beginPath(); g.arc(q.circle[0], q.circle[1], q.circle[2], 0, TAU); g.fill(); }), pc, { lip: 0.8, shadow: 0.6 });
        P.layer((g) => { g.beginPath(); g.arc(0, h, pr * 0.6, 0, TAU); g.fill(); }, cc, { lip: 0.8, shadow: 0.6 }); }, { x: el.x, z: el.z, sway: 0.4, res: 1.2 });
    },
    strip(el) {
      const w = el.width ?? W + 16, h = el.height ?? 1.2, c0 = col(el.color), acc = el.accent ? col(el.accent) : P2.shade(c0, 0.25), kind = el.kind || 'plain';
      let pts;
      if (kind === 'waves') pts = P2.shape.waves(r, { w, h, crests: Math.round(w / 4) });
      else if (kind === 'grass') { pts = [[-w / 2, 0], [w / 2, 0]]; for (let x = w / 2; x > -w / 2; x -= 0.55) pts.push([x - 0.27, h * (0.55 + 0.45 * r())], [x - 0.55, h * (0.3 + 0.15 * r())]); }
      else if (kind === 'hedge') { pts = [[-w / 2, 0], [w / 2, 0]]; for (let x = w / 2; x > -w / 2; x -= 1.2) for (let k = 0; k <= 6; k++) { const a = Math.PI * k / 6; pts.push([x - 0.6 + Math.cos(a) * 0.6, h * 0.75 + Math.sin(a) * h * 0.25]); } }
      else pts = [[-w / 2, 0], [w / 2, 0], [w / 2, h], [-w / 2, h]];
      put(pts, (P) => { const { box } = P; P.gradient(P2.shade(c0, 0.1), P2.shade(c0, -0.12), 0); coarse(P, c0);
        P.layer((g) => { g.beginPath(); g.moveTo(box.x0 - 1, h * 0.4); for (let x = box.x0; x <= box.x1 + 0.5; x += 0.5) g.lineTo(x, h * (0.34 + 0.08 * Math.sin(x * 0.9))); g.lineTo(box.x1 + 1, -1); g.lineTo(box.x0 - 1, -1); g.closePath(); g.fill(); }, P2.shade(c0, -0.12), { lip: 0.6 });
        P.marks(kind === 'waves' ? 'wave' : 'tick', { color: acc, alpha: 0.55, size: 0.12, density: 0.7 });
        P.innerShade(P2.shade(c0, -0.6), { alpha: 0.3, blurPx: 10 }); }, { x: 0, z: el.z, sway: el.sway ?? 0.3, res: 0.6 });
    },
    ledge(el) {
      const w = el.width ?? W * 0.8, h = el.height ?? 1.0, c0 = col(el.color), acc = el.accent ? col(el.accent) : P2.shade(c0, 0.15);
      const pts = P2.roughen([[-w / 2, 0], [w / 2, 0], [w / 2 - 0.3, h * 0.92], [w * 0.2, h], [-w * 0.25, h * 0.96], [-w / 2 + 0.3, h * 0.9]], r, { amp: 0.05 });
      put(pts, (P) => { const { box } = P; P.gradient(P2.shade(c0, 0.1), P2.shade(c0, -0.12), 0.2); coarse(P, c0);
        P.layer((g) => { let x = box.x0; while (x < box.x1) { const ww = 1.6 + r() * 1.4; P2.draw2.rect(g, x + 0.08, h * 0.2, ww - 0.16, h * 0.6, 0.3); x += ww; } }, acc, { lip: 0.9, shadow: 0.7 });
        P.innerShade(P2.shade(c0, -0.6), { alpha: 0.4, blurPx: 10 }); }, { x: 0, z: el.z, level: true, res: 0.7 });
    },
    flats(el) {
      const w = el.width ?? 4, h = el.height ?? HH * 1.1, c0 = col(el.color), acc = el.accent ? col(el.accent) : P2.shade(c0, 0.1), z = el.z ?? front - 1.5;
      for (const s of [-1, 1]) still(put(P2.shape.rect(w, h), (P) => { const { box } = P; P.gradient(P2.shade(c0, 0.06), P2.shade(c0, -0.14), 0.5); coarse(P, c0);
        P.layer((g) => { for (let y = 0.4; y < h; y += 1.9) P2.draw2.rect(g, box.x0 + 0.25, y, box.w - 0.5, 1.6, 0.4); }, acc, { lip: 0.7, shadow: 0.8 });
        P.innerShade(P2.shade(c0, -0.65), { alpha: 0.5, blurPx: 14 }); }, { x: s * (W / 2 + (el.inset ?? 1)), z, yaw: -s * 0.25, level: true, res: 0.5 }));
    },
    scatter(el) {
      const rr = P2.rng(el.seed ?? spec.seed + 99), [sa, sb] = el.scale || [0.85, 1.15];
      for (let i = 0; i < el.count; i++) {
        const k = sa + (sb - sa) * rr(), it = { ...el.item, x: el.x[0] + (el.x[1] - el.x[0]) * rr(), z: el.z[0] + (el.z[1] - el.z[0]) * rr() };
        for (const key of ['height', 'width']) if (it[key]) it[key] *= k;
        if (it.type === 'flat') it.scale = (it.scale ?? 1) * k;
        B[it.type](it);
      }
    },
  };
  for (const el of spec.elements) B[el.type](el);
  return { handles, extras, statics };
}

/** the set's light (resolved by scripts/studio_sets.py: key, key_dir, fill, leak always set) as a harness mood and
 *  createHarness options; sky, ground, haze, shadow tint and vignette colour derive from the light's own colours */
export function lightOf(spec) {
  const L = spec?.light;
  if (!L) return null;
  const sky = L.sky || P2.shade(L.fill, 0.35), ground = L.ground || L.leak, haze = L.haze || P2.shade(L.fill, 0.2);
  const vig = L.vignette_color || P2.shade(L.leak, -0.45), tint = L.shadow_tint || P2.shade(L.leak, -0.35);
  const ki = L.key_power ?? 2.4, fi = L.fill_power ?? 1.0, exp = L.exposure ?? 0.9, v = L.vignette ?? 0.14;
  return {
    mood: { key: L.key, ki, dir: L.key_dir, fill: L.fill, fi, sky, skyG: ground, si: 0.5, leak: L.leak,
      post: { exposure: exp, vignette: v, vignetteColor: vig, shadowTint: tint, haze } },
    light: { key: L.key, keyIntensity: ki, keyDir: L.key_dir, fill: L.fill, fillIntensity: fi, fillDir: [0.25, 0.35, 1.0], sky, ground, skyIntensity: 0.5, leak: L.leak, distance: 90, shadowExtent: 40, maxPenumbra: 0.9 },
    lens: { vignette: v, vignetteColor: vig, shadowTint: tint, haze, exposure: exp },
  };
}
