"""End-to-end tests: each runs the installed `newspaper` script in a subprocess, in a temporary directory."""

import re
import sqlite3
import subprocess
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
import yaml

from newspaper.models import StoryContent
from newspaper.storage import NewItem, Storage

NEWSPAPER = Path(sys.executable).parent / "newspaper"
NOV_30 = date(2026, 11, 30)

MINIMAL = """\
schedule:
  ready_time: "07:00"
  timezone: Asia/Kolkata
interests:
  - name: LLM internals
  - name: Databases
    color: mint
sources:
  hacker_news:
    name: Hacker News
    command: [newspaper-source-hn]
models:
  summary:
    base_url: http://localhost:11434/v1
    model: qwen3:14b
    api_key_env: null
  editor:
    base_url: http://localhost:11434/v1
    model: qwen3:14b
    api_key_env: null
"""


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    """Keep the developer's own settings out of the subprocess."""
    monkeypatch.delenv("NEWSPAPER_CONFIG", raising=False)
    monkeypatch.delenv("NEWSPAPER_DATA_DIR", raising=False)


def newspaper(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([NEWSPAPER, *args], cwd=cwd, capture_output=True, text=True, timeout=60)


def write_config(path: Path, text: str = MINIMAL) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def seed(db_path: Path, day: date) -> None:
    """Store an item, a story and a summary for `day`, as a run would."""
    key = f"https://example.com/{day.isoformat()}"
    with Storage.open(db_path) as storage:
        [item_id] = storage.upsert_items(
            day,
            [
                NewItem(
                    source_id="hacker_news",
                    source_item_id=day.isoformat(),
                    title="A story",
                    url=key,
                    discussion_url="https://news.ycombinator.com/item?id=1",
                    points=100,
                    comments=10,
                    created_at=datetime(2026, 11, 29, 8, tzinfo=UTC),
                )
            ],
        )
        story_id = storage.attach_items(key, key, [item_id])
        content = StoryContent(
            title="A factual title",
            summary="What happened.",
            tags=["llm", "gpu", "kv-cache"],
            relevance=7,
            relevance_reason="Matches an interest.",
            matched_interest="LLM internals",
        )
        storage.save_summary(story_id, day, content, "article")


def stored(db_path: Path, day: date) -> tuple[int, int]:
    """How many items and summaries are stored for `day`."""
    with Storage.open(db_path) as storage:
        return len(storage.items_for(day)), len(storage.summarized_story_ids(day))


# check-config


def test_check_config_prints_the_resolved_config(tmp_path):
    write_config(tmp_path / "config.yaml")
    result = newspaper(tmp_path, "check-config")
    assert result.returncode == 0, result.stderr
    printed = yaml.safe_load(result.stdout)
    assert printed["schedule"] == {"ready_time": "07:00", "timezone": "Asia/Kolkata", "lead_minutes": 20, "settle_hours": 24}
    assert printed["ranking"] == {"min_relevance": 5, "max_stories": 30}
    assert printed["retries"]["run_retries"] == 2
    assert printed["theme"] == {"default": "system"}
    assert printed["sources"]["hacker_news"]["enabled"] is True
    assert [i["color"] for i in printed["interests"]] == ["lavender", "mint"]


def test_check_config_accepts_the_example_file(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-sentinel-123")
    example = (Path(__file__).parents[1] / "config.example.yaml").read_text()
    write_config(tmp_path / "config.yaml", example)
    result = newspaper(tmp_path, "check-config")
    assert result.returncode == 0, result.stderr
    assert "sk-test-sentinel-123" not in result.stdout + result.stderr


def test_check_config_never_prints_a_secret(tmp_path, monkeypatch):
    monkeypatch.setenv("NEWSPAPER_TEST_EDITOR_KEY", "sk-test-sentinel-123")
    config = yaml.safe_load(MINIMAL)
    config["models"]["editor"]["api_key_env"] = "NEWSPAPER_TEST_EDITOR_KEY"
    write_config(tmp_path / "config.yaml", yaml.safe_dump(config))
    result = newspaper(tmp_path, "check-config")
    assert result.returncode == 0, result.stderr
    assert "NEWSPAPER_TEST_EDITOR_KEY" in result.stdout
    assert "sk-test-sentinel-123" not in result.stdout + result.stderr


def test_an_invalid_config_reports_every_error_and_exits_2(tmp_path, monkeypatch):
    monkeypatch.delenv("NEWSPAPER_TEST_MISSING_KEY", raising=False)
    config = yaml.safe_load(MINIMAL)
    config["schedule"]["timezone"] = "Asia/Kolkatta"
    config["ranking"] = {"min_relevance": 11}
    config["interests"][1]["color"] = "purple"
    config["sources"]["hacker_news"]["typo"] = True
    config["models"]["editor"]["api_key_env"] = "NEWSPAPER_TEST_MISSING_KEY"
    del config["models"]["summary"]["model"]
    write_config(tmp_path / "config.yaml", yaml.safe_dump(config))
    result = newspaper(tmp_path, "check-config")
    assert result.returncode == 2
    assert result.stdout == ""
    for path in (
        "schedule.timezone",
        "ranking.min_relevance",
        "interests[1].color",
        "sources.hacker_news.typo",
        "models.summary.model",
        "models.editor.api_key_env",
    ):
        assert f"config.yaml: {path}: " in result.stderr


def test_a_missing_config_file_exits_2(tmp_path):
    result = newspaper(tmp_path, "check-config")
    assert result.returncode == 2
    assert "config.yaml: file not found" in result.stderr


def test_an_invalid_config_stops_run_before_touching_the_database(tmp_path):
    write_config(tmp_path / "config.yaml", "schedule: {}\n")
    result = newspaper(tmp_path, "run", "--date", "2026-11-30")
    assert result.returncode == 2
    assert not (tmp_path / "data").exists()


# Choosing the config file and data directory


def test_config_yaml_in_the_working_directory_is_used_by_default(tmp_path):
    write_config(tmp_path / "config.yaml")
    assert newspaper(tmp_path, "check-config").returncode == 0


def test_newspaper_config_is_used_without_the_flag(tmp_path, monkeypatch):
    write_config(tmp_path / "settings" / "from-env.yaml")
    monkeypatch.setenv("NEWSPAPER_CONFIG", "settings/from-env.yaml")
    assert newspaper(tmp_path, "check-config").returncode == 0


def test_the_config_flag_beats_the_environment_variable(tmp_path, monkeypatch):
    write_config(tmp_path / "from-flag.yaml")
    monkeypatch.setenv("NEWSPAPER_CONFIG", str(tmp_path / "missing.yaml"))
    assert newspaper(tmp_path, "--config", "from-flag.yaml", "check-config").returncode == 0
    result = newspaper(tmp_path, "check-config")
    assert result.returncode == 2
    assert "missing.yaml: file not found" in result.stderr


def test_the_database_goes_in_data_by_default(tmp_path):
    write_config(tmp_path / "config.yaml")
    newspaper(tmp_path, "run", "--date", "2026-11-30")
    assert (tmp_path / "data" / "newspaper.db").is_file()


def test_newspaper_data_dir_is_used_without_the_flag(tmp_path, monkeypatch):
    write_config(tmp_path / "config.yaml")
    monkeypatch.setenv("NEWSPAPER_DATA_DIR", "from-env")
    newspaper(tmp_path, "run", "--date", "2026-11-30")
    assert (tmp_path / "from-env" / "newspaper.db").is_file()
    assert not (tmp_path / "data").exists()


def test_the_data_dir_flag_beats_the_environment_variable(tmp_path, monkeypatch):
    write_config(tmp_path / "config.yaml")
    monkeypatch.setenv("NEWSPAPER_DATA_DIR", "from-env")
    newspaper(tmp_path, "--data-dir", "from-flag", "run", "--date", "2026-11-30")
    assert (tmp_path / "from-flag" / "newspaper.db").is_file()
    assert not (tmp_path / "from-env").exists()
    assert not (tmp_path / "data").exists()


# run


def test_run_fails_until_the_pipeline_exists(tmp_path):
    write_config(tmp_path / "config.yaml")
    result = newspaper(tmp_path, "run", "--date", "2026-11-30")
    assert result.returncode == 1
    assert "2026-11-30" in result.stderr
    assert "pipeline not implemented yet" in result.stderr
    assert (tmp_path / "data" / "newspaper.db").is_file()


def test_a_fresh_run_clears_the_date(tmp_path):
    write_config(tmp_path / "config.yaml")
    db_path = tmp_path / "data" / "newspaper.db"
    seed(db_path, NOV_30)
    seed(db_path, NOV_30 - timedelta(days=1))
    result = newspaper(tmp_path, "run", "--date", "2026-11-30")
    assert result.returncode == 1
    assert "fresh" in result.stderr
    assert stored(db_path, NOV_30) == (0, 0)
    assert stored(db_path, NOV_30 - timedelta(days=1)) == (1, 1)


def test_reuse_keeps_the_dates_work(tmp_path):
    write_config(tmp_path / "config.yaml")
    db_path = tmp_path / "data" / "newspaper.db"
    seed(db_path, NOV_30)
    result = newspaper(tmp_path, "run", "--date", "2026-11-30", "--reuse")
    assert result.returncode == 1
    assert "reusing" in result.stderr
    assert stored(db_path, NOV_30) == (1, 1)


def test_run_without_a_date_uses_the_next_ready_time(tmp_path):
    write_config(tmp_path / "config.yaml")
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    result = newspaper(tmp_path, "run")
    assert result.returncode == 1
    [logged] = re.findall(r"edition (\d{4}-\d{2}-\d{2})", result.stderr)
    # Today before 07:00, tomorrow from then on; midnight passing during the run also gives tomorrow.
    assert date.fromisoformat(logged) in {today, today + timedelta(days=1)}


def test_a_database_from_a_newer_version_exits_1(tmp_path):
    write_config(tmp_path / "config.yaml")
    db_path = tmp_path / "data" / "newspaper.db"
    Storage.open(db_path).close()
    with sqlite3.connect(db_path) as db:
        db.execute("PRAGMA user_version = 99")
    result = newspaper(tmp_path, "run", "--date", "2026-11-30")
    assert result.returncode == 1
    assert "newer version" in result.stderr


# Arguments


def test_an_invalid_date_exits_2(tmp_path):
    write_config(tmp_path / "config.yaml")
    result = newspaper(tmp_path, "run", "--date", "not-a-date")
    assert result.returncode == 2
    assert "--date" in result.stderr


def test_no_command_exits_2(tmp_path):
    result = newspaper(tmp_path)
    assert result.returncode == 2
    assert "usage: newspaper" in result.stderr
