from pathlib import Path
from typing import Any

import yaml


def write_spec(
    directory: Path,
    file_name: str,
    macro: str,
    case: str,
    *,
    rows: list[dict[str, Any]] | str | None = None,
    expect_format: str | None = None,
    fixture: str | None = None,
    error: str | None = None,
    warning: str | None = None,
    error_pattern: str | None = None,
    warning_pattern: str | None = None,
    arguments: dict[str, Any] | None = None,
    output: str | None = None,
    overrides: dict[str, Any] | None = None,
    setup: dict[str, Any] | None = None,
    query: str | None = None,
) -> Path:
    """Write a spec file with one macro and one case, from the parts of the case."""
    body: dict[str, Any] = {"name": case}
    if arguments is not None:
        body["given"] = {"arguments": arguments}
    if output is not None:
        body["output"] = output
    if overrides is not None:
        body["overrides"] = overrides
    if setup is not None:
        body["setup"] = {"relations": setup}
    expect: dict[str, Any] = {}
    if expect_format is not None:
        expect["format"] = expect_format
    if fixture is not None:
        expect["fixture"] = fixture
    if rows is not None:
        expect["rows"] = rows
    if error is not None:
        expect["error"] = {"message": error}
    if error_pattern is not None:
        expect["error"] = {"pattern": error_pattern}
    if warning is not None:
        expect["warning"] = {"message": warning}
    if warning_pattern is not None:
        expect["warning"] = {"pattern": warning_pattern}
    if query is not None:
        expect["query"] = query
    body["expect"] = expect

    spec = {"macros": [{"macro": macro, "cases": [body]}]}
    path = directory / file_name
    path.write_text(yaml.safe_dump(spec, sort_keys=False))
    return path
