// papercraft-stu / engine / film.js: the whole film from film.json (scripts/studio_film.py) on the papercraft
// harness's fixed clock. Sets (greybox or real) toggle per scene; every actor is a character-builder puppet on a hinge,
// moved between its marks; acting tracks come from the timeline; the camera follows shot presets that adapt to the
// frame's aspect (16:9, 9:16, square); the score is papercraft's felt piano. A pure function of time: capture.py's
// restart(); step(T) repeats exactly.
import * as THREE from 'three';
import { createHarness } from 'papercraft/templates/popup-3d/harness.js';
import { createLife } from 'papercraft/lib/paper-life.js';
import { renderScoreOffline } from 'papercraft/lib/paper-music.js';
import { FLAP_PRESETS } from 'papercraft/lib/paper-sound.js';
import { buildCharacter, loadCustoms, colorOf } from './character-builder.js';
import { greybox, buildSet, lightOf } from './set-builder.js';

const F = await (await fetch(window.__FILM_URL)).json();
const customs = await loadCustoms(window.__CUSTOM || []);
const DEG = Math.PI / 180, lerp = (a, b, k) => a + (b - a) * k;
const sstep = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

const first = F.sets[F.scenes[0].set];
const L0 = lightOf(first.spec);
const H = createHarness({
  ground: '#c4c4c0', stock: '#f4f0e6',   // stock: the paper's own cream (papercraft), not a story colour
  bounds: { x0: -60, x1: 60, z0: -40, z1: 40 },
  // the harness's authored overview (sizes its ground skirt): always a positive pitch; every shot's own pitch, low
  // angles included, is set by the camera controller below
  view: { pitch: 10, dist: 40, target: [0, 3, 0], fov: F.shots[0].fov },
  // greybox (no real set yet): a plain neutral white light, nothing of any story's mood
  light: L0?.light || { key: '#ffffff', keyIntensity: 2.3, keyDir: [-0.45, 0.95, 0.8], fill: '#f0f0f0', fillIntensity: 1.0, fillDir: [0.25, 0.35, 1.0], sky: '#f2f2f2', ground: '#606060', skyIntensity: 0.5, leak: '#555555', distance: 90, shadowExtent: 40, maxPenumbra: 0.9 },
  lens: { depthWeight: 1.0, focusBand: 0.4, ramp: 0.34, maxBlur: 11, greenDesat: 0, shadowTint: '#303030', haze: '#d8d8d8', hazeStart: 60, hazeEnd: 140, hazeAmount: 0.1, vignette: 0.12, vignetteColor: '#303030', exposure: 0.9, contrast: 1.08, saturation: 1.0, ...(L0?.lens || {}) },
  paperTexture: { fibres: 2.6, mottle: 0.16, normalStrength: 4.5 },
  autoOpen: false, roam: true, crossTurn: 40, subject: [0, 0], flapVoicing: FLAP_PRESETS.warm,
});
const groundEl = first.spec?.elements?.find((e) => e.type === 'ground');
const groundCol = groundEl ? colorOf(first.spec.colors || {}, groundEl.color) : '#c4c4c0';
H.printGround(({ g, W, H: HH }) => { g.fillStyle = groundCol; g.fillRect(0, 0, W, HH); });

// ---- sets -----------------------------------------------------------------------------------------------------------
const SETS = {};
for (const [id, s] of Object.entries(F.sets)) {
  const built = s.spec ? buildSet(H, s.spec, { customs }) : greybox(H, s.contract);
  const lights = lightOf(s.spec);
  let life = null;
  if (F.life && s.spec?.life?.length) {
    life = createLife({ scene: H.scene, camera: H.camera, heroHeight: 3.6, seed: s.spec.seed || 3, wind: [0.4, 0.2], box: { w: s.spec.width, d: 14, h: 9 } });
    for (const { kind, ...o } of s.spec.life) life[kind](o);
  }
  SETS[id] = { ...built, life, mood: lights?.mood || null };
}
const sceneAt = (t) => F.scenes.find((s) => t >= s.t0 && t < s.t1) || F.scenes[F.scenes.length - 1];

