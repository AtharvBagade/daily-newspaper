import sqlite3
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest

from newspaper.models import FailedSource, StoryContent
from newspaper.storage import NewItem, RunNotes, Storage, StorageError

NOV_30 = date(2026, 11, 30)
DEC_1 = date(2026, 12, 1)
DEC_2 = date(2026, 12, 2)


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "data" / "newspaper.db"


@pytest.fixture
def storage(db_path: Path):
    with Storage.open(db_path) as s:
        yield s


def item(source_item_id: str = "1", **changes: Any) -> NewItem:
    return NewItem.model_validate(
        {
            "source_id": "hn",
            "source_item_id": source_item_id,
            "title": f"Story {source_item_id}",
            "url": f"https://example.com/{source_item_id}",
            "discussion_url": f"https://news.ycombinator.com/item?id={source_item_id}",
            "points": 100,
            "comments": 10,
            "created_at": datetime(2026, 11, 30, 8, tzinfo=UTC),
        }
        | changes
    )


def content(**changes: Any) -> StoryContent:
    return StoryContent.model_validate(
        {
            "title": "A factual title",
            "summary": "What happened.",
            "tags": ["llm", "gpu", "kv-cache"],
            "relevance": 7,
            "relevance_reason": "Matches an interest.",
            "matched_interest": "LLM inference",
        }
        | changes
    )


def count(storage: Storage, table: str) -> int:
    return storage._db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def counts(storage: Storage) -> dict[str, int]:
    return {t: count(storage, t) for t in ("stories", "items", "summaries", "editions")}


def run_edition(storage: Storage, day: date) -> None:
    """The steps one run takes, in order."""
    storage.start_run(day, attempt=1)
    a, b, c = storage.upsert_items(day, [item("1"), item("2"), item("3", url=None)])
    s1 = storage.attach_items("https://example.com/1", "https://example.com/1", [a, b])
    s2 = storage.attach_items("hn:3", None, [c])
    storage.save_summary(s1, day, content(), "article")
    storage.save_summary(s2, day, content(), "discussion_only")
    storage.mark_published(day, [s1, s2])
    storage.finish_run(day, "published")


# Opening


def test_open_creates_the_file_and_tables(db_path):
    with Storage.open(db_path):
        pass
    assert db_path.is_file()
    db = sqlite3.connect(db_path)
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert tables == {"stories", "items", "summaries", "editions"}
    assert db.execute("PRAGMA user_version").fetchone()[0] == 1
    assert db.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


def test_open_turns_on_foreign_keys(storage):
    assert storage._db.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_reopening_keeps_data(db_path):
    with Storage.open(db_path) as s:
        run_edition(s, DEC_1)
    with Storage.open(db_path) as s:
        assert counts(s) == {"stories": 2, "items": 3, "summaries": 2, "editions": 1}


def test_open_refuses_a_newer_database(db_path):
    db_path.parent.mkdir(parents=True)
    db = sqlite3.connect(db_path)
    db.execute("PRAGMA user_version = 2")
    db.close()
    with pytest.raises(StorageError, match="newer version"):
        Storage.open(db_path)


# Re-running a date does not duplicate rows


def test_upserting_the_same_items_twice_refreshes_them(storage):
    first = storage.upsert_items(DEC_1, [item("1", points=10, comments=1)])
    story_id = storage.attach_items("https://example.com/1", "https://example.com/1", first)
    second = storage.upsert_items(
        DEC_2,
        [item("1", title="Renamed", points=50, comments=9, created_at=datetime(2026, 12, 1, tzinfo=UTC))],
    )
    assert first == second
    assert count(storage, "items") == 1
    assert storage.items_for(DEC_2) == []
    [stored] = storage.items_for(DEC_1)
    assert (stored.title, stored.points, stored.comments) == ("Renamed", 50, 9)
    assert stored.created_at == datetime(2026, 11, 30, 8, tzinfo=UTC)
    assert stored.story_id == story_id


def test_attaching_to_the_same_key_twice_makes_one_story(storage):
    a, b = storage.upsert_items(DEC_1, [item("1"), item("2")])
    first = storage.attach_items("https://example.com/x", "https://example.com/x", [a])
    second = storage.attach_items("https://example.com/x", "https://example.com/x", [b])
    assert first == second
    assert count(storage, "stories") == 1
    assert {i.story_id for i in storage.items_for(DEC_1)} == {first}


def test_saving_a_summary_twice_keeps_one_row_per_date(storage):
    [a] = storage.upsert_items(DEC_1, [item("1")])
    story_id = storage.attach_items("https://example.com/1", "https://example.com/1", [a])
    storage.save_summary(story_id, DEC_1, content(relevance=3), "article")
    storage.save_summary(story_id, DEC_1, content(relevance=9), "readme")
    assert count(storage, "summaries") == 1
    stored = storage._db.execute("SELECT content, grounding FROM summaries").fetchone()
    assert StoryContent.model_validate_json(stored["content"]) == content(relevance=9)
    assert stored["grounding"] == "readme"

    storage.save_summary(story_id, DEC_2, content(), "article")
    assert count(storage, "summaries") == 2
    assert storage.summarized_story_ids(DEC_1) == {story_id}
    assert storage.summarized_story_ids(DEC_2) == {story_id}


