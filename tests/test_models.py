from pathlib import Path

import pytest
from pydantic import ValidationError

from newspaper.models import Edition, SourceItem, StoryContent

FIXTURE = Path(__file__).parent.parent / "fixtures" / "edition.json"


def content(**overrides):
    fields = dict(
        title="A factual title",
        summary="Two sentences. About a thing.",
        tags=["go", "testing", "developer-tools"],
        relevance=7,
        relevance_reason="You follow Go.",
        matched_interests=["Go"],
        source_link_label="Read the post",
    )
    return StoryContent(**{**fields, **overrides})


def test_fixture_is_a_valid_edition():
    edition = Edition.model_validate_json(FIXTURE.read_text())
    assert len(edition.stories) == 8


def test_title_over_90_characters_is_rejected():
    content(title="x" * 90)
    with pytest.raises(ValidationError):
        content(title="x" * 91)


@pytest.mark.parametrize("tags", [["a", "b"], ["a", "b", "c", "d", "e", "f", "g"]])
def test_tag_count_outside_3_to_6_is_rejected(tags):
    with pytest.raises(ValidationError):
        content(tags=tags)


@pytest.mark.parametrize(
    "tag, cleaned",
    [
        ("Go", "go"),
        ("LLM Inference", "llm-inference"),
        ("dev_tools", "dev-tools"),
        (" llm--inference ", "llm-inference"),
        ("-rust-", "rust"),
        ("C++", "c++"),
        ("C#", "c#"),
        (".NET", ".net"),
        ("Node.js", "node.js"),
        ("Modern C++", "modern-c++"),
    ],
)
def test_tags_are_cleaned(tag, cleaned):
    assert content(tags=["databases", "testing", tag]).tags == ["databases", "testing", cleaned]


def test_tags_that_clean_to_the_same_tag_are_merged():
    assert content(tags=["Go", "go", "testing", "dev tools"]).tags == ["go", "testing", "dev-tools"]


@pytest.mark.parametrize("tag", ["--", "++", "#"])
def test_tag_with_no_letters_or_digits_is_rejected(tag):
    with pytest.raises(ValidationError):
        content(tags=["go", "testing", tag])


def test_merging_below_3_tags_is_rejected():
    with pytest.raises(ValidationError):
        content(tags=["Go", "go", "testing"])


@pytest.mark.parametrize("relevance", [-1, 11])
def test_relevance_outside_0_to_10_is_rejected(relevance):
    with pytest.raises(ValidationError):
        content(relevance=relevance)


def test_github_item_needs_stars_today():
    with pytest.raises(ValidationError):
        SourceItem(source="github", url="https://github.com/a/b")


def test_discussion_item_needs_points_and_comments():
    with pytest.raises(ValidationError):
        SourceItem(source="hacker_news", url="https://x", discussion_url="https://y", points=1)


def test_failed_source_must_be_enabled():
    data = Edition.model_validate_json(FIXTURE.read_text()).model_dump()
    data["sources"] = ["hacker_news"]
    data["failed_sources"] = ["lobsters"]
    with pytest.raises(ValidationError):
        Edition.model_validate(data)
