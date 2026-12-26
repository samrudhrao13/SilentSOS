// The SilentSOS demo film. render(t) draws the frame at t seconds; capture.mjs records it.
// Yellow always means "what SilentSOS sees". Everything shown is an illustration of the real rules
// (6-second window, 1-second hold, 3-second second-person rule, 0.363 match threshold).
{
const { C, clamp, ease, seg, lerp, view, brackets, points, mesh, scanline, pose, ell } = Scan;
const W = 1920, H = 1080, FONT = '"Hanken Grotesk", "Segoe UI", sans-serif';
const CONCRETE = "#d8d8d4", WHITE = "#ffffff", NIGHT = "#1a1a19", GREY = "#5b5b57", RED = "#e5372b", GREEN = "#187a4b";
const canvas = document.getElementById("c"), main = canvas.getContext("2d");
const layer = document.createElement("canvas"); layer.width = W; layer.height = H;
const ctx = layer.getContext("2d");
const off = document.createElement("canvas"), offc = off.getContext("2d");
const off2 = document.createElement("canvas"), off2c = off2.getContext("2d");

// ---------- helpers ----------
function txt(s, x, y, o = {}) {
  const size = o.size || 40, a = o.alpha == null ? 1 : o.alpha;
  if (a <= 0) return y;
  ctx.save();
  ctx.globalAlpha = a;
  ctx.font = `${o.weight || 500} ${size}px ${FONT}`;
  ctx.fillStyle = o.color || C.ink; ctx.textBaseline = "alphabetic"; ctx.textAlign = o.align || "left";
  if (o.spacing) ctx.letterSpacing = o.spacing + "px";
  const rise = (1 - a) * (o.rise == null ? 18 : o.rise);
  const lines = wrap(s, o.maxW || 2000);
  const lh = size * (o.lh || 1.12);
  lines.forEach((l, i) => ctx.fillText(l, x, y + rise + i * lh));
  ctx.restore();
  return y + lines.length * lh;
}
function wrap(s, maxW) {
  const out = []; let line = "";
  for (const w of s.split(" ")) {
    const t = line ? line + " " + w : w;
    if (ctx.measureText(t).width > maxW && line) { out.push(line); line = w; } else line = t;
  }
  out.push(line); return out;
}
function fade(u, a, d = 0.5) { return ease((u - a) / d); }
function rrect(c, x, y, w, h, r) { c.beginPath(); c.roundRect(x, y, w, h, r); }
function chip(x, y, label, o = {}) {
  ctx.save(); ctx.globalAlpha = o.alpha == null ? 1 : o.alpha;
  ctx.font = `${o.weight || 600} ${o.size || 28}px ${FONT}`;
  const w = ctx.measureText(label).width + (o.pad || 26) * 2, h = (o.size || 28) * 1.9;
  const x0 = o.align === "right" ? x - w : o.align === "center" ? x - w / 2 : x;
  rrect(ctx, x0, y, w, h, h / 2); ctx.fillStyle = o.bg || C.ink; ctx.fill();
  if (o.line) { ctx.strokeStyle = o.line; ctx.lineWidth = 2.5; ctx.stroke(); }
  ctx.fillStyle = o.color || WHITE; ctx.textBaseline = "middle";
  ctx.fillText(label, x0 + (o.pad || 26), y + h / 2 + 1);
  ctx.restore();
  return w;
}
// pseudo-random but fixed, so every render of a frame is identical
function rnd(i) { const s = Math.sin(i * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); }

// The camera panel: a white-framed view with a flat cast shadow. fn draws in panel coordinates.
function panel(x, y, w, h, st, after, o = {}) {
  if (o.drift == null) o.drift = SCENE_K;
  ctx.save();
  ctx.fillStyle = "rgba(0,0,0,.13)"; rrect(ctx, x + 18, y + 18, w, h, 22); ctx.fill();
  ctx.fillStyle = WHITE; rrect(ctx, x - 10, y - 10, w + 20, h + 20, 26); ctx.fill();
  rrect(ctx, x, y, w, h, 16); ctx.clip();
  ctx.translate(x, y);
  const z = 1 + 0.03 * (o.drift || 0);
  ctx.translate(w / 2, h / 2); ctx.scale(z, z); ctx.translate(-w / 2, -h / 2);
  st = { ...LIFE, ...st, second: st.second ? { ...st.second, blink: LIFE.blink2 } : undefined };
  let res;
  if (o.blur) res = blurredView(ctx, w, h, st, o.blur);
  else res = view(ctx, w, h, st);
  if (after) after(res, w, h);
  ctx.restore();
  // live indicator: a small camera dot and label, sitting on the frame
  if (o.label !== false) txt("Camera view, illustrated person", x, y + h + 46, { size: 22, color: GREY, weight: 500, alpha: o.labelAlpha == null ? 1 : o.labelAlpha, rise: 0 });
  return res;
}
// Everything blurred except the user's face box: the same idea as silentsos/vision/blur.py.
function blurredView(c, w, h, st, radius) {
  off.width = w; off.height = h; const res = view(offc, w, h, st);
  off2.width = w; off2.height = h;
  off2c.filter = `blur(${radius}px)`; off2c.drawImage(off, 0, 0); off2c.filter = "none";
  c.drawImage(off2, 0, 0);
  const [bx, by, bw, bh] = res.me.box, p = bw * 0.08;
  c.save(); rrect(c, bx - p, by - p, bw + 2 * p, bh + 2 * p, 14); c.clip(); c.drawImage(off, 0, 0); c.restore();
  return res;
}
function lock(x, y, s, color) {
  ctx.save(); ctx.strokeStyle = color; ctx.fillStyle = color; ctx.lineWidth = s * 0.12;
  ctx.beginPath(); ctx.arc(x, y - s * 0.15, s * 0.28, Math.PI, 0); ctx.stroke();
  rrect(ctx, x - s * 0.42, y - s * 0.15, s * 0.84, s * 0.62, s * 0.1); ctx.fill(); ctx.restore();
}
function clock(x, y, s, color, k = 1) {
  ctx.save(); ctx.strokeStyle = color; ctx.lineWidth = s * 0.1; ctx.lineCap = "round";
  ctx.beginPath(); ctx.arc(x, y, s * 0.42, 0, Math.PI * 2); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x, y - s * 0.26); ctx.moveTo(x, y);
  const a = -Math.PI / 2 + k * Math.PI * 2; ctx.lineTo(x + Math.cos(a) * s * 0.2, y + Math.sin(a) * s * 0.2); ctx.stroke(); ctx.restore();
}
function eyeOff(x, y, s, color) {
  ctx.save(); ctx.strokeStyle = color; ctx.lineWidth = s * 0.1; ctx.lineCap = "round";
  ctx.beginPath(); ctx.moveTo(x - s * 0.45, y); ctx.quadraticCurveTo(x, y - s * 0.45, x + s * 0.45, y); ctx.quadraticCurveTo(x, y + s * 0.45, x - s * 0.45, y); ctx.stroke();
  ctx.beginPath(); ctx.arc(x, y, s * 0.12, 0, Math.PI * 2); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(x - s * 0.4, y + s * 0.38); ctx.lineTo(x + s * 0.4, y - s * 0.38); ctx.stroke(); ctx.restore();
}
function mark(x, y, s, color, k = 1) {   // the SilentSOS mark: an open ring with a dot
  ctx.save(); ctx.strokeStyle = color; ctx.fillStyle = color; ctx.lineWidth = s * 0.125; ctx.lineCap = "round";
  const a0 = -0.32 * Math.PI, sweep = 1.72 * Math.PI * clamp(k);
  ctx.beginPath(); ctx.arc(x, y, s * 0.38, a0 + 0.06, a0 + 0.06 + sweep); ctx.stroke();
  if (k > 0.9) { ctx.globalAlpha = clamp((k - 0.9) * 10); ell(ctx, x + Math.cos(a0 - 0.18) * s * 0.38, y + Math.sin(a0 - 0.18) * s * 0.38, s * 0.1, s * 0.1); ctx.fill(); }
  ctx.restore();
}
function headline(u, lines, x, y, o = {}) {
  let yy = y;
  lines.forEach(([at, s, style]) => { yy = txt(s, x, yy, { size: 72, weight: 650, maxW: o.maxW || 700, lh: 1.06, alpha: fade(u, at), ...style }) + (style && style.gap != null ? style.gap : 26); });
  return yy;
}
function kicker(u, s, x, y, color) { txt(s, x, y, { size: 26, weight: 600, color: color || GREY, alpha: fade(u, 0.1), rise: 0 }); }

