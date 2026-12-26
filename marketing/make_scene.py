"""Makes the privacy before/after pictures for the website.

The scene is the same illustration used in the film (marketing/film/still.html, drawn by
website/assets/js/scan.js). The "after" picture is made by the app's real blur code,
silentsos.vision.blur.blur_except, so the website shows what SilentSOS actually saves.
Usage:  python marketing/make_scene.py
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import cv2  # noqa: E402

from silentsos.vision.blur import blur_except  # noqa: E402

CHROME = next(p for p in (Path("C:/Program Files/Google/Chrome/Application/chrome.exe"),
                          Path("C:/Program Files (x86)/Google/Chrome/Application/chrome.exe")) if p.exists())


def main():
    page = (ROOT / "marketing" / "film" / "still.html").as_uri()
    out = ROOT / "website" / "assets"
    with tempfile.TemporaryDirectory() as tmp:
        common = [str(CHROME), "--headless=new", f"--user-data-dir={tmp}", "--hide-scrollbars", "--force-device-scale-factor=1",
                  "--allow-file-access-from-files"]
        shot = Path(tmp) / "scene.png"
        subprocess.run(common + ["--window-size=960,720", f"--screenshot={shot}", page], check=True, capture_output=True)
        dom = subprocess.run(common + ["--dump-dom", page], check=True, capture_output=True, text=True).stdout
        boxes = json.loads(re.search(r'<pre id="box">(.*?)</pre>', dom).group(1).replace("&quot;", '"'))
        scene = cv2.imread(str(shot))
    cv2.imwrite(str(out / "clip-original.png"), scene)
    cv2.imwrite(str(out / "clip-blurred.png"), blur_except(scene, tuple(boxes["me"]), [tuple(boxes["second"])]))
    print("boxes", boxes, "->", out)


if __name__ == "__main__":
    main()
