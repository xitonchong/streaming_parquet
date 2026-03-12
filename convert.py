import duckdb 



filepath = "./data/Electric_Vehicle_Population_Data.csv"

duckdb.execute(f"""
    COPY (select * from read_csv('{filepath}'))
    TO 'data/EletricCars'
    (FORMAT PARQUET, PARTITION_BY (State), ROW_GROUP_SIZE 1_000_000)            
""")