// subtle life for the illustrated people, set per frame in render()
let LIFE = { blink: 0, breath: 0, blink2: 0 };
function blinkAt(t, times) { let b = 0; for (const x of times) b = Math.max(b, 1 - Math.abs(t - x) / 0.09); return clamp(b); }
let SCENE_K = 0;
// ---------- scenes ----------
function intro(u) {
  ctx.fillStyle = NIGHT; ctx.fillRect(0, 0, W, H);
  mark(W / 2, 400, 150, C.yellow, seg(u, 0.2, 1.6));
  txt("SilentSOS", W / 2, 600, { size: 128, weight: 700, color: WHITE, align: "center", alpha: fade(u, 0.9, 0.7), spacing: -3 });
  txt("A silent alarm inside a face check", W / 2, 680, { size: 44, weight: 450, color: "#bdbdb6", align: "center", alpha: fade(u, 2.4, 0.7) });
}

function problem(u) {
  ctx.fillStyle = CONCRETE; ctx.fillRect(0, 0, W, H);
  kicker(u, "The problem", 120, 200);
  headline(u, [[0.4, "A face check proves who you are."], [4.5, "It can't tell if someone behind you is forcing you in.", { color: "#000" }]], 120, 300, { maxW: 720 });
  const second = { alpha: seg(u, 4.6, 6.4), x: lerp(0.9, 0.74, seg(u, 4.6, 7.2)) };
  panel(880, 150, 920, 690, { second }, (r) => {
    const k = seg(u, 0.6, 2.6);
    scanline(ctx, r.me.box, k);
    if (u > 1.2) brackets(ctx, r.me.box, C.yellow, 6, seg(u, 1.2, 2.0));
    if (u > 2.8) chip(r.me.box[0] + r.me.box[2] / 2, r.me.box[1] - 82, "Verified", { align: "center", alpha: fade(u, 2.8, 0.4), bg: GREEN });
  });
  txt("The door opens either way.", 880, 960, { size: 34, weight: 600, alpha: fade(u, 8.6) });
}

