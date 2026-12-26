const btn = document.getElementById("go");
const msg = document.getElementById("msg");
const TEXT = {
  idle: "Look at the camera, then press Verify.",
  checking: "Checking...",
  granted: "Access granted",
  not_recognised: "Not recognised",
};
function render(state) {
  msg.textContent = TEXT[state] || TEXT.idle;
  msg.className = "status " + (TEXT[state] ? state : "idle");
  btn.disabled = state === "checking";
}
async function poll() {
  const r = await fetch("/api/verify/status", { cache: "no-store" });
  const { state } = await r.json();
  render(state);
  if (state === "checking") setTimeout(poll, 300);
  else if (state === "granted" || state === "not_recognised") setTimeout(() => render("idle"), 4000);
}
btn.addEventListener("click", async () => {
  btn.disabled = true;
  await fetch("/api/verify/start", { method: "POST" });
  poll();
});
poll();
