"""
Router untuk endpoint API video processing.
"""
import os
import uuid
import asyncio
from typing import AsyncGenerator
from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse, StreamingResponse
import json

from models.schemas import ProcessRequest, JobStatus, ClipResult, ClipScore
from utils.job_manager import (
    create_job, get_job, update_job, set_job_error, set_job_done, delete_job
)
from services.downloader import download_video
from services.transcriber import transcribe_audio
from services.analyzer import analyze_transcript
from services.clipper import create_clip, extract_thumbnail
from services.subtitle import get_words_in_range_from_segments

router = APIRouter(prefix="/api", tags=["video"])

# Direktori untuk menyimpan output
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "outputs")
os.makedirs(OUTPUT_DIR, exist_ok=True)


@router.post("/process")
async def process_video(request: ProcessRequest, background_tasks: BackgroundTasks):
    """
    Mulai proses pipeline: download → transkripsi → analisis → clipping.
    Return job_id untuk tracking status.
    """
    job_id = create_job()
    
    # Jalankan pipeline di background
    background_tasks.add_task(
        run_pipeline,
        job_id=job_id,
        url=request.url,
        num_clips=request.num_clips,
        max_duration=request.max_duration.value,
        subtitle_style=request.subtitle_style.value,
        video_format=request.video_format.value,
        content_type=request.content_type.value,
    )

    return {"job_id": job_id, "message": "Pipeline dimulai!"}


@router.get("/status/{job_id}")
async def get_status(job_id: str):
    """Ambil status job saat ini."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job tidak ditemukan")
    return job


@router.get("/stream/{job_id}")
async def stream_status(job_id: str):
    """Server-Sent Events untuk update status real-time."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job tidak ditemukan")

    async def event_generator() -> AsyncGenerator[str, None]:
        last_status = None
        max_wait = 600  # 10 menit timeout
        elapsed = 0

        while elapsed < max_wait:
            job = get_job(job_id)
            if not job:
                break

            current_status = json.dumps({
                "job_id": job["job_id"],
                "status": job["status"],
                "progress": job["progress"],
                "message": job["message"],
                "video_title": job.get("video_title"),
                "video_thumbnail": job.get("video_thumbnail"),
            })

            if current_status != last_status:
                yield f"data: {current_status}\n\n"
                last_status = current_status

            if job["status"] in ("done", "error"):
                break

            await asyncio.sleep(2)
            elapsed += 2

        yield "data: {\"status\": \"closed\"}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/clips/{job_id}")
async def get_clips(job_id: str):
    """Ambil daftar klip hasil processing."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job tidak ditemukan")

    if job["status"] != "done":
        return {"status": job["status"], "clips": []}

    return {"status": "done", "clips": job.get("clips", [])}


@router.get("/transcript/{job_id}")
async def get_transcript(job_id: str):
    """Ambil transkrip lengkap."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job tidak ditemukan")

    return {"transcript": job.get("transcript", [])}


@router.get("/download/{job_id}/{clip_id}")
async def download_clip(job_id: str, clip_id: str):
    """Download klip MP4."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job tidak ditemukan")

    clips = job.get("clips", [])
    clip = next((c for c in clips if c["clip_id"] == clip_id), None)

    if not clip:
        raise HTTPException(status_code=404, detail="Clip tidak ditemukan")

    output_path = clip.get("output_path")
    if not output_path or not os.path.exists(output_path):
        raise HTTPException(status_code=404, detail="File klip belum tersedia")

    filename = f"clipper_{clip_id[:8]}.mp4"
    return FileResponse(
        path=output_path,
        media_type="video/mp4",
        filename=filename,
    )


@router.get("/preview/{job_id}/{clip_id}")
async def preview_clip(job_id: str, clip_id: str):
    """Stream preview klip."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job tidak ditemukan")

    clips = job.get("clips", [])
    clip = next((c for c in clips if c["clip_id"] == clip_id), None)

    if not clip:
        raise HTTPException(status_code=404, detail="Clip tidak ditemukan")

    output_path = clip.get("output_path")
    if not output_path or not os.path.exists(output_path):
        raise HTTPException(status_code=404, detail="File klip belum tersedia")

    return FileResponse(path=output_path, media_type="video/mp4")


@router.get("/thumbnail/{job_id}/{clip_id}")
async def get_thumbnail(job_id: str, clip_id: str):
    """Ambil thumbnail klip."""
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job tidak ditemukan")

    clips = job.get("clips", [])
    clip = next((c for c in clips if c["clip_id"] == clip_id), None)

    if not clip:
        raise HTTPException(status_code=404, detail="Clip tidak ditemukan")

    thumbnail_path = clip.get("thumbnail_path")
    if thumbnail_path and os.path.exists(thumbnail_path):
        return FileResponse(path=thumbnail_path, media_type="image/jpeg")

    raise HTTPException(status_code=404, detail="Thumbnail tidak tersedia")


@router.post("/cleanup/{job_id}")
async def cleanup_job(job_id: str):
    """
    Hapus semua file output yang terkait dengan job_id (video, audio, klip).
    Hapus juga data job dari in-memory manager agar tidak menuh-menuhin RAM/memori.
    """
    job_dir = os.path.join(OUTPUT_DIR, job_id)
    if os.path.exists(job_dir):
        try:
            import shutil
            shutil.rmtree(job_dir, ignore_errors=True)
            print(f"[Cleanup] Folder output untuk job {job_id} berhasil dihapus.")
        except Exception as e:
            print(f"[Cleanup] Error saat menghapus folder output untuk job {job_id}: {e}")
            raise HTTPException(status_code=500, detail=f"Gagal menghapus file: {e}")

    # Hapus juga dari database/in-memory store
    deleted = delete_job(job_id)
    if not deleted:
        print(f"[Cleanup] Job {job_id} tidak ditemukan di in-memory store.")

    return {"status": "success", "message": f"Job {job_id} dan file terkait berhasil dihapus"}