function detect(u) {
  ctx.fillStyle = WHITE; ctx.fillRect(0, 0, W, H);
  kicker(u, "How the face scan works", 120, 200);
  const steps = [["Find", "the face and five key points", 0.3], ["Describe", "it as 128 numbers. No photo is kept.", 4.0], ["Compare", "with the enrolled volunteer. Close enough is a match.", 8.6]];
  let y = 300;
  steps.forEach(([h, s, at], i) => {
    const on = u >= at && (i === 2 || u < steps[i + 1][2]);
    const col = on ? C.ink : "#a3a39d";
    txt(h, 120, y, { size: 64, weight: 650, color: col, alpha: fade(u, at - 0.1) });
    y = txt(s, 120, y + 52, { size: 32, weight: 450, color: on ? "#2b2b29" : "#a3a39d", maxW: 640, lh: 1.3, alpha: fade(u, at) }) + 46;
  });
  const P = [1000, 110, 800, 560];
  panel(...P, {}, (r) => {
    const k = seg(u, 0.4, 2.4);
    scanline(ctx, r.me.box, k);
    if (u > 1.0) brackets(ctx, r.me.box, C.yellow, 5, seg(u, 1.0, 1.8));
    mesh(ctx, r.me.pts, r.me.box, seg(u, 2.4, 3.6) * (1 - 0.6 * seg(u, 4.0, 4.6)));
    points(ctx, r.me.pts, 9, seg(u, 1.8, 3.0));
  }, { label: false });
  // the 128-number description, growing out of the face
  const bx = 1000, bw = 800, by = 770, n = 128, step = bw / n;
  const grow = seg(u, 4.4, 6.6);
  txt("This face", bx, by - 14, { size: 22, weight: 600, color: GREY, alpha: fade(u, 4.3), rise: 0 });
  for (let i = 0; i < n; i++) {
    const kk = clamp(grow * n - i * 0.6 + 2, 0, 1) * (u > 4.4 ? 1 : 0);
    const v = rnd(i) * 2 - 1, h = v * 46 * kk;
    ctx.fillStyle = C.yellow; ctx.fillRect(bx + i * step, by + 50 - Math.max(h, 0), step - 1.5, Math.abs(h));
    ctx.fillStyle = C.ink; ctx.fillRect(bx + i * step, by + 50 + (h < 0 ? 0 : -h), step - 1.5, 1.5 * kk);
  }
  // the enrolled template, and the match meter
  const ty = 900, show = fade(u, 8.7, 0.5);
  if (show > 0) {
    txt("Enrolled volunteer (encrypted)", bx, ty - 14, { size: 22, weight: 600, color: GREY, alpha: show, rise: 0 });
    ctx.save(); ctx.globalAlpha = show;
    for (let i = 0; i < n; i++) {
      const v = (rnd(i) * 2 - 1) * 0.85 + (rnd(i + 500) - 0.5) * 0.3, h = v * 30;
      ctx.fillStyle = "#3b3b38"; ctx.fillRect(bx + i * step, ty + 34 - Math.max(h, 0), step - 1.5, Math.abs(h));
    }
    ctx.restore();
    const mx = 120, my = 960, mw = 640, k = seg(u, 9.4, 10.8);
    txt("Similarity", mx, my - 26, { size: 22, weight: 600, color: GREY, alpha: show, rise: 0 });
    ctx.save(); ctx.globalAlpha = show;
    rrect(ctx, mx, my, mw, 22, 11); ctx.fillStyle = "#e7e7e3"; ctx.fill();
    rrect(ctx, mx, my, Math.max(22, mw * 0.62 * k), 22, 11); ctx.fillStyle = C.yellow; ctx.fill();
    const tx = mx + mw * 0.363;
    ctx.fillStyle = C.ink; ctx.fillRect(tx - 2, my - 14, 4, 50);
    ctx.restore();
    txt("Match threshold 0.363", tx + 12, my + 64, { size: 22, weight: 600, alpha: show, rise: 0 });
    if (u > 10.9) chip(mx + mw * 0.62 + 18, my - 18, "Match", { size: 24, alpha: fade(u, 10.9, 0.3), bg: GREEN });
  }
}

