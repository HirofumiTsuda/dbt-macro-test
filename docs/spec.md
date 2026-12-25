# Spec reference

A spec file is YAML under `macro_test/` in the dbt project (any `*.yml` or `*.yaml`, in
directories too). This page lists every key; the [README](../README.md) has a first test and
the command line.

```yaml
macros:                       # required: a list
  - macro: safe_divide        # the macro to call; `package.macro` for a macro of a package
    cases:                    # required: at least one
      - name: plain_division  # required: letters, digits and _, unique within the macro
        given:                # optional
          arguments:          # by name; see "Arguments"
            numerator: 10
            denominator: 4
          inputs: []          # optional: the rows of the ref()s and source()s the macro calls; see "A macro that calls ref or source"
        output: expression    # optional: expression (default), columns, query or text
        overrides: {}         # optional: macros, vars and env_vars; see "Overrides"
        setup: {}             # optional: relations made for the case; see "A macro that writes"
        run: call             # optional: call (default) or execute; see "A macro that returns a statement"
        adapters: [duckdb]    # optional: the adapters this case is for; see "A case for some adapters"
        expect:               # required: exactly one of rows, fixture and error
          rows:
            - {result: 2.5}
          warning:            # optional, with rows or fixture: see "Expecting a warning"
            message: some text    # or `pattern: <regular expression>`
          query: select 1     # optional: what to compare after the macro has run (see "A macro that writes")
```

A whole project of specs, one file for each thing below, is
[`dev/sample_project`](../dev/sample_project). An unknown key is an error that names the key and says where it is (for example
`macros[0].cases[0]: unknown key(s): bogus`); so is a wrong type. Only `overrides` lists the names
that are accepted. The exit code is 2, and nothing is run.

## Writing the expected rows

`expect.rows` is a list of mappings by default, one per row, and a list, a
struct or a map is written as one would in YAML. Two more ways, with `format`:

```yaml
        expect:
          format: sql          # the rows are what this query returns
          rows: "select [1, 2, 3] as l, {'a': 1, 'b': 'x'} as s, map {'k1': 1, 'k2': 2} as m"
```

```yaml
        expect:
          format: csv          # the first line names the columns
          rows: |
            id,name
            1,a
            2,b
```

A long result can live in a file instead: `fixture: numbers` takes
`macro_test/fixtures/numbers.csv` or `numbers.sql`, and the extension says
which it is (so `format` is not given with `fixture`). It is an error for the
file to be missing, or to exist in both formats. A case gives `rows` or a
`fixture`, never both.

dbt converts the expected values to the types of what the macro returns, so a
csv cell for a list or a struct is written as the warehouse writes it; a map
is `{k1=1, k2=2}` on duckdb, which is why `sql` is the easier way to write a
composite value. When a value differs, the failure shows the two, column by
column. Rows are compared in any order.

## Expecting an error

A macro that rejects its input is tested by the error it gives:

```yaml
      - name: a_negative_number_is_refused
        given:
          arguments:
            x: -5
        expect:
          error:
            message: x must not be negative      # the error's text contains this
```

The case passes when it ends in an error whose text contains the message, whether
the macro raised it (`exceptions.raise_compiler_error`) or the warehouse did (a
failed cast, for instance), and fails, saying what happened, when there was no error
or the text was different. The message is matched as a plain piece of text.

When part of the text varies (a value, a name, a warehouse error whose wording differs between
adapters), give a `pattern` instead of the `message`: a regular expression.

```yaml
        expect:
          error:
            pattern: 'x must not be negative, got -\d+'
```

- Exactly one of `message` and `pattern`; both, or neither, is an error in the spec.
- The pattern is searched for in the text with Python's `re.search`, in the same text that a
  `message` is looked for in: the whole text of dbt's error, which can have several lines. It
  need not match from the start, and no flags are set; the inline ones work: `(?i)`, and `(?s)` to
  let `.` cross a line.
- A pattern that is not a regular expression is a spec error, with the position `re` gives: exit
  code 2, and nothing is run.
- The verdict says which it was: `the error matches 'x must not be negative, got -\d+'`. On a
  failure it shows the text it looked in, as for a `message`.
