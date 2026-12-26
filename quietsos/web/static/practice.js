const $ = (id) => document.getElementById(id);
async function poll() {
  const s = await (await fetch("/staff/api/practice/status", { cache: "no-store" })).json();
  if (s.state === "running") {
    $("bar").hidden = false; $("bar").max = s.window_s; $("bar").value = s.elapsed;
    $("live").textContent = s.yaw === null ? "No face measured" : `yaw ${s.yaw}   pitch ${s.pitch}`;
    setTimeout(poll, 150);
  } else {
    $("bar").hidden = true; $("live").textContent = ""; $("start").disabled = false;
    if (s.state === "done") {
      const seen = s.moves_seen.length ? s.moves_seen.join(" \u2192 ") : "no moves";
      $("result").style.color = s.detected ? "var(--ok)" : "var(--bad)";
      $("result").textContent = (s.detected ? "Signal detected. " : "Signal NOT detected. ") +
        (s.face_seen ? "Moves seen: " + seen : "No face was seen.");
    } else if (s.state === "failed") { $("result").textContent = "Practice failed."; }
  }
}
$("start").addEventListener("click", async () => {
  $("result").textContent = "";
  const r = await fetch("/staff/api/practice/start", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ user_id: $("user").value }) });
  const j = await r.json();
  if (!j.ok) { $("result").style.color = "var(--bad)"; $("result").textContent = j.error; return; }
  $("start").disabled = true; poll();
});