// The secret signal. The 6-second window is shown at half speed: u 3.4..15.4 is 0..6 s.
const SIG = { w0: 3.4, rate: 0.5, moves: [["Left", 1.6, 2.4, 0.7, 0], ["Up", 2.9, 3.7, 0, -0.7], ["Right", 4.2, 5.0, -0.7, 0]] };
function poseAt(ws) {
  let yaw = 0, pitch = 0;
  for (const [, a, b, y, p] of SIG.moves) {
    const k = Math.sin(Math.PI * clamp((ws - a) / (b - a))) ** 1.4;
    yaw += y * k; pitch += p * k;
  }
  return { yaw, pitch };
}
function signal(u) {
  ctx.fillStyle = CONCRETE; ctx.fillRect(0, 0, W, H);
  kicker(u, "The secret signal", 120, 200);
  headline(u, [[0.3, "Under pressure, the user gives a signal only they know."]], 120, 300, { maxW: 680 });
  const ws = (u - SIG.w0) * SIG.rate;   // seconds into the real window
  const ps = poseAt(Math.max(ws, 0));
  let measured = null, rest = null;
  panel(980, 110, 820, 616, { yaw: ps.yaw, pitch: ps.pitch }, (r) => {
    brackets(ctx, r.me.box, C.yellow, 5);
    points(ctx, r.me.pts, 8, 1);
    measured = pose(r.me.pts);
  }, { label: false });
  // resting pose: the same drawing at yaw 0, pitch 0 (the app measures it in the first second)
  { const tmp = document.createElement("canvas").getContext("2d"); rest = pose(view(tmp, 820, 616, {}).me.pts); }
  const dyaw = measured.yaw - rest.yaw, dpitch = measured.pitch - rest.pitch;
  // sequence chips
  const cy = 560; let cx = 120;
  txt("Secret sequence, chosen at enrolment", 120, cy - 20, { size: 24, weight: 600, color: GREY, alpha: fade(u, 1.0), rise: 0 });
  SIG.moves.forEach(([name, a, b]) => {
    const lit = ws >= (a + b) / 2;
    cx += chip(cx, cy, name, { size: 30, alpha: fade(u, 1.2), bg: lit ? C.yellow : "transparent", color: C.ink, line: C.ink }) + 16;
  });
  if (u > 13.8) chip(120, cy + 96, "Sequence matched", { size: 30, alpha: fade(u, 13.8, 0.3), bg: C.ink });
  // live traces of the measured head angles, with the app's real thresholds
  trace(120, 760, 680, 110, "Turn", dyaw, 0.15, u, ws, (s) => poseFromDrawing(s).yaw);
  trace(120, 920, 680, 110, "Tilt", dpitch, 0.12, u, ws, (s) => poseFromDrawing(s).pitch);
  // the window timeline
  const tx = 980, ty = 820, tw = 820;
  txt("6-second window, shown at half speed", tx, ty - 26, { size: 22, weight: 600, color: GREY, alpha: fade(u, 3.0), rise: 0 });
  ctx.save(); ctx.globalAlpha = fade(u, 3.0);
  rrect(ctx, tx, ty, tw, 28, 14); ctx.fillStyle = "#c4c4be"; ctx.fill();
  ctx.save(); rrect(ctx, tx, ty, tw / 6, 28, 14); ctx.clip();
  for (let i = -2; i < 12; i++) { ctx.fillStyle = "#a9a9a3"; ctx.beginPath(); ctx.moveTo(tx + i * 14, ty + 28); ctx.lineTo(tx + i * 14 + 7, ty + 28); ctx.lineTo(tx + i * 14 + 35, ty); ctx.lineTo(tx + i * 14 + 28, ty); ctx.fill(); }
  ctx.restore();
  for (const [, a, b] of SIG.moves) { ctx.fillStyle = ws >= (a + b) / 2 ? C.yellow : "#b0b0aa"; rrect(ctx, tx + tw * a / 6, ty + 4, tw * (b - a) / 6, 20, 10); ctx.fill(); }
  const ph = tx + tw * clamp(ws / 6); ctx.fillStyle = C.ink; ctx.fillRect(ph - 2, ty - 12, 4, 52);
  for (let s = 0; s <= 6; s++) { ctx.fillStyle = GREY; ctx.font = `500 20px ${FONT}`; ctx.textAlign = "center"; ctx.fillText(s + " s", tx + tw * s / 6, ty + 64); }
  ctx.restore();
  txt("Hold still", tx, ty + 112, { size: 24, weight: 600, alpha: fade(u, 3.4) * (1 - fade(u, 6.4)), rise: 0 });
}
const _poseCache = new Map();
function poseFromDrawing(ws) {
  const key = Math.round(ws * 100);
  if (!_poseCache.has(key)) {
    const p = poseAt(ws), tmp = document.createElement("canvas").getContext("2d");
    const m = pose(view(tmp, 820, 616, { yaw: p.yaw, pitch: p.pitch }).me.pts), r = pose(view(tmp, 820, 616, {}).me.pts);
    _poseCache.set(key, { yaw: m.yaw - r.yaw, pitch: m.pitch - r.pitch });
  }
  return _poseCache.get(key);
}
function trace(x, y, w, h, label, now, thr, u, ws, fn) {
  const a = fade(u, 2.2);
  if (a <= 0) return;
  ctx.save(); ctx.globalAlpha = a;
  txt(label, x, y - 14, { size: 22, weight: 600, color: GREY, rise: 0 });
  txt(`${now >= 0 ? "+" : "−"}${Math.abs(now).toFixed(2)}`, x + w, y - 14, { size: 22, weight: 600, align: "right", rise: 0 });
  ctx.fillStyle = "rgba(255,255,255,.55)"; rrect(ctx, x, y, w, h, 10); ctx.fill();
  const mid = y + h / 2, sc = h / 2 / 0.45;
  ctx.setLineDash([8, 8]); ctx.strokeStyle = GREY; ctx.lineWidth = 1.5;
  for (const s of [1, -1]) { ctx.beginPath(); ctx.moveTo(x, mid - s * thr * sc); ctx.lineTo(x + w, mid - s * thr * sc); ctx.stroke(); }
  ctx.setLineDash([]);
  ctx.strokeStyle = C.ink; ctx.lineWidth = 3; ctx.beginPath();
  const end = clamp(ws / 6);
  for (let i = 0; i <= 240 * end; i++) {
    const s = (i / 240) * 6, v = fn(s), px = x + w * i / 240, py = mid - clamp(v, -0.45, 0.45) * sc;
    i ? ctx.lineTo(px, py) : ctx.moveTo(px, py);
  }
  ctx.stroke(); ctx.restore();
}

