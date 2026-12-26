// Renders film.html frame by frame in headless Chrome. The page exposes render(t) and DURATION.
//   node capture.mjs stills <outdir> 3,12.5,40          -> PNG stills at those times
//   node capture.mjs video  <out.mp4> <ffmpeg.exe> [fps] -> silent H.264 video, piped straight into ffmpeg
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync, existsSync, mkdtempSync } from "node:fs";
import { join, dirname, resolve } from "node:path";
import { tmpdir } from "node:os";
import { fileURLToPath, pathToFileURL } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const W = 1920, H = 1080, PORT = 9333;
const chromePaths = ["C:/Program Files/Google/Chrome/Application/chrome.exe", "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe"];
const chromeExe = chromePaths.find(existsSync);
if (!chromeExe) throw new Error("Chrome not found");

const profile = mkdtempSync(join(tmpdir(), "silentsos-film-"));
const chrome = spawn(chromeExe, ["--headless=new", `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`,
  "--hide-scrollbars", "--force-device-scale-factor=1", "--allow-file-access-from-files", `--window-size=${W},${H}`, "about:blank"], { stdio: "ignore" });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let targets;
for (let i = 0; i < 50; i++) {
  try { targets = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json(); if (targets.some((t) => t.type === "page")) break; } catch {}
  await sleep(200);
}
const page = targets.find((t) => t.type === "page");
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener("open", r, { once: true }));
let id = 0; const waiting = new Map();
ws.addEventListener("message", (ev) => { const m = JSON.parse(ev.data); if (m.id && waiting.has(m.id)) { waiting.get(m.id)(m); waiting.delete(m.id); } });
const send = (method, params = {}) => new Promise((res, rej) => {
  const i = ++id; waiting.set(i, (m) => (m.error ? rej(new Error(method + ": " + m.error.message)) : res(m.result)));
  ws.send(JSON.stringify({ id: i, method, params }));
});
const evaluate = async (expr) => {
  const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
  return r.result.value;
};

await send("Page.enable"); await send("Runtime.enable");
await send("Emulation.setDeviceMetricsOverride", { width: W, height: H, deviceScaleFactor: 1, mobile: false });
await send("Page.navigate", { url: pathToFileURL(join(here, "film.html")).href });
for (let i = 0; i < 100 && !(await evaluate("window.READY === true").catch(() => false)); i++) await sleep(100);
const duration = await evaluate("DURATION");
const shot = async (t, format) => {
  await evaluate(`render(${t})`);
  const r = await send("Page.captureScreenshot", { format, quality: format === "jpeg" ? 95 : undefined, clip: { x: 0, y: 0, width: W, height: H, scale: 1 } });
  return Buffer.from(r.data, "base64");
};

const [mode, out, arg3, arg4] = process.argv.slice(2);
try {
  if (mode === "stills") {
    mkdirSync(out, { recursive: true });
    for (const t of arg3.split(",").map(Number)) writeFileSync(join(out, `t${String(t).padStart(5, "0")}.png`), await shot(t, "png"));
    console.log("stills written to", resolve(out));
  } else if (mode === "video") {
    const fps = Number(arg4 || 30), n = Math.round(duration * fps);
    const ff = spawn(arg3, ["-y", "-hide_banner", "-loglevel", "error", "-f", "image2pipe", "-framerate", String(fps), "-c:v", "mjpeg", "-i", "-",
      "-vf", "scale=in_range=pc:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-color_range", "tv", "-movflags", "+faststart", out], { stdio: ["pipe", "inherit", "inherit"] });
    const t0 = Date.now();
    for (let f = 0; f < n; f++) {
      const buf = await shot(f / fps, "jpeg");
      if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once("drain", r));
      if (f % 150 === 0) console.log(`frame ${f}/${n}  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
    }
    ff.stdin.end();
    await new Promise((r) => ff.on("close", r));
    console.log(`wrote ${n} frames (${duration}s at ${fps} fps) to ${resolve(out)}`);
  }
} finally {
  ws.close(); chrome.kill();
}
