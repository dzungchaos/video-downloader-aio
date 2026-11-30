import os
import shutil
import tempfile
import threading
import time
import uuid
import zipfile
from dataclasses import dataclass, field
from typing import Optional

from . import downloader

JOBS_ROOT = os.path.join(tempfile.gettempdir(), "video_extract_tool_jobs")
os.makedirs(JOBS_ROOT, exist_ok=True)


@dataclass
class ItemStatus:
    url: str
    status: str = "pending"  # pending | downloading | done | error
    title: Optional[str] = None
    error: Optional[str] = None
    percent: float = 0.0
    resolved_target: Optional[int] = None
    best_available: Optional[int] = None
    path: Optional[str] = None


@dataclass
class Job:
    id: str
    media_type: str
    quality: str
    items: list
    dir: str
    status: str = "pending"  # pending | processing | done | error
    created_at: float = field(default_factory=time.time)
    finished_at: Optional[float] = None
    result_path: Optional[str] = None
    result_is_zip: bool = False
    result_filename: Optional[str] = None


class JobManager:
    def __init__(self, ttl_minutes: int = 30):
        self._jobs: dict = {}
        self._lock = threading.Lock()
        self.ttl_seconds = ttl_minutes * 60
        threading.Thread(target=self._cleanup_loop, daemon=True).start()

    def create_job(self, urls: list, media_type: str, quality: str) -> Job:
        job_id = uuid.uuid4().hex
        job_dir = os.path.join(JOBS_ROOT, job_id)
        os.makedirs(job_dir, exist_ok=True)
        items = [ItemStatus(url=u) for u in urls]
        job = Job(id=job_id, media_type=media_type, quality=quality, items=items, dir=job_dir)
        with self._lock:
            self._jobs[job_id] = job
        threading.Thread(target=self._run_job, args=(job_id,), daemon=True).start()
        return job

    def get_job(self, job_id: str):
        with self._lock:
            return self._jobs.get(job_id)

    def _run_job(self, job_id: str) -> None:
        job = self.get_job(job_id)
        if not job:
            return
        job.status = "processing"
        any_success = False

        for item in job.items:
            item.status = "downloading"

            def progress_cb(d, item=item):
                if d.get("status") == "downloading":
                    total = d.get("total_bytes") or d.get("total_bytes_estimate")
                    downloaded = d.get("downloaded_bytes")
                    if total and downloaded:
                        item.percent = round(downloaded / total * 100, 1)
                elif d.get("status") == "finished":
                    item.percent = 100.0

            try:
                result = downloader.download_media(
                    item.url, job.media_type, job.quality, job.dir, progress_cb
                )
                item.path = result["path"]
                item.title = result["title"]
                item.resolved_target = result["resolved_target"]
                item.best_available = result["best_available"]
                item.status = "done"
                any_success = True
            except downloader.DownloadError as exc:
                item.status = "error"
                item.error = str(exc)
            except Exception as exc:
                item.status = "error"
                item.error = f"Unexpected error: {exc}"

        if not any_success:
            job.status = "error"
            job.finished_at = time.time()
            return

        done_items = [i for i in job.items if i.status == "done"]
        if len(done_items) == 1:
            job.result_path = done_items[0].path
            job.result_filename = os.path.basename(done_items[0].path)
            job.result_is_zip = False
        else:
            zip_path = os.path.join(job.dir, f"{job_id}.zip")
            used_names: set = set()
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
                for i in done_items:
                    name = os.path.basename(i.path)
                    base, ext = os.path.splitext(name)
                    suffix = 2
                    while name in used_names:
                        name = f"{base} ({suffix}){ext}"
                        suffix += 1
                    used_names.add(name)
                    zf.write(i.path, name)
            job.result_path = zip_path
            job.result_filename = f"downloads_{job_id[:8]}.zip"
            job.result_is_zip = True

        job.status = "done"
        job.finished_at = time.time()

    def _cleanup_loop(self) -> None:
        while True:
            time.sleep(60)
            now = time.time()
            with self._lock:
                stale = [
                    jid for jid, j in self._jobs.items()
                    if j.finished_at and now - j.finished_at > self.ttl_seconds
                ]
                for jid in stale:
                    job = self._jobs.pop(jid)
                    shutil.rmtree(job.dir, ignore_errors=True)


job_manager = JobManager(ttl_minutes=int(os.environ.get("JOB_TTL_MINUTES", "30")))