def test_running_a_date_twice_gives_the_same_rows(storage):
    run_edition(storage, DEC_1)
    before = counts(storage)
    run_edition(storage, DEC_1)
    assert counts(storage) == before == {"stories": 2, "items": 3, "summaries": 2, "editions": 1}


def test_mark_published_replaces_the_previous_set(storage):
    ids = storage.upsert_items(DEC_1, [item("1"), item("2")])
    s1 = storage.attach_items("k1", None, ids[:1])
    s2 = storage.attach_items("k2", None, ids[1:])
    storage.mark_published(DEC_1, [s1])
    storage.mark_published(DEC_1, [s2])
    assert storage.published_before(DEC_2, ["k1", "k2"]) == {"k2"}


# Clearing a date


def test_reset_date_clears_only_that_date(storage):
    run_edition(storage, NOV_30)
    storage.upsert_items(DEC_1, [item("9")])
    [new] = storage.upsert_items(DEC_1, [item("10")])
    story = storage.attach_items("https://example.com/10", "https://example.com/10", [new])
    storage.save_summary(story, DEC_1, content(), "article")
    storage.mark_published(DEC_1, [story])

    storage.reset_date(DEC_1)

    assert storage.items_for(DEC_1) == []
    assert storage.summarized_story_ids(DEC_1) == set()
    assert storage.published_before(DEC_2, ["https://example.com/10"]) == set()
    assert counts(storage) == {"stories": 2, "items": 3, "summaries": 2, "editions": 1}
    assert len(storage.items_for(NOV_30)) == 3
    assert storage.published_before(DEC_2, ["https://example.com/1", "hn:3"]) == {"https://example.com/1", "hn:3"}


def test_reset_date_keeps_a_story_published_earlier_that_resurfaced(storage):
    run_edition(storage, NOV_30)
    [lobsters] = storage.upsert_items(DEC_1, [item("abc", source_id="lobsters")])
    story = storage.attach_items("https://example.com/1", "https://example.com/1", [lobsters])

    storage.reset_date(DEC_1)

    assert storage._db.execute("SELECT id FROM stories WHERE key = 'https://example.com/1'").fetchone()[0] == story
    assert storage.published_before(DEC_2, ["https://example.com/1"]) == {"https://example.com/1"}


def test_reset_date_removes_orphan_unpublished_stories(storage):
    [a] = storage.upsert_items(DEC_1, [item("1")])
    storage.attach_items("https://example.com/1", "https://example.com/1", [a])
    storage.reset_date(DEC_1)
    assert count(storage, "stories") == 0


# Repeats


def test_published_before_ignores_the_dates_own_edition(storage):
    run_edition(storage, DEC_1)
    keys = ["https://example.com/1", "hn:3", "https://unknown.example"]
    assert storage.published_before(DEC_1, keys) == set()
    assert storage.published_before(NOV_30, keys) == set()
    assert storage.published_before(DEC_2, keys) == {"https://example.com/1", "hn:3"}


# Foreign keys


def test_a_summary_for_a_missing_story_is_refused(storage):
    with pytest.raises(sqlite3.IntegrityError):
        storage.save_summary(999, DEC_1, content(), "article")
    assert count(storage, "summaries") == 0


def test_an_item_pointing_at_a_missing_story_is_refused(storage):
    storage.upsert_items(DEC_1, [item("1")])
    with pytest.raises(sqlite3.IntegrityError):
        storage._db.execute("UPDATE items SET story_id = 999")


# Edition runs


def test_run_lifecycle(storage):
    assert storage.run_for(DEC_1) is None
    assert storage.fetched_sources(DEC_1) == []

    storage.start_run(DEC_1, attempt=1)
    run = storage.run_for(DEC_1)
    assert (run.status, run.attempt, run.finished_at, run.published_at) == ("running", 1, None, None)
    assert run.notes == RunNotes()

    storage.finish_run(DEC_1, "failed")
    run = storage.run_for(DEC_1)
    assert run.status == "failed"
    assert run.finished_at is not None and run.published_at is None

    storage.start_run(DEC_1, attempt=2)
    run = storage.run_for(DEC_1)
    assert (run.status, run.attempt, run.finished_at) == ("running", 2, None)

    storage.finish_run(DEC_1, "published")
    run = storage.run_for(DEC_1)
    assert run.status == "published"
    assert run.started_at <= run.finished_at == run.published_at
    assert run.published_at.tzinfo is not None


def test_notes_round_trip_and_reset_on_start(storage):
    notes = RunNotes(
        fetched_sources=["hn"],
        failed_sources=[FailedSource(name="lobsters", attempts=3)],
        skipped_stories=["https://example.com/1"],
    )
    storage.start_run(DEC_1, attempt=1)
    storage.record_notes(DEC_1, notes)
    assert storage.run_for(DEC_1).notes == notes
    assert storage.fetched_sources(DEC_1) == ["hn"]
    assert storage.fetched_sources(DEC_2) == []

    storage.start_run(DEC_1, attempt=2)
    assert storage.run_for(DEC_1).notes == RunNotes()