function second(u) {
  ctx.fillStyle = WHITE; ctx.fillRect(0, 0, W, H);
  kicker(u, "Someone standing close", 120, 200);
  headline(u, [[0.4, "It also notices a second person who stays close."], [5.4, "They are counted, never identified.", { size: 44, weight: 550, color: "#2b2b29" }]], 120, 300, { maxW: 680 });
  const st = { second: { alpha: seg(u, 0.4, 1.4), x: lerp(0.86, 0.75, seg(u, 0.4, 1.8)), scale: 0.95 } };
  const near = clamp(u - 1.6, 0, 9);
  panel(980, 150, 820, 616, st, (r) => {
    brackets(ctx, r.me.box, C.yellow, 5);
    if (r.second && u > 1.2) {
      const b = r.second.box;
      ctx.save(); ctx.globalAlpha = fade(u, 1.2, 0.4);
      ctx.setLineDash([10, 8]); ctx.strokeStyle = WHITE; ctx.lineWidth = 3; ctx.strokeRect(...b); ctx.setLineDash([]);
      const a = [r.me.box[0] + r.me.box[2] / 2, r.me.box[1] + r.me.box[3] / 2], c2 = [b[0] + b[2] / 2, b[1] + b[3] / 2];
      ctx.strokeStyle = C.yellow; ctx.lineWidth = 4; ctx.beginPath(); ctx.moveTo(...a); ctx.lineTo(...c2); ctx.stroke();
      ctx.restore();
      chip(b[0] + b[2] / 2, b[1] - 70, "Person 2", { align: "center", size: 22, bg: "rgba(0,0,0,.75)", alpha: fade(u, 1.4, 0.4) });
    }
  });
  // the 3-second timer
  const rx = 330, ry = 820, R = 110, k = clamp(near / 3);
  ctx.save(); ctx.globalAlpha = fade(u, 1.4);
  ctx.lineWidth = 22; ctx.strokeStyle = "#ececea"; ctx.beginPath(); ctx.arc(rx, ry, R, 0, Math.PI * 2); ctx.stroke();
  ctx.strokeStyle = k >= 1 ? C.ink : C.yellow; ctx.lineCap = "round"; ctx.beginPath(); ctx.arc(rx, ry, R, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * k); ctx.stroke();
  ctx.restore();
  txt(`${near.toFixed(1)} s`, rx, ry + 22, { size: 64, weight: 650, align: "center", alpha: fade(u, 1.4), rise: 0 });
  txt("Close for over 3 s counts", rx + R + 50, ry - 10, { size: 28, weight: 600, maxW: 340, alpha: fade(u, 1.6), rise: 0 });
  txt("On its own it is only logged. Plenty of people stand close for innocent reasons.", rx + R + 50, ry + 36, { size: 24, weight: 450, color: GREY, maxW: 380, lh: 1.3, alpha: fade(u, 2.0), rise: 0 });
}

