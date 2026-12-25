"""The JSON the pipeline writes for the reader app.

These models are the source of truth for the edition format. They are exported
as JSON Schema into `schema/` (see `newspaper.schema`), and the reader app's
TypeScript types are generated from those files.
"""

from datetime import date
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

SCHEMA_VERSION = 1

Pastel = Literal["lavender", "mint", "blue", "apricot", "cyan", "coral", "rose", "acid"]
Grounding = Literal["article", "readme", "discussion_only"]
LinkKind = Literal["post", "paper", "postmortem", "repository", "discussion"]

Url = Annotated[str, Field(pattern=r"^https?://\S+$")]
Tag = Annotated[str, Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")]
Count = Annotated[int, Field(ge=0)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class StoryContent(Model):
    """The part of a story the summary pass writes. Its JSON Schema is that pass's output schema."""

    title: str = Field(min_length=1, max_length=90)
    summary: str = Field(min_length=1)
    tags: list[Tag] = Field(min_length=3, max_length=6)
    relevance: int = Field(ge=0, le=10)
    relevance_reason: str = Field(min_length=1)
    matched_interest: str = Field(min_length=1)

    @model_validator(mode="after")
    def tags_are_unique(self) -> Self:
        if len(set(self.tags)) != len(self.tags):
            raise ValueError("tags must not repeat")
        return self


class Image(Model):
    url: Url
    alt: str = Field(min_length=1)


class Discussion(Model):
    source: str = Field(min_length=1)
    url: Url
    comments: Count
    points: Count


class Story(StoryContent):
    """A published story: the summary pass's content plus the fields code sets."""

    rank: int = Field(ge=1)
    original_title: str = Field(min_length=1)
    grounding: Grounding
    url: Url | None
    link_kind: LinkKind
    image: Image | None
    stars_gained: Count | None
    discussions: list[Discussion]

    @model_validator(mode="after")
    def links_are_consistent(self) -> Self:
        if (self.url is None) != (self.link_kind == "discussion"):
            raise ValueError("link_kind is 'discussion' exactly when the story has no url")
        if self.stars_gained is not None and self.link_kind != "repository":
            raise ValueError("stars_gained is set only for repositories")
        if self.stars_gained is None and not self.discussions:
            raise ValueError("a story needs stars_gained or at least one discussion")
        return self


class Interest(Model):
    name: str = Field(min_length=1)
    color: Pastel


class FailedSource(Model):
    name: str = Field(min_length=1)
    attempts: int = Field(ge=1)


class Edition(Model):
    """One day's paper, written to `editions/<YYYY-MM-DD>.json`."""

    schema_version: Literal[1]
    date: date
    ready_at: AwareDatetime
    generated_at: AwareDatetime
    candidate_count: Count
    sources: list[str] = Field(min_length=1)
    failed_sources: list[FailedSource]
    interests: list[Interest]
    lean: list[str] = Field(max_length=2)
    min_relevance: int = Field(ge=0, le=10)
    stories: list[Story]

    @model_validator(mode="after")
    def parts_agree(self) -> Self:
        failed = {f.name for f in self.failed_sources}
        if not failed <= set(self.sources):
            raise ValueError("failed_sources must name sources from sources")
        if failed == set(self.sources):
            raise ValueError("an edition needs at least one source that responded")
        responding = set(self.sources) - failed

        names = [i.name for i in self.interests]
        if len(set(names)) != len(names):
            raise ValueError("interest names must be unique")
        if not set(self.lean) <= set(names):
            raise ValueError("lean must name interests from interests")

        for n, story in enumerate(self.stories, start=1):
            if story.rank != n:
                raise ValueError(f"story ranks must run 1, 2, 3… in order; found {story.rank} at position {n}")
            if story.matched_interest not in names:
                raise ValueError(f"story {n} matches {story.matched_interest!r}, which is not in interests")
            if story.relevance < self.min_relevance:
                raise ValueError(f"story {n} scores below min_relevance")
            if n > 1 and story.relevance > self.stories[n - 2].relevance:
                raise ValueError(f"story {n} scores higher than the story ranked above it")
            for d in story.discussions:
                if d.source not in responding:
                    raise ValueError(f"story {n} has a discussion on {d.source!r}, which did not respond")
        return self


class EditionEntry(Model):
    date: date
    story_count: Count


class EditionsIndex(Model):
    """Every published edition, newest first, written to `editions.json`."""

    schema_version: Literal[1]
    ready_time: str = Field(
        pattern=r"^([01]\d|2[0-3]):[0-5]\d$",
        description="The configured ready time as HH:MM, for the 'No editions yet' message.",
    )
    editions: list[EditionEntry]

    @model_validator(mode="after")
    def newest_first(self) -> Self:
        dates = [e.date for e in self.editions]
        if any(a <= b for a, b in zip(dates, dates[1:])):
            raise ValueError("editions must be listed newest first, one entry per date")
        return self
