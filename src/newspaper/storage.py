"""The SQLite database that carries a run's work between steps and retries.

See Storage in `specs/design.md` for the tables and the rules they follow. Every
public method is one transaction. Timestamps are UTC ISO 8601 text; edition dates
are `YYYY-MM-DD`.
"""

import json
import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Literal, Self

from pydantic import AwareDatetime, Field

from newspaper.models import Count, FailedSource, Grounding, Model, StoryContent, Url

SCHEMA_VERSION = 1

Status = Literal["running", "published", "failed"]

SCHEMA = """
CREATE TABLE stories (
    id INTEGER PRIMARY KEY,
    key TEXT NOT NULL UNIQUE,
    url TEXT,
    published_in TEXT
);
CREATE TABLE items (
    id INTEGER PRIMARY KEY,
    source_id TEXT NOT NULL,
    source_item_id TEXT NOT NULL,
    date TEXT NOT NULL,
    story_id INTEGER REFERENCES stories(id),
    title TEXT NOT NULL,
    url TEXT,
    discussion_url TEXT NOT NULL,
    points INTEGER NOT NULL,
    comments INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    UNIQUE(source_id, source_item_id)
);
CREATE TABLE summaries (
    story_id INTEGER NOT NULL REFERENCES stories(id),
    date TEXT NOT NULL,
    content TEXT NOT NULL,
    grounding TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY(story_id, date)
);
CREATE TABLE editions (
    date TEXT PRIMARY KEY,
    status TEXT NOT NULL CHECK(status IN ('running', 'published', 'failed')),
    attempt INTEGER NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    published_at TEXT,
    notes TEXT NOT NULL
);
"""


class StorageError(Exception):
    """The database file cannot be used by this version."""


# Stand-in until task 4 defines the shared `Item` model, which replaces it.
class NewItem(Model):
    """An item as a source returns it."""

    source_id: str = Field(min_length=1)
    source_item_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    url: Url | None
    discussion_url: Url
    points: Count
    comments: Count
    created_at: AwareDatetime


class StoredItem(NewItem):
    id: int
    date: date
    story_id: int | None
    fetched_at: AwareDatetime


class RunNotes(Model):
    """What a run recorded about itself, kept as JSON on its `editions` row."""

    fetched_sources: list[str] = []
    failed_sources: list[FailedSource] = []
    skipped_stories: list[str] = []


class Run(Model):
    """The latest run for an edition date."""

    date: date
    status: Status
    attempt: int = Field(ge=1)
    started_at: AwareDatetime
    finished_at: AwareDatetime | None
    published_at: AwareDatetime | None
    notes: RunNotes


def _now() -> str:
    return datetime.now(UTC).isoformat()


