import duckdb 
import pandas as pd 

conn = duckdb.connect() 

def build_where(filters: dict):
    if not filters:
        return "1=1"
    conditions = []
    for key, value in filters.items():
        if isinstance(value, str):
            conditions.append(f"{key} = '{value}'")
        elif isinstance(value, (int, float)):
            conditions.append(f"{key} = {value}")
        elif isinstance(value, list):
            string_agg = ', '.join(f"'{v}'" for v in value)
            conditions.append(f"{key} IN ({string_agg})")
        else:
            raise NotImplementedError(f"filter type {type(value)} is not implemented")
    return " AND ".join(conditions)


def query_parquet_chunked(chunk_size: int = 5000, filters: dict = None):
    offset = 0
    filters = filters or {}
    while True:
        df = query_parquet(filters, columns=None, offset=offset, limit=chunk_size)
        if df.empty:
            break
        yield df
        offset += chunk_size


def stream_csv(chunk_size: int = 5000, filters: dict = None):
    """Stream CSV data row by row for memory-efficient export."""
    first_chunk = True
    for df in query_parquet_chunked(chunk_size=chunk_size, filters=filters):
        if first_chunk:
            yield df.to_csv(index=False)
            first_chunk = False
        else:
            yield df.to_csv(index=False, header=False)


def query_parquet(filters: dict, columns: list, offset: int, limit: int) -> pd.DataFrame:
    col_clause = ", ".join(columns) if columns else "*"
    where_clause = build_where(filters)  # your filter builder

    return conn.execute(f"""
        select {col_clause} 
        from read_parquet('data/**/*.parquet')
        where {where_clause}
        LIMIT {limit} OFFSET {offset}
    """).fetchdf()
