from datetime import date, time
from pathlib import Path

import pytest

from newspaper import copy
from newspaper.models import Edition, SourceItem

FIXTURE = Path(__file__).parent.parent / "fixtures" / "edition.json"


@pytest.fixture
def edition() -> Edition:
    return Edition.model_validate_json(FIXTURE.read_text())


def with_interests(edition: Edition, *matched: list[str]) -> Edition:
    """The fixture edition with one story per entry, matching those interests."""
    template = edition.stories[0]
    stories = [
        template.model_copy(update={"content": template.content.model_copy(update={"matched_interests": m})})
        for m in matched
    ]
    return edition.model_copy(update={"stories": stories})


@pytest.mark.parametrize(
    "relevance, tier",
    [(10, "a"), (9, "a"), (8, "b"), (7, "b"), (6, "c"), (5, "c"), (4, "c"), (0, "c")],
)
def test_tier(relevance, tier):
    assert copy.tier(relevance) == tier


@pytest.mark.parametrize("n, text", [(0, "zero"), (1, "one"), (9, "nine"), (10, "10"), (1240, "1,240")])
def test_number(n, text):
    assert copy.number(n) == text


@pytest.mark.parametrize(
    "parts, text",
    [(["A"], "A"), (["A", "B"], "A and B"), (["A", "B", "C"], "A, B, and C")],
)
def test_join(parts, text):
    assert copy.join(parts) == text


@pytest.mark.parametrize(
    "t, text",
    [(time(7, 0), "7:00 am"), (time(0, 15), "12:15 am"), (time(12, 0), "12:00 pm"), (time(18, 30), "6:30 pm")],
)
def test_ready_time(t, text):
    assert copy.ready_time(t) == text


def test_date_heading():
    assert copy.date_heading(date(2026, 11, 30)) == ("Monday,", "30 November")


class TestLeadingInterests:
    def test_second_named_when_at_least_half_of_first(self, edition):
        e = with_interests(edition, ["Go"], ["Go"], ["databases"])
        assert copy.leading_interests(e) == ["Go", "databases"]

    def test_only_first_named_when_second_under_half(self, edition):
        e = with_interests(edition, ["Go"], ["Go"], ["Go"], ["databases"])
        assert copy.leading_interests(e) == ["Go"]

    def test_only_one_interest_matched(self, edition):
        e = with_interests(edition, ["Go"], ["Go"])
        assert copy.leading_interests(e) == ["Go"]

    def test_ties_go_to_profile_order(self, edition):
        # Profile order: LLM internals, Go, systems programming, databases, developer tools.
        e = with_interests(edition, ["databases"], ["Go"], ["systems programming"])
        assert copy.leading_interests(e) == ["Go", "systems programming"]

    def test_interest_counted_once_per_story(self, edition):
        e = with_interests(edition, ["Go", "Go"], ["databases"])
        assert copy.leading_interests(e) == ["Go", "databases"]

    def test_nothing_matched(self, edition):
        assert copy.leading_interests(with_interests(edition, [], [])) == []


class TestEditorLine:
    def test_fixture(self, edition):
        assert copy.editor_line(edition) == (
            "Today leans toward Go and systems programming. "
            "Eight stories from 412 posts on Hacker News and GitHub, ready at 7:00 am."
        )

    def test_singular_and_no_matches(self, edition):
        e = with_interests(edition, []).model_copy(update={"items_considered": 1, "failed_sources": []})
        assert copy.editor_line(e) == (
            "One story from one post on Hacker News, GitHub, and Lobsters, ready at 7:00 am."
        )


class TestFailureNotice:
    def test_none_when_nothing_failed(self, edition):
        assert copy.failure_notice(edition.model_copy(update={"failed_sources": []})) is None

    def test_one_failed(self, edition):
        assert copy.failure_notice(edition) == (
            "Lobsters was unavailable today, so this paper uses Hacker News and GitHub only."
        )

    def test_two_failed(self, edition):
        e = edition.model_copy(update={"failed_sources": ["github", "lobsters"]})
        assert copy.failure_notice(e) == (
            "GitHub and Lobsters were unavailable today, so this paper uses Hacker News only."
        )


def hn(**kw):
    return SourceItem(source="hacker_news", url="https://x", discussion_url="https://hn", points=612, comments=184, **kw)


def lobsters():
    return SourceItem(source="lobsters", url="https://x", discussion_url="https://lob", points=5, comments=2)


def github(stars):
    return SourceItem(source="github", url="https://github.com/a/b", stars_today=stars)


@pytest.mark.parametrize(
    "items, text",
    [
        ([hn()], "On Hacker News"),
        ([hn(), lobsters()], "On Hacker News and Lobsters"),
        ([github(1240)], "On GitHub, 1,240 new stars today"),
        ([github(1)], "On GitHub, 1 new star today"),
        ([github(1240), hn()], "On GitHub, 1,240 new stars today, and on Hacker News"),
        ([hn(), github(3), lobsters()], "On GitHub, 3 new stars today, and on Hacker News and Lobsters"),
    ],
)
def test_source_line(edition, items, text):
    card = edition.stories[0].model_copy(update={"items": items})
    assert copy.source_line(card) == text


def test_discussion_link_text():
    assert copy.discussion_link_text(hn()) == "184 comments and 612 points on Hacker News"
    one = SourceItem(source="lobsters", url="https://x", discussion_url="https://l", points=1, comments=1)
    assert copy.discussion_link_text(one) == "1 comment and 1 point on Lobsters"


def test_source_link_label_overridden_when_discussion_only(edition):
    card = edition.stories[0]
    assert copy.source_link_label(card) == "Read the post"
    assert copy.source_link_label(card.model_copy(update={"grounding": "discussion_only"})) == (
        "Open the original link"
    )


def test_image_alt_falls_back_to_title(edition):
    card = edition.stories[1]
    assert card.image_alt is None
    assert copy.image_alt(card) == f"Preview image for {card.content.title}"
