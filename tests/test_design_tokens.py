"""The stylesheet's theme rules stay in step (DESIGN.md §2 and §6)."""

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "app/static/src/app.css").read_text()


def _block(selector: str) -> set[str]:
    start = CSS.index(selector)
    body = CSS[CSS.index("{", start) + 1 : CSS.index("}", start)]
    return set(re.findall(r"(--[\w-]+):", body))


def test_both_dark_themes_set_the_same_colors():
    """Dark can come from the person's choice or from System on a dark device.
    Both must change every color, or one of them shows light colors on black."""
    chosen = _block(':root[data-theme="dark"] {')
    system = _block(':root[data-theme="system"] {')
    assert chosen == system
    assert {"--band-ink", "--accent-fill", "--canvas"} <= chosen


def test_light_is_the_default():
    script = (Path(__file__).resolve().parents[1] / "app/static/js/theme.js").read_text()
    assert 'root.setAttribute("data-theme", "light")' in script


def test_reduced_motion_turns_off_page_transitions():
    reduced = CSS[CSS.index("@media (prefers-reduced-motion: reduce)") :]
    assert "navigation: none" in reduced
