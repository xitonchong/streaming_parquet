from fastapi import FastAPI
from fastapi.responses import StreamingResponse
import duckdb
import json 
from query_layer import query_parquet, query_parquet_chunked
import uvicorn



app = FastAPI() 


@app.get("/api/data")
async def get_data(
    page: int = 1, 
    pageSize: int = 1000, 
    fitlerModel: str = None, 
    sortModel: str= None
): 
    offset = page * pageSize 
    # filters = parse_filters(filterModel) 

    df = query_parquet({}, columns=None, offset=offset, limit=pageSize) 
    total = len(df)
    return { 
        "totalRows": total,
        "rows": df.to_dict(orient="records"), 
    }



@app.get("/api/data/export")
async def export_data(): 
    def generate(): 
        yield "["
        first = True
        for chunk in query_parquet_chunked(chunk_size=5000):
            if not first:
                yield ","
            yield json.dumps(chunk.to_dict(orient="records"))[1:-1]
            first = False
        yield "]"

    return StreamingResponse(generate(), media_type="application/json")


if __name__ == "__main__":
    uvicorn.run(app, host="localhost", port=8000)
