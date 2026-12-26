"""The marketing site must not break, and must not make claims the project can't back up."""
import re
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "website"
HTML = (SITE / "index.html").read_text(encoding="utf-8")


def test_every_local_link_image_and_script_exists():
    refs = re.findall(r'(?:href|src|poster)="([^"#?:][^"#?]*)"', HTML)
    refs += re.findall(r'url\("([^")]+)"\)', (SITE / "styles.css").read_text())
    assert refs, "no references found"
    missing = [r for r in refs if not r.startswith(("data:", "mailto:", "https:")) and not (SITE / r).exists()]   # inline data and email links are not files
    assert not missing, missing


def test_no_invented_statistics():
    text = re.sub(r"<[^>]+>", " ", HTML)
    assert re.findall(r"\d+(?:\.\d+)?\s*%", text) == ["95%"]          # only the "95% range" definition
    for banned in ("bank-grade", "military", "99.", "guarantee", "100% secure", "trusted by", "testimonial"):
        assert banned not in text.lower(), banned


def test_prototype_disclaimers_present():
    low = HTML.lower()
    assert "not a certified security product" in low and "photo or video" in low and "no accuracy figures" in low


def test_video_files_exist_and_are_real():
    for name in ("silentsos-demo.mp4", "poster.png", "captions.vtt"):
        assert (SITE / "assets" / "video" / name).stat().st_size > (500 if name.endswith(".vtt") else 50_000), name


def test_film_scenes_and_narration_have_the_same_timing():
    import importlib.util
    film = (SITE.parent / "marketing" / "film" / "film.js").read_text(encoding="utf-8")
    block = re.search(r"const SCENES = \[(.*?)\];", film, re.S).group(1)
    film_lengths = [int(n) for n in re.findall(r"\[\w+, (\d+), \w+\]", block)]
    spec = importlib.util.spec_from_file_location("narration", SITE.parent / "marketing" / "make_narration.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    assert film_lengths == [d for _, d, _ in mod.NARRATION]


def test_documents_open_on_github_and_prototype_is_highlighted():
    repo = "https://github.com/samrudhrao13/SilentSOS"
    assert not re.findall(r'href="(?!https:)[^"]*\.md"', HTML)          # every document link goes to GitHub
    assert HTML.index(f'href="{repo}"') < HTML.index('href="#problem"')  # the repository is the first link
    assert "Prototype only." in HTML
    for name in re.findall(rf'href="{repo}/blob/main/([^"#]+)"', HTML):
        assert (SITE.parent / name).exists(), name
