"""The configuration file: one YAML file holding every setting.

`load_config` reads the file and the environment, and either returns a `Config`
with defaults and interest colours filled in, or raises `ConfigError` listing
every problem at once. Secrets stay in the environment: a model names the
variable holding its key, and the key itself is never read here.
"""

import os
import re
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Annotated, Any, Literal, get_args
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml
from pydantic import AfterValidator, Field, TypeAdapter, ValidationError, field_validator
from pydantic_core import ErrorDetails, InitErrorDetails, PydanticCustomError

from newspaper.models import Model, Pastel, Url

PASTELS: tuple[Pastel, ...] = get_args(Pastel)

Name = Annotated[str, Field(min_length=1)]


def _source_id(value: str) -> str:
    if not re.fullmatch(r"[a-z][a-z0-9_]*", value):
        raise PydanticCustomError(
            "source_id", "source id must be snake_case: a lowercase letter, then lowercase letters, digits or _"
        )
    return value


SourceId = Annotated[str, AfterValidator(_source_id)]


def _validation_error(errors: list[InitErrorDetails]) -> ValidationError:
    return ValidationError.from_exception_data("Config", errors)


class Schedule(Model):
    ready_time: str = Field(description="When the edition should be ready, as HH:MM.")
    timezone: str
    lead_minutes: int = Field(default=20, ge=1)
    settle_hours: int = Field(default=24, ge=0)

    @field_validator("ready_time", mode="before")
    @classmethod
    def is_hh_mm(cls, value: Any) -> Any:
        if not isinstance(value, str) or not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", value):
            raise PydanticCustomError("ready_time", 'must be a quoted 24-hour time "HH:MM", for example "07:00"')
        return value

    @field_validator("timezone")
    @classmethod
    def is_known_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise PydanticCustomError("timezone", "unknown timezone '{timezone}'", {"timezone": value}) from None
        return value


class Ranking(Model):
    min_relevance: int = Field(default=5, ge=0, le=10)
    max_stories: int = Field(default=30, ge=1)


class InterestEntry(Model):
    """An interest as written in the file, where `color` is optional."""

    name: Name
    description: str | None = None
    color: Pastel | None = None


class InterestConfig(Model):
    """An interest after loading, with its colour assigned."""

    name: Name
    description: str | None
    color: Pastel


_INTEREST_ENTRIES = TypeAdapter(list[InterestEntry])


class Source(Model):
    name: Name = Field(description="Display name, unique across sources.")
    command: list[Name] = Field(min_length=1, description="argv that starts the source's MCP server.")
    enabled: bool = True
    min_popularity: int = Field(default=0, ge=0)
    env: list[Name] = Field(default=[], description="Environment variables passed to the server.")


class ModelSettings(Model):
    base_url: Url
    model: Name
    api_key_env: Name | None = Field(default=None, description="The variable holding the key; null for local runtimes.")
    timeout_seconds: int = Field(default=120, gt=0)


class Models(Model):
    summary: ModelSettings
    editor: ModelSettings


class Retries(Model):
    source_attempts: int = Field(default=3, ge=1)
    model_attempts: int = Field(default=3, ge=1)
    run_retries: int = Field(default=2, ge=0)
    run_delay_minutes: int = Field(default=5, ge=0)


class Theme(Model):
    default: Literal["system", "light", "dark"] = "system"


class Config(Model):
    schedule: Schedule
    ranking: Ranking = Field(default_factory=Ranking)
    interests: list[InterestConfig] = Field(min_length=1)
    exclusions: list[str] = []
    sources: dict[SourceId, Source] = Field(min_length=1)
    models: Models
    retries: Retries = Field(default_factory=Retries)
    theme: Theme = Field(default_factory=Theme)

    @field_validator("interests", mode="before")
    @classmethod
    def resolve_interests(cls, value: Any) -> Any:
        entries = _INTEREST_ENTRIES.validate_python(value)
        first: dict[str, str] = {}
        errors: list[InitErrorDetails] = []
        for n, entry in enumerate(entries):
            key = entry.name.casefold()
            if key in first:
                errors.append({
                    "type": PydanticCustomError("duplicate", "duplicate of '{other}'", {"other": first[key]}),
                    "loc": (n, "name"),
                    "input": entry.name,
                })
            first.setdefault(key, entry.name)
        if errors:
            raise _validation_error(errors)
        colors = assign_colors([e.color for e in entries])
        return [e.model_dump() | {"color": c} for e, c in zip(entries, colors)]

    @field_validator("sources")
    @classmethod
    def sources_are_usable(cls, value: dict[str, Source]) -> dict[str, Source]:
        first: dict[str, str] = {}
        errors: list[InitErrorDetails] = []
        for source_id, source in value.items():
            if source.name in first:
                errors.append({
                    "type": PydanticCustomError("duplicate", "same name as source '{other}'", {"other": first[source.name]}),
                    "loc": (source_id, "name"),
                    "input": source.name,
                })
            first.setdefault(source.name, source_id)
        if not any(s.enabled for s in value.values()):
            errors.append({
                "type": PydanticCustomError("no_enabled_source", "at least one source must be enabled"),
                "loc": (),
                "input": None,
            })
        if errors:
            raise _validation_error(errors)
        return value


