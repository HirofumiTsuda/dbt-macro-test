import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, TypedDict


class InlineExpect(TypedDict):
    """The `expect` of a native unit test whose rows are written out."""

    format: str
    rows: list[dict[str, Any]] | str


class FixtureExpect(TypedDict):
    """The `expect` of a native unit test whose rows are in a fixture file."""

    format: str
    fixture: str


UnitTestExpect = InlineExpect | FixtureExpect


@dataclass(frozen=True)
class InlineRows:
    """Rows written in the case: a list of mappings (format `dict`), or csv or sql text."""

    format: str
    content: list[dict[str, Any]] | str

    @property
    def fixture_name(self) -> None:
        return None

    @property
    def isolated(self) -> bool:
        return False

    def for_unit_test(self, fixture_formats: Mapping[str, str]) -> InlineExpect:
        """The `expect` of the native unit test."""
        return InlineExpect(format=self.format, rows=self.content)


@dataclass(frozen=True)
class FixtureRef:
    """Rows kept in a file under the fixtures directory, whose extension is its format."""

    name: str

    @property
    def fixture_name(self) -> str:
        return self.name

    @property
    def isolated(self) -> bool:
        return False

    def for_unit_test(self, fixture_formats: Mapping[str, str]) -> FixtureExpect:
        return FixtureExpect(format=fixture_formats[self.name], fixture=self.name)


@dataclass(frozen=True)
class TextMatch:
    """What the text of an error or of a warning has to be like: it contains `message`, or
    `re.search` finds `pattern` in it. A spec has exactly one of the two (the parser sees to it).
    """

    message: str | None = None
    pattern: str | None = None

    def found_in(self, text: str) -> bool:
        if self.pattern is not None:
            return re.search(self.pattern, text) is not None
        assert self.message is not None
        return self.message in text

    @property
    def verb(self) -> str:
        """`contains` or `matches`, for a verdict: `the error contains 'x'`."""
        return "contains" if self.pattern is None else "matches"

    @property
    def participle(self) -> str:
        """`containing` or `matching`, for a verdict: `expected an error containing 'x'`."""
        return "containing" if self.pattern is None else "matching"

    @property
    def shown(self) -> str:
        """The text, quoted, or the pattern as it was written (a backslash is not doubled)."""
        return repr(self.message) if self.pattern is None else f"'{self.pattern}'"


@dataclass(frozen=True)
class ExpectedError(TextMatch):
    """The case ends in an error whose text matches (a raise or a warehouse error)."""

    @property
    def fixture_name(self) -> None:
        return None

    @property
    def isolated(self) -> bool:
        """Whether the case runs on its own: a raise that is not guarded stops the whole run."""
        return True

    def for_unit_test(self, fixture_formats: Mapping[str, str]) -> InlineExpect:
        """Rows that the case cannot match: it is expected to end before they are compared."""
        return InlineExpect(format="dict", rows=[])


@dataclass(frozen=True)
class ExpectedWarning(TextMatch):
    """A warning whose text matches is given while the case runs.

    It comes with rows (written out or in a fixture), which must match as well: the case runs,
    gives its warning and returns what it returns.
    """


Expectation = InlineRows | FixtureRef | ExpectedError