# ──────────────────────────────────────────────
# Pipeline Runner (Background Task)
# ──────────────────────────────────────────────

async def run_pipeline(
    job_id: str,
    url: str,
    num_clips: int,
    max_duration: str,
    subtitle_style: str,
    video_format: str = "9:16",
    content_type: str = "podcast",
):
    """Pipeline utama yang dijalankan di background."""
    job_dir = os.path.join(OUTPUT_DIR, job_id)
    os.makedirs(job_dir, exist_ok=True)

    try:
        # ── Step 1: Download ──
        update_job(
            job_id,
            status="downloading",
            progress=5,
            message="⬇️ Mengunduh video dari YouTube...",
        )

        loop = asyncio.get_event_loop()
        download_result = await loop.run_in_executor(
            None, download_video, url, job_dir
        )

        update_job(
            job_id,
            status="downloading",
            progress=20,
            message=f"✅ Video berhasil diunduh: {download_result.title}",
            video_title=download_result.title,
            video_duration=download_result.duration,
            video_thumbnail=download_result.thumbnail_url,
        )

        # ── Step 2: Transcribe ──
        update_job(
            job_id,
            status="transcribing",
            progress=25,
            message="🎙️ Melakukan transkripsi audio dengan Whisper...",
        )

        segments = await loop.run_in_executor(
            None,
            transcribe_audio,
            download_result.audio_path,
            "base",  # Whisper model size
        )

        # Serialize segments untuk storage
        segments_data = [
            {
                "start": seg.start,
                "end": seg.end,
                "text": seg.text,
                "words": [
                    {"word": w.word, "start": w.start, "end": w.end}
                    for w in (seg.words or [])
                ],
            }
            for seg in segments
        ]

        update_job(
            job_id,
            status="transcribing",
            progress=45,
            message=f"✅ Transkripsi selesai: {len(segments)} segmen",
            transcript=segments_data,
        )

        # ── Step 3: Analyze ──
        provider = "Groq" if os.getenv("GROQ_API_KEY") else "Gemini"
        update_job(
            job_id,
            status="analyzing",
            progress=50,
            message=f"🤖 Menganalisis konten dengan AI ({provider})...",
        )

        clips_data = await loop.run_in_executor(
            None,
            analyze_transcript,
            segments,
            download_result.title,
            num_clips,
            max_duration,
            content_type,
        )

        update_job(
            job_id,
            status="analyzing",
            progress=65,
            message=f"✅ AI menemukan {len(clips_data)} klip terbaik",
        )

        # ── Step 4: Create Clips ──
        update_job(
            job_id,
            status="clipping",
            progress=70,
            message="✂️ Memotong dan memproses klip video...",
        )

        processed_clips = []
        clips_dir = os.path.join(job_dir, "clips")
        os.makedirs(clips_dir, exist_ok=True)

        for i, clip_info in enumerate(clips_data):
            clip_id = str(uuid.uuid4())
            clip_output = os.path.join(clips_dir, f"clip_{clip_id[:8]}.mp4")
            thumbnail_output = os.path.join(clips_dir, f"thumb_{clip_id[:8]}.jpg")

            progress = 70 + int((i / len(clips_data)) * 25)
            update_job(
                job_id,
                status="clipping",
                progress=progress,
                message=f"✂️ Memproses klip {i+1}/{len(clips_data)}: {clip_info['title']}",
            )

            try:
                # Buat klip
                await loop.run_in_executor(
                    None,
                    create_clip,
                    download_result.video_path,
                    clip_info["start_time"],
                    clip_info["end_time"],
                    clip_output,
                    segments,
                    subtitle_style,
                    None,
                    video_format,
                    content_type,
                )

                # Extract thumbnail
                mid_time = clip_info["start_time"] + clip_info["duration"] / 2
                await loop.run_in_executor(
                    None,
                    extract_thumbnail,
                    clip_output,
                    1.0,  # 1 detik dari awal klip
                    thumbnail_output,
                )

                clip_status = "done"
            except Exception as e:
                print(f"[Pipeline] Error membuat klip {i+1}: {e}")
                clip_status = "error"

            score = clip_info["score"]
            processed_clips.append({
                "clip_id": clip_id,
                "job_id": job_id,
                "title": clip_info["title"],
                "start_time": clip_info["start_time"],
                "end_time": clip_info["end_time"],
                "duration": clip_info["duration"],
                "transcript_text": clip_info["transcript_text"],
                "reason": clip_info.get("reason", ""),
                "score": score,
                "output_path": clip_output if clip_status == "done" else None,
                "thumbnail_path": thumbnail_output if os.path.exists(thumbnail_output) else None,
                "preview_url": f"/api/preview/{job_id}/{clip_id}",
                "download_url": f"/api/download/{job_id}/{clip_id}",
                "thumbnail_url": f"/api/thumbnail/{job_id}/{clip_id}",
                "status": clip_status,
            })

        # ── Done ──
        set_job_done(job_id, processed_clips, segments_data)
        print(f"[Pipeline] Job {job_id} selesai! {len(processed_clips)} klip dibuat.")

    except Exception as e:
        import traceback
        print(f"[Pipeline] Fatal error untuk job {job_id}: {e}")
        print(traceback.format_exc())
        set_job_error(job_id, str(e))
