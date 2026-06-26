"""
Video clipper: potong video, convert ke 9:16, dynamic speaker tracking, dan burn subtitle.
Speaker tracking: mengikuti pembicara yang aktif (wajah terbesar) secara dinamis.
"""
import os
import subprocess
# pyrefly: ignore [missing-import]
import cv2
# pyrefly: ignore [missing-import]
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


def _detect_active_speaker(frame, face_cascade, profile_cascade, upperbody_cascade, video_width: int, video_height: int) -> Optional[Tuple[int, int]]:
    """
    Deteksi "pembicara aktif" (wajah/badan terbesar) dari satu frame secara responsif dan cepat.
    Mendeteksi tubuh bagian atas (upper body), wajah depan, dan wajah samping (profile).
    """
    scale = 360.0 / video_height
    small_w = int(video_width * scale)
    small_h = 360
    small_frame = cv2.resize(frame, (small_w, small_h))

    gray = cv2.cvtColor(small_frame, cv2.COLOR_BGR2GRAY)
    
    # 1. Coba deteksi wajah depan
    faces = face_cascade.detectMultiScale(
        gray, scaleFactor=1.1, minNeighbors=4, minSize=(20, 20)
    )
    
    # 2. Coba deteksi wajah samping jika tidak ada wajah depan
    profile_faces = []
    if len(faces) == 0:
        profile_faces = profile_cascade.detectMultiScale(
            gray, scaleFactor=1.1, minNeighbors=4, minSize=(20, 20)
        )
        
    # 3. Coba deteksi tubuh bagian atas (upper body)
    upper_bodies = []
    try:
        upper_bodies = upperbody_cascade.detectMultiScale(
            gray, scaleFactor=1.1, minNeighbors=3, minSize=(40, 40)
        )
    except Exception:
        pass

    # Kumpulkan semua kandidat deteksi
    candidates = []
    for (x, y, w, h) in faces:
        candidates.append(("face", x, y, w, h))
    for (x, y, w, h) in profile_faces:
        candidates.append(("profile", x, y, w, h))
    for (x, y, w, h) in upper_bodies:
        candidates.append(("upperbody", x, y, w, h))

    if len(candidates) == 0:
        return None

    # Pisahkan deteksi wajah dan tubuh
    detected_faces = [c for c in candidates if c[0] in ("face", "profile")]
    detected_bodies = [c for c in candidates if c[0] == "upperbody"]
    
    if detected_faces:
        # Pilih wajah terbesar
        largest_face = max(detected_faces, key=lambda c: c[3] * c[4])
        _, fx, fy, fw, fh = largest_face
        cx = fx + fw // 2
        cy = fy + fh // 2
        
        # Jika ada tubuh bagian atas terdeteksi, seimbangkan posisi X agar orangnya benar-benar di tengah
        if detected_bodies:
            # Cari body terdekat secara horizontal
            best_body = min(detected_bodies, key=lambda b: abs((b[1] + b[3]//2) - cx))
            bx = best_body[1] + best_body[3] // 2
            # Rata-rata X wajah dan X badan
            cx = int((cx + bx) / 2)
            # Turunkan sedikit posisi Y agar mencakup dada/badan lebih baik
            by = best_body[2] + best_body[4] // 2
            cy = int((cy * 0.7) + (by * 0.3))
            
        cx_scaled = int(cx / scale)
        cy_scaled = int(cy / scale)
        return (cx_scaled, cy_scaled)
        
    elif detected_bodies:
        # Jika hanya tubuh bagian atas yang terdeteksi
        largest_body = max(detected_bodies, key=lambda c: c[3] * c[4])
        _, bx, by, bw, bh = largest_body
        cx = bx + bw // 2
        cy = by + bh // 3  # Ambil sepertiga atas tubuh untuk menyeimbangkan kepala dan bahu
        
        cx_scaled = int(cx / scale)
        cy_scaled = int(cy / scale)
        return (cx_scaled, cy_scaled)

    return None


def _detect_motion_center(prev_gray, gray) -> Optional[Tuple[int, int]]:
    """Deteksi koordinat pusat gerakan (motion) antara dua frame grayscale."""
    if prev_gray is None or gray is None:
        return None
    
    # Hitung absolute difference
    frame_diff = cv2.absdiff(prev_gray, gray)
    _, thresh = cv2.threshold(frame_diff, 15, 255, cv2.THRESH_BINARY)
    
    # Dilate agar contour-contour kecil menyatu
    kernel = np.ones((5, 5), np.uint8)
    thresh = cv2.dilate(thresh, kernel, iterations=1)
    
    # Cari contour gerakan
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
        
    # Rata-rata terbobot lokasi pergerakan berdasarkan luas contour
    total_x = 0.0
    total_y = 0.0
    total_area = 0.0
    
    for c in contours:
        area = cv2.contourArea(c)
        if area > 100:  # Abaikan noise gerakan sangat kecil
            M = cv2.moments(c)
            if M["m00"] > 0:
                cx = int(M["m10"] / M["m00"])
                cy = int(M["m01"] / M["m00"])
                total_x += cx * area
                total_y += cy * area
                total_area += area
                
    if total_area > 0:
        return int(total_x / total_area), int(total_y / total_area)
    return None


def get_speaker_keyframes(
    video_path: str,
    start_time: float,
    end_time: float,
    crop_w: int,
    crop_h: int,
    video_width: int,
    video_height: int,
    sample_interval: float = 2.5,
    content_type: str = "podcast",
) -> List[Tuple[float, int, int]]:
    """
    Sample video setiap beberapa detik dan deteksi posisi pembicara aktif atau pergerakan aksi (sports).
    Returns list of (clip_time, crop_x, crop_y) — posisi crop di setiap keyframe.
    """
    face_cascade = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )
    
    # Load cascade tambahan dengan aman
    profile_path = os.path.join(cv2.data.haarcascades, "haarcascade_profileface.xml")
    profile_cascade = cv2.CascadeClassifier(profile_path) if os.path.exists(profile_path) else face_cascade
    
    upperbody_path = os.path.join(cv2.data.haarcascades, "haarcascade_upperbody.xml")
    upperbody_cascade = cv2.CascadeClassifier(upperbody_path) if os.path.exists(upperbody_path) else face_cascade

    cap = cv2.VideoCapture(video_path)
    duration = end_time - start_time
    keyframes = []

    # Default center (jika belum ada wajah/badan/gerakan yang terdeteksi)
    default_x = (video_width - crop_w) // 2
    default_y = max(0, (video_height - crop_h) // 3)  # Sedikit ke atas dari center

    # Simpan koordinat terakhir yang valid untuk menstabilkan pergerakan kamera
    last_crop_x = default_x
    last_crop_y = default_y

    t = 0.0
    prev_gray = None
    scale = 360.0 / video_height if video_height > 0 else 1.0

    while t <= duration + 0.1:
        abs_time = start_time + t
        cap.set(cv2.CAP_PROP_POS_MSEC, abs_time * 1000)
        ret, frame = cap.read()

        if not ret:
            break

        # 1. Coba deteksi pembicara aktif (wajah / badan)
        speaker_center = _detect_active_speaker(
            frame, face_cascade, profile_cascade, upperbody_cascade, video_width, video_height
        )

        # 2. Coba deteksi pusat gerakan jika tipe olahraga atau fallback untuk tipe film/umum
        motion_center = None
        small_w = int(video_width * scale)
        small_h = 360
        if small_w > 0 and small_h > 0:
            small_frame = cv2.resize(frame, (small_w, small_h))
            gray = cv2.cvtColor(small_frame, cv2.COLOR_BGR2GRAY)
            
            # Cari motion center jika sports, atau sebagai fallback untuk non-sports ketika speaker tidak terdeteksi
            if content_type == "sports" or (speaker_center is None and content_type == "general"):
                motion_center_small = _detect_motion_center(prev_gray, gray)
                if motion_center_small:
                    mx, my = motion_center_small
                    motion_center = (int(mx / scale), int(my / scale))
            
            prev_gray = gray.copy()

        # Tentukan posisi target center berdasarkan kategori video
        target_center = None
        if content_type == "sports":
            # Olahraga memprioritaskan pergerakan (bola/pemain utama) daripada wajah
            target_center = motion_center or speaker_center
        else:
            # Podcast / Film memprioritaskan wajah pembicara aktif
            target_center = speaker_center or motion_center

        if target_center:
            cx, cy = target_center
            # Posisikan wajah/badan/gerakan secara proporsional
            crop_x = max(0, min(cx - crop_w // 2, video_width - crop_w))
            crop_y = max(0, min(cy - crop_h // 3, video_height - crop_h))
            last_crop_x = crop_x
            last_crop_y = crop_y
        else:
            # Gunakan posisi valid terakhir agar kamera tidak lompat ke tengah
            crop_x = last_crop_x
            crop_y = last_crop_y

        keyframes.append((round(t, 3), crop_x, crop_y))
        t += sample_interval

    cap.release()

    if not keyframes:
        keyframes = [(0.0, default_x, default_y)]

    print(f"[Clipper] Frame tracking: {len(keyframes)} keyframe terdeteksi (tipe: {content_type})")
    for kf in keyframes:
        print(f"[Clipper]   t={kf[0]:.1f}s → crop_x={kf[1]}, crop_y={kf[2]}")

    return keyframes


def _cluster_coordinates(values: List[int], gap: int) -> List[int]:
    """Helper untuk mengelompokkan nilai koordinat yang berdekatan."""
    sorted_vals = sorted(list(set(values)))
    if not sorted_vals:
        return []

    clusters = []
    current_cluster = [sorted_vals[0]]

    for val in sorted_vals[1:]:
        if val - current_cluster[-1] <= gap:
            current_cluster.append(val)
        else:
            clusters.append(current_cluster)
            current_cluster = [val]
    clusters.append(current_cluster)

    return [int(np.mean(cluster)) for cluster in clusters]


def _stabilize_keyframes(
    keyframes: List[Tuple[float, int, int]],
    threshold_x: int = 150,  # Gap clustering horizontal
    threshold_y: int = 100,  # Gap clustering vertikal
) -> List[Tuple[float, int, int]]:
    """
    Stabilkan pergerakan kamera dengan mendeteksi posisi jangkar tetap pembicara
    (anchor positions) lewat clustering seluruh durasi video.
    Menghilangkan goyangan akibat pembicara yang bergerak kanan-kiri sedikit.
    """
    if not keyframes:
        return keyframes

    # Ambil semua koordinat x dan y
    x_values = [kf[1] for kf in keyframes]
    y_values = [kf[2] for kf in keyframes]

    # Temukan anchor/titik pusat kerumunan koordinat
    anchors_x = _cluster_coordinates(x_values, threshold_x)
    anchors_y = _cluster_coordinates(y_values, threshold_y)

    stabilized = []
    for t, x, y in keyframes:
        # Snap ke anchor x terdekat
        stable_x = min(anchors_x, key=lambda a: abs(a - x)) if anchors_x else x
        # Snap ke anchor y terdekat
        stable_y = min(anchors_y, key=lambda a: abs(a - y)) if anchors_y else y
        stabilized.append((t, stable_x, stable_y))

    return stabilized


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
    Buat ekspresi FFmpeg untuk posisi crop pembicara.
    coord: 'x' atau 'y'
    
    Menghasilkan step-wise camera jumps (hard cuts/langsung snap ke pembicara).
    """
    idx = 1 if coord == "x" else 2

    if len(keyframes) == 1:
        return str(keyframes[0][idx])

    # Build nested if expressions dari belakang untuk step-wise snap
    result = str(keyframes[-1][idx])

    for i in range(len(keyframes) - 2, -1, -1):
        t1 = keyframes[i + 1][0]
        v0 = keyframes[i][idx]
        # Tahan posisi v0 sampai waktu t1, lalu langsung jump/cut ke posisi berikutnya
        result = f"if(lt(t,{t1:.3f}),{v0},{result})"

    return result


def _build_dynamic_vf(
    keyframes: List[Tuple[float, int, int]],
    crop_w: int,
    crop_h: int,
    target_w: int,
    target_h: int,
    subtitle_file: Optional[str],
    enhance_quality: bool = False,
) -> str:
    """
    Buat FFmpeg video filter dengan dynamic speaker tracking.
    Menggunakan piecewise linear interpolation untuk gerakan kamera smooth.
    """
    x_expr = _make_ffmpeg_crop_expr(keyframes, "x")
    y_expr = _make_ffmpeg_crop_expr(keyframes, "y")

    filters = [
        # Dynamic crop mengikuti speaker (enclose expressions in single quotes to escape commas)
        f"crop={crop_w}:{crop_h}:'{x_expr}':'{y_expr}'",
        # Scale ke 1080x1920 menggunakan filter lanczos untuk upscaling jernih
        f"scale={target_w}:{target_h}:flags=lanczos",
    ]

    if enhance_quality:
        # Peningkatan kontras & sharpness secara halus
        filters.append("eq=contrast=1.03:brightness=0.01")
        filters.append("unsharp=3:3:0.4:3:3:0.0")

    if subtitle_file and os.path.exists(subtitle_file):
        escaped = subtitle_file.replace("\\", "\\\\").replace("'", "\\'").replace(":", "\\:")
        filters.append(f"ass='{escaped}'")

    return ",".join(filters)


def _build_static_vf(
    crop_params: Optional[Tuple[int, int, int, int]],
    target_w: int,
    target_h: int,
    subtitle_file: Optional[str],
    enhance_quality: bool = False,
) -> str:
    """Fallback: static crop tanpa dynamic tracking."""
    filters = []

    if crop_params:
        cx, cy, cw, ch = crop_params
        filters.append(f"crop={cw}:{ch}:{cx}:{cy}")
        filters.append(f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase:flags=lanczos")
        filters.append(f"crop={target_w}:{target_h}")
    else:
        filters.append(f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase:flags=lanczos")
        filters.append(f"crop={target_w}:{target_h}")

    if enhance_quality:
        filters.append("eq=contrast=1.03:brightness=0.01")
        filters.append("unsharp=3:3:0.4:3:3:0.0")

    if subtitle_file and os.path.exists(subtitle_file):
        escaped = subtitle_file.replace("\\", "\\\\").replace("'", "\\'").replace(":", "\\:")
        filters.append(f"ass='{escaped}'")

    return ",".join(filters)


def _build_letterbox_vf(
    scaled_w: int,
    scaled_h: int,
    pad_x: int,
    pad_y: int,
    target_w: int,
    target_h: int,
    subtitle_file: Optional[str],
    enhance_quality: bool = False,
) -> str:
    """Buat FFmpeg video filter untuk letterboxing video asli ke canvas target."""
    filters = [
        f"scale={scaled_w}:{scaled_h}:flags=lanczos",
        f"pad={target_w}:{target_h}:{pad_x}:{pad_y}:black",
    ]

    if enhance_quality:
        filters.append("eq=contrast=1.03:brightness=0.01")
        filters.append("unsharp=3:3:0.4:3:3:0.0")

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
    video_format: str = "9:16",
    content_type: str = "podcast",
) -> str:
    """
    Potong video, convert ke 9:16 (cropped/dynamic speaker tracking atau letterboxed), burn subtitle.
    """
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    duration = end_time - start_time
    target_w, target_h = 1080, 1920

    print(f"[Clipper] Memproses klip {start_time:.1f}s–{end_time:.1f}s (durasi {duration:.1f}s)")

    # ── Dimensi video asli ────────────────────────────────────────────────────
    video_width, video_height = _get_video_dimensions(video_path)
    crop_w, crop_h = _get_crop_size(video_width, video_height, target_w, target_h)
    print(f"[Clipper] Video: {video_width}x{video_height}, crop: {crop_w}x{crop_h}")

    # Tentukan apakah video kualitas rendah (di bawah 1080p) untuk peningkatan visual
    enhance_quality = (video_height < 1080 or video_width < 1920)
    if enhance_quality:
        print("[Clipper] Input video di bawah 1080p, mengaktifkan auto-enhancement kontras & sharpness.")

    # ── Hitung dimensi scaling untuk letterbox ────────────────────────────────
    aspect_target = target_w / target_h  # 1080 / 1920
    aspect_video = video_width / video_height

    if aspect_video > aspect_target:
        # Landscape atau square: scale width ke 1080, pad atas/bawah
        scaled_w = target_w
        scaled_h = int(round(target_w / aspect_video))
        if scaled_h % 2 != 0:
            scaled_h += 1
        pad_x = 0
        pad_y = (target_h - scaled_h) // 2
    else:
        # Taller dibanding 9:16: scale height ke 1920, pad kiri/right
        scaled_h = target_h
        scaled_w = int(round(target_h * aspect_video))
        if scaled_w % 2 != 0:
            scaled_w += 1
        pad_x = (target_w - scaled_w) // 2
        pad_y = 0

    # ── Generate subtitle ─────────────────────────────────────────────────────
    words = get_words_in_range_from_segments(segments, start_time, end_time)
    if subtitle_style != "none" and not subtitle_file and words:
        subtitle_dir = os.path.dirname(output_path)
        clip_basename = os.path.splitext(os.path.basename(output_path))[0]
        subtitle_file = os.path.join(subtitle_dir, f"sub_{clip_basename}.ass")
        try:
            custom_margin_v = None
            if video_format == "original":
                # Cari target font size
                font_size = 90
                if subtitle_style == "reels":
                    font_size = 80
                elif subtitle_style == "shorts":
                    font_size = 95
                
                b_height = target_h - (pad_y + scaled_h)
                if b_height > 100:
                    custom_margin_v = max(10, b_height // 2 - font_size // 3)
            
            generate_ass_subtitle(
                words, start_time, subtitle_file, style=subtitle_style, custom_margin_v=custom_margin_v
            )
            print(f"[Clipper] Subtitle: {len(words)} kata, custom_margin_v: {custom_margin_v}")
        except Exception as e:
            print(f"[Clipper] Warning subtitle: {e}")
            subtitle_file = None

    # ── Video filter selection ────────────────────────────────────────────────
    vf_used = "dynamic"
    if video_format == "original":
        vf_used = "letterbox"
        vf = _build_letterbox_vf(scaled_w, scaled_h, pad_x, pad_y, target_w, target_h, subtitle_file, enhance_quality)
    else:
        # ── Dynamic speaker tracking ──────────────────────────────────────────────
        try:
            raw_keyframes = get_speaker_keyframes(
                video_path, start_time, end_time,
                crop_w, crop_h, video_width, video_height,
                sample_interval=0.5,
                content_type=content_type,
            )
            # Stabilkan keyframe untuk mencegah goyang/jitter saat orang yang sama berbicara
            stabilized_kf = _stabilize_keyframes(raw_keyframes, threshold_x=150)
            # Haluskan gerakan kamera (window=0 agar kamera sat-set langsung tracking tanpa lagging di tengah)
            smooth_kf = _smooth_keyframes(stabilized_kf, window=0)
            vf = _build_dynamic_vf(smooth_kf, crop_w, crop_h, target_w, target_h, subtitle_file, enhance_quality)
        except Exception as e:
            print(f"[Clipper] Warning speaker tracking: {e}, pakai static crop")
            vf = _build_static_vf(None, target_w, target_h, subtitle_file, enhance_quality)
            vf_used = "static"

    # ── FFmpeg command ────────────────────────────────────────────────────────
    def run_ffmpeg(vf_filter: str, out_path: str, preset: str = "fast", crf: int = 18) -> bool:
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

    # Attempt 1: dynamic tracking/letterbox + subtitle
    if run_ffmpeg(vf, output_path):
        print(f"[Clipper] ✅ Berhasil ({vf_used})")
        return output_path

    # Attempt 2: retry tanpa subtitle
    if subtitle_file:
        print("[Clipper] Retry tanpa subtitle...")
        if video_format == "original":
            vf_nosub = _build_letterbox_vf(scaled_w, scaled_h, pad_x, pad_y, target_w, target_h, None, enhance_quality)
        else:
            if vf_used == "dynamic":
                vf_nosub = _build_dynamic_vf(smooth_kf, crop_w, crop_h, target_w, target_h, None, enhance_quality)
            else:
                vf_nosub = _build_static_vf(None, target_w, target_h, None, enhance_quality)
        if run_ffmpeg(vf_nosub, output_path):
            print("[Clipper] ✅ Berhasil tanpa subtitle")
            return output_path

    # Attempt 3: simple scale+crop (paling aman)
    print("[Clipper] Retry dengan simple scale+crop...")
    simple_vf = f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase:flags=lanczos,crop={target_w}:{target_h}"
    if enhance_quality:
        simple_vf += ",eq=contrast=1.03:brightness=0.01,unsharp=3:3:0.4:3:3:0.0"
    if run_ffmpeg(simple_vf, output_path, preset="veryfast", crf=22):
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
