"""
In-memory job manager untuk tracking status pipeline processing.
"""
import uuid
from typing import Dict, Optional
from models.schemas import JobStatus, ClipResult, TranscriptSegment


# Global in-memory store
_jobs: Dict[str, dict] = {}


def create_job() -> str:
    """Buat job baru dan return job_id."""
    job_id = str(uuid.uuid4())
    _jobs[job_id] = {
        "job_id": job_id,
        "status": "queued",
        "progress": 0,
        "message": "Job dibuat, menunggu antrian...",
        "video_title": None,
        "video_duration": None,
        "video_thumbnail": None,
        "transcript": None,
        "clips": None,
        "error": None,
    }
    return job_id


def get_job(job_id: str) -> Optional[dict]:
    """Ambil data job berdasarkan job_id."""
    return _jobs.get(job_id)


def update_job(job_id: str, **kwargs):
    """Update field-field pada job."""
    if job_id in _jobs:
        _jobs[job_id].update(kwargs)


def set_job_error(job_id: str, error_message: str):
    """Set job ke status error."""
    update_job(
        job_id,
        status="error",
        progress=0,
        message=f"Error: {error_message}",
        error=error_message,
    )


def set_job_done(job_id: str, clips: list, transcript: list):
    """Set job ke status selesai."""
    update_job(
        job_id,
        status="done",
        progress=100,
        message="Semua klip berhasil diproses!",
        clips=clips,
        transcript=transcript,
    )


def list_jobs() -> list:
    """List semua jobs."""
    return list(_jobs.values())


def delete_job(job_id: str) -> bool:
    """Hapus data job dari in-memory store."""
    if job_id in _jobs:
        del _jobs[job_id]
        return True
    return False

