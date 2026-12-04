from collections.abc import Collection
from dataclasses import replace
from fnmatch import fnmatchcase

from dbt_macro_test.spec.spec import Case, SpecFile

TAG_PREFIX = "tag:"


def case_id(macro: str, case: str) -> str:
    return f"{macro}::{case}"


def _matches(patterns: Collection[str], macro: str, case: Case) -> bool:
    """`tag:NAME` is compared with the tags of the case (the tool's `own-sql` among them), a pattern
    with `::` with `macro::case`, any other with the macro name."""
    for pattern in patterns:
        if pattern.startswith(TAG_PREFIX):
            wanted = pattern.removeprefix(TAG_PREFIX)
            if any(fnmatchcase(tag, wanted) for tag in case.all_tags):
                return True
            continue
        target = case_id(macro, case.name) if "::" in pattern else macro
        if fnmatchcase(target, pattern):
            return True
    return False


def select_cases(
    spec_files: list[SpecFile], patterns: Collection[str], exclude: Collection[str] = ()
) -> list[SpecFile]:
    """The specs reduced to the cases that match any pattern (all of them with no pattern), less
    those that match any pattern of `exclude`."""
    if not patterns and not exclude:
        return spec_files
    selected = []
    for spec_file in spec_files:
        macros = []
        for macro_spec in spec_file.macros:
            cases = [
                c
                for c in macro_spec.cases
                if (not patterns or _matches(patterns, macro_spec.macro, c))
                and not (exclude and _matches(exclude, macro_spec.macro, c))
            ]
            if cases:
                macros.append(replace(macro_spec, cases=cases))
        if macros:
            selected.append(replace(spec_file, macros=macros))
    return selected


def own_sql_count(spec_files: list[SpecFile]) -> tuple[int, int]:
    """How many of the cases bring SQL of their own, and how many cases there are."""
    cases = [c for f in spec_files for m in f.macros for c in m.cases]
    return sum(1 for c in cases if c.runs_own_sql), len(cases)


def for_adapter(
    spec_files: list[SpecFile], adapter: str
) -> tuple[list[SpecFile], list[tuple[str, tuple[str, ...]]]]:
    """The specs without the cases that are not for `adapter`, and those cases as
    `(macro::case, the adapters it is for)`. A case that names no adapter is for all of them."""
    kept: list[SpecFile] = []
    skipped: list[tuple[str, tuple[str, ...]]] = []
    for spec_file in spec_files:
        macros = []
        for macro_spec in spec_file.macros:
            cases = []
            for case in macro_spec.cases:
                if case.adapters and adapter not in case.adapters:
                    skipped.append((case_id(macro_spec.macro, case.name), case.adapters))
                else:
                    cases.append(case)
            if cases:
                macros.append(replace(macro_spec, cases=cases))
        if macros:
            kept.append(replace(spec_file, macros=macros))
    return kept, skipped


def split_isolated(spec_files: list[SpecFile]) -> tuple[list[SpecFile], list[SpecFile]]:
    """The specs without the cases that must run alone, and one spec per case that must.

    A case that expects an error is one of those: if it raises where dbt parses the project, no
    other case in the same run gets to run. So is one that expects a warning, which is told from
    the other cases' warnings only when it runs alone. Each of them comes back as a spec of its
    own, with one macro and one case.
    """
    together: list[SpecFile] = []
    alone: list[SpecFile] = []
    for spec_file in spec_files:
        macros = []
        for macro_spec in spec_file.macros:
            kept = [c for c in macro_spec.cases if not c.isolated]
            if kept:
                macros.append(replace(macro_spec, cases=kept))
            for case in macro_spec.cases:
                if case.isolated:
                    one = replace(macro_spec, cases=[case])
                    alone.append(replace(spec_file, macros=[one]))
        if macros:
            together.append(replace(spec_file, macros=macros))
    return together, alone


def case_ids(spec_files: list[SpecFile]) -> list[str]:
    return [
        case_id(macro_spec.macro, case.name)
        for spec_file in spec_files
        for macro_spec in spec_file.macros
        for case in macro_spec.cases
    ]