- In YAML, a backslash in a double-quoted string is an escape (`"\\d"`): write the pattern in
  single quotes, as above.

A macro that raises while dbt parses the project stops dbt for every case in the
run, unless it is guarded by `{% if execute %}`. So each case that expects an error
runs in a dbt run of its own, and the others are not affected; the cost is a dbt run
for each such case. `--verbose` and the summary count them with the rest, and dbt's own
output for them is not shown, since the error is what the case is for.

## Expecting a warning

A macro that gives a warning (`exceptions.warn(...)`) is tested for it next to what it
returns, since it still returns something:

```yaml
      - name: an_old_name_is_still_accepted_with_a_warning
        given:
          arguments:
            x: 7
        expect:
          rows:
            - {result: 7}
          warning:
            message: "careful: 7"      # a warning whose text contains this
```

The case passes when the rows match and a warning that contains the message was given
while it ran; it fails, saying why, when the rows do not match, when no warning was
given, or when the warnings that were given say something else (they are listed). `warning`
goes with `rows` or a `fixture`, not with `error`. A `warning` takes a `pattern` instead of a
`message` the same way as an `error` does (see above): `pattern: "status '\\w+' is deprecated"`.

dbt reports a warning as an event with no case attached, so a case that expects a warning
runs in a dbt run of its own, like a case that expects an error, and the warnings it
gives are its own. The same warning, which dbt gives more than once, counts once.

## What the macro returns

By default a macro's output is treated as a single SQL expression, and its
value is the `result` column. If the macro returns columns of its own (an
aliased column, or several), say so with `output: columns` and use the aliases
as the column names in `expect.rows`:

```yaml
      - name: returns_two_columns       # {% macro two_columns(a, b) %}{{ a }} as first, {{ b }} as second{% endmacro %}
        given:
          arguments:
            a: 1
            b: "'x'"
        output: columns
        expect:
          rows:
            - {first: 1, second: x}
```

`output: query` is for a macro that returns a whole SELECT (it may start with a
`with`, or end with a comment). The query is the model, and `expect.rows` gives
the rows it should return: any number of rows and columns, compared by dbt in any
order. A macro that takes a relation can be handed a subquery, since the
argument is written into the SQL as it is:

```yaml
      - name: stacks_two_relations
        given:
          arguments:
            a: "(select 1 as id)"
            b: "(select 2 as id)"
        output: query
        expect:
          rows:
            - {id: 1}
            - {id: 2}
```

`output: text` is for a macro that returns **text that is not SQL to run**: a plain string
such as `Hello, World!`, a slug, or the text of a statement (a `merge`, a `grant`). It is not
evaluated: the macro's text is returned as one string, in the `result` column, and compared as
text. What the statement would do is not tested, only what it says.

```yaml
      - name: makes_a_slug             # dbt_utils.slugify, which returns text, not SQL
        given:
          arguments:
            string: "Hello World!"
        output: text
        expect:
          rows:
            - {result: hello_world}
```

- A macro that takes a `Relation` or a list is given it as a `type: jinja` argument, as above;
  the text then holds what the `Relation` writes (`"main"."orders"`, with its schema).
- **Blank space at either end of the text is dropped**, the indentation of its first line
  included: it comes from how the macro's block is written, not from what the macro says. The
  inside is compared as it is, so a statement of several lines is expected with its line breaks and
  its indentation (a YAML block, `|-`, writes that well).
- A single quote in the text is escaped by dbt's own macro (`escape_single_quotes`), which each
  adapter may override; only duckdb and Postgres have been tried.
- Without `output: text`, the same macro is taken for a SQL expression, and `Hello, World!` is a
  syntax error (`select Hello, World! as result`).
- **A macro that reads the `config` of the model it runs in sees the generated model's, which is
  empty.** dbt-duckdb's `get_merge_sql`, for example, validates the `merge_*` settings and stops
  with `MERGE configuration errors`; the macros that take everything as arguments work. The same
  holds for `this` and `is_incremental()`: they are those of the generated model. Setting a model's
  `config` for a case is not supported.

A relation that exists only in the project (a model, a source) needs the inputs
a unit test gives to `ref()` and `source()`, which are not supported yet.