class ConfigError(Exception):
    """The configuration can't be used. `messages` holds one line per problem."""

    def __init__(self, messages: list[str]) -> None:
        super().__init__("\n".join(messages))
        self.messages = messages


def assign_colors(colors: list[Pastel | None]) -> list[Pastel]:
    """Keep the colours given and fill each gap with the least-used pastel, ties going to the earliest in PASTELS.

    Explicit colours count from the start, so a pastel chosen further down the
    list isn't handed out to an earlier interest while others are still free.
    """
    counts = Counter(c for c in colors if c is not None)
    resolved: list[Pastel] = []
    for color in colors:
        if color is None:
            color = min(PASTELS, key=lambda p: counts[p])
            counts[color] += 1
        resolved.append(color)
    return resolved


def error_path(loc: Iterable[int | str]) -> str:
    """`('interests', 2, 'name')` becomes `interests[2].name`."""
    path = ""
    for part in loc:
        if isinstance(part, int):
            path += f"[{part}]"
        elif part != "[key]":  # pydantic marks an invalid dict key this way; the key itself is the path
            path += f".{part}" if path else part
    return path


_MESSAGES = {"missing": "required", "extra_forbidden": "unknown setting"}


def format_errors(file_name: str, errors: Iterable[ErrorDetails]) -> list[str]:
    """One `<file>: <path>: <message>` line per pydantic error. Inputs are never echoed, since they may be secrets."""
    lines = []
    for error in errors:
        message = _MESSAGES.get(error["type"], error["msg"])
        if error["type"] == "extra_forbidden" and error["loc"][-1] == "api_key":
            message += "; put the key in an environment variable and name it in api_key_env"
        lines.append(f"{file_name}: {error_path(error['loc']) or '(top level)'}: {message[0].lower()}{message[1:]}")
    return lines


def _unset_key_variables(file_name: str, data: dict[Any, Any]) -> list[str]:
    models = data.get("models")
    if not isinstance(models, dict):
        return []
    lines = []
    for role in Models.model_fields:
        settings = models.get(role)
        if not isinstance(settings, dict) or not isinstance(var := settings.get("api_key_env"), str) or not var:
            continue
        if var not in os.environ:
            lines.append(f"{file_name}: models.{role}.api_key_env: environment variable {var} is not set")
        elif not os.environ[var]:
            lines.append(f"{file_name}: models.{role}.api_key_env: environment variable {var} is empty")
    return lines


def load_config(path: Path) -> Config:
    """Read and validate the configuration file, checking that every model's key variable is set."""
    name = path.name
    try:
        text = path.read_text()
    except FileNotFoundError:
        raise ConfigError([f"{name}: file not found"]) from None
    except OSError as e:
        raise ConfigError([f"{name}: cannot read the file: {e.strerror}"]) from None

    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as e:
        # Only the problem and its position, never the offending text, which may hold a secret.
        mark = getattr(e, "problem_mark", None)
        where = f"line {mark.line + 1}: " if mark else ""
        raise ConfigError([f"{name}: {where}invalid YAML: {getattr(e, 'problem', None) or 'cannot parse'}"]) from None
    if not isinstance(data, dict):
        raise ConfigError([f"{name}: expected a mapping of settings at the top level"])

    messages: list[str] = []
    config = None
    try:
        config = Config.model_validate(data)
    except ValidationError as e:
        messages += format_errors(name, e.errors(include_url=False, include_input=False))
    messages += _unset_key_variables(name, data)
    if messages or config is None:
        raise ConfigError(messages)
    return config
