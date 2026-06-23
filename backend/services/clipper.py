"""
Video clipper: potong video, convert ke 9:16, dynamic speaker tracking, dan burn subtitle.
Speaker tracking: mengikuti pembicara yang aktif (wajah terbesar) secara dinamis.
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


def _get_video_dimensions(video_path: str) -> Tuple[int, int]:
    """Ambil lebar dan tinggi video."""
    cap = cv2.VideoCapture(video_path)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    return w, h


def _get_crop_size(video_width: int, video_height: int, target_w: int = 1080, target_h: int = 1920) -> Tuple[int, int]:
    """Hitung ukuran crop 9:16 yang proporsional."""
    target_aspect = target_w / target_h  # 9/16
    vid_aspect = video_width / video_height

    if vid_aspect > target_aspect:
        # Landscape → potong kiri/kanan
        crop_h = video_height
        crop_w = int(crop_h * target_aspect)
    else:
        # Portrait / square → potong atas/bawah
        crop_w = video_width
        crop_h = int(crop_w / target_aspect)

    return min(crop_w, video_width), min(crop_h, video_height)


def _detect_active_speaker(frame, face_cascade, video_width: int, video_height: int) -> Optional[Tuple[int, int]]:
    """
    Deteksi "pembicara aktif" dari satu frame.
    Heuristik: wajah TERBESAR = paling dekat ke kamera = sedang aktif berbicara.
    Returns (center_x, center_y) atau None.
    """
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces = face_cascade.detectMultiScale(
        gray, scaleFactor=1.1, minNeighbors=4, minSize=(30, 30)
    )

    if len(faces) == 0:
        return None

    if len(faces) == 1:
        fx, fy, fw, fh = faces[0]
        return (fx + fw // 2, fy + fh // 2)

    # Banyak wajah: pilih yang terbesar (paling dekat kamera = aktif bicara)
    largest = max(faces, key=lambda f: f[2] * f[3])
    fx, fy, fw, fh = largest
    return (fx + fw // 2, fy + fh // 2)


def get_speaker_keyframes(
    video_path: str,
    start_time: float,
    end_time: float,
    crop_w: int,
    crop_h: int,
    video_width: int,
    video_height: int,
    sample_interval: float = 2.5,
) -> List[Tuple[float, int, int]]:
    """
    Sample video setiap beberapa detik dan deteksi posisi pembicara aktif.
    Returns list of (clip_time, crop_x, crop_y) — posisi crop di setiap keyframe.
    """
    face_cascade = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )

    cap = cv2.VideoCapture(video_path)
    duration = end_time - start_time
    keyframes = []

    # Default center (jika tidak ada wajah)
    default_x = (video_width - crop_w) // 2
    default_y = max(0, (video_height - crop_h) // 3)  # Sedikit ke atas dari center

    t = 0.0
    while t <= duration + 0.1:
        abs_time = start_time + t
        cap.set(cv2.CAP_PROP_POS_MSEC, abs_time * 1000)
        ret, frame = cap.read()

        if not ret:
            break

        speaker_center = _detect_active_speaker(frame, face_cascade, video_width, video_height)

        if speaker_center:
            cx, cy = speaker_center
            # Posisikan wajah di 1/3 atas frame
            crop_x = max(0, min(cx - crop_w // 2, video_width - crop_w))
            crop_y = max(0, min(cy - crop_h // 3, video_height - crop_h))
        else:
            crop_x = default_x
            crop_y = default_y

        keyframes.append((round(t, 3), crop_x, crop_y))
        t += sample_interval

    cap.release()

    if not keyframes:
        keyframes = [(0.0, default_x, default_y)]

    print(f"[Clipper] Speaker tracking: {len(keyframes)} keyframe terdeteksi")
    for kf in keyframes:
        print(f"[Clipper]   t={kf[0]:.1f}s → crop_x={kf[1]}, crop_y={kf[2]}")

    return keyframes


def _smooth_keyframes(keyframes: List[Tuple[float, int, int]], window: int = 2) -> List[Tuple[float, int, int]]:
    """
    Haluskan pergerakan kamera dengan moving average.
    Mencegah jump yang terlalu tiba-tiba saat pergantian speaker.
    """
    if len(keyframes) <= 2:
        return keyframes

    smoothed = []
    n = len(keyframes)
    for i in range(n):
        lo = max(0, i - window)
        hi = min(n - 1, i + window)
        nearby = keyframes[lo:hi + 1]
        avg_x = int(np.mean([kf[1] for kf in nearby]))
        avg_y = int(np.mean([kf[2] for kf in nearby]))
        smoothed.append((keyframes[i][0], avg_x, avg_y))

    return smoothed


def _make_ffmpeg_crop_expr(keyframes: List[Tuple[float, int, int]], coord: str) -> str:
    """
    Buat ekspresi FFmpeg untuk interpolasi linear posisi crop.
    coord: 'x' atau 'y'
    
    Menghasilkan: if(lt(t,t1), v0+(v1-v0)*(t-t0)/(t1-t0), if(lt(t,t2),...))
    yang merupakan piecewise linear interpolation.
    """
    idx = 1 if coord == "x" else 2

    if len(keyframes) == 1:
        return str(keyframes[0][idx])

    # Build nested if expressions dari belakang
    result = str(keyframes[-1][idx])

    for i in range(len(keyframes) - 2, -1, -1):
        t0 = keyframes[i][0]
        t1 = keyframes[i + 1][0]
        v0 = keyframes[i][idx]
        v1 = keyframes[i + 1][idx]
        dt = t1 - t0

        if dt <= 0:
            interp = str(v0)
        elif v0 == v1:
            interp = str(v0)
        else:
            # Linear interpolation: v0 + (v1-v0) * (t-t0) / (t1-t0)
            interp = f"{v0}+({v1 - v0})*(t-{t0:.3f})/{dt:.3f}"

        result = f"if(lt(t\\,{t1:.3f}),{interp},{result})"

    return result


def _build_dynamic_vf(
    keyframes: List[Tuple[float, int, int]],
    crop_w: int,
    crop_h: int,
    target_w: int,
    target_h: int,
    subtitle_file: Optional[str],
) -> str:
    """
    Buat FFmpeg video filter dengan dynamic speaker tracking.
    Menggunakan piecewise linear interpolation untuk gerakan kamera smooth.
    """
    x_expr = _make_ffmpeg_crop_expr(keyframes, "x")
    y_expr = _make_ffmpeg_crop_expr(keyframes, "y")

    filters = [
        # Dynamic crop mengikuti speaker
        f"crop={crop_w}:{crop_h}:{x_expr}:{y_expr}",
        # Scale ke 1080x1920
        f"scale={target_w}:{target_h}",
    ]

    if subtitle_file and os.path.exists(subtitle_file):
        escaped = subtitle_file.replace("\\", "\\\\").replace("'", "\\'").replace(":", "\\:")
        filters.append(f"ass='{escaped}'")

    return ",".join(filters)


def _build_static_vf(
    crop_params: Optional[Tuple[int, int, int, int]],
    target_w: int,
    target_h: int,
    subtitle_file: Optional[str],
) -> str:
    """Fallback: static crop tanpa dynamic tracking."""
    filters = []

    if crop_params:
        cx, cy, cw, ch = crop_params
        filters.append(f"crop={cw}:{ch}:{cx}:{cy}")
        filters.append(f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase")
        filters.append(f"crop={target_w}:{target_h}")
    else:
        filters.append(f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase")
        filters.append(f"crop={target_w}:{target_h}")

    if subtitle_file and os.path.exists(subtitle_file):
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
    Potong video, convert ke 9:16 dengan dynamic speaker tracking, burn subtitle.
    """
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    duration = end_time - start_time
    target_w, target_h = 1080, 1920

    print(f"[Clipper] Memproses klip {start_time:.1f}s–{end_time:.1f}s (durasi {duration:.1f}s)")

    # ── Dimensi video asli ────────────────────────────────────────────────────
    video_width, video_height = _get_video_dimensions(video_path)
    crop_w, crop_h = _get_crop_size(video_width, video_height, target_w, target_h)
    print(f"[Clipper] Video: {video_width}x{video_height}, crop: {crop_w}x{crop_h}")

    # ── Generate subtitle ─────────────────────────────────────────────────────
    words = get_words_in_range_from_segments(segments, start_time, end_time)
    if not subtitle_file and words:
        subtitle_dir = os.path.dirname(output_path)
        subtitle_file = os.path.join(subtitle_dir, f"sub_{os.path.basename(output_path)}.ass")
        try:
            generate_ass_subtitle(words, start_time, subtitle_file, style=subtitle_style)
            print(f"[Clipper] Subtitle: {len(words)} kata")
        except Exception as e:
            print(f"[Clipper] Warning subtitle: {e}")
            subtitle_file = None

    # ── Dynamic speaker tracking ──────────────────────────────────────────────
    vf_used = "dynamic"
    try:
        raw_keyframes = get_speaker_keyframes(
            video_path, start_time, end_time,
            crop_w, crop_h, video_width, video_height,
            sample_interval=2.5,
        )
        # Haluskan gerakan kamera
        smooth_kf = _smooth_keyframes(raw_keyframes, window=1)
        vf = _build_dynamic_vf(smooth_kf, crop_w, crop_h, target_w, target_h, subtitle_file)
    except Exception as e:
        print(f"[Clipper] Warning speaker tracking: {e}, pakai static crop")
        vf = _build_static_vf(None, target_w, target_h, subtitle_file)
        vf_used = "static"

    # ── FFmpeg command ────────────────────────────────────────────────────────
    def run_ffmpeg(vf_filter: str, out_path: str, preset: str = "fast", crf: int = 23) -> bool:
        cmd = [
            "ffmpeg", "-y",
            "-ss", f"{start_time:.3f}",
            "-i", video_path,
            "-t", f"{duration:.3f}",
            "-vf", vf_filter,
            "-c:v", "libx264",
            "-preset", preset,
            "-crf", str(crf),
            "-c:a", "aac",
            "-b:a", "128k",
            "-movflags", "+faststart",
            out_path,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            print(f"[Clipper] FFmpeg error:\n{result.stderr[-1500:]}")
        return result.returncode == 0

    # Attempt 1: dynamic tracking + subtitle
    if run_ffmpeg(vf, output_path):
        print(f"[Clipper] ✅ Berhasil ({vf_used})")
        return output_path

    # Attempt 2: dynamic tracking tanpa subtitle
    if subtitle_file:
        print("[Clipper] Retry tanpa subtitle...")
        vf_nosub = vf.rsplit(",ass=", 1)[0] if ",ass=" in vf else vf
        if run_ffmpeg(vf_nosub, output_path):
            print("[Clipper] ✅ Berhasil tanpa subtitle")
            return output_path

    # Attempt 3: simple scale+crop (paling aman)
    print("[Clipper] Retry dengan simple scale+crop...")
    simple_vf = f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase,crop={target_w}:{target_h}"
    if run_ffmpeg(simple_vf, output_path, preset="ultrafast", crf=28):
        print("[Clipper] ✅ Berhasil simple mode")
        return output_path

    # Attempt 4: copy stream (tanpa encoding)
    print("[Clipper] Retry dengan stream copy...")
    cmd_copy = [
        "ffmpeg", "-y",
        "-ss", f"{start_time:.3f}",
        "-i", video_path,
        "-t", f"{duration:.3f}",
        "-c", "copy",
        output_path,
    ]
    result = subprocess.run(cmd_copy, capture_output=True, text=True)
    if result.returncode == 0:
        print("[Clipper] ✅ Berhasil stream copy")
        return output_path

    raise RuntimeError(
        f"Semua metode gagal untuk klip {start_time:.1f}s–{end_time:.1f}s"
    )


def extract_thumbnail(video_path: str, timestamp: float, output_path: str) -> str:
    """Extract thumbnail dari video."""
    cmd = [
        "ffmpeg", "-y",
        "-ss", str(max(0, timestamp)),
        "-i", video_path,
        "-vframes", "1",
        "-q:v", "2",
        output_path,
    ]
    subprocess.run(cmd, capture_output=True)
    return output_path
