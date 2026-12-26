const seq = [];
const $ = (id) => document.getElementById(id);
const SEQ_MIN = 3, SEQ_MAX = 4;

function showSeq() { $("seq").textContent = seq.length ? seq.join(" \u2192 ") : "(none)"; }
document.querySelectorAll(".move").forEach((b) => b.addEventListener("click", () => {
  const m = b.dataset.move;
  if (seq.length >= SEQ_MAX) return setMsg("Maximum " + SEQ_MAX + " moves.", true);
  if (seq.length && seq[seq.length - 1] === m) return setMsg("Do not repeat the same move twice in a row.", true);
  seq.push(m); setMsg(""); showSeq();
}));
$("clear").addEventListener("click", () => { seq.length = 0; showSeq(); });

function setMsg(t, bad) { $("msg").textContent = t; $("msg").style.color = bad ? "var(--bad)" : ""; }

let timer = null;
function running(on) {
  $("start").disabled = on; $("cancel").hidden = !on; $("bar").hidden = !on;
}
async function poll() {
  const r = await fetch("/staff/api/enrol/status", { cache: "no-store" });
  const s = await r.json();
  $("bar").max = s.target; $("bar").value = s.collected;
  setMsg(s.message + (s.state === "running" ? ` (${s.collected}/${s.target})` : ""), s.state === "failed");
  if (s.state === "running") timer = setTimeout(poll, 400);
  else { running(false); if (s.state === "done") { seq.length = 0; showSeq(); $("name").value = ""; $("consent").checked = false; } }
}
$("start").addEventListener("click", async () => {
  if (seq.length < SEQ_MIN) return setMsg("Choose at least " + SEQ_MIN + " moves.", true);
  const r = await fetch("/staff/api/enrol/start", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name: $("name").value, consent: $("consent").checked, sequence: seq }),
  });
  const j = await r.json();
  if (!j.ok) return setMsg(j.error, true);
  running(true); poll();
});
$("cancel").addEventListener("click", () => fetch("/staff/api/enrol/cancel", { method: "POST" }));
showSeq();