function decide(u) {
  ctx.fillStyle = CONCRETE; ctx.fillRect(0, 0, W, H);
  const gridOut = seg(u, 4.4, 5.2);
  if (gridOut < 1) {
    ctx.save(); ctx.globalAlpha = 1 - gridOut; ctx.translate(0, -60 * gridOut);
    kicker(u, "Two signals, four fixed rules", 120, 200);
    const gx = 520, gy = 300, cw = 520, ch = 280;
    txt("Second person close", gx + cw, gy - 40, { size: 26, weight: 600, color: GREY, align: "center", alpha: fade(u, 0.4), rise: 0 });
    txt("No", gx + cw / 2, gy - 4, { size: 26, weight: 600, align: "center", alpha: fade(u, 0.4), rise: 0 });
    txt("Yes", gx + cw * 1.5, gy - 4, { size: 26, weight: 600, align: "center", alpha: fade(u, 0.4), rise: 0 });
    txt("Secret signal", gx - 40, gy - 4, { size: 26, weight: 600, color: GREY, align: "right", alpha: fade(u, 0.4), rise: 0 });
    txt("No", gx - 40, gy + ch / 2 + 10, { size: 26, weight: 600, align: "right", alpha: fade(u, 0.4), rise: 0 });
    txt("Yes", gx - 40, gy + ch * 1.5 + 10, { size: 26, weight: 600, align: "right", alpha: fade(u, 0.4), rise: 0 });
    const cells = [["NORMAL", "Nothing kept", "#f4f4f1", 0, 0], ["LOW", "Logged, no alert", "#f4f4f1", 1, 0], ["HIGH", "Alert and blurred clip", "#f29100", 0, 1], ["CRITICAL", "Alert and blurred clip", RED, 1, 1]];
    cells.forEach(([lvl, sub, col, cx, cy], i) => {
      const a = fade(u, 0.6 + i * 0.25, 0.4), x = gx + cx * cw + 8, y = gy + 20 + cy * ch + 8, w = cw - 16, h = ch - 16;
      const lit = lvl === "CRITICAL" && u > 2.6;
      ctx.save(); ctx.globalAlpha = a;
      rrect(ctx, x, y, w, h, 18); ctx.fillStyle = lit ? col : WHITE; ctx.fill();
      if (!lit && cy === 1) { ctx.fillStyle = col; rrect(ctx, x + 34, y + 40, 18, 18, 9); ctx.fill(); }
      ctx.restore();
      txt(lvl, x + 34, y + 130, { size: 56, weight: 700, color: lit ? WHITE : C.ink, alpha: a, rise: 0 });
      txt(sub, x + 34, y + 186, { size: 28, weight: 500, color: lit ? WHITE : GREY, alpha: a, rise: 0 });
    });
    ctx.restore();
  }
  if (u > 4.6) {
    const a = fade(u, 4.8, 0.6);
    kicker(u - 4.7, "Same answer at the door. The alert goes to a person.", 120, 140);
    // the door screen
    ctx.save(); ctx.globalAlpha = a; ctx.translate(0, 30 * (1 - a));
    const dx = 120, dy = 210, dw = 640, dh = 760;
    ctx.fillStyle = "rgba(0,0,0,.13)"; rrect(ctx, dx + 18, dy + 18, dw, dh, 40); ctx.fill();
    ctx.fillStyle = "#2a2a28"; rrect(ctx, dx, dy, dw, dh, 40); ctx.fill();
    ctx.fillStyle = WHITE; rrect(ctx, dx + 24, dy + 24, dw - 48, dh - 48, 22); ctx.fill();
    ctx.restore();
    txt("Door screen", 144 + 40, 300, { size: 26, weight: 600, color: GREY, alpha: a, rise: 0 });
    ctx.save(); ctx.globalAlpha = a; ctx.fillStyle = GREEN; ell(ctx, 440, 520, 90, 90); ctx.fill();
    ctx.strokeStyle = WHITE; ctx.lineWidth = 18; ctx.lineCap = "round"; ctx.lineJoin = "round";
    ctx.beginPath(); ctx.moveTo(398, 522); ctx.lineTo(430, 554); ctx.lineTo(486, 494); ctx.stroke(); ctx.restore();
    txt("Access granted", 440, 690, { size: 58, weight: 700, align: "center", alpha: a, rise: 0 });
    txt("Same words, same timing, no sound,", 440, 760, { size: 26, weight: 500, color: GREY, align: "center", alpha: a, rise: 0 });
    txt("in every one of the four cases.", 440, 796, { size: 26, weight: 500, color: GREY, align: "center", alpha: a, rise: 0 });
    // the operator console
    const b = fade(u, 7.4, 0.6), ox = 860, oy = 210, ow = 940, oh = 760;
    ctx.save(); ctx.globalAlpha = b; ctx.translate(0, 30 * (1 - b));
    ctx.fillStyle = "rgba(0,0,0,.13)"; rrect(ctx, ox + 18, oy + 18, ow, oh, 26); ctx.fill();
    ctx.fillStyle = NIGHT; rrect(ctx, ox, oy, ow, oh, 26); ctx.fill();
    ctx.restore();
    if (b > 0) {
      txt("Operator dashboard", ox + 48, oy + 76, { size: 30, weight: 650, color: WHITE, alpha: b, rise: 0 });
      txt("1 needs review", ox + ow - 48, oy + 76, { size: 24, weight: 600, color: C.yellow, align: "right", alpha: b, rise: 0 });
      chip(ox + 48, oy + 130, "CRITICAL", { bg: RED, size: 26, alpha: b });
      txt("Today, 09:41", ox + 260, oy + 166, { size: 24, weight: 500, color: "#bdbdb6", alpha: b, rise: 0 });
      txt("Secret head-movement sequence", ox + 48, oy + 250, { size: 28, weight: 500, color: WHITE, alpha: b, rise: 0 });
      txt("Second person close for 4.2 s", ox + 48, oy + 292, { size: 28, weight: 500, color: WHITE, alpha: b, rise: 0 });
      // blurred clip thumbnail, made by the same blur-everything-but-the-user step
      ctx.save(); ctx.globalAlpha = b;
      const vx = ox + 48, vy = oy + 340, vw = 400, vh = 300;
      ctx.save(); rrect(ctx, vx, vy, vw, vh, 12); ctx.clip(); ctx.translate(vx, vy);
      blurredView(ctx, vw, vh, { second: { alpha: 1, x: 0.75, scale: 0.95 } }, 10); ctx.restore();
      ctx.restore();
      txt("Short clip. Everyone but the user is blurred.", vx + vw + 28, vy + 40, { size: 24, weight: 500, color: "#bdbdb6", maxW: 400, lh: 1.3, alpha: b, rise: 0 });
      const pressed = u > 11.6;
      chip(vx + vw + 28, vy + 180, "Confirm", { size: 28, alpha: b, bg: pressed ? C.yellow : WHITE, color: C.ink });
      chip(vx + vw + 200, vy + 180, "False alarm", { size: 28, alpha: b, bg: "transparent", line: "#6b6b66", color: WHITE });
      if (pressed) txt("Confirmed by the operator. Nobody is called automatically.", vx, oy + oh - 46, { size: 24, weight: 500, color: "#bdbdb6", alpha: fade(u, 11.7, 0.4), rise: 0 });
    }
  }
}

