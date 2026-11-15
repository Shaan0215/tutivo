"""Phase 7: DESIGN.md §9 copy rules, checked on every template, email, message, and page.

This catches the mechanical rules (em dashes, banned words, vague buttons).
Tone and clarity still need a person reading the screens.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FILES = sorted(
    [
        *ROOT.glob("app/templates/**/*.html"),
        *ROOT.glob("app/**/*.py"),
        *ROOT.glob("content/**/*.md"),
        ROOT / "README.md",
    ]
)

BANNED = re.compile(
    r"\b(seamless(ly)?|empower\w*|unlock\w*|elevate\w*|supercharge\w*|revolutioni[sz]e\w*"
    r"|game-changer|next-level|cutting-edge|effortless\w*|magic\w*|journey\w*|leverage\w*"
    r"|robust|delightful|world-class|all-in-one)\b",
    re.I,
)
# Claims Tutivo must never make (DESIGN.md §9, TRUST_AND_SAFETY.md §7).
CLAIMS = re.compile(
    r"verified tutors?|vetted|background-checked|safe and secure|trusted by|loved by|#1\b", re.I
)
VAGUE = re.compile(
    r">\s*(Submit|Click here|OK, got it|Oops[^<]*|Something went wrong[^<]*)\s*<", re.I
)


def _rel(path: Path) -> str:
    return str(path.relative_to(ROOT))


@pytest.mark.parametrize("path", FILES, ids=_rel)
def test_copy_rules(path):
    text = path.read_text(encoding="utf-8")
    assert "—" not in text, "em dash: use a period, comma, colon, or parentheses"
    assert not re.search(r"[\U0001f300-\U0001faff\u2600-\u27bf]", text), "emoji"
    found = BANNED.search(text)
    assert found is None, f"banned word: {found.group(0)}"
    if _rel(path) != "tests/test_copy.py":
        claim = CLAIMS.search(text)
        # The legal pages say plainly that tutors are *not* checked.
        if claim and not path.match("content/legal/*.md"):
            pytest.fail(f"unsupported claim: {claim.group(0)}")
    vague = VAGUE.search(text)
    assert vague is None, f"vague button or error: {vague.group(0)}"
