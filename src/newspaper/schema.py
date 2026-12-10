"""Export the edition models as JSON Schema.

    uv run python -m newspaper.schema

writes `schema/v<SCHEMA_VERSION>/`. The reader app generates its TypeScript
types from these files, and keeps the folders of earlier versions so it can
still render old editions.
"""

import json
import sys
from pathlib import Path

from pydantic import BaseModel

from newspaper.models import SCHEMA_VERSION, Edition, EditionsIndex

MODELS: dict[str, type[BaseModel]] = {
    "edition.json": Edition,
    "editions.json": EditionsIndex,
}


def _strip_property_titles(node: object) -> None:
    """Drop pydantic's per-field titles, which the type generator would turn
    into a named alias for every field. Model titles stay."""
    if isinstance(node, dict):
        for prop in node.get("properties", {}).values():
            prop.pop("title", None)
        for value in node.values():
            _strip_property_titles(value)
    elif isinstance(node, list):
        for value in node:
            _strip_property_titles(value)


def schema_files() -> dict[str, str]:
    """The current version's schema files, by file name."""
    files = {}
    for name, model in MODELS.items():
        schema = model.model_json_schema(mode="serialization")
        _strip_property_titles(schema)
        files[name] = json.dumps(schema, indent=2) + "\n"
    return files


def version_dir(root: Path) -> Path:
    return root / f"v{SCHEMA_VERSION}"


def write(root: Path) -> list[Path]:
    folder = version_dir(root)
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for name, text in schema_files().items():
        path = folder / name
        path.write_text(text)
        written.append(path)
    return written


if __name__ == "__main__":
    for path in write(Path(sys.argv[1] if len(sys.argv) > 1 else "schema")):
        print(path)
