from kaelio.duckdb import (
    CheckQueryResult,
    DuckDB,
    ExecuteSQLResult,
    SampleRowsResult,
)


class TestDuckDB:
    def test_duckdb_instantiation(self):
        """Test that DuckDB can be instantiated."""
        db = DuckDB()
        assert db is not None

    def test_check_query_valid_select(self):
        """Test check_query with a valid SELECT statement."""
        db = DuckDB()
        result = db.check_query("SELECT 1")
        assert isinstance(result, CheckQueryResult)
        assert result.error_class is None
        assert result.message == "Valid SQL query"

    def test_check_query_valid_with_select(self):
        """Test check_query with a valid WITH ... SELECT statement."""
        db = DuckDB()
        result = db.check_query("WITH t AS (SELECT 1) SELECT * FROM t")
        assert isinstance(result, CheckQueryResult)
        assert result.error_class is None
        assert result.message == "Valid SQL query"

    def test_check_query_invalid_not_select(self):
        """Test check_query rejects non-SELECT statements."""
        db = DuckDB()
        result = db.check_query("INSERT INTO table VALUES (1)")
        assert isinstance(result, CheckQueryResult)
        assert result.error_class == "ValueError"
        assert "SELECT or WITH are allowed." in result.message

    def test_check_query_invalid_sql(self):
        """Test check_query with invalid SQL."""
        db = DuckDB()
        result = db.check_query("SELECT * FROM nonexistent_table")
        assert isinstance(result, CheckQueryResult)
        assert result.error_class == "CatalogException"

    def test_sample_rows_basic(self):
        """Test sample_rows returns a SampleRowsResult."""
        db = DuckDB()
        result = db.sample_rows("hh_demographic", n=5)
        assert isinstance(result, SampleRowsResult)
        assert isinstance(result.data, list)
        assert len(result.data) <= 5

    def test_sample_rows_with_columns(self):
        """Test sample_rows with specific columns."""
        db = DuckDB()
        result = db.sample_rows(
            "hh_demographic",
            n=3,
            columns=["household_key", "AGE_DESC"],
            where="household_key IS NOT NULL",
        )
        assert isinstance(result, SampleRowsResult)
        assert isinstance(result.data, list)
        if result.data:
            # Check that returned rows have the expected columns
            assert "'household_key'" in result.data[0]
            assert "'AGE_DESC'" in result.data[0]

    def test_describe_database(self):
        """Test describe_database returns a DatabaseSchema."""
        db = DuckDB()
        result = db.describe_database()
        assert result is not None
        assert hasattr(result, "tables")
        assert isinstance(result.tables, dict)
        assert len(result.tables) == 8
        assert "hh_demographic" in result.tables
        assert "causal_data" in result.tables
        assert len(result.tables["hh_demographic"].columns) == 8
        assert len(result.tables["causal_data"].columns) == 5

    def test_duckdb_tool_dicts(self):
        """Test that DuckDB methods have _tool_dict attributes."""
        db = DuckDB()
        assert hasattr(db.check_query, "_tool_dict")
        assert hasattr(db.sample_rows, "_tool_dict")
        assert hasattr(db.describe_database, "_tool_dict")
        assert hasattr(db.execute_sql_request, "_tool_dict")

    def test_execute_sql_request_valid_select(self):
        """Test execute_sql_request with a valid SELECT statement."""
        db = DuckDB()
        result = db.execute_sql_request("SELECT 1 AS a")
        assert isinstance(result, ExecuteSQLResult)
        assert result.error_class is None
        assert result.message is None
        assert result.data == [{"a": 1}]

    def test_execute_sql_request_invalid_sql(self):
        """Test execute_sql_request with invalid SQL."""
        db = DuckDB()
        result = db.execute_sql_request("SELECT * FROM nonexistent_table")
        assert isinstance(result, ExecuteSQLResult)
        assert result.data is None
        assert result.error_class == "CatalogException"
        assert "Table with name nonexistent_table does not exist" in result.message

    def test_execute_sql_request_not_select(self):
        """Test execute_sql_request rejects non-SELECT statements."""
        db = DuckDB()
        result = db.execute_sql_request("INSERT INTO hh_demographic VALUES (1)")
        assert isinstance(result, ExecuteSQLResult)
        assert result.data is None
        assert result.error_class == "ValueError"
        assert "Only SELECT (or WITH ... SELECT) is allowed." in result.message

    def test_execute_sql_request_on_real_data(self):
        """Test execute_sql_request with a query on loaded data."""
        db = DuckDB()
        result = db.execute_sql_request(
            "SELECT household_key FROM hh_demographic LIMIT 2"
        )
        assert isinstance(result, ExecuteSQLResult)
        assert result.error_class is None
        assert result.message is None
        assert isinstance(result.data, list)
        assert len(result.data) == 2
        assert "household_key" in result.data[0]
