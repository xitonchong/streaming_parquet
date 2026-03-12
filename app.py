from fastapi import FastAPI, Query, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from typing import Literal, Optional
from datetime import datetime
from pathlib import Path
import json
import uuid
import tempfile
import threading
import time

from models import DataRequest, ColumnFilter, SortItem
from query_layer import query_parquet, query_parquet_chunked, get_total_count
import uvicorn

# Export job storage and temp directory
EXPORT_DIR = Path(tempfile.gettempdir()) / "parquet_exports"
EXPORT_DIR.mkdir(exist_ok=True)

# In-memory job store (use Redis in production)
export_jobs: dict = {}
jobs_lock = threading.Lock()


app = FastAPI()
origins = [
    "http://localhost:8000",
    "http://localhost:4200"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/api/data")
async def get_data(request: DataRequest):
    """
    Fetch paginated data with optional filtering and sorting.

    Uses AG Grid filter/sort model format.
    """
    offset = (request.page - 1) * request.pageSize

    df = query_parquet(
        filter_model=request.filterModel,
        sort_model=request.sortModel,
        columns=None,
        offset=offset,
        limit=request.pageSize
    )

    total = get_total_count(filter_model=request.filterModel)

    # Use pandas to_json which handles NaN properly, then parse back
    rows = json.loads(df.to_json(orient="records"))

    return {
        "totalRows": total,
        "rows": rows,
    }


def write_export_file(
    job_id: str,
    file_path: Path,
    format: str,
    filter_model: Optional[dict[str, ColumnFilter]] = None,
    sort_model: Optional[list[SortItem]] = None
):
    """Background task to write export data to file."""
    try:
        with jobs_lock:
            export_jobs[job_id]["status"] = "processing"

        rows_written = 0
        with open(file_path, "w") as f:
            if format == "csv":
                first_chunk = True
                for df in query_parquet_chunked(
                    chunk_size=5000,
                    filter_model=filter_model,
                    sort_model=sort_model
                ):
                    if first_chunk:
                        f.write(df.to_csv(index=False))
                        first_chunk = False
                    else:
                        f.write(df.to_csv(index=False, header=False))
                    rows_written += len(df)
                    with jobs_lock:
                        export_jobs[job_id]["rows_written"] = rows_written
            else:  # json
                f.write("[")
                first = True
                for chunk in query_parquet_chunked(
                    chunk_size=5000,
                    filter_model=filter_model,
                    sort_model=sort_model
                ):
                    if not first:
                        f.write(",")
                    # Use pandas to_json which handles NaN properly
                    chunk_json = chunk.to_json(orient="records")
                    # Remove outer brackets to append to array
                    f.write(chunk_json[1:-1])
                    first = False
                    rows_written += len(chunk)
                    with jobs_lock:
                        export_jobs[job_id]["rows_written"] = rows_written
                f.write("]")

        file_size = file_path.stat().st_size
        with jobs_lock:
            export_jobs[job_id].update({
                "status": "ready",
                "file_size": file_size,
                "completed_at": datetime.now().isoformat()
            })
    except Exception as e:
        with jobs_lock:
            export_jobs[job_id].update({
                "status": "failed",
                "error": str(e)
            })


def cleanup_old_exports(max_age_hours: int = 1):
    """Remove export files older than max_age_hours."""
    now = time.time()
    for file_path in EXPORT_DIR.glob("*"):
        if now - file_path.stat().st_mtime > max_age_hours * 3600:
            file_path.unlink(missing_ok=True)
            job_id = file_path.stem.split("_")[0]
            with jobs_lock:
                export_jobs.pop(job_id, None)


class ExportRequest(DataRequest):
    """Export request extends DataRequest with format."""
    format: Literal["json", "csv"] = "csv"


@app.post("/api/data/export")
async def start_export(
    background_tasks: BackgroundTasks,
    request: ExportRequest
):
    """
    Start an export job with optional filters and sorting.
    Returns job_id to check status and download.
    """
    cleanup_old_exports()

    job_id = str(uuid.uuid4())[:8]
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{job_id}_{timestamp}.{request.format}"
    file_path = EXPORT_DIR / filename

    with jobs_lock:
        export_jobs[job_id] = {
            "job_id": job_id,
            "status": "pending",
            "format": request.format,
            "filename": f"export_{timestamp}.{request.format}",
            "file_path": str(file_path),
            "created_at": datetime.now().isoformat(),
            "rows_written": 0
        }

    background_tasks.add_task(
        write_export_file,
        job_id,
        file_path,
        request.format,
        request.filterModel,
        request.sortModel
    )

    return {
        "job_id": job_id,
        "status": "pending",
        "message": "Export started. Poll /api/data/export/{job_id}/status for progress."
    }


@app.get("/api/data/export/{job_id}/status")
async def get_export_status(job_id: str):
    """Check the status of an export job."""
    with jobs_lock:
        job = export_jobs.get(job_id)

    if not job:
        raise HTTPException(status_code=404, detail="Export job not found")

    response = {
        "job_id": job["job_id"],
        "status": job["status"],
        "format": job["format"],
        "rows_written": job["rows_written"],
        "created_at": job["created_at"]
    }

    if job["status"] == "ready":
        response["file_size"] = job["file_size"]
        response["file_size_mb"] = round(job["file_size"] / (1024 * 1024), 2)
        response["download_url"] = f"/api/data/export/{job_id}/download"
    elif job["status"] == "failed":
        response["error"] = job.get("error")

    return response


@app.get("/api/data/export/{job_id}/download")
async def download_export(job_id: str):
    """Download the exported file."""
    with jobs_lock:
        job = export_jobs.get(job_id)

    if not job:
        raise HTTPException(status_code=404, detail="Export job not found")

    if job["status"] != "ready":
        raise HTTPException(status_code=400, detail=f"Export not ready. Status: {job['status']}")

    file_path = Path(job["file_path"])
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Export file not found")

    media_type = "text/csv" if job["format"] == "csv" else "application/json"

    return FileResponse(
        path=file_path,
        filename=job["filename"],
        media_type=media_type,
        headers={"Cache-Control": "no-cache"}
    )


if __name__ == "__main__":
    uvicorn.run(app, host="localhost", port=8000)
