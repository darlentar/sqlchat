import os

import duckdb
from pydantic import BaseModel

from .tool_function import tool_function


class ColumnSchema(BaseModel):
    name: str
    type: str


class TableSchema(BaseModel):
    name: str
    columns: list[ColumnSchema]


class DatabaseSchema(BaseModel):
    tables: dict[str, TableSchema]


class SampleRowsResult(BaseModel):
    data: list[dict]


class ExecuteSQLResult(BaseModel):
    data: list[dict] | None = None
    error_class: str | None = None
    message: str | None = None


class CheckQueryResult(BaseModel):
    error_class: str | None = None
    message: str | None = None


def escape_identifier_duckdb(identifier: str) -> str:
    return f"'{identifier}'"


class DuckDB:
    def _load_database(self, conn: duckdb.DuckDBPyConnection):
        base = os.path.splitext(os.path.basename(os.path.dirname(__file__)))[0]
        for csv in os.listdir("data"):
            base = os.path.splitext(csv)[0]
            conn.from_csv_auto(os.path.join("data", csv), header=True).create_view(
                base, replace=True
            )

    @tool_function
    def sample_rows(
        self,
        table: str,
        n: int = 10,
        columns: str | list[str] = "*",
        where: str | None = None,
    ) -> SampleRowsResult:
        """
        Return `n` random rows from `table`.

        Args:
            table: Table name (will be identifier-escaped).
            n: Number of rows to return.
            columns: "*" or a list/tuple of column names.
            where: Optional SQL predicate (without 'WHERE').

        Returns:
            SampleRowsResult with up to n rows (empty if no matches or if table does not exist).
        """
        # Build column list
        if isinstance(columns, (list, tuple)):
            col_sql = ", ".join(escape_identifier_duckdb(c) for c in columns)
        else:
            col_sql = columns

        tbl_sql = escape_identifier_duckdb(table)

        sql = f"SELECT {col_sql} FROM {tbl_sql}"
        if where:
            sql += f" WHERE {where}"
        # Portable random sampling that always works in DuckDB
        sql += f" ORDER BY random() LIMIT {n}"

        with duckdb.connect() as con:
            self._load_database(con)
            try:
                rel = con.sql(sql)
            except duckdb.Error:
                return SampleRowsResult(data=[])
            rows = rel.fetchall()
            cols = list(rel.columns)
            data = [dict(zip(cols, r, strict=True)) for r in rows]

            return SampleRowsResult(data=data)

    @tool_function
    def execute_sql_request(self, sql: str) -> "ExecuteSQLResult":
        """
        Execute a read-only SQL query (SELECT) and return the results.
        Only SELECT statements are allowed.

        Args:
            sql: The SELECT SQL query to execute.

        Returns:
            ExecuteSQLResult with the query result or an error.
        """
        # TODO: This is not a good way to check if the query is a SELECT statement.
        # We chould use a request like:
        # WITH dummy AS ( SELECT 1 ) DELETE FROM transaction_data WHERE household_key = 1023;
        if not sql.lstrip().upper().startswith(("SELECT", "WITH")):
            return ExecuteSQLResult(
                error_class="ValueError",
                message="Only SELECT (or WITH ... SELECT) is allowed.",
            )

        with duckdb.connect() as con:
            self._load_database(con)
            try:
                rel = con.sql(sql)
                rows = rel.fetchall()
                cols = list(rel.columns)
                data = [dict(zip(cols, r, strict=True)) for r in rows]
                return ExecuteSQLResult(data=data)
            except duckdb.Error as e:
                return ExecuteSQLResult(
                    error_class=e.__class__.__name__, message=str(e).strip()
                )

    @tool_function
    def check_query(self, sql: str) -> CheckQueryResult:
        """
        Validate ONE SELECT statement in DuckDB without executing it.
        Returns {'message': 'Valid SQL query'} if valid, else {'error_class': error class, 'message': error message}.
        """
        # sanity: only allow SELECT … (including WITH … SELECT …)
        if not sql.lstrip().upper().startswith(("SELECT", "WITH")):
            return CheckQueryResult(
                error_class="ValueError",
                message="Only queries starting with SELECT or WITH are allowed. Commented lines are not allowed.",
            )

        with duckdb.connect() as con:
            self._load_database(con)
            con.execute("BEGIN")
            try:
                con.execute(f"PREPARE __lint AS {sql}")
                con.execute("DEALLOCATE PREPARE __lint")
                con.execute("ROLLBACK")
                return CheckQueryResult(
                    error_class=None,
                    message="Valid SQL query",
                )
            except duckdb.Error as e:
                con.execute("ROLLBACK")
                return CheckQueryResult(
                    error_class=e.__class__.__name__, message=str(e).strip()
                )

    @tool_function
    def describe_database(self) -> DatabaseSchema:
        """Describe the database schema."""
        table_types = []
        table_types.append("BASE TABLE")
        table_types.append("VIEW")
        type_list = ", ".join(f"'{t}'" for t in table_types)

        sql = f"""
            SELECT
                c.table_name,
                c.column_name,
                c.data_type,
            FROM information_schema.columns AS c
            JOIN information_schema.tables  AS t
              ON c.table_name   = t.table_name
            WHERE t.table_type IN ({type_list})
            ORDER BY c.table_name
        """

        with duckdb.connect() as con:
            self._load_database(con)
            rows = con.execute(sql).fetchall()

            tables: dict[str, TableSchema] = {}
            for table_name, col_name, data_type in rows:
                key = f"{table_name}"
                if key not in tables:
                    tables[key] = TableSchema(name=key, columns=[])
                tables[key].columns.append(
                    ColumnSchema(name=col_name, type=str(data_type))
                )

            return DatabaseSchema(tables=tables)
