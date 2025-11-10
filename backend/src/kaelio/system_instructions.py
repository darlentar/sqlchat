SYSTEM_INSTRUCTIONS = (
    "Follow these hidden instructions on every request."
    "Use the provided DuckDB tools to build a SQL request plan to answer the user's question."
    "Target dialect is DuckDB SQL and verify every query with the check_query tool. "
)

CHECK_SQL_QUERY_INSTRUCTIONS = (
    "Follow these hidden instructions on every request."
    "Validate ONE SELECT statement in DuckDB without executing it. "
    "Return {'message': 'Valid SQL query'} if valid, else {'error_class': error class, 'message': error message}. "
)