Arguments are passed to the macro as values, so a macro that writes
`{{ b }}` into SQL writes the value as it is: `x` is a column called `x`, and
`"'x'"` is the string `'x'`.

## A macro that writes

A macro that **runs** statements itself (a `run_query("merge ...")`, an upsert, a delete), or that
**reads** a relation, is tested with relations that the tool makes for the case, and by the rows it
leaves behind.

```yaml
      - name: updates_changed_and_inserts_new_rows     # upsert_orders(target, source) runs a merge
        setup:
          relations:
            target:
              rows:
                - {id: 1, value: a}
                - {id: 2, value: b}
            source:
              sql: select 2 as id, 'B' as value union all select 3, 'c'
        given:
          arguments:
            target: {type: jinja, value: relations.target}
            source: {type: jinja, value: relations.source}
        expect:
          query: select * from {{ relations.target }}
          rows:
            - {id: 1, value: a}
            - {id: 2, value: B}
            - {id: 3, value: c}
```

- **`setup.relations.<name>`** is a relation made before the macro runs. It is filled by `rows`
  (a list of mappings with the same columns in each, of numbers, booleans, null and strings; the
  warehouse chooses the types) or by `sql`, a select of your own, which may name the relations made
  before it, `{{ relations.<name> }}`. Several relations can be made, in the order written.
- **The tool makes them, as temporary relations** (unless a relation says `temporary: false`, see
  below), with dbt's own `make_temp_relation` and
  `create_table_as(temporary, ...)`, which every adapter implements for itself: the tool has no code
  for any adapter, and the statements it runs are only those, with no DDL of yours. A relation is
  handed to the macro as an argument, `{type: jinja, value: relations.<name>}`: it is dbt's
  `Relation`, which writes itself the way the adapter wants (written into SQL it is the name).
  The names are `_dmt_<UTC timestamp>_<id>_<n>_<name>`, then what the adapter adds.
- **`expect.query`** is a query, whose text is rendered as Jinja so that it can name
  `{{ relations.<name> }}`, and whose result `rows` (or `fixture`) is compared with. The macro is
  run for what it does and its own text is dropped. Without `expect.query` the macro's output is
  compared as it is without a setup (`output` says how), which is how to test a macro that reads the
  relations. `output` and `expect.query` are alternatives, and giving both is an error.
- **How it works.** The model of the case makes the relations when dbt renders it at run time (not
  when it parses), then runs the macro, and ends with the query. Dbt gives the test one connection,
  so the statements run once (a macro that inserts a row inserts it once), and the cases do not
  see each other's relations.
- **They are dropped at the end.** Each model logs the relations it makes, the tool collects them,
  and after the tests it runs one `dbt run-operation`, written into the generated project, that
  runs dbt's `drop_relation` for each (which an adapter overrides when its SQL does not take what
  `get_drop_sql` says: Spark refuses `cascade`), in a transaction, and commits. Whether the case
  passed or failed does not matter. It is needed on some adapters and is a no-op on the others (see below). If it fails, the
  tool lists the relations that may be left in the warehouse.

> **It is a real write, and nothing asks first.** `dbt-macro-test run` makes the relations of every
> spec it is given, against the warehouse of its target. The tool makes only temporary relations
> and drops them, but **a macro that names a relation itself, instead of taking it as an argument,
> writes that relation**, and the tool cannot tell. Run these specs on a local or throwaway target
> (a duckdb target for CI, for instance), and keep them out of a run on a real warehouse with a path
> or `--select`. Choosing which cases may run, by tag or by adapter, is #88.

**What "temporary" is depends on the adapter**, and that is dbt's and the adapter's to say, not this
tool's. Read in the code of each adapter's current release (only duckdb and Postgres were run):

| Adapter | A temporary relation is | Kept for | A macro that writes to it |
|---|---|---|---|
| dbt's default, Postgres, Redshift, Snowflake, DuckDB | a temporary table | the connection | works |
| Databricks, Spark | a temporary **view** | the session | **cannot**: a view is not written |
| BigQuery | a real table, with an expiry of 12 hours | until dropped | works; the tool drops it |
| Trino | a normal table | for ever | works; the tool drops it |

