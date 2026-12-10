import json
import typing
from pathlib import Path

from newspaper import schema
from newspaper.models import SCHEMA_VERSION, Edition, EditionsIndex

ROOT = Path(__file__).parents[1]
PUBLIC = ROOT / "web/public"


def test_schema_folder_matches_the_models():
    """Fails when the models changed but `python -m newspaper.schema` was not rerun."""
    folder = schema.version_dir(ROOT / "schema")
    for name, text in schema.schema_files().items():
        assert (folder / name).read_text() == text, (
            f"{folder / name} is out of date; run `uv run python -m newspaper.schema`"
        )


def test_schema_version_literal_matches_the_constant():
    for model in (Edition, EditionsIndex):
        assert typing.get_args(model.model_fields["schema_version"].annotation) == (SCHEMA_VERSION,)


def test_schema_files_carry_no_field_titles():
    edition = json.loads(schema.schema_files()["edition.json"])
    story = edition["$defs"]["Story"]
    assert story["title"] == "Story"
    assert "title" not in story["properties"]["url"]
    assert "title" in story["properties"]  # the field named title survives


def test_fixture_editions_validate():
    paths = sorted((PUBLIC / "editions").glob("*.json"))
    assert paths
    for path in paths:
        edition = Edition.model_validate_json(path.read_text())
        assert path.stem == edition.date.isoformat()


def test_fixture_index_lists_every_fixture_edition():
    index = EditionsIndex.model_validate_json((PUBLIC / "editions.json").read_text())
    listed = {e.date.isoformat(): e.story_count for e in index.editions}
    on_disk = {
        path.stem: len(Edition.model_validate_json(path.read_text()).stories)
        for path in (PUBLIC / "editions").glob("*.json")
    }
    assert listed == on_disk
