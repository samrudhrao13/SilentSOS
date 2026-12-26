const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
const pct = (x) => (x * 100).toFixed(0) + "%";
const f1 = (x) => x.toFixed(1);

function metricsTable(title, g) {
  const box = el("div"); box.append(el("h3", `${title}  (${g.trials} trials, ${g.unidentified} not recognised and left out of the rates)`));
  const t = el("table");
  const row = (name, value, note) => { const tr = el("tr"); tr.append(el("td", name), el("td", value), el("td", note || "", "hint")); t.append(tr); };
  const d = g.duress, n = g.normal, a = g.alert_delay;
  row("Detection rate", d.rate === null ? "No data yet" : `${pct(d.rate)}  (${d.detected} of ${d.n})`,
      d.rate_range ? `95% range ${pct(d.rate_range[0])} to ${pct(d.rate_range[1])}` : "");
  row("Missed cases", d.n ? `${d.missed} of ${d.n} duress trials` : "No data yet");
  row("False alerts per 100 normal trials", n.per_100 === null ? "No data yet" : `${f1(n.per_100)}  (${n.false_alerts} of ${n.n})`,
      n.per_100_range ? `95% range ${f1(n.per_100_range[0])} to ${f1(n.per_100_range[1])}` : "");
  row("Average alert delay", a.mean_s === null ? "No data yet" : `${f1(a.mean_s)} s  (${a.n} alerts)`,
      a.mean_s === null ? "" : `shortest ${f1(a.min_s)} s, longest ${f1(a.max_s)} s; from finishing the signal to the alert being saved`);
  box.append(t); return box;
}
async function refresh() {
  const m = await (await fetch("/staff/api/metrics", { cache: "no-store" })).json();
  const box = $("metrics"); box.replaceChildren(metricsTable("All trials", m.overall));
  for (const [k, g] of Object.entries(m.by_lighting)) box.append(metricsTable("Lighting: " + k, g));
  const log = (await (await fetch("/staff/api/trials", { cache: "no-store" })).json()).trials;
  const body = $("log"); body.replaceChildren();
  for (const t of log) {
    const tr = el("tr");
    [t.id, new Date(t.created_at).toLocaleString(), t.label, t.lighting, t.identified ? "yes" : "NO", t.risk || "-",
     t.alert ? "yes" : "no", t.alert_delay_s === null ? "-" : f1(t.alert_delay_s), t.brightness === null ? "-" : t.brightness.toFixed(0)]
      .forEach((v) => tr.append(el("td", String(v))));
    const td = el("td"); const b = el("button", "Delete", "danger");
    b.onclick = async () => { if (confirm("Delete this trial (e.g. it was labelled wrongly)?")) { await fetch(`/staff/api/trials/${t.id}/delete`, { method: "POST" }); refresh(); } };
    td.append(b); tr.append(td); body.append(tr);
  }
}
async function poll() {
  const s = await (await fetch("/staff/api/trials/status", { cache: "no-store" })).json();
  if (s.state === "running") { $("bar").hidden = false; $("bar").max = s.window_s; $("bar").value = s.elapsed; setTimeout(poll, 200); return; }
  $("bar").hidden = true; $("run").disabled = false;
  const r = $("result");
  if (s.state === "done") {
    const x = s.result; r.style.color = "";
    r.textContent = !x.identified ? "Not recognised: counted separately, not in the rates."
      : `Recorded: risk ${x.risk}, ${x.alert ? "ALERT" : "no alert"}` + (x.delay_s === null ? "" : `, delay ${f1(x.delay_s)} s`) + ".";
    refresh();
  } else if (s.state === "failed") { r.style.color = "var(--bad)"; r.textContent = "The trial could not be saved."; }
}
$("run").onclick = async () => {
  $("result").textContent = "";
  const r = await fetch("/staff/api/trials/start", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ label: $("label").value, lighting: $("lighting").value }) });
  const j = await r.json();
  if (!j.ok) { $("result").style.color = "var(--bad)"; $("result").textContent = j.error; return; }
  $("run").disabled = true; poll();
};
refresh();