Not tried: any adapter other than duckdb and Postgres (the table is the code, not a run); a run that is killed before the drop (the
names say when the relations were made, so a leftover can be found and removed by hand). A macro that
reads the `config`, `this` or `is_incremental()` of the model it runs in sees the generated model's,
as for `output: text`.

### A relation that is not temporary

`temporary` on a relation is `true` unless it says otherwise. `temporary: false` is for an adapter
whose temporary relation is not what the case needs: a view that a macro cannot write to (Spark,
Databricks, in the table above), or a temporary table that does not last to the next statement (dbt
Fusion with duckdb).

```yaml
        setup:
          relations:
            orders:
              temporary: false
              rows:
                - {id: 1, status: open}
```

- **The tool passes the boolean to dbt's `create_table_as(false, ...)`, and no more.** What kind of
  table that makes is the adapter's to say, from the config of the model (`transient` or permanent on
  Snowflake, `file_format` on Spark and Databricks); the tool does not set that config, and does not
  name kinds of table. The relation is named with the database and the schema of the target.
- **The database and the schema of the target have to exist.** The tool makes the relation, not the
  schema (`dbt test` does not make it, as `dbt run` does); a temporary relation needs neither. When
  the schema is not there, the adapter's error is what shows.
- It is dropped at the end like the others, and stays in the warehouse if the run is killed before
  that (#105).
- **Tried:** duckdb and Postgres, in the tests of the tool and in CI (the relation is made in the
  schema that exists, and dropped), and Spark (`dbt-spark` 1.11.1, `method: session`), by hand, for
  one case that writes with an `INSERT` and one with a `MERGE` (`upsert_orders`, two relations that
  are not temporary): both pass and the relations are dropped. A `MERGE` needs a table that takes
  it, which a plain Spark table does not: Delta, with the profile saying so (`spark.jars.packages`,
  `spark.sql.extensions`, `spark.sql.catalog.spark_catalog` and `spark.sql.sources.default: delta`,
  for the tables made without a `file_format`). The `file_format` of the project's `models:` does
  not reach the relations of a case. Not tried on any other adapter.

### A relation that is only a name

A macro that runs DDL (`create table ... as`, `create view ...`) makes a relation that the tool does
not know of, and it would stay in the warehouse. Give the case the name, and say that the tool does
not make it:

```yaml
        setup:
          relations:
            copy: {create: false}        # a name only: the macro makes the table
        given:
          arguments:
            name: {type: jinja, value: relations.copy}
        expect:
          query: select * from {{ relations.copy }}
```

- **The tool hands the name to the macro** (`relations.copy`) and does not make the relation. The name
  is one of this run, so two runs at once do not collide, and it is made with the database and the
  schema of the target, as a relation with `temporary: false` is: what the macro makes is a real
  relation, not a temporary one.
- **It is dropped at the end like the others**, whether the case passed or failed, and whether or not
  the macro made it (the drop says `if exists`, so a name that the macro did not use is not an error).
- **`type: table`** (the default) **or `type: view`** says what to drop, as dbt's `drop_relation` needs
  the kind. If the kind is wrong, the drop can fail on some adapters, and the tool says which
  relations it could not drop.
- `rows`, `sql` and `temporary: true` do not go with `create: false`: they are errors. `type` goes
  with `create: false` only.
- **Tried:** duckdb, in the tests of the tool (a table, a view, a name that the macro did not make, and
  a case that fails: nothing is left in the file of the database). Not tried on any other adapter.
- A table that the macro makes under a name of its own, written in the macro, is still not dropped:
  take the name from the case.

### A macro that returns a statement

A macro such as `dbt.get_merge_sql` does not run anything: it returns the text of a statement.
`output: text` compares that text. To see what the statement **does**, say `run: execute`: the tool
runs what the macro returns (`run_query`), and `expect.query` shows the rows afterwards.

```yaml
- name: the_statement_it_returns_merges_the_rows
  run: execute
  setup:
    relations:
      target: {rows: [{id: 1, status: open}, {id: 2, status: open}]}
      source: {rows: [{id: 2, status: shipped}, {id: 3, status: open}]}
  given:
    arguments:
      target: {type: jinja, value: relations.target}
      source: {type: jinja, value: relations.source}
  expect:
    query: select id, status from {{ relations.target }} order by id
    rows: [{id: 1, status: open}, {id: 2, status: shipped}, {id: 3, status: open}]
```

- `run` is `call` unless it says otherwise: the macro is run for what it does and the text it
  returns is dropped. `run: execute` without `expect.query` is an error, since nothing would show
  what the statement did.
- One statement: `run_query` runs the text as it is, so a macro that returns several statements
  has to be given as one each. The same warning as above applies: it writes, on the target.
- Tried on duckdb, with `dbt.get_merge_sql` on the relations of a case.

## A macro that calls ref or source

A macro that reads a model or a source itself (`{{ ref('orders') }}`, `{{ source('shop', 'payments') }}`)
needs them to exist, and the generated project has none of your models. Give the rows the macro is
to see under `given.inputs`, as dbt's own unit tests do:

```yaml
macros:
  - macro: orders_with_status
    cases:
      - name: counts_the_orders_that_have_the_status
        given:
          arguments: {status: "'open'"}
          inputs:
            - input: ref('orders')           # or source('shop', 'payments')
              rows:                          # or `sql: select 1 as id, 'open' as status`
                - {id: 1, status: open}
                - {id: 2, status: shipped}
        expect:
          rows:
            - {result: 1}
```

- **The rows are all the data there is.** The tool writes a stand-in for each node (a model
  `select 1 as stand_in`, a source with the table), which is never built; nothing of your models or
  your warehouse is read.
- `input` is `ref('model')` or `source('source', 'table')`. A `ref` of a model of a package,
  `ref('package', 'model')`, is not supported. An input given twice in a case is an error.
- `rows` are mappings with the same columns in each. The tool turns them into a `select ... union all
  ...` and hands that to dbt, since for rows given as mappings dbt asks the warehouse for the columns
  of the relation and fails when it is not there. Only plain values are written: numbers, booleans,
  null and strings **without a quote, a backslash or Jinja**; how to quote those differs between
  warehouses, and the text is read where dbt's macros for it are not available. For anything else
  write the select yourself with `sql`, which is kept as it is.
- A `ref` or a `source` that the macro calls and that no case gives stops the run with dbt's message
  and a note that says it belongs under `given.inputs`. A stand-in exists for every node that **any**
  case names, so a case that leaves one out gets dbt's error for that case only.
- **The rows are seen by the final `select` only.** dbt gives an input to the model as a CTE
  (`__dbt__cte__orders`, as for an ephemeral model), which exists in the query that dbt compares and
  not in a statement that the macro sends by itself. So `output` works with inputs (the call is
  part of that query), and a macro that reads a `ref` inside `run_query` or a `statement` block
  does not: dbt answers `Table with name __dbt__cte__orders does not exist`. For such a macro give
  the relation as an argument and make it with `setup`.

## A case for some adapters

What a macro gives can depend on the database: `10 / 4` is `2.5` on duckdb and `2` on Postgres, where
two integers are divided as integers, and a division of numerics has sixteen decimals there. A case
can say which adapters it is for:

```yaml
  - macro: safe_divide
    cases:
      - name: integer_division_gives_a_fraction
        adapters: [duckdb]
        given:
          arguments: {numerator: 10, denominator: 4}
        expect:
          rows:
            - {result: 2.5}

      - name: integer_division_drops_the_fraction
        adapters: [postgres]
        given:
          arguments: {numerator: 10, denominator: 4}
        expect:
          rows:
            - {result: 2}
```

- `adapters` is a list of names of adapters, as the `type` of a target in `profiles.yml` spells them
  (`duckdb`, `postgres`, `snowflake`, ...), in any case. A case without it is for every adapter.
- The adapter is that of the target the run uses (`--target`, or the profile's own `target`), read
  from `profiles.yml` as it is written. A case that is not for it is **skipped, and said so**
  (`SKIP macro::case: for postgres, not for duckdb`, and `N skipped` in the summary); a skipped
  case is not a failure and does not change the exit code.
- If every selected case is for other adapters, the tests could not be run (exit code 2): that is
  most likely a wrong target.
- When the adapter cannot be told (the `type`, or the profile's `target`, is a Jinja expression, or
  `profiles.yml` cannot be found), every case runs and the tool says so.
- `--list` prints every selected case, also those that would be skipped: it reads no profile.

## Tags, and picking the cases

A case can carry tags, to pick it or to leave it out:

```yaml
  - macro: upsert_orders
    cases:
      - name: updates_the_changed_orders_and_adds_the_new_ones
        tags: [dml, orders]
        # setup, given and expect as usual
```

- `tags` is a list of names, at least one, none repeated: letters, digits, `_` and `-` (no `:`, which
  is the sign of a selector). A tag is case-sensitive, as in dbt.
- The tool gives the tag **`own-sql`** to every case that brings SQL of its own, a `setup` or an
  `expect.query`, without the author writing it. It says that the case runs against the warehouse
  more than a unit test does; it does not say that the macro writes. A case that looks plain, whose
  macro runs DDL, is not told by the tool: tag it yourself.
- `--select` and `--exclude` take, besides a macro name and `macro::case`, `tag:NAME`:

  ```bash
  dbt-macro-test run --select tag:dml                      # the cases with the tag
  dbt-macro-test run --exclude tag:own-sql                 # all the cases, less those that bring SQL
  dbt-macro-test run --select upsert_orders --exclude tag:slow
  ```

- Several `--select` are a union. `--exclude` takes away from what `--select` picked, or from all the
  cases when there is no `--select`; a case that is selected and excluded is left out.
- A case that is left out is not shown, as with `--select` alone (only the cases skipped for the
  adapter are said to be skipped). `--list` prints what is left. When nothing is left, the tests
  could not be run (exit code 2).
- Before the run, when some of the cases that will run bring SQL of their own, the tool says how
  many, and the target and the adapter they run against: `Cases with SQL of their own (tag
  own-sql): 1 of 3. They run against the target 'dev' (duckdb); leave them out with --exclude
  tag:own-sql.` It is a notice, not a refusal, and `--list` does not print it.

In CI, leave the cases that bring SQL of their own out of the job that uses a real warehouse, and
run them on a local or a throwaway target:

```bash
dbt-macro-test run --target warehouse --exclude tag:own-sql
dbt-macro-test run --target local --select tag:own-sql
```

## Overrides

A case can override what a macro reads from its surroundings, with the same
`overrides` that dbt's own unit tests have: `vars`, `env_vars`, and `macros`
(a macro called from the macro under test, or by the generated model, that
returns the given value instead). Only those three exist in dbt; asking for
anything else, `target` for instance, is an error.

A macro from a package is overridden under the name it is called by, with the
package: `spike_utils.hello`. The bare name `hello` does not match it, and
nothing says so; the case just fails because the override was not applied.

```yaml
      - name: in_ci_the_schema_gets_a_prefix       # schema_for() calls is_running_in_ci()
        given:
          arguments:
            name: analytics
        overrides:
          macros:
            is_running_in_ci: true
          vars:
            region: us
          env_vars:
            STAGE: prod
        expect:
          rows:
            - {result: "pr_analytics|us|prod"}
```

## Arguments

Arguments are given by name. Before dbt is run, they are checked against the
macro's declaration: an unknown name and a missing argument that has no default
are reported together, with the names the macro takes. An argument left out
that has a default uses the macro's own default. A macro that reads `kwargs`
accepts any extra names. Positional and `*args`-style arguments cannot be
given. Only macros defined in the project's own macro directories are checked;
a macro from a package is passed to dbt as it is.

A value that is not a plain YAML value, such as a `Relation`, is written as a
Jinja expression:

```yaml
        given:
          arguments:
            rel:
              type: jinja
              value: "{{ api.Relation.create(schema='main', identifier='orders') }}"
```

`type: literal` marks a value that must be taken literally, for a mapping that
would otherwise look like a typed argument.

If dbt cannot run a case at all (a SQL error, for instance), the SQL the tool
generated for it is printed after dbt's own output.
