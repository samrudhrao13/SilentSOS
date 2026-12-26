// SilentSOS website. Drawings come from assets/js/scan.js (the same code that draws the film).
// Text is set with textContent only.
{
const { C, clamp, seg, view, brackets, points, mesh, scanline } = Scan;
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;

// Size a canvas to its on-screen width (sharp on high-density screens); returns ctx in CSS pixels.
function fit(cv) {
  const dpr = Math.min(devicePixelRatio || 1, 2), w = cv.clientWidth || 480, h = Math.round(w * 0.75);
  if (cv.width !== Math.round(w * dpr)) { cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); }
  const ctx = cv.getContext("2d"); ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { ctx, w, h };
}

// ---------- hero: one 14-second loop of a scan and a secret signal ----------
const hero = document.getElementById("hero-cam"), status = document.getElementById("hero-status");
const chips = [...document.querySelectorAll(".seq span")];
const MOVES = [[4.6, 5.8, 0.7, 0], [6.4, 7.6, 0, -0.7], [8.2, 9.4, -0.7, 0]];
const LOOP = 14;
function heroFrame(u) {
  const { ctx, w, h } = fit(hero);
  let yaw = 0, pitch = 0;
  for (const [a, b, y, p] of MOVES) { const k = Math.sin(Math.PI * clamp((u - a) / (b - a))) ** 1.4; yaw += y * k; pitch += p * k; }
  const blink = clamp(1 - Math.abs((u % 4.3) - 3.6) / 0.09);
  const r = view(ctx, w, h, { yaw, pitch, blink, breath: Math.sin(u * 1.6) });
  scanline(ctx, r.me.box, seg(u, 0.2, 1.8));
  const out = 1 - seg(u, 13.3, 13.9);
  ctx.globalAlpha = out;
  if (u > 1.0) brackets(ctx, r.me.box, C.yellow, Math.max(3, w / 160), seg(u, 1.0, 1.7));
  mesh(ctx, r.me.pts, r.me.box, seg(u, 2.0, 2.8) * (1 - seg(u, 3.2, 3.8)));
  points(ctx, r.me.pts, Math.max(4, w / 95), seg(u, 1.8, 2.8));
  ctx.globalAlpha = 1;
  const label = u < 1.8 ? "Looking for a face" : u < 3 ? "Face found" : u < 3.3 ? "Match" : u < 4.4 ? "Hold still" : u < 10 ? "Watching for the signal" : "Access granted";
  if (status.textContent !== label) status.textContent = label;
  status.classList.toggle("is-match", label === "Match" || label === "Access granted");
  chips.forEach((c, i) => c.classList.toggle("on", u >= (MOVES[i][0] + MOVES[i][1]) / 2 && u < 13.4));
}
let visible = true, t0 = performance.now();
if (still) {
  heroFrame(11);
  new ResizeObserver(() => heroFrame(11)).observe(hero);
} else {
  const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting; }); io.observe(hero);
  const tick = (now) => { if (visible && !document.hidden) heroFrame(((now - t0) / 1000) % LOOP); requestAnimationFrame(tick); };
  requestAnimationFrame(tick);
}

// ---------- the three small drawings in "How it works" ----------
function mini(cv) {
  const { ctx, w, h } = fit(cv), kind = cv.dataset.mini, lw = Math.max(3, w / 150), pr = Math.max(4, w / 90);
  if (kind === "scan") {
    const r = view(ctx, w, h, {});
    mesh(ctx, r.me.pts, r.me.box, 1); brackets(ctx, r.me.box, C.yellow, lw); points(ctx, r.me.pts, pr, 1);
  } else if (kind === "signal") {
    const r = view(ctx, w, h, { yaw: 0.65 });
    brackets(ctx, r.me.box, C.yellow, lw); points(ctx, r.me.pts, pr, 1);
  } else {
    const r = view(ctx, w, h, { second: { alpha: 1, x: 0.75, scale: 0.95 } });
    brackets(ctx, r.me.box, C.yellow, lw);
    const b = r.second.box, a = [r.me.box[0] + r.me.box[2] / 2, r.me.box[1] + r.me.box[3] / 2], c = [b[0] + b[2] / 2, b[1] + b[3] / 2];
    ctx.setLineDash([8, 6]); ctx.strokeStyle = "#fff"; ctx.lineWidth = lw * 0.8; ctx.strokeRect(...b); ctx.setLineDash([]);
    ctx.strokeStyle = C.yellow; ctx.lineWidth = lw; ctx.beginPath(); ctx.moveTo(...a); ctx.lineTo(...c); ctx.stroke();
  }
}
const minis = [...document.querySelectorAll(".mini")];
const miniObserver = new ResizeObserver((es) => es.forEach((e) => mini(e.target)));
minis.forEach((m) => miniObserver.observe(m));

