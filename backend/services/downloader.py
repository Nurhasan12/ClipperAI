"""
YouTube video downloader menggunakan yt-dlp.
Pendekatan: simpel, robust, selalu berhasil download.
"""
import os
import subprocess
import yt_dlp
from models.schemas import DownloadResult


def _get_cookie_opts() -> dict:
    """
    Coba dapatkan cookies dari browser yang tersedia.
    Return dict kosong jika tidak ada browser yang cocok.
    """
    for browser in ["chrome", "safari", "firefox", "edge"]:
        try:
            test_opts = {
                "quiet": True,
                "cookiesfrombrowser": (browser, None, None, None),
            }
            with yt_dlp.YoutubeDL(test_opts):
                pass
            print(f"[Downloader] Menggunakan cookies dari {browser}")
            return {"cookiesfrombrowser": (browser, None, None, None)}
        except Exception:
            continue
    print("[Downloader] Tidak ada browser cookies, lanjut tanpa cookies")
    return {}


def download_video(url: str, output_dir: str) -> DownloadResult:
    """
    Download video YouTube dan ekstrak audio untuk Whisper.
    Menggunakan format 'best' sebagai fallback universal.
    """
    os.makedirs(output_dir, exist_ok=True)

    # Dapatkan cookies dari browser (fix 403)
    cookie_opts = _get_cookie_opts()

    # Base opts — seminimal mungkin agar tidak ada konflik
    common_opts = {
        "quiet": True,
        "no_warnings": True,
        "retries": 5,
        "http_headers": {
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
        },
        **cookie_opts,
    }

    # ── Step 1: Extract metadata (tanpa download, tanpa format spec) ──────────
    print(f"[Downloader] Mengambil metadata: {url}")
    meta_opts = {
        **common_opts,
        # JANGAN set "format" di sini — biarkan yt-dlp pilih sendiri
        # agar extract_info tidak gagal validasi format
    }

    metadata = {"title": "Video", "duration": 0, "thumbnail": None, "channel": ""}
    try:
        with yt_dlp.YoutubeDL(meta_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            if info:
                metadata["title"] = info.get("title", "Video")
                metadata["duration"] = float(info.get("duration") or 0)
                metadata["thumbnail"] = info.get("thumbnail")
                metadata["channel"] = info.get("channel", "")
        print(f"[Downloader] Judul: {metadata['title']} ({metadata['duration']:.0f}s)")
    except Exception as e:
        print(f"[Downloader] Warning metadata: {e}, lanjut download...")

    # ── Step 2: Download video ─────────────────────────────────────────────────
    video_path = os.path.join(output_dir, "video.mp4")

    # Coba beberapa format dari yang terbaik ke yang paling universal
    format_attempts = [
        "bestvideo[height<=1080]+bestaudio/best",   # Terbaik, pisah stream
        "bestvideo+bestaudio/best",                  # Tanpa batasan resolusi
        "best[height<=1080]/best",                   # Single stream max 1080p
        "best",                                      # Apapun yang ada (ALWAYS works)
    ]

    video_downloaded = False
    for fmt in format_attempts:
        try:
            print(f"[Downloader] Mencoba format: {fmt}")
            video_opts = {
                **common_opts,
                "format": fmt,
                "outtmpl": os.path.join(output_dir, "video.%(ext)s"),
                "merge_output_format": "mp4",
            }
            with yt_dlp.YoutubeDL(video_opts) as ydl:
                ydl.download([url])
            video_downloaded = True
            print(f"[Downloader] Video berhasil didownload dengan format: {fmt}")
            break
        except Exception as e:
            print(f"[Downloader] Format '{fmt}' gagal: {e}, mencoba format berikutnya...")
            continue

    if not video_downloaded:
        raise RuntimeError(
            "Gagal download video setelah mencoba semua format. "
            "Pastikan URL valid dan video tidak terkunci/private."
        )

    # Cari file video yang didownload
    actual_video_path = None
    for f in os.listdir(output_dir):
        if f.startswith("video") and (f.endswith(".mp4") or f.endswith(".mkv") or f.endswith(".webm")):
            actual_video_path = os.path.join(output_dir, f)
            break

    if not actual_video_path:
        # Fallback: ambil file video apapun
        for f in os.listdir(output_dir):
            fp = os.path.join(output_dir, f)
            if os.path.isfile(fp) and f.split(".")[-1] in ("mp4", "mkv", "webm", "mov"):
                actual_video_path = fp
                break

    if not actual_video_path:
        raise FileNotFoundError(f"File video tidak ditemukan di {output_dir}")

    # Konversi ke mp4 jika bukan mp4
    if not actual_video_path.endswith(".mp4"):
        converted = os.path.join(output_dir, "video.mp4")
        subprocess.run(
            ["ffmpeg", "-i", actual_video_path, "-c", "copy", converted, "-y"],
            capture_output=True, check=True
        )
        actual_video_path = converted

    # ── Step 3: Extract audio WAV untuk Whisper ────────────────────────────────
    audio_path = os.path.join(output_dir, "audio.wav")
    print("[Downloader] Mengekstrak audio untuk transkripsi...")
    subprocess.run(
        [
            "ffmpeg", "-i", actual_video_path,
            "-vn",                  # Tidak ada video
            "-acodec", "pcm_s16le", # WAV PCM 16-bit
            "-ar", "16000",         # 16kHz (optimal untuk Whisper)
            "-ac", "1",             # Mono
            audio_path,
            "-y",                   # Overwrite
        ],
        check=True,
        capture_output=True,
    )

    print(f"[Downloader] ✅ Selesai! Video: {actual_video_path}, Audio: {audio_path}")

    return DownloadResult(
        video_path=actual_video_path,
        audio_path=audio_path,
        title=metadata["title"],
        duration=metadata["duration"],
        thumbnail_url=metadata.get("thumbnail"),
        channel=metadata.get("channel"),
    )