class Storage:
    def __init__(self, db: sqlite3.Connection) -> None:
        self._db = db

    @classmethod
    def open(cls, path: Path) -> Self:
        """Open the database at `path`, creating the file and its tables if needed."""
        path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(path, isolation_level=None)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("PRAGMA journal_mode = WAL")
            storage = cls(db)
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                with storage._transaction():
                    for statement in SCHEMA.split(";"):
                        if statement.strip():
                            db.execute(statement)
                    db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            elif version > SCHEMA_VERSION:
                raise StorageError(
                    f"{path}: database was created by a newer version (schema {version}, this version reads {SCHEMA_VERSION})"
                )
        except BaseException:
            db.close()
            raise
        return storage

    def close(self) -> None:
        self._db.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        self._db.execute("BEGIN")
        try:
            yield self._db
        except BaseException:
            self._db.execute("ROLLBACK")
            raise
        self._db.execute("COMMIT")

    def upsert_items(self, day: date, items: Iterable[NewItem]) -> list[int]:
        """Store fetched items, refreshing ones seen before. Returns their ids in order."""
        fetched_at = _now()
        with self._transaction() as db:
            return [
                db.execute(
                    """
                    INSERT INTO items (source_id, source_item_id, date, title, url, discussion_url,
                                       points, comments, created_at, fetched_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT (source_id, source_item_id) DO UPDATE SET
                        title = excluded.title, points = excluded.points,
                        comments = excluded.comments, fetched_at = excluded.fetched_at
                    RETURNING id
                    """,
                    (
                        item.source_id, item.source_item_id, day.isoformat(), item.title, item.url,
                        item.discussion_url, item.points, item.comments,
                        item.created_at.astimezone(UTC).isoformat(), fetched_at,
                    ),
                ).fetchone()[0]
                for item in items
            ]

    def attach_items(self, key: str, url: str | None, item_ids: Iterable[int]) -> int:
        """Attach items to the story with this key, creating it if new. Returns the story id."""
        with self._transaction() as db:
            db.execute("INSERT INTO stories (key, url) VALUES (?, ?) ON CONFLICT (key) DO NOTHING", (key, url))
            story_id = db.execute("SELECT id FROM stories WHERE key = ?", (key,)).fetchone()[0]
            db.execute(
                "UPDATE items SET story_id = ? WHERE id IN (SELECT value FROM json_each(?))",
                (story_id, json.dumps(list(item_ids))),
            )
            return story_id

    def save_summary(self, story_id: int, day: date, content: StoryContent, grounding: Grounding) -> None:
        """Store a story's summary for a date, replacing an earlier one."""
        with self._transaction() as db:
            db.execute(
                """
                INSERT INTO summaries (story_id, date, content, grounding, created_at) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (story_id, date) DO UPDATE SET
                    content = excluded.content, grounding = excluded.grounding, created_at = excluded.created_at
                """,
                (story_id, day.isoformat(), content.model_dump_json(), grounding, _now()),
            )

    def mark_published(self, day: date, story_ids: Iterable[int]) -> None:
        """Make these stories, and only these, the ones published in the edition for `day`."""
        with self._transaction() as db:
            db.execute("UPDATE stories SET published_in = NULL WHERE published_in = ?", (day.isoformat(),))
            db.execute(
                "UPDATE stories SET published_in = ? WHERE id IN (SELECT value FROM json_each(?))",
                (day.isoformat(), json.dumps(list(story_ids))),
            )

    def start_run(self, day: date, attempt: int) -> None:
        """Record that a run for `day` started, replacing the previous run's row."""
        with self._transaction() as db:
            db.execute(
                """
                INSERT INTO editions (date, status, attempt, started_at, finished_at, published_at, notes)
                VALUES (?, 'running', ?, ?, NULL, NULL, ?)
                ON CONFLICT (date) DO UPDATE SET
                    status = 'running', attempt = excluded.attempt, started_at = excluded.started_at,
                    finished_at = NULL, published_at = NULL, notes = excluded.notes
                """,
                (day.isoformat(), attempt, _now(), RunNotes().model_dump_json()),
            )

    def record_notes(self, day: date, notes: RunNotes) -> None:
        """Replace the notes of the run for `day`."""
        with self._transaction() as db:
            db.execute("UPDATE editions SET notes = ? WHERE date = ?", (notes.model_dump_json(), day.isoformat()))

    def finish_run(self, day: date, status: Literal["published", "failed"]) -> None:
        """Record how the run for `day` ended."""
        now = _now()
        with self._transaction() as db:
            db.execute(
                "UPDATE editions SET status = ?, finished_at = ?, published_at = ? WHERE date = ?",
                (status, now, now if status == "published" else None, day.isoformat()),
            )

    def reset_date(self, day: date) -> None:
        """Clear a date's summaries, publication marks and items for a fresh run."""
        d = day.isoformat()
        with self._transaction() as db:
            db.execute("DELETE FROM summaries WHERE date = ?", (d,))
            db.execute("UPDATE stories SET published_in = NULL WHERE published_in = ?", (d,))
            db.execute("DELETE FROM items WHERE date = ?", (d,))
            # A story still summarized for another date is kept, or that summary would dangle.
            db.execute(
                """
                DELETE FROM stories WHERE published_in IS NULL
                    AND id NOT IN (SELECT story_id FROM items WHERE story_id IS NOT NULL)
                    AND id NOT IN (SELECT story_id FROM summaries)
                """
            )

    def run_for(self, day: date) -> Run | None:
        row = self._db.execute("SELECT * FROM editions WHERE date = ?", (day.isoformat(),)).fetchone()
        if row is None:
            return None
        return Run.model_validate(dict(row) | {"notes": json.loads(row["notes"])})

    def fetched_sources(self, day: date) -> list[str]:
        """The sources the run for `day` has already fetched."""
        run = self.run_for(day)
        return run.notes.fetched_sources if run else []

    def items_for(self, day: date) -> list[StoredItem]:
        rows = self._db.execute("SELECT * FROM items WHERE date = ? ORDER BY id", (day.isoformat(),))
        return [StoredItem.model_validate(dict(row)) for row in rows]

    def summarized_story_ids(self, day: date) -> set[int]:
        rows = self._db.execute("SELECT story_id FROM summaries WHERE date = ?", (day.isoformat(),))
        return {row[0] for row in rows}

    def published_before(self, day: date, keys: Iterable[str]) -> set[str]:
        """The keys whose story appeared in an edition before `day`."""
        rows = self._db.execute(
            "SELECT key FROM stories WHERE published_in < ? AND key IN (SELECT value FROM json_each(?))",
            (day.isoformat(), json.dumps(list(keys))),
        )
        return {row[0] for row in rows}