// ---------- try it: the door screen never changes its words; only the console does ----------
const SITUATIONS = {
  normal:   { cam: {}, count: "Nothing to review", note: "No alert. Nothing is kept. The check passed like any other." },
  low:      { cam: { second: { alpha: 1, x: 0.75, scale: 0.95 } }, count: "Nothing to review", risk: "LOW",
              reasons: ["Second person close to the user for 4.2 s"], note: "Logged for the record. No alert, no clip." },
  high:     { cam: { yaw: 0.6 }, count: "1 needs review", on: true, risk: "HIGH", reasons: ["Secret head-movement sequence detected"] },
  critical: { cam: { yaw: 0.6, second: { alpha: 1, x: 0.75, scale: 0.95 } }, count: "1 needs review", on: true, risk: "CRITICAL",
              reasons: ["Secret head-movement sequence detected", "Second person close to the user for 4.2 s"] },
};
const doorCam = document.getElementById("door-cam"), body = document.getElementById("console-body"), count = document.getElementById("count");
let current = "normal";
function el(tag, text, cls) { const e = document.createElement(tag); if (text != null) e.textContent = text; if (cls) e.className = cls; return e; }
function drawDoor() { const { ctx, w, h } = fit(doorCam); view(ctx, w, h, SITUATIONS[current].cam); }
function show(key) {
  current = key; const s = SITUATIONS[key];
  drawDoor();
  count.textContent = s.count; count.classList.toggle("on", !!s.on);
  body.replaceChildren();
  if (!s.risk) { body.append(el("p", s.note, "console__note")); return; }
  const alert = el("div", null, "alert"), head = el("div", null, "alert__head");
  head.append(el("span", s.risk, `risk risk--${s.risk}`), el("span", "Today, 09:41", "alert__time"));
  const ul = el("ul"); s.reasons.forEach((r) => ul.append(el("li", r)));
  alert.append(head, ul);
  if (s.on) {
    const clip = el("div", null, "alert__clip"), img = document.createElement("img");
    img.src = "assets/clip-blurred.png"; img.width = 960; img.height = 720; img.alt = "Blurred clip frame: only the user's face is sharp.";
    clip.append(img, el("small", "Short clip. Everyone but the user is blurred."));
    const review = el("div", null, "review"), ok = el("button", "Confirm", "ok"), no = el("button", "False alarm");
    ok.type = no.type = "button";
    const decide = (msg) => { review.replaceChildren(el("span", msg, "done")); count.textContent = "Nothing to review"; count.classList.remove("on"); };
    ok.onclick = () => decide("Confirmed by the operator. Nobody is called automatically.");
    no.onclick = () => decide("Marked as a false alarm.");
    review.append(ok, no);
    alert.append(clip, review);
  } else alert.append(el("p", s.note, "console__note"));
  body.append(alert);
}
document.querySelectorAll('input[name="sit"]').forEach((r) => r.addEventListener("change", () => show(r.value)));
const wanted = new URLSearchParams(location.search).get("sit");   // e.g. index.html?sit=critical
if (wanted && SITUATIONS[wanted]) document.getElementById("sit-" + wanted).checked = true;
show(document.querySelector('input[name="sit"]:checked').value);
const doorObserver = new ResizeObserver(drawDoor); doorObserver.observe(doorCam);

// ---------- privacy before/after ----------
const range = document.getElementById("compare-range"), box = document.getElementById("compare");
range.addEventListener("input", () => box.style.setProperty("--pos", range.value + "%"));
}
