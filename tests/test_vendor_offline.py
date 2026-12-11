"""Verify the studio's animation library is vendored offline and loaded without any CDN."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / "docs/vendor/anime.min.js"
LICENSE = ROOT / "docs/vendor/anime.LICENSE.md"
# Anime.js 5.0.1, dist/bundles/anime.umd.min.js from the npm package, unmodified.
ANIME_SHA256 = "4bf5c6f445d2199252d8e2a986d05f3612483485d02d7102fc7046ee70ccd811"


def test_vendored_anime_is_pinned_and_mit() -> None:
    blob = VENDOR.read_bytes()
    assert hashlib.sha256(blob).hexdigest() == ANIME_SHA256
    head = blob[:400].decode("utf-8")
    assert "Anime.js" in head and "@version v5.0.1" in head and "@license MIT" in head
    lic = LICENSE.read_text(encoding="utf-8")
    assert lic.startswith("The MIT License") and "Julian Garnier" in lic


def test_studio_loads_vendored_anime_without_cdn() -> None:
    for p in (ROOT / "docs/index.html", ROOT / "scripts/studio_template.html"):
        html = p.read_text(encoding="utf-8")
        srcs = re.findall(r"<script[^>]*\bsrc=\"([^\"]+)\"", html)
        assert srcs == ["vendor/anime.min.js"], f"{p.name} script sources: {srcs}"
        assert (p.parent / "vendor/anime.min.js").exists() or p.name == "studio_template.html"
        assert not re.search(r"(?:cdn\.jsdelivr|unpkg\.com|cdnjs|esm\.sh)", html)


def test_motion_respects_reduced_motion_and_off_switch() -> None:
    html = (ROOT / "docs/index.html").read_text(encoding="utf-8")
    assert "prefers-reduced-motion: reduce" in html
    assert 'qs.get("motion") === "off"' in html
    # The page must still render if the library is missing: motion is gated on window.anime.
    assert "window.anime || null" in html


def test_studio_fonts_are_vendored_woff2_with_ofl() -> None:
    fonts = ROOT / "docs/vendor/fonts"
    for p in (ROOT / "docs/index.html", ROOT / "scripts/studio_template.html"):
        html = p.read_text(encoding="utf-8")
        assert "fonts.googleapis.com" not in html and "fonts.gstatic.com" not in html
        urls = re.findall(r'url\("(vendor/fonts/[^"]+\.woff2)"\)', html)
        assert len(urls) == 4, f"{p.name} font sources: {urls}"
        for u in urls:
            blob = (ROOT / "docs" / u).read_bytes()
            assert blob[:4] == b"wOF2", f"{u} is not a woff2 file"
    for fam in ("instrumentsans", "instrumentserif", "jetbrainsmono"):
        assert "SIL OPEN FONT LICENSE" in (fonts / f"OFL-{fam}.txt").read_text(encoding="utf-8").upper()
