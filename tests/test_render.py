import re
from pathlib import Path

import pytest

from newspaper.models import Edition
from newspaper.render import STATIC_DIR, render_edition, render_html

FIXTURE = Path(__file__).parent.parent / "fixtures" / "edition.json"
CSS = (STATIC_DIR / "css" / "edition.css").read_text()


@pytest.fixture
def edition() -> Edition:
    return Edition.model_validate_json(FIXTURE.read_text())


@pytest.mark.parametrize("theme", ["system", "light", "dark"])
@pytest.mark.parametrize("base", ["../", ""], ids=["dated", "root"])
def test_snapshot(edition, theme, base, snapshot):
    assert render_html(edition.model_copy(update={"theme": theme}), base) == snapshot


@pytest.mark.parametrize(
    "theme, attribute",
    [("system", "<html lang=\"en\">"), ("light", 'data-theme="light"'), ("dark", 'data-theme="dark"')],
)
def test_theme_attribute(edition, theme, attribute):
    html = render_html(edition.model_copy(update={"theme": theme}), "")
    assert attribute in html
    if theme == "system":
        assert "data-theme" not in html


def test_render_writes_dated_page_root_copy_and_static(edition, tmp_path):
    render_edition(edition, tmp_path)
    dated = (tmp_path / "2026-11-30" / "index.html").read_text()
    root = (tmp_path / "index.html").read_text()
    assert 'href="../static/css/edition.css"' in dated
    assert 'href="../2026-11-29/"' in dated
    assert 'href="static/css/edition.css"' in root
    assert 'href="2026-11-29/"' in root
    assert (tmp_path / "static" / "css" / "edition.css").exists()
    assert not list((tmp_path / "static").rglob("*.md"))


def test_stories_are_one_ranked_list_without_sections(edition):
    html = render_html(edition, "")
    assert html.count("<ol") == 1
    assert "<section" not in html
    assert re.findall(r'<li class="story-\w+ tier-(\w)" value="(\d+)"', html) == [
        ("a", "1"), ("a", "2"), ("b", "3"), ("b", "4"), ("c", "5"), ("c", "6"), ("c", "7"), ("c", "8"),
    ]


def test_only_rank_one_uses_lead_headline(edition):
    assert render_html(edition, "").count("headline-lead") == 1


def test_yesterday_link_omitted_on_first_edition(edition):
    html = render_html(edition.model_copy(update={"previous_date": None}), "")
    assert "Yesterday's paper" not in html


def test_notice_only_when_a_source_failed(edition):
    assert 'role="status"' in render_html(edition, "")
    assert 'role="status"' not in render_html(edition.model_copy(update={"failed_sources": []}), "")


def test_no_image_area_without_an_image(edition):
    html = render_html(edition, "")
    with_image = sum(1 for s in edition.stories if s.image_url)
    assert html.count("<img") == with_image


def test_discussion_only_story_shows_note_and_overrides_label(edition):
    html = render_html(edition, "")
    assert html.count("this summary comes from the comments") == 1
    assert ">Open the original link</a>" in html
    assert ">Read the paper</a>" not in html


def test_github_item_has_no_discussion_link(edition):
    html = render_html(edition, "")
    assert "on GitHub</a>" not in html
    assert ">View the repository</a>" in html


# Contrast (Requirement 18.4): computed from the token values in the stylesheet.

def tokens(block_selector: str) -> dict[str, str]:
    start = CSS.index(block_selector)
    body = CSS[CSS.index("{", start) + 1 : CSS.index("}", start)]
    return dict(re.findall(r"(--[\w-]+):\s*(#[0-9A-Fa-f]{6})", body))


def luminance(hex_colour: str) -> float:
    channels = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(a: str, b: str) -> float:
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


LIGHT = tokens(":root {")
DARK = tokens(':root[data-theme="dark"] {')

# --accent is only used at 24px and larger, so it needs 3:1; everything else is text at 4.5:1.
REQUIRED = {
    "--ink": 4.5, "--body": 4.5, "--note": 4.5, "--muted": 4.5, "--link": 4.5,
    "--link-hover": 4.5, "--accent": 3.0, "--accent-text": 4.5, "--warning-text": 4.5,
}


@pytest.mark.parametrize("theme", [LIGHT, DARK], ids=["light", "dark"])
@pytest.mark.parametrize("token", REQUIRED)
def test_token_contrast_against_background(theme, token):
    assert contrast(theme[token], theme["--bg"]) >= REQUIRED[token]


@pytest.mark.parametrize("theme", [LIGHT, DARK], ids=["light", "dark"])
def test_tag_text_contrast_on_surface(theme):
    assert contrast(theme["--body"], theme["--surface"]) >= 4.5


def test_system_dark_tokens_match_forced_dark():
    assert tokens(':root:not([data-theme="light"]) {') == DARK
