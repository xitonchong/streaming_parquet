import duckdb 

conn = duckdb.connect() 


def query_parquet(filters: dict, columns: list, offset: int, limit: int): 
    col_caluse = ", ".join(columns) if columns else "" 
    
