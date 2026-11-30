"""Reader-facing sentences, built in code so each form can be tested directly."""

from collections import Counter
from datetime import date, time
from typing import Literal

from newspaper.models import Edition, Source, SourceItem, StoryCard

Tier = Literal["a", "b", "c"]

SOURCE_NAMES: dict[Source, str] = {
    "hacker_news": "Hacker News",
    "github": "GitHub",
    "lobsters": "Lobsters",
}

NUMBER_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]

DISCUSSION_ONLY_LABEL = "Open the original link"


def tier(relevance: int) -> Tier:
    """Tier A is 9–10, B is 7–8, and everything published below 7 is C."""
    if relevance >= 9:
        return "a"
    if relevance >= 7:
        return "b"
    return "c"


def number(n: int) -> str:
    """Numbers under 10 as words, larger ones as digits with thousands separators."""
    return NUMBER_WORDS[n] if 0 <= n < 10 else f"{n:,}"


def count(n: int, singular: str, plural: str | None = None) -> str:
    noun = singular if n == 1 else (plural or singular + "s")
    return f"{number(n)} {noun}"


def join(parts: list[str]) -> str:
    """'A', 'A and B', 'A, B, and C'."""
    if len(parts) <= 2:
        return " and ".join(parts)
    return ", ".join(parts[:-1]) + ", and " + parts[-1]


def sentence_case(text: str) -> str:
    return text[:1].upper() + text[1:]


def ready_time(t: time) -> str:
    """12-hour form: '7:00 am', '12:30 pm'."""
    hour = t.hour % 12 or 12
    meridiem = "am" if t.hour < 12 else "pm"
    return f"{hour}:{t.minute:02d} {meridiem}"


def date_heading(d: date) -> tuple[str, str]:
    """The h1's two lines: ('Monday,', '30 November')."""
    return f"{d:%A},", f"{d.day} {d:%B}"


def leading_interests(edition: Edition) -> list[str]:
    """The one or two interests the published stories match most often.

    Ties go to the order of edition.interests (profile weight, then profile
    order). The second interest is named only when its count is at least half
    of the first's.
    """
    counts = Counter(i for story in edition.stories for i in set(story.content.matched_interests))
    if not counts:
        return []
    position = {interest: n for n, interest in enumerate(edition.interests)}
    ranked = sorted(counts, key=lambda i: (-counts[i], position.get(i, len(position))))
    first = ranked[0]
    if len(ranked) > 1 and counts[ranked[1]] * 2 >= counts[first]:
        return [first, ranked[1]]
    return [first]


def responding_sources(edition: Edition) -> list[str]:
    return [SOURCE_NAMES[s] for s in edition.sources if s not in edition.failed_sources]


def editor_line(edition: Edition) -> str:
    sentences = []
    interests = leading_interests(edition)
    if interests:
        sentences.append(f"Today leans toward {join(interests)}.")
    stories = count(len(edition.stories), "story", "stories")
    posts = count(edition.items_considered, "post")
    sources = join(responding_sources(edition))
    sentences.append(
        sentence_case(f"{stories} from {posts} on {sources}, ready at {ready_time(edition.ready_time)}.")
    )
    return " ".join(sentences)


def failure_notice(edition: Edition) -> str | None:
    if not edition.failed_sources:
        return None
    failed = [SOURCE_NAMES[s] for s in edition.failed_sources]
    verb = "was" if len(failed) == 1 else "were"
    return (
        f"{join(failed)} {verb} unavailable today, "
        f"so this paper uses {join(responding_sources(edition))} only."
    )


def source_line(card: StoryCard) -> str:
    """'On Hacker News and Lobsters', 'On GitHub, 1,240 new stars today',
    or both: 'On GitHub, 1,240 new stars today, and on Hacker News'."""
    github = next((item for item in card.items if item.source == "github"), None)
    discussions = []
    for item in card.items:
        name = SOURCE_NAMES[item.source]
        if item.source != "github" and name not in discussions:
            discussions.append(name)
    if github is None:
        return f"On {join(discussions)}"
    stars = github.stars_today or 0
    line = f"On GitHub, {stars:,} new {'star' if stars == 1 else 'stars'} today"
    if discussions:
        line += f", and on {join(discussions)}"
    return line


def discussion_link_text(item: SourceItem) -> str:
    """'184 comments and 612 points on Hacker News'."""
    comments = item.comments or 0
    points = item.points or 0
    return (
        f"{comments:,} {'comment' if comments == 1 else 'comments'} and "
        f"{points:,} {'point' if points == 1 else 'points'} on {SOURCE_NAMES[item.source]}"
    )


def source_link_label(card: StoryCard) -> str:
    if card.grounding == "discussion_only":
        return DISCUSSION_ONLY_LABEL
    return card.content.source_link_label


def image_alt(card: StoryCard) -> str:
    return card.image_alt or f"Preview image for {card.content.title}"


def footer(edition: Edition) -> str:
    return (
        "The closer a story matches what you follow, the bigger it's set. "
        f"Stories scoring under {edition.min_relevance} were left out."
    )
