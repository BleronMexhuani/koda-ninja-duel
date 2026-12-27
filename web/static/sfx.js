// Small synthesised sound effects, so the game ships without audio files.
let ac = null, out = null, noiseBuf = null;
let muted = false;
try { muted = localStorage.getItem("koda-muted") === "1"; } catch { /* storage blocked */ }

function ready() {
  if (muted) return false;
  if (!ac) {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return false;
    ac = new AC();
    const comp = ac.createDynamicsCompressor();
    out = ac.createGain(); out.gain.value = .5; out.connect(comp); comp.connect(ac.destination);
    noiseBuf = ac.createBuffer(1, ac.sampleRate * 2, ac.sampleRate);
    const d = noiseBuf.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
  }
  if (ac.state !== "running" && ac.state !== "closed") ac.resume().catch(() => {});
  return ac.state !== "closed";
}
function env(g, t, a, peak, dur) { g.gain.setValueAtTime(.0001, t); g.gain.exponentialRampToValueAtTime(peak, t + a); g.gain.exponentialRampToValueAtTime(.0001, t + dur); }
function noise({ type = "bandpass", f0 = 800, f1 = f0, q = 1, a = .005, dur = .3, vol = .5, delay = 0 }) {
  if (!ready()) return;
  const t = ac.currentTime + delay, s = ac.createBufferSource(), f = ac.createBiquadFilter(), g = ac.createGain();
  s.buffer = noiseBuf; s.loop = true; f.type = type; f.Q.value = q;
  f.frequency.setValueAtTime(f0, t); f.frequency.exponentialRampToValueAtTime(f1, t + dur);
  env(g, t, a, vol, dur); s.connect(f); f.connect(g); g.connect(out); s.start(t, Math.random()); s.stop(t + dur + .05);
}
function tone({ type = "sine", f0 = 200, f1 = f0, a = .005, dur = .3, vol = .4, delay = 0 }) {
  if (!ready()) return;
  const t = ac.currentTime + delay, o = ac.createOscillator(), g = ac.createGain();
  o.type = type; o.frequency.setValueAtTime(f0, t); o.frequency.exponentialRampToValueAtTime(f1, t + dur);
  env(g, t, a, vol, dur); o.connect(g); g.connect(out); o.start(t); o.stop(t + dur + .05);
}
const BANK = {
  whoosh: () => noise({ f0: 500, f1: 2400, q: .8, a: .05, dur: .26, vol: .28 }),
  dash: () => noise({ f0: 300, f1: 1500, q: .6, a: .08, dur: .38, vol: .3 }),
  hit: p => { noise({ type: "lowpass", f0: 2600, f1: 300, dur: .16, vol: .6 * p }); tone({ f0: 170, f1: 45, dur: .22, vol: .7 * p }); },
  block: () => { tone({ type: "triangle", f0: 900, f1: 620, dur: .18, vol: .3 }); noise({ f0: 3200, f1: 1800, q: 4, dur: .14, vol: .3 }); },
  star: () => { noise({ f0: 4200, f1: 6500, q: 5, dur: .12, vol: .22 }); tone({ type: "triangle", f0: 2600, f1: 3400, dur: .1, vol: .08 }); },
  charge: () => { tone({ type: "sawtooth", f0: 90, f1: 330, a: .3, dur: .75, vol: .10 }); noise({ f0: 400, f1: 2200, q: 2, a: .4, dur: .75, vol: .14 }); },
  fire: () => { noise({ type: "lowpass", f0: 900, f1: 250, a: .06, dur: .8, vol: .55 }); tone({ f0: 90, f1: 50, dur: .6, vol: .3 }); },
  boom: p => { noise({ type: "lowpass", f0: 1400, f1: 60, dur: .9 * p, vol: .9 }); tone({ f0: 110, f1: 28, dur: .9 * p, vol: .9 }); },
  thunder: () => { noise({ type: "highpass", f0: 1800, f1: 5000, dur: .12, vol: .5 }); noise({ type: "lowpass", f0: 2400, f1: 70, dur: 1.2, vol: .8, delay: .03 }); },
  zap: () => { for (let i = 0; i < 4; i++) noise({ f0: 2600 + i * 700, f1: 1200, q: 6, dur: .07, vol: .22, delay: i * .05 }); },
  ice: () => { for (let i = 0; i < 5; i++) tone({ type: "triangle", f0: 1700 + Math.random() * 2400, dur: .25, vol: .09, delay: i * .03 }); noise({ type: "highpass", f0: 5000, dur: .2, vol: .2 }); },
  water: () => { noise({ type: "lowpass", f0: 500, f1: 1800, a: .25, dur: 1.1, vol: .5 }); noise({ type: "bandpass", f0: 1500, f1: 500, q: 2, a: .1, dur: .9, vol: .25, delay: .2 }); },
  rock: () => { for (let i = 0; i < 4; i++) noise({ type: "lowpass", f0: 700, f1: 110, dur: .3, vol: .6, delay: i * .07 }); },
  heal: () => [523, 659, 784, 1047].forEach((f, i) => tone({ f0: f, dur: .8, a: .03, vol: .13, delay: i * .09 })),
  void: () => { tone({ type: "sawtooth", f0: 220, f1: 32, a: .2, dur: 1.5, vol: .22 }); tone({ f0: 60, f1: 30, a: .3, dur: 1.6, vol: .5 }); },
  smoke: () => noise({ type: "lowpass", f0: 1200, f1: 300, a: .01, dur: .5, vol: .45 }),
  gong: () => [98, 147, 233, 311].forEach((f, i) => tone({ f0: f, f1: f * .985, dur: 2.2 - i * .3, vol: .22 / (i + 1) })),
  win: () => [392, 494, 587, 784].forEach((f, i) => tone({ type: "triangle", f0: f, dur: .9, vol: .16, delay: i * .13 })),
  lose: () => [330, 294, 247, 196].forEach((f, i) => tone({ type: "triangle", f0: f, dur: .9, vol: .15, delay: i * .18 })),
  seal: () => { noise({ f0: 1900, f1: 900, q: 2, dur: .07, vol: .22 }); tone({ type: "triangle", f0: 520, f1: 380, dur: .07, vol: .12 }); },
  breath: () => { noise({ f0: 350, f1: 1300, q: .7, a: .22, dur: .34, vol: .26 }); },
  roar: () => { noise({ type: "lowpass", f0: 500, f1: 1500, a: .15, dur: 1.3, vol: .7 }); noise({ f0: 900, f1: 380, q: .6, a: .1, dur: 1.2, vol: .3 }); tone({ type: "sawtooth", f0: 62, f1: 44, a: .1, dur: 1.2, vol: .22 }); },
  crow: () => { for (let i = 0; i < 3; i++) { tone({ type: "sawtooth", f0: 760 + Math.random() * 160, f1: 420, a: .01, dur: .16, vol: .07, delay: i * .11 + Math.random() * .05 }); noise({ f0: 1500, f1: 800, q: 3, dur: .14, vol: .16, delay: i * .11 }); } noise({ f0: 700, f1: 1900, q: .8, a: .08, dur: .5, vol: .2 }); },
  thump: p => { noise({ type: "lowpass", f0: 420, f1: 90, dur: .2, vol: .6 * p }); tone({ f0: 95, f1: 40, dur: .24, vol: .6 * p }); },
  bell: () => [1318, 2637, 3951, 5587].forEach((f, i) => tone({ f0: f, f1: f * .998, a: .004, dur: 1.8 - i * .35, vol: .12 / (i + 1) })),
  tick: () => { tone({ type: "triangle", f0: 1900, f1: 1500, dur: .035, vol: .12 }); noise({ f0: 3400, f1: 2600, q: 5, dur: .03, vol: .12 }); },
  growl: () => { tone({ type: "sawtooth", f0: 88, f1: 64, a: .08, dur: .7, vol: .16 }); noise({ type: "lowpass", f0: 340, f1: 180, a: .1, dur: .7, vol: .35 }); },
  howl: () => { for (const [k, v] of [[1, .15], [2.01, .05], [.5, .05]]) { tone({ type: k === 1 ? "triangle" : "sine", f0: 265 * k, f1: 520 * k, a: .16, dur: .55, vol: v }); tone({ type: k === 1 ? "triangle" : "sine", f0: 520 * k, f1: 505 * k, a: .12, dur: .75, vol: v, delay: .34 }); tone({ type: k === 1 ? "triangle" : "sine", f0: 505 * k, f1: 300 * k, a: .20, dur: .9, vol: v * .8, delay: .82 }); } noise({ f0: 700, f1: 1100, q: 3, a: .3, dur: 1.3, vol: .05 }); },
  hoot: () => { for (const [d, l] of [[0, .22], [.30, .16], [.48, .60]]) { tone({ f0: 340, f1: 318, a: .05, dur: l + .15, vol: .24, delay: d }); tone({ f0: 682, f1: 640, a: .05, dur: l + .1, vol: .05, delay: d }); } },
  click: () => tone({ type: "triangle", f0: 620, f1: 820, dur: .07, vol: .12 }),
  turn: () => { tone({ type: "triangle", f0: 660, dur: .3, vol: .15 }); tone({ type: "triangle", f0: 990, dur: .4, vol: .12, delay: .08 }); },
};
export const sfx = (name, p = 1) => { try { BANK[name]?.(p); } catch { /* audio is optional */ } };
export const isMuted = () => muted;
export function setMuted(v) { muted = v; try { localStorage.setItem("koda-muted", v ? "1" : "0"); } catch { /* storage blocked */ } if (v && ac) ac.suspend(); }
