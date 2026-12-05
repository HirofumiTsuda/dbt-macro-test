from dataclasses import replace
from pathlib import Path

from dbt_macro_test.engine import RunOutcome
from dbt_macro_test.spec import (
    Case,
    ExpectedError,
    ExpectedWarning,
    InlineRows,
    MacroSpec,
    SpecFile,
    case_ids,
    for_adapter,
    own_sql_count,
    select_cases,
    split_isolated,
)


def case(name: str) -> Case:
    return Case(name=name, arguments={}, expect=InlineRows("dict", []))


def specs() -> list[SpecFile]:
    return [
        SpecFile(
            Path("a.yml"),
            [
                MacroSpec("safe_divide", [case("by_zero"), case("plain")]),
                MacroSpec("greeting", [case("default")]),
            ],
        ),
        SpecFile(Path("b.yml"), [MacroSpec("dbt_utils.star", [case("all"), case("by_zero")])]),
    ]


def test_without_patterns_everything_is_selected() -> None:
    assert case_ids(select_cases(specs(), [])) == [
        "safe_divide::by_zero",
        "safe_divide::plain",
        "greeting::default",
        "dbt_utils.star::all",
        "dbt_utils.star::by_zero",
    ]


def test_a_macro_name_selects_all_of_its_cases() -> None:
    assert case_ids(select_cases(specs(), ["safe_divide"])) == [
        "safe_divide::by_zero",
        "safe_divide::plain",
    ]


def test_macro_and_case_select_one_case() -> None:
    assert case_ids(select_cases(specs(), ["safe_divide::plain"])) == ["safe_divide::plain"]


def test_a_case_name_alone_is_not_a_macro_name() -> None:
    assert select_cases(specs(), ["plain"]) == []


def test_wildcards_work_on_the_macro_and_on_the_case() -> None:
    assert case_ids(select_cases(specs(), ["safe_*"])) == [
        "safe_divide::by_zero",
        "safe_divide::plain",
    ]
    assert case_ids(select_cases(specs(), ["*::by_zero"])) == [
        "safe_divide::by_zero",
        "dbt_utils.star::by_zero",
    ]


def test_patterns_are_ored_together() -> None:
    assert case_ids(select_cases(specs(), ["greeting", "safe_divide::plain"])) == [
        "safe_divide::plain",
        "greeting::default",
    ]


def test_a_package_qualified_macro_can_be_selected_by_its_full_name() -> None:
    assert case_ids(select_cases(specs(), ["dbt_utils.star"])) == [
        "dbt_utils.star::all",
        "dbt_utils.star::by_zero",
    ]


def test_files_and_macros_without_a_selected_case_are_dropped() -> None:
    selected = select_cases(specs(), ["greeting"])

    assert [f.path.name for f in selected] == ["a.yml"]
    assert [m.macro for m in selected[0].macros] == ["greeting"]


def test_the_original_specs_are_not_modified() -> None:
    original = specs()

    select_cases(original, ["greeting"])

    assert len(case_ids(original)) == 5


def error_case(name: str) -> Case:
    return Case(name=name, arguments={}, expect=ExpectedError("boom"))


def test_cases_that_expect_an_error_are_split_off_one_to_a_spec() -> None:
    spec = SpecFile(
        Path("s.yml"),
        [
            MacroSpec("m", [case("a"), error_case("raises"), case("b")]),
            MacroSpec("n", [error_case("x")]),
        ],
    )

    together, alone = split_isolated([spec])

    assert case_ids(together) == ["m::a", "m::b"]
    assert [case_ids([one]) for one in alone] == [["m::raises"], ["n::x"]]
    assert all(len(one.macros) == 1 and len(one.macros[0].cases) == 1 for one in alone)


def test_a_case_that_expects_a_warning_runs_alone_too() -> None:
    warned = Case(
        name="warns",
        arguments={},
        expect=InlineRows("dict", []),
        warning=ExpectedWarning("careful"),
    )
    spec = SpecFile(Path("s.yml"), [MacroSpec("m", [case("a"), warned])])

    together, alone = split_isolated([spec])

    assert case_ids(together) == ["m::a"]
    assert [case_ids([one]) for one in alone] == [["m::warns"]]


def test_nothing_is_split_off_when_no_case_expects_an_error() -> None:
    together, alone = split_isolated(specs())

    assert case_ids(together) == case_ids(specs())
    assert alone == []


def test_a_file_whose_cases_all_expect_an_error_is_not_left_empty_in_the_batch() -> None:
    spec = SpecFile(Path("s.yml"), [MacroSpec("m", [error_case("a"), error_case("b")])])

    together, alone = split_isolated([spec])

    assert together == []
    assert len(alone) == 2


def test_the_summary_puts_problems_first_and_leaves_out_zeros() -> None:
    assert RunOutcome(False, counts={"pass": 8, "fail": 1}).summary() == "1 failed, 8 passed"
    assert RunOutcome(True, counts={"pass": 3}).summary() == "3 passed"
    assert (
        RunOutcome(False, counts={"error": 1, "fail": 2, "pass": 4}).summary()
        == "1 errored, 2 failed, 4 passed"
    )
    assert RunOutcome(True).summary() == "no cases ran"


