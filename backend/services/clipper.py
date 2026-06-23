"""
Video clipper: potong video, convert ke 9:16, face tracking, dan burn subtitle.
Menggunakan FFmpeg + OpenCV untuk face detection dan auto-reframe.
"""
import os
import subprocess
import cv2
import numpy as np
from typing import List, Optional, Tuple

from models.schemas import TranscriptSegment, WordTimestamp
from services.subtitle import generate_ass_subtitle


def get_words_in_range_from_segments(
    segments: List[TranscriptSegment], start: float, end: float
) -> List[WordTimestamp]:
    """Ambil words dari segmen dalam range waktu tertentu."""
    words = []
    for seg in segments:
        if seg.end < start or seg.start > end:
            continue
        for w in (seg.words or []):
            if w.start >= start - 0.5 and w.end <= end + 0.5:
                words.append(w)
    return words


def detect_face_crop_params(
    video_path: str, start_time: float, sample_duration: float = 3.0
) -> Optional[Tuple[int, int, int, int]]:
    """
    Deteksi wajah dari beberapa frame dan return crop coordinates untuk 9:16.
    Returns (x, y, width, height) atau None jika tidak ada wajah.
    """
    try:
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return None

        face_cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        face_cascade = cv2.CascadeClassifier(face_cascade_path)

        cap.set(cv2.CAP_PROP_POS_MSEC, start_time * 1000)
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        video_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        video_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        if video_width == 0 or video_height == 0:
            cap.release()
            return None

        face_centers = []
        frame_count = 0
        max_frames = int(fps * min(sample_duration, 3))

        while frame_count < max_frames:
            ret, frame = cap.read()
            if not ret:
                break

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = face_cascade.detectMultiScale(
                gray, scaleFactor=1.1, minNeighbors=5, minSize=(50, 50)
            )
            for (fx, fy, fw, fh) in faces:
                face_centers.append((fx + fw // 2, fy + fh // 2))

            frame_count += 1

        cap.release()

        if not face_centers:
            return None

        avg_cx = int(np.mean([c[0] for c in face_centers]))
        avg_cy = int(np.mean([c[1] for c in face_centers]))

        # Hitung crop 9:16 dari dimensi original
        target_aspect = 9 / 16  # width/height

        if video_width / video_height > target_aspect:
            # Video lebih lebar dari 9:16 → potong kiri/kanan
            crop_height = video_height
            crop_width = int(crop_height * target_aspect)
        else:
            # Video lebih tinggi dari 9:16 (atau sudah 9:16) → potong atas/bawah
            crop_width = video_width
            crop_height = int(crop_width / target_aspect)

        # Pastikan tidak melebihi dimensi video
        crop_width = min(crop_width, video_width)
        crop_height = min(crop_height, video_height)

        # Center crop pada wajah (wajah di 1/3 bagian atas frame)
        crop_x = max(0, min(avg_cx - crop_width // 2, video_width - crop_width))
        crop_y = max(0, min(avg_cy - crop_height // 3, video_height - crop_height))

        print(f"[Clipper] Wajah terdeteksi di ({avg_cx}, {avg_cy}), crop: {crop_x},{crop_y},{crop_width}x{crop_height}")
        return (crop_x, crop_y, crop_width, crop_height)

    except Exception as e:
        print(f"[Clipper] Face detection error: {e}")
        return None


def _build_vf_chain(
    crop_params: Optional[Tuple[int, int, int, int]],
    subtitle_file: Optional[str],
    target_w: int = 1080,
    target_h: int = 1920,
) -> str:
    """
    Build FFmpeg video filter chain untuk convert ke 9:16.
    
    Strategi:
    - Jika ada face crop: crop ke area wajah dulu, lalu scale+pad ke target
    - Jika tidak ada face: scale UP untuk memenuhi target, lalu center crop
    """
    filters = []

    if crop_params:
        cx, cy, cw, ch = crop_params
        # 1. Crop ke area wajah
        filters.append(f"crop={cw}:{ch}:{cx}:{cy}")
        # 2. Scale agar memenuhi 1080x1920 (scale UP jika perlu)
        filters.append(f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase")
        # 3. Crop ke tepat 1080x1920
        filters.append(f"crop={target_w}:{target_h}")
    else:
        # Tanpa face detection:
        # 1. Scale UP agar setidaknya salah satu dimensi = target (cover mode)
        #    force_original_aspect_ratio=increase: scale hingga video MEMENUHI area target
        filters.append(f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase")
        # 2. Center crop ke tepat target
        filters.append(f"crop={target_w}:{target_h}")

    # 3. Tambahkan subtitle jika ada
    if subtitle_file and os.path.exists(subtitle_file):
        # Escape khusus untuk FFmpeg filter: single quote dan backslash
        escaped = subtitle_file.replace("\\", "\\\\").replace("'", "\\'").replace(":", "\\:")
        filters.append(f"ass='{escaped}'")

    return ",".join(filters)


def create_clip(
    video_path: str,
    start_time: float,
    end_time: float,
    output_path: str,
    segments: List[TranscriptSegment],
    subtitle_style: str = "tiktok",
    subtitle_file: Optional[str] = None,
) -> str:
    """
    Potong video, convert ke 9:16 vertikal, dan burn subtitle.
    """
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    duration = end_time - start_time

    print(f"[Clipper] Memproses klip {start_time:.1f}s - {end_time:.1f}s (durasi: {duration:.1f}s)")

    # 1. Deteksi wajah
    crop_params = detect_face_crop_params(video_path, start_time)

    # 2. Generate subtitle ASS jika belum ada
    words = get_words_in_range_from_segments(segments, start_time, end_time)
    if not subtitle_file and words:
        subtitle_dir = os.path.dirname(output_path)
        os.makedirs(subtitle_dir, exist_ok=True)
        subtitle_file = os.path.join(subtitle_dir, f"sub_{os.path.basename(output_path)}.ass")
        try:
            generate_ass_subtitle(words, start_time, subtitle_file, style=subtitle_style)
        except Exception as e:
            print(f"[Clipper] Warning: gagal generate subtitle: {e}")
            subtitle_file = None

    # 3. Build filter chain
    vf = _build_vf_chain(crop_params, subtitle_file)

    # 4. FFmpeg command
    cmd = [
        "ffmpeg", "-y",
        "-ss", f"{start_time:.3f}",
        "-i", video_path,
        "-t", f"{duration:.3f}",
        "-vf", vf,
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "23",
        "-c:a", "aac",
        "-b:a", "128k",
        "-movflags", "+faststart",
        output_path,
    ]

    print(f"[Clipper] FFmpeg: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode == 0:
        print(f"[Clipper] ✅ Klip berhasil: {output_path}")
        return output_path

    print(f"[Clipper] ❌ FFmpeg gagal (rc={result.returncode}):")
    print(f"[Clipper] STDERR: {result.stderr[-2000:]}")  # Last 2000 chars

    # Fallback 1: tanpa subtitle (jika subtitle yang menyebabkan error)
    if subtitle_file:
        print("[Clipper] Mencoba tanpa subtitle...")
        vf_no_sub = _build_vf_chain(crop_params, None)
        cmd_no_sub = cmd.copy()
        cmd_no_sub[cmd_no_sub.index(vf)] = vf_no_sub
        result2 = subprocess.run(cmd_no_sub, capture_output=True, text=True)
        if result2.returncode == 0:
            print("[Clipper] ✅ Berhasil tanpa subtitle")
            return output_path

    # Fallback 2: tanpa subtitle dan tanpa face crop (paling simpel)
    print("[Clipper] Mencoba mode sederhana (scale+crop saja)...")
    simple_vf = f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
    cmd_simple = [
        "ffmpeg", "-y",
        "-ss", f"{start_time:.3f}",
        "-i", video_path,
        "-t", f"{duration:.3f}",
        "-vf", simple_vf,
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "28",
        "-c:a", "aac",
        "-b:a", "96k",
        output_path,
    ]
    result3 = subprocess.run(cmd_simple, capture_output=True, text=True)
    if result3.returncode == 0:
        print("[Clipper] ✅ Berhasil dengan mode sederhana")
        return output_path

    print(f"[Clipper] STDERR fallback: {result3.stderr[-1000:]}")

    # Fallback 3: copy stream saja (tanpa re-encode, tanpa crop)
    print("[Clipper] Mencoba copy stream (tanpa encoding ulang)...")
    cmd_copy = [
        "ffmpeg", "-y",
        "-ss", f"{start_time:.3f}",
        "-i", video_path,
        "-t", f"{duration:.3f}",
        "-c", "copy",
        output_path,
    ]
    result4 = subprocess.run(cmd_copy, capture_output=True, text=True)
    if result4.returncode == 0:
        print("[Clipper] ✅ Berhasil dengan copy stream")
        return output_path

    raise RuntimeError(
        f"Semua metode clipping gagal untuk {start_time:.1f}s-{end_time:.1f}s. "
        f"FFmpeg error: {result.stderr[-500:]}"
    )


def extract_thumbnail(video_path: str, timestamp: float, output_path: str) -> str:
    """Extract thumbnail dari video pada timestamp tertentu."""
    cmd = [
        "ffmpeg", "-y",
        "-ss", str(max(0, timestamp)),
        "-i", video_path,
        "-vframes", "1",
        "-q:v", "2",
        output_path,
    ]
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode != 0:
        print(f"[Clipper] Warning thumbnail: {result.stderr.decode()[-200:]}")
    return output_path
