// papercraft-stu / engine / sheet.js: the CHARACTER SHEET page for compiled character specs. The papercraft
// template's sheet (templates/character-sheet/sheet.js) with one change: the cast comes from window.__CAST_URL (a
// cast.json written by `studio build <ep> cast` or `studio char <yaml>`), built by character-builder.js. It exposes
// window.__sheet for papercraft's scripts/character_sheet.py, and window.__contracts (the measured puppets).
import { createHarness } from 'papercraft/templates/popup-3d/harness.js';
import { buildCharacter, loadCustoms } from './character-builder.js';

const data = await (await fetch(window.__CAST_URL)).json();
const customs = await loadCustoms(window.__CUSTOM || []);
const CAST = data.cast.map((s) => ({ id: s.id, name: s.name, height: s.height, width: s.width, spec: s, sheet: s.sheet }));

const H = createHarness({
  ground: '#e8e0d0', stock: '#f6f2e8',
  bounds: { x0: -40, x1: 40, z0: -20, z1: 30 },
  view: { pitch: 5, dist: 20, target: [0, 2.5, 0], fov: 26 },
  light: { key: '#fff4e2', keyIntensity: 2.4, keyDir: [-0.5, 0.85, 0.9], fill: '#eef0ea', fillIntensity: 1.0, fillDir: [0.3, 0.3, 1.0], sky: '#f6f2e8', ground: '#a89c84', skyIntensity: 0.5, leak: '#8a6a4a', shadowExtent: 30, maxPenumbra: 0.6 },
  lens: { depthWeight: 1.0, focusBand: 0.7, ramp: 0.5, maxBlur: 4, vignette: 0.04, haze: '#e8e0d0', hazeAmount: 0, exposure: 0.88, contrast: 1.08, greenDesat: 0.05 },
  paperTexture: { fibres: 2.6, mottle: 0.16, normalStrength: 4.5 },
  autoOpen: true, roam: true,
});
const { THREE } = H;
// the studio: a plain paper floor and a back wall with a faint 1-unit grid, a darker line every 3.6 units
H.printGround(({ g, W, H: HH }) => { g.fillStyle = '#e6ddcc'; g.fillRect(0, 0, W, HH); });
H.popup([[-40, 0], [40, 0], [40, 24], [-40, 24]], (P) => {
  P.gradient('#f1ebde', '#e2d9c6', 0); P.felt(0.8);
  P.draw((g) => {
    for (let y = 0; y <= 24; y += 1) { g.strokeStyle = Math.abs(y / 3.6 - Math.round(y / 3.6)) < 0.01 ? 'rgba(120,100,80,0.28)' : 'rgba(120,100,80,0.10)'; g.lineWidth = 0.03; g.beginPath(); g.moveTo(-40, y); g.lineTo(40, y); g.stroke(); }
    for (let x = -40; x <= 40; x += 1) { g.strokeStyle = 'rgba(120,100,80,0.10)'; g.lineWidth = 0.03; g.beginPath(); g.moveTo(x, 0); g.lineTo(x, 24); g.stroke(); }
  });
}, { x: 0, z: -4, yaw: 0, level: true, edge: 0, res: 0.35 });