// ---- actors ---------------------------------------------------------------------------------------------------------
const stepAt = (keys, t, dflt) => { let v = dflt; for (const k of keys || []) if (t >= k[0]) v = k[1]; else break; return v; };
/** held values that ease over `ease` s when they change: [[t, v], ...] -> keys for paper-puppet's smooth sampler */
const held = (keys, v0, ease = 0.22) => {
  const out = [[0, v0]]; let prev = v0;
  for (const [t, v] of keys) { out.push([Math.max(t - 1e-3, out[out.length - 1][0] + 1e-3), prev]); out.push([t + ease, v]); prev = v; }
  return out;
};
const ACT = {};
for (const A of F.actors) {
  const spec = F.chars[A.char];
  const p = buildCharacter(H, spec, { customs });
  const x0 = A.path[0]?.[1] ?? 0, z0 = A.path[0]?.[2] ?? 0;
  // standing characters rise on a hinge from the page; hanging / rod / free ones are flown in from above
  const floating = A.mount && A.mount !== 'stand';
  let h;
  if (floating) { H.scene.add(p.group); p.group.position.set(x0, (A.path[0]?.[4] ?? 0) - (spec.origin_dy || 0), z0); h = { group: p.group, floating: true }; }
  else h = H.popup(null, null, { node: p.group, height: A.height, x: x0, z: z0, yaw: 0, level: true });
  const poses = A.poses.length ? A.poses : [[0, 'neutral', 0]];
  if (poses[0][0] > 0) poses.unshift([0, poses[0][1], 0]);
  p.pose(poses.map(([t, n, b]) => [t, n, b]));
  if (F.auto.talk && A.has_mouth && A.talk.length) p.talk('mouth', A.talk, { states: ['talk', 'open', 'closed', 'talk'], rate: 7, rest: 'closed' });
  if (F.auto.blink && A.has_eyes) {
    // no blinking while a pose holds the lids (sleep, half-closed, happy arcs): the blink would reopen them
    const lidded = (n) => { const s = spec.poses[n]?.states || {}; return s.eLL != null || s.eRL != null; };
    const except = [];
    poses.forEach(([t, n], i) => { if (lidded(n)) except.push([t, poses[i + 1]?.[0] ?? 1e9]); });
    p.blinks({ eyes: ['eLL', 'eRL'], every: [2.6, 5.0], seed: A.key.length * 7 + A.char.length, from: 2.0, except, open: null });
    // the lids follow the poses as an explicit track (paper-puppet reopens lids that no track owns after a blink)
    for (const lid of ['eLL', 'eRL']) p.states(lid, poses.map(([t, n, b = 0]) => [t + (b || 0) / 2, spec.poses[n]?.states?.[lid] ?? null]));
  }
  if (F.auto.breathe) p.breathe({ part: spec.parts[0].name, amp: 0.6, hz: 0.3 + (A.key.length % 5) * 0.015 });
  if (A.hops.length) p.hop(A.hops);
  if (A.turns.length) p.turns(A.turns[0][0] > 0 ? [[0, A.turns[0][1]], ...A.turns] : A.turns);
  for (const [part, keys] of Object.entries(A.rot)) p.rot(part, keys);
  for (const [part, keys] of Object.entries(A.move)) p.move(part, keys);
  if (A.lean.length) p.lean(A.lean);
  if (A.has_eyes && A.look.length && (F.auto.look || A.look.some((k) => k[2] === 'explicit'))) {
    const keys = held(A.look.filter((k) => F.auto.look || k[2] === 'explicit').map(([t, v]) => [t, v]), [0, 0]);
    p.move('eLP', keys); p.move('eRP', keys);
  }
  ACT[A.key] = { A, p, h, flyIn: 1.0 + 0.12 * (Object.keys(ACT).length % 6) };
}
/** [x, z, y] of an actor at t: steps between marks at cuts, eased along a walk / flight */
const posAt = (A, t) => {
  const P = A.path; if (!P.length) return [0, 0, 0];
  let i = 0; while (i + 1 < P.length && P[i + 1][0] <= t) i++;
  const a = P[i], b = P[i + 1];
  if (b && b[3] === 'smooth' && t > a[0]) { const u = sstep(a[0], b[0], t); return [lerp(a[1], b[1], u), lerp(a[2], b[2], u), lerp(a[4] ?? 0, b[4] ?? 0, u)]; }
  return [a[1], a[2], a[4] ?? 0];
};
/** a flown-in character: drops from above the frame, overshoots a little and settles (~1 s); then a slow float */
const flyOffset = (t, t0, H0) => {
  const u = t - t0; if (u < 0) return 45;
  return 45 * Math.exp(-7 * u) * Math.cos(4.6 * u) + 0.04 * H0 * Math.sin(t * 0.9);   // a dip under the mark of ~3 % of the drop
};

