"""Render an edition to static HTML.

    python -m newspaper.render fixtures/edition.json out/

writes out/<date>/index.html, out/index.html (the same edition at the site
root) and out/static/.
"""

import shutil
import sys
from pathlib import Path

from jinja2 import Environment, PackageLoader, StrictUndefined, select_autoescape

from newspaper import copy
from newspaper.models import Edition

STATIC_DIR = Path(__file__).parent / "static"

env = Environment(
    loader=PackageLoader("newspaper", "templates"),
    autoescape=select_autoescape(["html", "j2"]),
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
    keep_trailing_newline=True,
)
env.globals["copy"] = copy


def render_html(edition: Edition, base: str) -> str:
    """Render the edition page. `base` prefixes every URL: '../' on the
    dated page, '' at the site root."""
    tiered = [(story, copy.tier(story.content.relevance)) for story in edition.stories]
    return env.get_template("edition.html.j2").render(
        edition=edition,
        base=base,
        rows=[(rank, story, t) for rank, (story, t) in enumerate(tiered, 1) if t != "c"],
        cards=[(rank, story) for rank, (story, t) in enumerate(tiered, 1) if t == "c"],
    )


def render_edition(edition: Edition, out_dir: Path) -> None:
    dated = out_dir / edition.date.isoformat()
    dated.mkdir(parents=True, exist_ok=True)
    (dated / "index.html").write_text(render_html(edition, base="../"))
    (out_dir / "index.html").write_text(render_html(edition, base=""))
    shutil.copytree(
        STATIC_DIR, out_dir / "static", dirs_exist_ok=True, ignore=shutil.ignore_patterns("*.md")
    )


def main(argv: list[str]) -> None:
    if len(argv) != 2:
        sys.exit("usage: python -m newspaper.render EDITION_JSON OUT_DIR")
    edition = Edition.model_validate_json(Path(argv[0]).read_text())
    out_dir = Path(argv[1])
    render_edition(edition, out_dir)
    print(f"Rendered {edition.date} to {out_dir / edition.date.isoformat() / 'index.html'}")


if __name__ == "__main__":
    main(sys.argv[1:])
