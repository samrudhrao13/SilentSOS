// All text goes in with textContent, so names or reasons cannot inject HTML.
const $ = (id) => document.getElementById(id);
let status = "pending", timer = null;

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}
const STATUS_TEXT = { confirmed: "Confirmed", false_alarm: "False alarm", none: "Logged only", pending: "Needs review" };

async function load() {
  const r = await fetch(`/staff/api/alerts?status=${status}&include_low=${$("low").checked ? 1 : 0}`, { cache: "no-store" });
  if (r.status === 401) { location.href = "/staff/login"; return; }
  const data = await r.json();
  $("count").textContent = data.pending_count ? `${data.pending_count} need review` : "";
  document.title = (data.pending_count ? `(${data.pending_count}) ` : "") + "Alerts";
  const body = $("rows"); body.replaceChildren();
  $("empty").hidden = data.alerts.length > 0; $("tbl").hidden = data.alerts.length === 0;
  for (const a of data.alerts) {
    const tr = el("tr");
    tr.append(el("td", new Date(a.time).toLocaleString()), el("td", a.user), el("td", a.risk, "risk " + a.risk));
    const reasons = el("td"); a.reasons.forEach((x) => reasons.append(el("div", x))); tr.append(reasons);
    const clip = el("td");
    if (a.clip_id) { const b = el("button", "View"); b.onclick = () => play(a.clip_id); clip.append(b); }
    else clip.textContent = a.is_alert ? "expired" : "-";
    tr.append(clip);
    const rev = el("td");
    if (a.status === "pending") {
      const c = el("button", "Confirm"); c.onclick = () => decide(a.id, "confirmed");
      const f = el("button", "False alarm", "link"); f.onclick = () => decide(a.id, "false_alarm");
      rev.append(c, f);
    } else rev.textContent = STATUS_TEXT[a.status] + (a.reviewed_by ? ` by ${a.reviewed_by}` : "");
    tr.append(rev); body.append(tr);
  }
}
async function decide(id, decision) {
  const r = await fetch(`/staff/api/events/${id}/review`, { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ decision }) });
  if (!r.ok) alert((await r.json()).error);
  load();
}
document.querySelectorAll(".tab").forEach((b) => b.onclick = () => { status = b.dataset.status; mark(); load(); });
function mark() { document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("on", b.dataset.status === status)); }
$("low").onchange = load;

let frames = [], fps = 10, anim = null;
async function play(clipId) {
  $("pmsg").textContent = "Loading..."; $("player").showModal();
  const r = await fetch(`/staff/api/clips/${clipId}`, { cache: "no-store" });
  if (!r.ok) { $("pmsg").textContent = (await r.json()).error; $("frame").removeAttribute("src"); return; }
  const d = await r.json(); fps = d.fps; frames = d.frames; $("pmsg").textContent = `${frames.length} frames, others blurred`;
  replay();
}
function replay() {
  clearInterval(anim); let i = 0;
  anim = setInterval(() => { if (i >= frames.length) { clearInterval(anim); return; } $("frame").src = "data:image/jpeg;base64," + frames[i++]; }, 1000 / fps);
}
$("replay").onclick = replay;
$("close").onclick = () => { clearInterval(anim); $("player").close(); };
mark(); load(); timer = setInterval(load, 4000);
