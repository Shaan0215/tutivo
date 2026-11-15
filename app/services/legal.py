"""Legal and info pages, written as Markdown files in content/legal/ (TRUST_AND_SAFETY.md §5.3).

Each file starts with a small header:

    ---
    title: Privacy Policy
    version: 1
    effective: 2026-11-15
    status: draft
    ---

Words in braces, such as {operator_name}, are filled in from the settings, so
the operator's name and support address live in one place. The files are part
of the code (nobody can edit them on the site), and raw HTML in them is turned
off anyway.
"""

import re
from dataclasses import dataclass
from pathlib import Path

from flask import current_app
from markdown_it import MarkdownIt
from markupsafe import Markup, escape

CONTENT_DIR = Path(__file__).resolve().parents[2] / "content" / "legal"

# URL path -> file name. The footer and the tests use this list.
PAGES = {
    "privacy": "privacy",
    "terms": "terms",
    "refunds": "refunds",
    "cookies": "cookies",
    "guidelines": "community-guidelines",
    "accessibility": "accessibility",
    "about": "about",
    "contact": "contact",
}

_markdown = MarkdownIt("commonmark", {"html": False}).enable("table")
# Inside links, Markdown writes the braces as %7B and %7D.
_TOKEN = re.compile(r"(?:\{|%7B)([a-z_]+)(?:\}|%7D)")


def _status(slug: str, status: str) -> str:
    """ "draft" shows a note on the page. Only the operator moves a page to "approved"."""
    if status not in ("draft", "approved"):
        raise ValueError(f"{slug}: status must be draft or approved, not {status!r}.")
    return status


@dataclass(frozen=True)
class LegalPage:
    slug: str
    title: str
    version: str
    effective: str
    is_draft: bool
    body: str  # Markdown, before the settings are filled in


def _parse(slug: str, text: str) -> LegalPage:
    match = re.match(r"\A---\n(.*?)\n---\n(.*)\Z", text, re.S)
    if not match:
        raise ValueError(f"{slug}: the file must start with a --- header ---.")
    header = dict(line.split(":", 1) for line in match.group(1).splitlines() if ":" in line)
    header = {key.strip(): value.strip() for key, value in header.items()}
    for key in ("title", "version", "effective"):
        if not header.get(key):
            raise ValueError(f"{slug}: the header needs a {key}.")
    return LegalPage(
        slug=slug,
        title=header["title"],
        version=header["version"],
        effective=header["effective"],
        is_draft=_status(slug, header.get("status", "draft")) == "draft",
        body=match.group(2),
    )


def load(slug: str) -> LegalPage:
    if slug not in PAGES:
        raise KeyError(slug)
    path = CONTENT_DIR / f"{PAGES[slug]}.md"
    return _parse(slug, path.read_text(encoding="utf-8"))


def values() -> dict[str, str]:
    """What the braces are filled with. Missing settings show as a visible gap."""
    config = current_app.config
    return {
        "app_name": config["APP_NAME"],
        "operator_name": config["OPERATOR_NAME"] or "[operator name]",
        "operator_state": config["OPERATOR_STATE"] or "[state]",
        "support_email": config["SUPPORT_EMAIL"] or "[support email]",
    }


def render(page: LegalPage) -> Markup:
    html = _markdown.render(page.body)
    filled = values()

    def fill(match: re.Match) -> str:
        name = match.group(1)
        if name not in filled:
            raise KeyError(f"{page.slug}: unknown setting {{{name}}}.")
        return str(escape(filled[name]))

    html = _TOKEN.sub(fill, html)
    return Markup(_TABLE.sub(_wrap_table, html))


_TABLE = re.compile(r"<table>.*?</table>", re.S)
_HEADER_CELL = re.compile(r"<th[^>]*>(.*?)</th>", re.S)


def _wrap_table(match: re.Match) -> str:
    """Wide tables scroll sideways on phones, so a keyboard user must be able
    to reach them too. Each one is named after its columns, so a screen reader
    can tell two tables on the same page apart."""
    table = match.group(0)
    columns = [re.sub(r"<[^>]+>", "", cell) for cell in _HEADER_CELL.findall(table)]
    label = escape("Table: " + ", ".join(columns))

    # On phones each row becomes a small card, with the column name above each
    # value (the CSS shows data-label). Rows are numbered cell by cell.
    def label_row(row: re.Match) -> str:
        cells = iter(columns)
        return re.sub(
            r"<td([^>]*)>",
            lambda cell: f'<td{cell.group(1)} data-label="{escape(next(cells, ""))}">',
            row.group(0),
        )

    table = re.sub(r"<tr>.*?</tr>", label_row, table, flags=re.S)
    return (
        f'<div class="table-scroll" tabindex="0" role="region" aria-label="{label}">{table}</div>'
    )
