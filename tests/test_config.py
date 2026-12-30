from pathlib import Path

import pytest
import yaml

from newspaper.config import (
    PASTELS,
    ConfigError,
    ModelSettings,
    assign_colors,
    error_path,
    format_errors,
    load_config,
)

EXAMPLE = Path(__file__).parents[1] / "config.example.yaml"

MINIMAL = """\
schedule:
  ready_time: "07:00"
  timezone: Asia/Kolkata
interests:
  - name: LLM internals
sources:
  hacker_news:
    name: Hacker News
    command: [newspaper-source-hn]
models:
  summary:
    base_url: http://localhost:11434/v1
    model: qwen3:14b
  editor:
    base_url: http://localhost:11434/v1
    model: qwen3:14b
"""


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "config.yaml"
    path.write_text(text)
    return path


def write_data(tmp_path: Path, data: dict) -> Path:
    return write(tmp_path, yaml.safe_dump(data, sort_keys=False))


def minimal(**changes) -> dict:
    return yaml.safe_load(MINIMAL) | changes


def errors_for(path: Path) -> list[str]:
    with pytest.raises(ConfigError) as caught:
        load_config(path)
    return caught.value.messages


# Loading real files


def test_example_loads(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    config = load_config(EXAMPLE)
    assert list(config.sources) == ["hacker_news", "github", "lobsters"]
    assert config.sources["github"].env == ["GITHUB_TOKEN"]
    assert config.models.summary.api_key_env is None
    assert config.models.editor.api_key_env == "OPENAI_API_KEY"
    assert [i.color for i in config.interests] == ["lavender", "mint", "lavender", "blue"]


def test_example_needs_the_editor_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert errors_for(EXAMPLE) == [
        "config.example.yaml: models.editor.api_key_env: environment variable OPENAI_API_KEY is not set"
    ]


def test_an_empty_key_variable_counts_as_missing(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    assert errors_for(EXAMPLE) == [
        "config.example.yaml: models.editor.api_key_env: environment variable OPENAI_API_KEY is empty"
    ]


def test_minimal_config_gets_every_default(tmp_path):
    config = load_config(write(tmp_path, MINIMAL))
    assert config.schedule.model_dump() == {
        "ready_time": "07:00", "timezone": "Asia/Kolkata", "lead_minutes": 20, "settle_hours": 24,
    }
    assert config.ranking.model_dump() == {"min_relevance": 5, "max_stories": 30}
    assert config.interests[0].model_dump() == {"name": "LLM internals", "description": None, "color": "lavender"}
    assert config.exclusions == []
    assert config.sources["hacker_news"].model_dump() == {
        "name": "Hacker News", "command": ["newspaper-source-hn"], "enabled": True, "min_popularity": 0, "env": [],
    }
    assert config.models.summary.api_key_env is None
    assert config.models.summary.timeout_seconds == 120
    assert config.retries.model_dump() == {
        "source_attempts": 3, "model_attempts": 3, "run_retries": 2, "run_delay_minutes": 5,
    }
    assert config.theme.default == "system"


def test_config_never_holds_a_key(tmp_path, monkeypatch):
    monkeypatch.setenv("SENTINEL_KEY", "sk-sentinel-value")
    data = minimal()
    data["models"]["editor"]["api_key_env"] = "SENTINEL_KEY"
    config = load_config(write_data(tmp_path, data))
    assert "sk-sentinel-value" not in config.model_dump_json()
    assert "api_key" not in ModelSettings.model_fields


# Missing and invalid settings


def test_missing_ready_time(tmp_path):
    data = minimal()
    del data["schedule"]["ready_time"]
    assert errors_for(write_data(tmp_path, data)) == ["config.yaml: schedule.ready_time: required"]


def test_missing_summary_model(tmp_path):
    data = minimal()
    del data["models"]["summary"]["model"]
    assert errors_for(write_data(tmp_path, data)) == ["config.yaml: models.summary.model: required"]


def test_missing_interests(tmp_path):
    data = minimal()
    del data["interests"]
    assert errors_for(write_data(tmp_path, data)) == ["config.yaml: interests: required"]


def test_empty_interests(tmp_path):
    assert errors_for(write_data(tmp_path, minimal(interests=[]))) == [
        "config.yaml: interests: list should have at least 1 item after validation, not 0"
    ]


def test_unknown_timezone(tmp_path):
    data = minimal()
    data["schedule"]["timezone"] = "Asia/Kolkatta"
    assert errors_for(write_data(tmp_path, data)) == [
        "config.yaml: schedule.timezone: unknown timezone 'Asia/Kolkatta'"
    ]


@pytest.mark.parametrize("ready_time", ["7am", "7:00", "24:00", "07:60", 420])
def test_ready_time_must_be_hh_mm(tmp_path, ready_time):
    data = minimal()
    data["schedule"]["ready_time"] = ready_time
    assert errors_for(write_data(tmp_path, data)) == [
        'config.yaml: schedule.ready_time: must be a quoted 24-hour time "HH:MM", for example "07:00"'
    ]


@pytest.mark.parametrize(
    "section, setting, value, path",
    [
        ("ranking", "min_relevance", 11, "ranking.min_relevance"),
        ("ranking", "min_relevance", -1, "ranking.min_relevance"),
        ("ranking", "max_stories", 0, "ranking.max_stories"),
        ("schedule", "lead_minutes", 0, "schedule.lead_minutes"),
        ("schedule", "settle_hours", -1, "schedule.settle_hours"),
        ("retries", "source_attempts", 0, "retries.source_attempts"),
        ("retries", "run_retries", -1, "retries.run_retries"),
        ("theme", "default", "sepia", "theme.default"),
    ],
)
def test_out_of_range_values_are_named(tmp_path, section, setting, value, path):
    data = minimal()
    data.setdefault(section, {})[setting] = value
    [error] = errors_for(write_data(tmp_path, data))
    assert error.startswith(f"config.yaml: {path}: ")


def test_unknown_pastel(tmp_path):
    data = minimal(interests=[{"name": "LLM internals", "color": "teal"}])
    [error] = errors_for(write_data(tmp_path, data))
    assert error.startswith("config.yaml: interests[0].color: input should be 'lavender', 'mint'")


def test_unknown_key_is_a_typo(tmp_path):
    data = minimal(ranking={"max_storeis": 10})
    assert errors_for(write_data(tmp_path, data)) == ["config.yaml: ranking.max_storeis: unknown setting"]


def test_pasted_api_key_is_rejected_without_echoing_it(tmp_path):
    data = minimal()
    data["models"]["editor"]["api_key"] = "sk-pasted-secret"
    errors = errors_for(write_data(tmp_path, data))
    assert errors == [
        "config.yaml: models.editor.api_key: unknown setting; "
        "put the key in an environment variable and name it in api_key_env"
    ]
    with pytest.raises(ConfigError) as caught:
        load_config(tmp_path / "config.yaml")
    assert "sk-pasted-secret" not in str(caught.value)
    assert caught.value.__cause__ is None and caught.value.__context__ is None


def test_needs_an_enabled_source(tmp_path):
    data = minimal()
    data["sources"]["hacker_news"]["enabled"] = False
    assert errors_for(write_data(tmp_path, data)) == ["config.yaml: sources: at least one source must be enabled"]


def test_interest_names_are_unique_ignoring_case(tmp_path):
    data = minimal(interests=[{"name": "LLM internals"}, {"name": "Go and systems"}, {"name": "go AND systems"}])
    assert errors_for(write_data(tmp_path, data)) == [
        "config.yaml: interests[2].name: duplicate of 'Go and systems'"
    ]


def test_source_names_are_unique(tmp_path):
    data = minimal()
    data["sources"]["hn_mirror"] = {"name": "Hacker News", "command": ["other"]}
    assert errors_for(write_data(tmp_path, data)) == [
        "config.yaml: sources.hn_mirror.name: same name as source 'hacker_news'"
    ]


@pytest.mark.parametrize("source_id", ["HackerNews", "hacker-news", "1hn", "_hn"])
def test_source_ids_are_snake_case(tmp_path, source_id):
    data = minimal()
    data["sources"][source_id] = {"name": "Other", "command": ["other"]}
    [error] = errors_for(write_data(tmp_path, data))
    assert error.startswith(f"config.yaml: sources.{source_id}: source id must be snake_case")


@pytest.mark.parametrize("command", [[], [""]])
def test_source_command_must_not_be_empty(tmp_path, command):
    data = minimal()
    data["sources"]["hacker_news"]["command"] = command
    [error] = errors_for(write_data(tmp_path, data))
    assert error.startswith("config.yaml: sources.hacker_news.command")


def test_every_problem_is_reported_at_once(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    data = minimal(ranking={"min_relevance": 11, "max_storeis": 10})
    data["schedule"]["timezone"] = "Asia/Kolkatta"
    del data["models"]["summary"]["model"]
    data["models"]["editor"]["api_key_env"] = "OPENAI_API_KEY"
    data["interests"].append({"name": "Rust", "color": "teal"})
    paths = [error.split(": ")[1] for error in errors_for(write_data(tmp_path, data))]
    assert sorted(paths) == sorted([
        "schedule.timezone",
        "ranking.min_relevance",
        "ranking.max_storeis",
        "interests[1].color",
        "models.summary.model",
        "models.editor.api_key_env",
    ])


def test_missing_file(tmp_path):
    assert errors_for(tmp_path / "config.yaml") == ["config.yaml: file not found"]


def test_invalid_yaml(tmp_path):
    errors = errors_for(write(tmp_path, "schedule:\n  ready_time: [07:00\n"))
    assert len(errors) == 1
    assert errors[0].startswith("config.yaml: line ") and "invalid YAML" in errors[0]


def test_invalid_yaml_does_not_echo_the_file(tmp_path):
    [error] = errors_for(write(tmp_path, "models:\n  editor:\n    api_key: sk-secret: oops\n"))
    assert "sk-secret" not in error


@pytest.mark.parametrize("text", ["", "- a list\n", "just text\n"])
def test_top_level_must_be_a_mapping(tmp_path, text):
    assert errors_for(write(tmp_path, text)) == ["config.yaml: expected a mapping of settings at the top level"]


# Colour assignment


def test_explicit_colours_are_kept():
    assert assign_colors(["coral", "acid", "coral"]) == ["coral", "acid", "coral"]


def test_unset_colours_take_the_least_used_pastel_in_order():
    assert assign_colors([None, None, None]) == ["lavender", "mint", "blue"]
    assert assign_colors(["lavender", None, "mint", None]) == ["lavender", "blue", "mint", "apricot"]


def test_colours_chosen_later_in_the_list_are_not_handed_out_first():
    assert assign_colors([None, "lavender"]) == ["mint", "lavender"]


def test_colours_wrap_once_every_pastel_is_used():
    assert assign_colors([None] * 10) == [*PASTELS, "lavender", "mint"]


def test_least_used_counts_explicit_repeats():
    colors = assign_colors(["lavender", "lavender", *[None] * 8])
    assert colors[2:] == ["mint", "blue", "apricot", "cyan", "coral", "rose", "acid", "mint"]


# Error formatting


@pytest.mark.parametrize(
    "loc, path",
    [
        (("schedule", "timezone"), "schedule.timezone"),
        (("interests", 2, "name"), "interests[2].name"),
        (("sources", "Bad-Id", "[key]"), "sources.Bad-Id"),
        (("sources", "hn", "command", 0), "sources.hn.command[0]"),
        ((), ""),
    ],
)
def test_error_path(loc, path):
    assert error_path(loc) == path


def test_format_errors_never_shows_the_input():
    errors = [
        {"type": "extra_forbidden", "loc": ("models", "editor", "api_key"), "msg": "Extra inputs are not permitted",
         "input": "sk-secret"},
        {"type": "missing", "loc": ("schedule", "ready_time"), "msg": "Field required", "input": {}},
        {"type": "less_than_equal", "loc": ("ranking", "min_relevance"), "msg": "Input should be less than or equal to 10",
         "input": 11},
        {"type": "model_type", "loc": (), "msg": "Input should be a valid dictionary", "input": []},
    ]
    assert format_errors("c.yaml", errors) == [
        "c.yaml: models.editor.api_key: unknown setting; put the key in an environment variable and name it in api_key_env",
        "c.yaml: schedule.ready_time: required",
        "c.yaml: ranking.min_relevance: input should be less than or equal to 10",
        "c.yaml: (top level): input should be a valid dictionary",
    ]
