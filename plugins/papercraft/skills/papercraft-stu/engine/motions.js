// papercraft-stu / engine / motions.js: motion presets for character YAML (`motions:`). Each preset turns its
// parameters into a papercraft puppet cycle: (puppet, t, weight) -> { lift, lean } that moves parts as a pure function
// of time (paper-puppet.js definePoses `cycle`). Turns only, in the card's plane; nothing scales.
const DEG = Math.PI / 180, TAU = Math.PI * 2;

const pick = (P, names) => names.find((n) => P[n]);
const expand = (P, list) => (list || []).flatMap((n) => (n.endsWith('*') ? Object.keys(P).filter((k) => k.startsWith(n.slice(0, -1))) : [n])).filter((n) => P[n]);

export const PRESETS = {
  /** front-view walk: feet lift in turn, arms swing, the body rocks, the head counters, a small bob */
  biped_walk(c) {
    const hz = c.hz ?? 2.2, step = c.step ?? 0.18, arm = (c.arm_swing ?? 17) * DEG, sway = (c.sway ?? 2.3) * DEG, bob = c.bob ?? 0.08;
    return (q, t) => {
      const P = q.parts, ph = t * hz * TAU, s = Math.sin(ph);
      const fl = c.feet?.[0] ?? pick(P, ['footL', 'legL', 'thighL']), fr = c.feet?.[1] ?? pick(P, ['footR', 'legR', 'thighR']);
      if (P[fl]) P[fl].pivot.position.y += Math.max(0, s) * step;
      if (P[fr]) P[fr].pivot.position.y += Math.max(0, -s) * step;
      for (const a of c.arms ?? ['armL', 'armR']) if (P[a]) P[a].pivot.rotation.z += s * arm;
      const body = c.body ?? 'body', head = c.head ?? 'head';
      if (P[body]) P[body].pivot.rotation.z += s * sway;
      if (P[head]) P[head].pivot.rotation.z -= s * sway * 0.75;
      return { lift: Math.abs(Math.cos(ph)) * bob };
    };
  },
  /** one part swings about its pin (a waving arm, a wagging tail); its raised angle (`base`) lives in the pose */
  wave(c) {
    const amp = (c.amp ?? 20) * DEG, hz = c.hz ?? 2.3;
    return (q, t) => { const p = q.parts[c.part]; if (p) p.pivot.rotation.z += amp * Math.sin(t * hz * TAU); };
  },
  /** several parts swing in a travelling wave (tentacles, a fringe, whiskers, a tail of segments): parts may end in * */
  wiggle(c) {
    const amp = (c.amp ?? 12) * DEG, hz = c.hz ?? 1.5, phase = c.phase_step ?? 0.4;
    let list = null;
    return (q, t) => {
      list = list || expand(q.parts, c.parts);
      list.forEach((n, i) => { q.parts[n].pivot.rotation.z += amp * Math.sin(t * hz * TAU + i * phase); });
    };
  },
  /** a part turns steadily about its pin (rays, a wheel, a pinwheel): speed in deg / s, plus a wobble */
  spin(c) {
    const speed = (c.speed ?? 20) * DEG, wob = (c.wobble ?? 0) * DEG;
    return (q, t) => { const p = q.parts[c.part]; if (p) p.pivot.rotation.z += speed * t + wob * Math.sin(t * 1.3 * TAU); };
  },
  /** the whole character drifts sideways and up / down on a slow loop (clouds, a floating moon, a ghost) */
  drift(c) {
    const ax = c.x ?? 0.3, ay = c.y ?? 0.15, hz = c.hz ?? 0.15, lean = c.lean ?? 2;
    return (q, t) => {
      const root = q.parts[c.part] || Object.values(q.parts).find((p) => !p.name.startsWith('__')) ;
      if (root) root.pivot.position.x += ax * Math.sin(t * hz * TAU);
      return { lift: ay * Math.sin(t * hz * TAU * 1.7 + 0.6), lean: lean * Math.sin(t * hz * TAU) };
    };
  },
  /** paired parts push outward and back (cheeks puffing to blow, gills, bellows): dx in units */
  puff(c) {
    const dx = c.dx ?? 0.12, hz = c.hz ?? 1.2;
    const [l, r] = c.parts || ['cheekL', 'cheekR'];
    return (q, t) => { const k = 0.5 - 0.5 * Math.cos(t * hz * TAU); if (q.parts[l]) q.parts[l].pivot.position.x -= dx * k; if (q.parts[r]) q.parts[r].pivot.position.x += dx * k; };
  },
  /** parts rock back and forth in turn, like light pulsing round a lamp or petals breathing (no scaling: paper turns) */
  pulse(c) {
    const amp = (c.amp ?? 4) * DEG, hz = c.hz ?? 0.6;
    let list = null;
    return (q, t) => { list = list || expand(q.parts, c.parts || [c.part]); list.forEach((n, i) => { q.parts[n].pivot.rotation.z += amp * Math.sin(t * hz * TAU + (i % 2) * Math.PI); }); };
  },
  /** the whole puppet bobs (floating, hovering, bouncing in place) */
  bob(c) {
    const h = c.height ?? 0.12, hz = c.hz ?? 1.2, lean = c.lean ?? 0;
    return (q, t) => ({ lift: h * (0.5 - 0.5 * Math.cos(t * hz * TAU)), lean: lean * Math.sin(t * hz * TAU) });
  },
};

/** a cycle function for a compiled motion { preset, ...params }; customs: { name: module } from library/custom */
export function cycleFor(c, customs = {}) {
  if (c.preset === 'custom') {
    const m = customs[c.custom];
    const fn = m?.cycle || m?.default;
    if (typeof fn !== 'function') throw new Error(`motion custom "${c.custom}": library/custom/${c.custom}.js must export cycle(puppet, t, params)`);
    return (q, t, w) => fn(q, t, c, w);
  }
  const make = PRESETS[c.preset];
  if (!make) throw new Error(`unknown motion preset "${c.preset}"`);
  return make(c);
}