def for_adapters(name: str, *adapters: str) -> Case:
    return replace(case(name), adapters=adapters)


def test_a_case_without_adapters_is_for_every_adapter_and_one_with_them_only_for_those() -> None:
    spec = SpecFile(
        Path("s.yml"),
        [
            MacroSpec(
                "m",
                [
                    case("everywhere"),
                    for_adapters("duck", "duckdb"),
                    for_adapters("pg", "postgres"),
                    for_adapters("both", "duckdb", "postgres"),
                ],
            ),
            MacroSpec("n", [for_adapters("only_pg", "postgres")]),
        ],
    )

    kept, skipped = for_adapter([spec], "duckdb")

    assert case_ids(kept) == ["m::everywhere", "m::duck", "m::both"]
    assert skipped == [("m::pg", ("postgres",)), ("n::only_pg", ("postgres",))]


def test_a_spec_with_nothing_left_is_dropped() -> None:
    spec = SpecFile(Path("s.yml"), [MacroSpec("m", [for_adapters("pg", "postgres")])])

    kept, skipped = for_adapter([spec], "duckdb")

    assert kept == []
    assert skipped == [("m::pg", ("postgres",))]


def tagged(name: str, *tags: str) -> Case:
    return replace(case(name), tags=tags)


def own_sql(name: str, *tags: str) -> Case:
    return replace(case(name), tags=tags, query="select 1")


def tag_specs() -> list[SpecFile]:
    return [
        SpecFile(
            Path("t.yml"),
            [
                MacroSpec(
                    "alpha",
                    [
                        tagged("fast_one", "fast"),
                        tagged("slow_one", "slow", "nightly"),
                        case("plain"),
                    ],
                ),
                MacroSpec("beta", [tagged("slow_two", "slow"), own_sql("writes")]),
            ],
        )
    ]


def test_a_case_has_the_tags_it_names_and_own_sql_when_it_brings_sql_of_its_own() -> None:
    assert tagged("a", "slow").all_tags == ("slow",)
    assert case("a").all_tags == ()
    assert own_sql("a", "dml").all_tags == ("dml", "own-sql")
    assert own_sql("a").all_tags == ("own-sql",)


def test_the_tag_of_the_tool_is_not_repeated_when_the_author_wrote_it() -> None:
    assert own_sql("a", "own-sql", "dml").all_tags == ("own-sql", "dml")


def test_a_tag_selects_the_cases_that_have_it() -> None:
    assert case_ids(select_cases(tag_specs(), ["tag:slow"])) == [
        "alpha::slow_one",
        "beta::slow_two",
    ]
    assert case_ids(select_cases(tag_specs(), ["tag:nightly"])) == ["alpha::slow_one"]


def test_the_cases_that_bring_sql_of_their_own_are_selected_by_the_tag_of_the_tool() -> None:
    assert case_ids(select_cases(tag_specs(), ["tag:own-sql"])) == ["beta::writes"]


def test_a_tag_is_not_a_macro_name_and_a_whole_name_is_needed() -> None:
    assert case_ids(select_cases(tag_specs(), ["tag:alpha"])) == []
    assert case_ids(select_cases(tag_specs(), ["tag:slo"])) == []
    assert case_ids(select_cases(tag_specs(), ["alpha", "tag:fast"])) == [
        "alpha::fast_one",
        "alpha::slow_one",
        "alpha::plain",
    ]


def test_a_tag_selector_and_a_name_together_are_a_union() -> None:
    assert case_ids(select_cases(tag_specs(), ["tag:fast", "beta"])) == [
        "alpha::fast_one",
        "beta::slow_two",
        "beta::writes",
    ]


def test_exclude_alone_leaves_all_the_cases_but_those() -> None:
    assert case_ids(select_cases(tag_specs(), [], exclude=["tag:slow"])) == [
        "alpha::fast_one",
        "alpha::plain",
        "beta::writes",
    ]


def test_exclude_takes_the_same_patterns_as_select() -> None:
    assert case_ids(select_cases(tag_specs(), [], exclude=["beta"])) == [
        "alpha::fast_one",
        "alpha::slow_one",
        "alpha::plain",
    ]
    assert case_ids(select_cases(tag_specs(), [], exclude=["alpha::plain", "tag:own-sql"])) == [
        "alpha::fast_one",
        "alpha::slow_one",
        "beta::slow_two",
    ]


def test_exclude_removes_from_what_select_picked() -> None:
    assert case_ids(select_cases(tag_specs(), ["alpha"], exclude=["tag:slow"])) == [
        "alpha::fast_one",
        "alpha::plain",
    ]


def test_a_case_that_is_both_selected_and_excluded_is_left_out() -> None:
    assert case_ids(select_cases(tag_specs(), ["tag:slow"], exclude=["tag:slow"])) == []


def test_without_select_and_exclude_everything_is_selected() -> None:
    assert case_ids(select_cases(tag_specs(), [], exclude=[])) == case_ids(tag_specs())


def test_the_cases_that_bring_sql_of_their_own_are_counted() -> None:
    assert own_sql_count(tag_specs()) == (1, 5)
    assert own_sql_count(specs()) == (0, 5)
