"""Run `dbt-macro-test` with Snowflake connections served by fakesnow (#155).

Takes the arguments of the command line of the tool: `run_on_fakesnow.py run --project-dir ...`.
"""

import fakesnow

from dbt_macro_test.cli import main

# The database and the schema of the profile are made when the connection is opened, as the tool
# makes no schema itself.
with fakesnow.patch(create_database_on_connect=True, create_schema_on_connect=True):
    main()
