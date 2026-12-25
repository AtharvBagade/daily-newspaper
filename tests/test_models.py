import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from newspaper.models import Edition, EditionsIndex, Story, StoryContent

FIXTURE = Path(__file__).parents[1] / "web/public/editions/2026-11-30.json"


def edition_data() -> dict[str, Any]:
    return json.loads(FIXTURE.read_text())


def story_data(**changes: Any) -> dict[str, Any]:
    return edition_data()["stories"][0] | changes


def content_data(**changes: Any) -> dict[str, Any]:
    return {k: v for k, v in story_data().items() if k in StoryContent.model_fields} | changes


def test_story_content_is_the_llm_written_part():
    assert set(StoryContent.model_fields) == {
        "title", "summary", "tags", "relevance", "relevance_reason", "matched_interest",
    }
    StoryContent.model_validate(content_data())


@pytest.mark.parametrize(
    "changes",
    [
        {"title": "x" * 91},
        {"tags": ["one", "two"]},
        {"tags": ["a", "b", "c", "d", "e", "f", "g"]},
        {"tags": ["llm", "llm", "gpu"]},
        {"tags": ["LLM", "gpu", "kv-cache"]},
        {"tags": ["kv_cache", "gpu", "llm"]},
        {"tags": ["-gpu", "llm", "kv"]},
        {"relevance": 11},
        {"relevance": -1},
        {"matched_interest": ""},
    ],
)
def test_story_content_rejects(changes):
    with pytest.raises(ValidationError):
        StoryContent.model_validate(content_data(**changes))


def test_story_content_accepts_a_90_character_title():
    StoryContent.model_validate(content_data(title="x" * 90))


@pytest.mark.parametrize(
    "changes",
    [
        {"url": None},
        {"link_kind": "discussion"},
        {"stars_gained": 10},
        {"discussions": []},
        {"image": {"url": "not a url", "alt": "x"}},
        {"grounding": "summary"},
        {"surprise": True},
    ],
)
def test_story_rejects(changes):
    with pytest.raises(ValidationError):
        Story.model_validate(story_data(**changes))


def test_story_without_a_link_is_a_discussion():
    Story.model_validate(story_data(url=None, link_kind="discussion"))


def test_repository_may_have_stars_and_no_discussions():
    Story.model_validate(story_data(link_kind="repository", stars_gained=0, discussions=[]))


def edition_with(**changes: Any) -> dict[str, Any]:
    return edition_data() | changes


def test_edition_fixture_is_valid():
    edition = Edition.model_validate(edition_data())
    assert [s.rank for s in edition.stories] == list(range(1, 9))


@pytest.mark.parametrize(
    "mutate",
    [
        lambda e: e.update(failed_sources=[{"name": "Reddit", "attempts": 3}]),
        lambda e: e.update(failed_sources=[{"name": s, "attempts": 3} for s in e["sources"]]),
        lambda e: e.update(lean=["Rust"]),
        lambda e: e.update(lean=["LLM internals", "Go and systems", "Databases"]),
        lambda e: e["interests"].append({"name": "Databases", "color": "rose"}),
        lambda e: e["interests"].append({"name": "Rust", "color": "brown"}),
        lambda e: e["stories"][0].update(rank=2),
        lambda e: e["stories"][0].update(matched_interest="Rust"),
        lambda e: e["stories"][-1].update(relevance=3),
        lambda e: e["stories"][1].update(relevance=10, rank=2) or e["stories"][0].update(relevance=9),
        lambda e: e["stories"][0]["discussions"].append(
            {"source": "Lobsters", "url": "https://lobste.rs/s/x", "comments": 1, "points": 1}
        ),
        lambda e: e.update(ready_at="2026-11-30T07:00:00"),
        lambda e: e.update(schema_version=2),
    ],
)
def test_edition_rejects(mutate):
    data = edition_data()
    mutate(data)
    with pytest.raises(ValidationError):
        Edition.model_validate(data)


def test_edition_serializes_to_the_json_it_was_read_from():
    data = edition_data()
    assert Edition.model_validate(data).model_dump(mode="json") == data


def index_data(**changes: Any) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "ready_time": "07:00",
        "editions": [{"date": "2026-11-30", "story_count": 8}, {"date": "2026-11-28", "story_count": 3}],
    } | changes


def test_editions_index_accepts_no_editions():
    EditionsIndex.model_validate(index_data(editions=[]))


@pytest.mark.parametrize(
    "changes",
    [
        {"editions": [{"date": "2026-11-28", "story_count": 3}, {"date": "2026-11-30", "story_count": 8}]},
        {"editions": [{"date": "2026-11-30", "story_count": 8}, {"date": "2026-11-30", "story_count": 8}]},
        {"ready_time": "7:00"},
        {"ready_time": "24:00"},
    ],
)
def test_editions_index_rejects(changes):
    with pytest.raises(ValidationError):
        EditionsIndex.model_validate(index_data(**changes))
