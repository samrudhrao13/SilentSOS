# QuietSOS website

> **Prototype only.** Not a certified security product.

A static site: open `index.html` in a browser (no build step, no internet needed; the font is included).

- `index.html`, `styles.css`, `site.js`: the page. The hero camera view is animated; `index.html?sit=critical` opens the "Try it" demo with a situation selected.
- `assets/js/scan.js`: draws the illustrated person and the scan marks. The same file draws the film, so the site and the film always match.
- `assets/video/`: the 97-second film (`quietsos-film.mp4`, H.264 and AAC, 1080p, 30 fps), `captions.vtt` and `poster.png`. Narrated by a synthetic Windows voice over a quiet synthesised music bed. Script: [`docs/NARRATION.md`](../docs/NARRATION.md).
- `assets/clip-original.png`, `assets/clip-blurred.png`: the privacy before/after. The "after" is made by the app's real blur code.
- `assets/shots/`: real screenshots of the app running on simulated sample data.
- Document links on the page (README, PRD, walkthrough script, narration) open on [GitHub](https://github.com/samrudhrao13/SilentSOS).

## Rebuilding (scripts in `../marketing/`)

1. `python marketing/make_scene.py`: privacy before/after (needs Chrome).
2. `python marketing/make_screens.py`: app screenshots (needs Chrome).
3. `node marketing/film/capture.mjs video film.mp4 <ffmpeg.exe>`: renders `marketing/film/film.html` frame by frame in headless Chrome. Open `film.html?t=40` in a browser to look at one frame, or `film.html?play` to watch it.
4. `python marketing/make_narration.py <ffmpeg.exe> film.mp4`: voice, music, captions and the final MP4.
5. `node marketing/film/capture.mjs stills <dir> 41.4`: a still for `poster.png`.

All people shown are illustrations, and the screenshots use simulated data. Font: Hanken Grotesk (SIL Open Font License).

To put it online, upload this folder to any static host.