function privacy(u) {
  ctx.fillStyle = WHITE; ctx.fillRect(0, 0, W, H);
  kicker(u, "Privacy", 120, 200);
  headline(u, [[0.4, "Before a clip is saved, everyone but the user is blurred."]], 120, 300, { maxW: 680 });
  const blur = 22 * seg(u, 1.4, 3.4);
  panel(980, 150, 820, 616, { second: { alpha: 1, x: 0.75, scale: 0.95 } }, (r) => {
    if (u > 3.0) brackets(ctx, r.me.box.map((v, i) => v + (i < 2 ? -r.me.box[2] * 0.08 : r.me.box[2] * 0.16)), C.yellow, 5, seg(u, 3.0, 3.6));
  }, { blur: Math.max(blur, 0.01) });
  const items = [[lock, "Encrypted on disk", 4.8], [clock, "Deleted after 24 hours", 5.6], [eyeOff, "Bystanders never identified", 6.4]];
  items.forEach(([icon, label, at], i) => {
    const a = fade(u, at, 0.4), y = 640 + i * 110;
    ctx.save(); ctx.globalAlpha = a; ctx.fillStyle = C.yellow; ell(ctx, 160, y, 40, 40); ctx.fill(); ctx.restore();
    if (a > 0) { ctx.save(); ctx.globalAlpha = a; icon(160, y + (icon === lock ? 4 : 0), 44, C.ink, icon === clock ? seg(u, at, at + 3) : undefined); ctx.restore(); }
    txt(label, 230, y + 12, { size: 34, weight: 600, alpha: a, rise: 8 });
  });
}

