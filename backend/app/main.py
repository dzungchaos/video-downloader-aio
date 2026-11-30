import os

from dotenv import load_dotenv

load_dotenv()

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import downloader
from .jobs import job_manager
from .security import require_access_code

app = FastAPI(title="Video Extract Tool API")

allowed_origins = [o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins or ["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class JobCreateRequest(BaseModel):
    urls: list[str] = Field(min_length=1, max_length=20)
    media_type: str
    quality: str


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/qualities")
def qualities():
    return {
        "video": list(downloader.VIDEO_HEIGHT_TARGETS.keys()),
        "audio": list(downloader.AUDIO_BITRATE_TARGETS.keys()),
    }


@app.post("/api/jobs", dependencies=[Depends(require_access_code)])
def create_job(payload: JobCreateRequest):
    if payload.media_type not in ("video", "audio"):
        raise HTTPException(400, "media_type must be 'video' or 'audio'")

    targets = downloader.VIDEO_HEIGHT_TARGETS if payload.media_type == "video" else downloader.AUDIO_BITRATE_TARGETS
    if payload.quality not in targets:
        raise HTTPException(400, f"quality must be one of {list(targets.keys())}")

    urls = [u.strip() for u in payload.urls if u.strip()]
    if not urls:
        raise HTTPException(400, "At least one URL is required")

    job = job_manager.create_job(urls, payload.media_type, payload.quality)
    return {"job_id": job.id}


@app.get("/api/jobs/{job_id}", dependencies=[Depends(require_access_code)])
def get_job(job_id: str):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    return {
        "id": job.id,
        "status": job.status,
        "media_type": job.media_type,
        "quality": job.quality,
        "result_is_zip": job.result_is_zip,
        "result_filename": job.result_filename,
        "items": [
            {
                "url": i.url,
                "status": i.status,
                "title": i.title,
                "error": i.error,
                "percent": i.percent,
                "resolved_target": i.resolved_target,
                "best_available": i.best_available,
            }
            for i in job.items
        ],
    }


@app.get("/api/jobs/{job_id}/download", dependencies=[Depends(require_access_code)])
def download_job(job_id: str):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    if job.status != "done" or not job.result_path or not os.path.exists(job.result_path):
        raise HTTPException(409, "Job is not ready for download")
    media_type = "application/zip" if job.result_is_zip else "application/octet-stream"
    return FileResponse(job.result_path, media_type=media_type, filename=job.result_filename)
