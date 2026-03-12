import duckdb
import pandas as pd
from typing import Optional
from models import ColumnFilter, SortItem, FilterCondition

conn = duckdb.connect()


def escape_value(value: str) -> str:
    """Escape single quotes in string values for SQL."""
    if isinstance(value, str):
        return value.replace("'", "''")
    return value


def build_filter_condition(column: str, condition_type: str, value, value_to=None) -> str:
    """Build a single filter condition SQL clause."""
    col = f'"{column}"'  # Quote column names to handle spaces/special chars

    # Handle blank/notBlank first (no value needed)
    if condition_type == "blank":
        return f"({col} IS NULL OR {col} = '')"
    elif condition_type == "notBlank":
        return f"({col} IS NOT NULL AND {col} != '')"

    # Text filters
    if condition_type == "contains":
        return f"{col} ILIKE '%{escape_value(value)}%'"
    elif condition_type == "notContains":
        return f"{col} NOT ILIKE '%{escape_value(value)}%'"
    elif condition_type == "equals":
        if isinstance(value, str):
            return f"{col} = '{escape_value(value)}'"
        return f"{col} = {value}"
    elif condition_type == "notEqual":
        if isinstance(value, str):
            return f"{col} != '{escape_value(value)}'"
        return f"{col} != {value}"
    elif condition_type == "startsWith":
        return f"{col} ILIKE '{escape_value(value)}%'"
    elif condition_type == "endsWith":
        return f"{col} ILIKE '%{escape_value(value)}'"

    # Number filters
    elif condition_type == "lessThan":
        return f"{col} < {value}"
    elif condition_type == "lessThanOrEqual":
        return f"{col} <= {value}"
    elif condition_type == "greaterThan":
        return f"{col} > {value}"
    elif condition_type == "greaterThanOrEqual":
        return f"{col} >= {value}"
    elif condition_type == "inRange":
        return f"{col} >= {value} AND {col} <= {value_to}"

    return "1=1"


def build_column_filter(column: str, filter_model: ColumnFilter) -> str:
    """Build SQL WHERE clause for a single column filter."""
    # Check if it has multiple conditions
    if filter_model.conditions and len(filter_model.conditions) > 0:
        conditions = []
        for cond in filter_model.conditions:
            conditions.append(
                build_filter_condition(column, cond.type, cond.filter, cond.filterTo)
            )
        operator = f" {filter_model.operator or 'AND'} "
        return f"({operator.join(conditions)})"

    # Single condition
    if filter_model.type:
        return build_filter_condition(
            column, filter_model.type, filter_model.filter, filter_model.filterTo
        )

    return "1=1"


def build_where_clause(filter_model: Optional[dict[str, ColumnFilter]]) -> str:
    """Build complete WHERE clause from AG Grid filter model."""
    if not filter_model:
        return "1=1"

    conditions = []
    for column, col_filter in filter_model.items():
        conditions.append(build_column_filter(column, col_filter))

    return " AND ".join(conditions) if conditions else "1=1"


def build_order_clause(sort_model: Optional[list[SortItem]]) -> str:
    """Build ORDER BY clause from AG Grid sort model."""
    if not sort_model:
        return ""

    order_parts = []
    for sort_item in sort_model:
        direction = "ASC" if sort_item.sort == "asc" else "DESC"
        order_parts.append(f'"{sort_item.colId}" {direction}')

    return f"ORDER BY {', '.join(order_parts)}" if order_parts else ""


def query_parquet(
    filter_model: Optional[dict[str, ColumnFilter]] = None,
    sort_model: Optional[list[SortItem]] = None,
    columns: Optional[list[str]] = None,
    offset: int = 0,
    limit: int = 100
) -> pd.DataFrame:
    """Query parquet files with AG Grid filter and sort models."""
    col_clause = ", ".join(f'"{c}"' for c in columns) if columns else "*"
    where_clause = build_where_clause(filter_model)
    order_clause = build_order_clause(sort_model)

    query = f"""
        SELECT {col_clause}
        FROM read_parquet('data/**/*.parquet')
        WHERE {where_clause}
        {order_clause}
        LIMIT {limit} OFFSET {offset}
    """
    return conn.execute(query).fetchdf()


def get_total_count(filter_model: Optional[dict[str, ColumnFilter]] = None) -> int:
    """Get total row count with optional filters."""
    where_clause = build_where_clause(filter_model)
    query = f"""
        SELECT COUNT(*)
        FROM read_parquet('data/**/*.parquet')
        WHERE {where_clause}
    """
    result = conn.execute(query).fetchone()
    return result[0] if result else 0


def query_parquet_chunked(
    chunk_size: int = 5000,
    filter_model: Optional[dict[str, ColumnFilter]] = None,
    sort_model: Optional[list[SortItem]] = None
):
    """Yield data in chunks for memory-efficient processing."""
    offset = 0
    while True:
        df = query_parquet(
            filter_model=filter_model,
            sort_model=sort_model,
            columns=None,
            offset=offset,
            limit=chunk_size
        )
        if df.empty:
            break
        yield df
        offset += chunk_size


def stream_csv(
    chunk_size: int = 5000,
    filter_model: Optional[dict[str, ColumnFilter]] = None,
    sort_model: Optional[list[SortItem]] = None
):
    """Stream CSV data row by row for memory-efficient export."""
    first_chunk = True
    for df in query_parquet_chunked(
        chunk_size=chunk_size,
        filter_model=filter_model,
        sort_model=sort_model
    ):
        if first_chunk:
            yield df.to_csv(index=False)
            first_chunk = False
        else:
            yield df.to_csv(index=False, header=False)