// ---- the clock: scenes, actors, life ---------------------------------------------------------------------------------
let curScene = null;
function apply(t) {
  const sc = sceneAt(t);
  for (const [id, S] of Object.entries(SETS)) {
    const vis = id === sc.set;
    for (const h of S.handles) h.group.visible = vis;
    for (const m of S.extras) m.visible = vis;
    if (S.life) S.life.group.visible = vis;
  }
  if (curScene !== sc.id) { curScene = sc.id; const m = SETS[sc.set].mood; if (m && H.mixMood && H.__started) H.mixMood(m); }
  for (const { A, p, h } of Object.values(ACT)) {
    h.group.visible = A.scene === sc.id && stepAt(A.on, t, false);
    const [x, z, y] = posAt(A, t); h.group.position.x = x; h.group.position.z = z;
    if (h.floating) h.group.position.y = y - (F.chars[A.char].origin_dy || 0) + flyOffset(t, ACT[A.key].flyIn, A.height);
    p.update(t);
  }
}
const lifeTarget = new THREE.Vector3(0, 0, 0);
H.onStep((t, dt) => { apply(t); for (const S of Object.values(SETS)) if (S.life && S.life.group.visible) S.life.update(dt, lifeTarget); });
H.onRestart(() => { curScene = null; apply(0); for (const S of Object.values(SETS)) S.life?.reset(lifeTarget); });
// the back drop, hills and side flats stand from the first frame (no void behind a set that is still lying flat)
H.cue(0, () => { for (const S of Object.values(SETS)) for (const h of S.statics || []) h.reset(1); });

// rise: the sets from the back, then the actors one by one
H.cue(0.05, () => { H.__started = true; const m = SETS[F.scenes[0].set].mood; if (m) H.mixMood(m); });
H.cue(0.3, () => { for (const S of Object.values(SETS)) S.handles.filter((h) => !(S.statics || []).includes(h)).forEach((h, i) => H.fold(h, true, Math.min(0.9, i * 0.02))); });
H.cue(1.0, () => Object.values(ACT).forEach(({ h }, i) => { if (!h.floating) H.fold(h, true, 0.12 * (i % 6)); }));

