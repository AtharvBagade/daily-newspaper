"""Models the renderer consumes. The pipeline fills these in later tasks."""

import re
from datetime import date, time
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Source = Literal["hacker_news", "github", "lobsters"]
Grounding = Literal["article", "readme", "discussion_only"]
Theme = Literal["system", "light", "dark"]

# Letters, digits and the symbols that carry meaning in names like C++, C#, .NET and Node.js.
TAG_WORD = re.compile(r"[a-z0-9+#.]+")
HAS_LETTER_OR_DIGIT = re.compile(r"[a-z0-9]")


def clean_tag(tag: str) -> str:
    """Lowercase the tag and join its words with hyphens.

    'LLM Inference', 'llm_inference' and ' llm--inference ' all become 'llm-inference';
    'C++' becomes 'c++'.
    """
    return "-".join(TAG_WORD.findall(tag.lower()))


class StoryContent(BaseModel):
    """The LLM-written part of a story card; the summary pass's output schema."""

    title: str = Field(min_length=1, max_length=90)
    summary: str = Field(min_length=1)
    tags: list[str] = Field(min_length=3, max_length=6)
    relevance: int = Field(ge=0, le=10)
    relevance_reason: str = Field(min_length=1)
    matched_interests: list[str]
    source_link_label: str = Field(min_length=1, max_length=40)

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, tags: list[str]) -> list[str]:
        """Clean each tag and drop duplicates that cleaning creates. Reject a tag with
        no letters or digits, or a list left with fewer than 3 tags."""
        cleaned: list[str] = []
        for tag in tags:
            tag_clean = clean_tag(tag)
            if not HAS_LETTER_OR_DIGIT.search(tag_clean):
                raise ValueError(f"tag {tag!r} has no letters or digits")
            if tag_clean not in cleaned:
                cleaned.append(tag_clean)
        if len(cleaned) < 3:
            raise ValueError(f"tags {tags!r} leave fewer than 3 distinct tags after cleaning")
        return cleaned


class SourceItem(BaseModel):
    """One item on one source, as shown on a story."""

    source: Source
    url: str
    discussion_url: str | None = None
    points: int | None = None
    comments: int | None = None
    stars_today: int | None = None

    @model_validator(mode="after")
    def check_popularity_fields(self) -> "SourceItem":
        if self.source == "github":
            if self.stars_today is None:
                raise ValueError("a GitHub item needs stars_today")
        elif self.discussion_url is None or self.points is None or self.comments is None:
            raise ValueError(f"a {self.source} item needs discussion_url, points and comments")
        return self


class StoryCard(BaseModel):
    """One story in an edition: LLM-written content plus code-set fields."""

    id: str
    content: StoryContent
    original_title: str
    grounding: Grounding
    image_url: str | None = None
    image_alt: str | None = None
    link_url: str
    items: list[SourceItem] = Field(min_length=1)
    popularity: int = Field(ge=0)


class Edition(BaseModel):
    """The newspaper for one date."""

    date: date
    ready_time: time
    timezone: str
    stories: list[StoryCard]
    items_considered: int = Field(ge=0)
    sources: list[Source] = Field(min_length=1)
    failed_sources: list[Source] = []
    interests: list[str]
    min_relevance: int = Field(ge=0, le=10)
    previous_date: date | None = None
    theme: Theme = "system"

    @model_validator(mode="after")
    def failed_sources_are_enabled(self) -> "Edition":
        unknown = set(self.failed_sources) - set(self.sources)
        if unknown:
            raise ValueError(f"failed sources not in sources: {sorted(unknown)}")
        return self