function limits(u) {
  ctx.fillStyle = NIGHT; ctx.fillRect(0, 0, W, H);
  kicker(u, "Honest limits", 120, 220, "#9a9a94");
  txt("It's a prototype.", 120, 330, { size: 84, weight: 650, color: WHITE, alpha: fade(u, 0.3) });
  const lines = ["A photo or video of an enrolled person can fool it.", "Head tracking from five points is approximate.", "No accuracy figures until real volunteer trials are run."];
  lines.forEach((s, i) => {
    const a = fade(u, 1.9 + i * 1.6, 0.5), y = 500 + i * 120;
    ctx.save(); ctx.globalAlpha = a; ctx.fillStyle = C.yellow; ctx.fillRect(120, y - 34, 10, 44); ctx.restore();
    txt(s, 160, y, { size: 46, weight: 500, color: "#ececea", alpha: a });
  });
}

function outro(u) {
  ctx.fillStyle = NIGHT; ctx.fillRect(0, 0, W, H);
  mark(W / 2, 390, 130, C.yellow, 1);
  txt("SilentSOS", W / 2, 580, { size: 112, weight: 700, color: WHITE, align: "center", alpha: fade(u, 0.3, 0.6), spacing: -3 });
  txt("A research prototype for consenting volunteers.", W / 2, 670, { size: 38, weight: 450, color: "#bdbdb6", align: "center", alpha: fade(u, 1.6, 0.6) });
  txt("Not a certified security product.", W / 2, 724, { size: 38, weight: 450, color: "#bdbdb6", align: "center", alpha: fade(u, 2.2, 0.6) });
  txt("To know more about this project: samrudhgrao@gmail.com", W / 2, 860, { size: 34, weight: 600, color: C.yellow, align: "center", alpha: fade(u, 2.8, 0.6) });
}

const SCENES = [[intro, 7, NIGHT], [problem, 12, CONCRETE], [detect, 12, WHITE], [signal, 18, CONCRETE], [second, 10, WHITE],
                [decide, 14, CONCRETE], [privacy, 11, WHITE], [limits, 9, NIGHT], [outro, 6, NIGHT]];
const DURATION = SCENES.reduce((s, x) => s + x[1], 0);

function render(t) {
  let start = 0;
  for (const [fn, d, bg] of SCENES) {
    if (t < start + d || fn === outro) {
      const u = t - start;
      SCENE_K = u / d;
      LIFE = { blink: blinkAt(t % 4.7, [3.9]), blink2: blinkAt(t % 5.3, [1.2]), breath: Math.sin(t * 1.6) };
      ctx.clearRect(0, 0, W, H); fn(u);
      main.globalAlpha = 1; main.fillStyle = bg; main.fillRect(0, 0, W, H);
      const isFirst = fn === intro, isLast = fn === outro;
      const a = Math.min(isFirst ? clamp(u / 0.6) : clamp(u / 0.45), isLast ? clamp((d - u) / 0.8) : clamp((d - u) / 0.35));
      main.globalAlpha = ease(a); main.drawImage(layer, 0, 0); main.globalAlpha = 1;
      if (isLast && a < 1) { main.fillStyle = `rgba(0,0,0,${1 - ease(a)})`; }
      return;
    }
    start += d;
  }
}
window.render = render; window.DURATION = DURATION;
window.SCENE_STARTS = SCENES.reduce((acc, s, i) => (acc.push(i ? acc[i - 1] + SCENES[i - 1][1] : 0), acc), []);
document.fonts.load(`600 40px ${FONT}`).then(() => document.fonts.ready).then(() => { render(0); window.READY = true; });
// Open film.html?t=12 in a browser to look at one frame; ?play to watch it.
const q = new URLSearchParams(location.search);
if (q.has("t")) document.fonts.ready.then(() => render(Number(q.get("t"))));
if (q.has("play")) document.fonts.ready.then(() => { const t0 = performance.now(); const loop = () => { render(((performance.now() - t0) / 1000) % DURATION); requestAnimationFrame(loop); }; loop(); });
}