// ---- camera ---------------------------------------------------------------------------------------------------------
// shot presets frame the actors by their real heights; ratios, pitch and lens come from film.json (blocking defaults)
const FR = F.framing;
const BAND = { wide: 0.46, medium: 0.4, two_shot: 0.42, close: 0.36 };
function frameShot(s, aspect) {
  const tan = Math.tan((s.fov / 2) * DEG);
  const acts = s.on.map((k) => ACT[k]?.A).filter(Boolean);
  const c = F.sets[s.set].contract, setW = c.width, setH = c.height ?? 20;
  let x0 = Infinity, x1 = -Infinity, h = 0, zs = 0, n = 0, ylo = Infinity, yhi = -Infinity, flying = 0;
  for (const A of acts) for (const tt of [s.t0 + 0.01, s.t1 - 0.01]) {
    const [x, z, y] = posAt(A, tt);
    if (Math.abs(x) > setW / 2) continue;                    // off stage (an entrance / exit): not framed
    x0 = Math.min(x0, x - A.width / 2); x1 = Math.max(x1, x + A.width / 2); zs += z; n++; h = Math.max(h, A.height);
    ylo = Math.min(ylo, y + (A.y0 ?? 0)); yhi = Math.max(yhi, y + (A.y1 ?? A.height));
    if (A.mount && A.mount !== 'stand') flying++;
  }
  if (!n) { x0 = -setW * 0.3; x1 = setW * 0.3; h = setH * 0.25; n = 1; ylo = 0; yhi = h; }
  const span = x1 - x0, tx = (x0 + x1) / 2, tz = n ? zs / n : 0;
  const share = FR[s.preset] ?? FR.medium;
  let Fh, ty;
  if (s.preset === 'close') { Fh = Math.max(h * share, (span * 0.9) / aspect); ty = Math.max(h * 0.72, Fh * (0.5 - FR.floor)); }
  else {
    const pad = s.preset === 'wide' ? h * 2.2 : h * 0.8;
    Fh = Math.max(h / share, (span + pad) / aspect);
    // the set closes every edge: never taller than the back drop allows, never wider than the stage, the lead never tiny
    Fh = Math.min(Fh, s.preset === 'wide' ? Infinity : h / FR.min_lead, setH * FR.set_fill, (setW + 4) / aspect);   // a wide shot may make the lead small
    ty = (0.5 - FR.floor) * Fh;
  }
  if (flying) {
    // characters in the air: the frame holds their real vertical extent (ground actors' feet still near the bottom)
    const vspan = yhi - ylo;
    if (s.preset !== 'close') Fh = Math.max(Fh, Math.min(vspan / 0.8, setH * FR.set_fill));
    const groundToo = flying < acts.length * 2;
    ty = groundToo ? Math.max((0.5 - FR.floor) * Fh + ylo, yhi + 0.06 * Fh - 0.5 * Fh) : (ylo + yhi) / 2;
  }
  let fx = tx;
  if (span > Fh * aspect * 0.92) {           // they do not all fit (a tall frame): frame the focus, not the gap between
    const fa = ACT[s.focus]?.A || acts[0];
    if (fa) fx = Math.max(-setW / 2, Math.min(setW / 2, posAt(fa, s.t0 + 0.01)[0]));
  }
  return { tx: fx, ty, tz, Fh, d: Fh / (2 * tan) };
}
const shotAt = (t) => { let s = F.shots[0]; for (const x of F.shots) if (t >= x.t0) s = x; return s; };
function camAt(t, aspect) {
  const s = shotAt(t), f = frameShot(s, aspect), u = sstep(s.t0, s.t1, t), P = s.pitch * DEG;
  let k = 1, dx = 0;
  if (s.move === 'push_in') k = lerp(1.06, 0.95, u);
  else if (s.move === 'pull_back') k = lerp(0.95, 1.08, u);
  else if (s.move === 'drift_left') dx = lerp(0.05, -0.05, u) * f.Fh * aspect;
  else if (s.move === 'drift_right') dx = lerp(-0.05, 0.05, u) * f.Fh * aspect;
  const d = f.d * k, tx = f.tx + dx;
  return { s, target: [tx, f.ty, f.tz], pos: [tx, f.ty + Math.sin(P) * d, f.tz + Math.cos(P) * d] };
}
H.setCameraController((t, dt, ctx) => {
  const c = camAt(t, ctx.frame.aspect);
  if (ctx.camera.fov !== c.s.fov) { ctx.camera.fov = c.s.fov; ctx.camera.updateProjectionMatrix(); }
  ctx.target.set(...c.target); ctx.camera.position.set(...c.pos); ctx.camera.lookAt(ctx.target);
  const fa = ACT[c.s.focus]?.A;
  if (fa) { const [x, z] = posAt(fa, t); ctx.setFocus(x, fa.height * 0.6, z); } else ctx.setFocus(...c.target);
  ctx.post.o.focusBand = BAND[c.s.preset] ?? 0.4;
  ctx.fitShadow(ctx.lights, ctx.target);
});

// ---- music ----------------------------------------------------------------------------------------------------------
if (F.score) H.setMusicRenderer((sec, sr, from) => renderScoreOffline(F.score, sec, { sampleRate: sr, from }));

window.__film = { duration: F.duration, shots: F.shots.map((s) => [s.id, s.t0, s.t1]), camAt: (t) => camAt(t, H.frame.aspect) };
H.start();