const cast = [];
const GAP = 2.2, totalW = CAST.reduce((s, c) => s + c.width, 0) + GAP * (CAST.length - 1);
let x0 = -totalW / 2;
for (const c of CAST) {
  const p = buildCharacter(H, c.spec, { customs }), x = x0 + c.width / 2;
  let h;
  if (c.spec.mount && c.spec.mount !== 'stand') {      // a hanging / floating character: shown just above the floor
    p.group.position.set(x, 0.3, 0); H.scene.add(p.group); h = { group: p.group };   // compiled lifted: its bottom at y = 0
  } else h = H.popup(null, null, { node: p.group, height: c.height, x, z: 0, yaw: 0, level: true });
  cast.push({ ...c, puppet: p, handle: h, x }); x0 += c.width + GAP;
  p.showPose('neutral');
}
const cells = [];
for (const c of cast) {
  cells.push({ char: c.id, kind: 'pose', pose: 'neutral', label: `${c.name} · neutral` });
  cells.push({ char: c.id, kind: 'silhouette', pose: 'neutral', label: `${c.name} · silhouette` });
  for (const e of c.sheet.expressions || []) if (e !== 'neutral') cells.push({ char: c.id, kind: 'pose', pose: e, label: `${c.name} · ${e}` });
  for (const a of c.sheet.actions || []) cells.push({ char: c.id, kind: 'pose', pose: a, label: `${c.name} · ${a}` });
  for (const m of c.sheet.motions || []) cells.push({ char: c.id, kind: 'motion', pose: m.pose, dur: m.dur, label: `${c.name} · ${m.pose}` });
}
if (cast.length > 1) cells.push({ char: null, kind: 'lineup', pose: 'neutral', label: 'line-up' });

let cur = cells[0];
const tanHalf = Math.tan(THREE.MathUtils.degToRad(13));
H.setCameraController((t, dt, ctx) => {
  let tx, ty, dist;
  if (cur.kind === 'lineup') { const maxH = Math.max(...cast.map((c) => c.height)); tx = 0; ty = maxH * 0.5; dist = Math.max(totalW * 1.15 / (2 * tanHalf * Math.max(1, ctx.frame.aspect)), maxH * 1.3 / (2 * tanHalf)); }
  else {
    // frame what the cell shows: the rest box, or the reach (with parts hidden at rest) when the pose shows them
    const c = cast.find((k) => k.id === cur.char), sp = c.spec, floating = sp.mount && sp.mount !== 'stand';
    const b = sp.pose_box?.[cur.pose] || sp.box || null;
    if (b) { const w = b[1] - b[0], h = b[3] - b[2]; tx = c.x + (b[0] + b[1]) / 2; ty = (floating ? 0.3 : 0) + (b[2] + b[3]) / 2; dist = Math.max(h, w / Math.min(1, ctx.frame.aspect)) * 1.32 / (2 * tanHalf); }
    else { tx = c.x; ty = c.height * 0.5; dist = Math.max(c.height, c.width / Math.min(1, ctx.frame.aspect)) * 1.32 / (2 * tanHalf); }
  }
  ctx.target.set(tx, ty, 0); const p = 5 * Math.PI / 180;
  ctx.camera.position.set(tx, ty + Math.sin(p) * dist, Math.cos(p) * dist); ctx.camera.lookAt(ctx.target); ctx.setFocus(tx, ty, 0.3);
  ctx.fitShadow(ctx.lights, ctx.target);
});
const sil = new THREE.MeshBasicMaterial({ color: '#2b2520' });
window.__sheet = {
  cells, cast: cast.map((c) => ({ id: c.id, name: c.name })),
  get ready() { return !!window.__papercraft?.ready; },
  show(i, t = 0) {
    cur = cells[i];
    for (const c of cast) { c.handle.group.visible = cur.kind === 'lineup' || c.id === cur.char; c.puppet.showPose(cur.kind === 'lineup' ? 'neutral' : cur.pose, { t }); }
    return cur;
  },
  silhouette() {
    const keep = [];
    H.scene.traverse((o) => { if (o.isMesh && o.visible) { let inCast = false; for (let q = o; q; q = q.parent) if (cast.some((c) => c.handle.group === q)) inCast = true; if (!inCast) { keep.push(o); o.visible = false; } } });
    const bg = H.scene.background; H.scene.background = new THREE.Color('#efe8da'); H.scene.overrideMaterial = sil;
    H.renderer.render(H.scene, H.camera);
    H.scene.overrideMaterial = null; H.scene.background = bg; for (const o of keep) o.visible = true;
  },
};
H.start();
