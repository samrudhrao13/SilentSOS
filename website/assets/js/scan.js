// Shared drawing for the website hero and the demo film: an illustrated person in front of
// a door camera, and the scan overlays SilentSOS uses (face box, five key points, head pose).
// The person is drawn, not photographed: no real face appears anywhere.
(function (root) {
  const C = {
    wallTop: "#ecece8", wallBot: "#d3d3ce", door: "#bdbdb6", doorEdge: "#a5a59e", floor: "#c4c4be",
    skin: "#c98f6b", skinShade: "#ad7454", skinLine: "#8e5a3f", hair: "#2a201c", shirt: "#2f4a6e", shirtShade: "#253c5a",
    skin2: "#8f6247", skin2Shade: "#78503a", hair2: "#4a3a2f", shirt2: "#5d5d58",
    ink: "#000000", yellow: "#ffe600", white: "#ffffff",
  };
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const ease = (x) => { x = clamp(x); return x < 0.5 ? 4 * x * x * x : 1 - ((-2 * x + 2) ** 3) / 2; };
  const seg = (t, a, b) => ease((t - a) / (b - a));
  const lerp = (a, b, k) => a + (b - a) * k;

  function ell(ctx, x, y, rx, ry) { ctx.beginPath(); ctx.ellipse(x, y, Math.max(rx, 0.1), Math.max(ry, 0.1), 0, 0, Math.PI * 2); }

  // One person. Returns the face box and the five YuNet-style points
  // (right eye, left eye, nose tip, right mouth corner, left mouth corner, in image order).
  function person(ctx, o) {
    const { x, y, s } = o, yaw = o.yaw || 0, pitch = o.pitch || 0;
    const k = o.alt ? { skin: C.skin2, shade: C.skin2Shade, hair: C.hair2, shirt: C.shirt2, shirtS: "#4b4b47" }
                    : { skin: C.skin, shade: C.skinShade, hair: C.hair, shirt: C.shirt, shirtS: C.shirtShade };
    const bot = Math.max(o.bottom || 0, y + 1.6 * s), hx = x + yaw * 0.06 * s, hy = y + pitch * 0.03 * s, blink = o.blink || 0;
    ctx.save();
    ctx.globalAlpha = o.alpha == null ? 1 : o.alpha;
    // torso and neck
    ctx.fillStyle = k.shirt;
    ctx.beginPath();
    ctx.moveTo(x - 0.95 * s, bot);
    ctx.lineTo(x - 0.95 * s, y + 1.6 * s);
    ctx.bezierCurveTo(x - 0.9 * s, y + 0.78 * s, x - 0.55 * s, y + 0.62 * s, x - 0.16 * s, y + 0.56 * s);
    ctx.lineTo(x + 0.16 * s, y + 0.56 * s);
    ctx.bezierCurveTo(x + 0.55 * s, y + 0.62 * s, x + 0.9 * s, y + 0.78 * s, x + 0.95 * s, y + 1.6 * s);
    ctx.lineTo(x + 0.95 * s, bot);
    ctx.closePath(); ctx.fill();
    ctx.save(); ctx.clip(); ctx.fillStyle = k.shirtS;
    ctx.beginPath(); ctx.moveTo(x + 0.2 * s, y + 0.56 * s); ctx.bezierCurveTo(x + 0.5 * s, y + 0.9 * s, x + 0.55 * s, y + 1.2 * s, x + 0.5 * s, y + 1.6 * s);
    ctx.lineTo(x + 0.5 * s, bot); ctx.lineTo(x + 1.2 * s, bot); ctx.lineTo(x + 1.2 * s, y + 0.4 * s); ctx.closePath(); ctx.fill(); ctx.restore();
    ctx.fillStyle = k.shade;
    ctx.beginPath(); ctx.moveTo(x - 0.15 * s, y + 0.25 * s); ctx.lineTo(x + 0.15 * s, y + 0.25 * s);
    ctx.lineTo(x + 0.16 * s, y + 0.6 * s); ctx.quadraticCurveTo(x, y + 0.72 * s, x - 0.16 * s, y + 0.6 * s); ctx.closePath(); ctx.fill();
    // ears (behind the head)
    ctx.fillStyle = k.skin;
    ell(ctx, hx - 0.33 * s - yaw * 0.12 * s, hy + 0.02 * s, 0.06 * s * (1 + yaw * 0.4), 0.1 * s); ctx.fill();
    ell(ctx, hx + 0.33 * s - yaw * 0.12 * s, hy + 0.02 * s, 0.06 * s * (1 - yaw * 0.4), 0.1 * s); ctx.fill();
    // head with a shadow plane (light from the upper left)
    ell(ctx, hx, hy, 0.34 * s, 0.44 * s); ctx.fill();
    ctx.save(); ell(ctx, hx, hy, 0.34 * s, 0.44 * s); ctx.clip();
    ctx.fillStyle = k.shade; ctx.globalAlpha *= 0.55;
    ell(ctx, hx + 0.3 * s + yaw * 0.12 * s, hy + 0.08 * s, 0.22 * s, 0.5 * s); ctx.fill();
    ctx.globalAlpha /= 0.55;
    // hair, clipped to a slightly larger head
    ctx.restore(); ctx.save(); ell(ctx, hx, hy - 0.03 * s, 0.37 * s, 0.49 * s); ctx.clip();
    ctx.fillStyle = k.hair; ctx.beginPath();
    ctx.moveTo(hx - 0.5 * s, hy - 0.7 * s); ctx.lineTo(hx + 0.5 * s, hy - 0.7 * s); ctx.lineTo(hx + 0.5 * s, hy - 0.02 * s);
    ctx.lineTo(hx + 0.33 * s, hy - 0.02 * s);
    ctx.quadraticCurveTo(hx + 0.3 * s, hy - 0.22 * s, hx + yaw * 0.22 * s + 0.1 * s, hy - 0.27 * s + pitch * 0.05 * s);
    ctx.quadraticCurveTo(hx + yaw * 0.2 * s - 0.2 * s, hy - 0.34 * s + pitch * 0.05 * s, hx - 0.33 * s, hy - 0.04 * s);
    ctx.lineTo(hx - 0.5 * s, hy - 0.04 * s); ctx.closePath(); ctx.fill(); ctx.restore();
    // features move with yaw (positive = towards image right) and pitch (positive = down)
    const fx = hx + yaw * 0.2 * s, ey = hy - 0.03 * s + pitch * 0.06 * s;
    const sepR = 0.13 * s * (1 - yaw * 0.45), sepL = 0.13 * s * (1 + yaw * 0.45);
    const eR = [fx - sepR, ey], eL = [fx + sepL, ey];
    const nose = [hx + yaw * 0.36 * s, hy + 0.12 * s + pitch * 0.2 * s];
    const my = hy + 0.25 * s + pitch * 0.14 * s, mx = hx + yaw * 0.22 * s;
    const mR = [mx - 0.1 * s * (1 - yaw * 0.4), my], mL = [mx + 0.1 * s * (1 + yaw * 0.4), my];
    ctx.strokeStyle = k.hair; ctx.lineCap = "round"; ctx.lineWidth = 0.035 * s;
    for (const [e, sgn] of [[eR, -1], [eL, 1]]) {
      ctx.beginPath(); ctx.moveTo(e[0] - 0.06 * s, e[1] - 0.08 * s + sgn * 0.004 * s); ctx.quadraticCurveTo(e[0], e[1] - 0.11 * s, e[0] + 0.06 * s, e[1] - 0.085 * s); ctx.stroke();
      ctx.fillStyle = "#1a1412"; ell(ctx, e[0], e[1], 0.032 * s * (sgn < 0 ? 1 - yaw * 0.3 : 1 + yaw * 0.3), 0.036 * s * (1 - 0.9 * blink)); ctx.fill();
      if (blink < 0.5) { ctx.fillStyle = "rgba(255,255,255,.85)"; ell(ctx, e[0] - 0.01 * s, e[1] - 0.012 * s, 0.009 * s, 0.009 * s); ctx.fill(); }
    }
    ctx.strokeStyle = k.shade === C.skinShade ? C.skinLine : "#5d3d2b"; ctx.lineWidth = 0.022 * s;
    ctx.beginPath(); ctx.moveTo(fx + yaw * 0.02 * s, ey + 0.03 * s); ctx.quadraticCurveTo(nose[0] + 0.02 * s, nose[1] - 0.05 * s, nose[0] + 0.03 * s * (yaw >= 0 ? 1 : -1), nose[1]); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(nose[0] - 0.05 * s, nose[1] + 0.005 * s); ctx.quadraticCurveTo(nose[0], nose[1] + 0.035 * s, nose[0] + 0.05 * s, nose[1] + 0.005 * s); ctx.stroke();
    ctx.strokeStyle = "#6f3a2c"; ctx.lineWidth = 0.026 * s;
    ctx.beginPath(); ctx.moveTo(mR[0], mR[1]); ctx.quadraticCurveTo(mx, my + 0.035 * s, mL[0], mL[1]); ctx.stroke();
    ctx.restore();
    const box = [hx - 0.33 * s, hy - 0.4 * s, 0.66 * s, 0.86 * s];
    return { box, pts: [eR, eL, nose, mR, mL] };
  }

  // The camera's view: a corridor wall, a door, the user, and maybe someone close behind.
  function view(ctx, W, H, st) {
    st = st || {};
    const g = ctx.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, C.wallTop); g.addColorStop(1, C.wallBot);
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    // ceiling light pool
    const lg = ctx.createRadialGradient(W * 0.42, -H * 0.1, 10, W * 0.42, -H * 0.1, H * 0.9);
    lg.addColorStop(0, "rgba(255,255,255,.75)"); lg.addColorStop(1, "rgba(255,255,255,0)");
    ctx.fillStyle = lg; ctx.fillRect(0, 0, W, H);
    // door on the left: frame, leaf, handle, cast shadow
    const dx = W * 0.06, dw = W * 0.24, dt = H * 0.08;
    ctx.fillStyle = "rgba(0,0,0,.07)"; ctx.fillRect(dx + dw, dt + 8, W * 0.018, H);
    ctx.fillStyle = C.doorEdge; ctx.fillRect(dx - 10, dt - 10, dw + 20, H);
    ctx.fillStyle = C.door; ctx.fillRect(dx, dt, dw, H);
    ctx.fillStyle = "rgba(255,255,255,.35)"; ctx.fillRect(dx, dt, 6, H);
    ctx.fillStyle = "#8a8a84"; ctx.fillRect(dx + dw - 34, H * 0.55, 22, 8);
    ctx.fillStyle = C.floor; ctx.fillRect(0, H * 0.9, W, H * 0.1);
    let second = null;
    if (st.second && st.second.alpha > 0) {
      second = person(ctx, { x: W * (st.second.x || 0.72), y: H * 0.42, s: H * 0.27 * (st.second.scale || 1), yaw: -0.25, alt: true, bottom: H, alpha: st.second.alpha, blink: st.second.blink || 0 });
    }
    const me = person(ctx, { x: W * 0.5, y: H * 0.47 + (st.breath || 0) * H * 0.004, s: H * 0.36, bottom: H, yaw: st.yaw || 0, pitch: st.pitch || 0, blink: st.blink || 0 });
    return { me, second };
  }

  function brackets(ctx, b, color, lw, k) {
    const [x, y, w, h] = b, L = Math.min(w, h) * 0.22 * (k == null ? 1 : k);
    ctx.save(); ctx.strokeStyle = color; ctx.lineWidth = lw; ctx.lineCap = "square";
    for (const [cx, cy, sx, sy] of [[x, y, 1, 1], [x + w, y, -1, 1], [x, y + h, 1, -1], [x + w, y + h, -1, -1]]) {
      ctx.beginPath(); ctx.moveTo(cx, cy + sy * L); ctx.lineTo(cx, cy); ctx.lineTo(cx + sx * L, cy); ctx.stroke();
    }
    ctx.restore();
  }

  function points(ctx, pts, r, k, color) {
    ctx.save();
    pts.forEach((p, i) => {
      const a = clamp(k * 5 - i);
      if (a <= 0) return;
      ctx.globalAlpha = a;
      ctx.fillStyle = color || C.yellow; ctx.strokeStyle = C.ink; ctx.lineWidth = r * 0.45;
      ell(ctx, p[0], p[1], r, r); ctx.fill(); ctx.stroke();
    });
    ctx.restore();
  }

  function mesh(ctx, pts, box, k) {
    if (k <= 0) return;
    const [e1, e2, n, m1, m2] = pts, [x, y, w, h] = box;
    const top = [x + w / 2, y + h * 0.06], l = [x + w * 0.02, y + h * 0.45], r = [x + w * 0.98, y + h * 0.45], chin = [x + w / 2, y + h * 0.98];
    const lines = [[e1, e2], [e1, n], [e2, n], [n, m1], [n, m2], [m1, m2], [e1, m1], [e2, m2], [top, e1], [top, e2], [l, e1], [r, e2], [l, m1], [r, m2], [m1, chin], [m2, chin]];
    ctx.save(); ctx.strokeStyle = "rgba(255,230,0,.9)"; ctx.lineWidth = Math.max(1.2, w * 0.006);
    const n2 = Math.ceil(lines.length * clamp(k));
    for (let i = 0; i < n2; i++) { const [a, b] = lines[i]; ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke(); }
    ctx.restore();
  }

  function scanline(ctx, box, k) {
    if (k <= 0 || k >= 1) return;
    const [x, y, w, h] = box, yy = y + h * k;
    const g = ctx.createLinearGradient(0, yy - h * 0.18, 0, yy);
    g.addColorStop(0, "rgba(255,230,0,0)"); g.addColorStop(1, "rgba(255,230,0,.35)");
    ctx.fillStyle = g; ctx.fillRect(x - w * 0.12, yy - h * 0.18, w * 1.24, h * 0.18);
    ctx.fillStyle = C.yellow; ctx.fillRect(x - w * 0.12, yy - 2, w * 1.24, 4);
  }

  // Head pose from the five points, the same formula the app uses (silentsos/vision/head_pose.py).
  function pose(pts) {
    const [e1, e2, n, m1, m2] = pts;
    const emx = (e1[0] + e2[0]) / 2, emy = (e1[1] + e2[1]) / 2, dx = Math.abs(e2[0] - e1[0]);
    const my = (m1[1] + m2[1]) / 2;
    return { yaw: (n[0] - emx) / dx, pitch: (n[1] - emy) / (my - emy) };
  }

  root.Scan = { C, clamp, ease, seg, lerp, person, view, brackets, points, mesh, scanline, pose, ell };
})(typeof window !== "undefined" ? window : globalThis);
