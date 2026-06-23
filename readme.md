# ClipperAI — AI-Powered Video Clipper (YouTube to Short-Form 9:16 Video)

ClipperAI adalah aplikasi web inovatif berbasis kecerdasan buatan (AI) yang dirancang untuk mendeteksi segmen paling menarik (potensi viral, emosi tinggi, hook kuat) dari video YouTube berdurasi panjang, memotongnya secara otomatis, mengubah rasio ke vertikal (9:16) dengan pelacakan wajah aktif (*speaker tracking*), serta menyematkan subtitle dinamis ala TikTok/Reels.

---

## 🚀 Alur Kerja Aplikasi (Pipeline Workflow)

Berikut adalah diagram alur data dari input URL hingga video siap diunduh:

```mermaid
graph TD
    A[Input URL YouTube di Frontend] -->|API POST /api/process| B(FastAPI Backend)
    B -->|Background Task| C[Step 1: Download Audio & Video via yt-dlp]
    C --> D[Step 2: Transkripsi Audio via Whisper]
    D --> E[Step 3: Analisis Segmentasi Menarik via Gemini/Groq LLM]
    E --> F[Step 4: Pemrosesan Klip via FFmpeg & OpenCV]
    F -->|Deteksi Wajah 0.5s| G(Anchor Stabilization & Jumps)
    F -->|Materi Subtitle| H(Bakar Subtitle ASS)
    G & H --> I[Simpan Output & Update State]
    I -->|SSE Stream /api/stream| J[Frontend Update Realtime]
```

---

## 🌟 Fitur Utama

1. **AI Viral Analyzer (Gemini & Groq)**
   * Menganalisis transkrip teks penuh dan memberikan penilaian segmentasi video berdasarkan skor *Engagement*, *Emotion*, *Information*, dan *Viral Potential*.
2. **Auto-Reframe 9:16 (Snappy Speaker Tracking)**
   * Menggunakan OpenCV untuk mendeteksi wajah pembicara aktif setiap **0.5 detik sekali**.
   * Memakai algoritma **Anchor-Based Clustering** untuk mengunci koordinat kamera secara mutlak agar tidak bergoyang/jitter saat pembicara bergerak sedikit.
   * Melakukan **Snap Jumps (Hard Cuts)** instan saat pembicara berganti posisi tanpa ada efek pergerakan geser (sliding) yang mengganggu pandangan.
3. **Word-by-Word Highlight Subtitles**
   * Pilihan gaya subtitle trendi: **TikTok-Style** (font Arial Black tebal, highlight kuning), **Reels-Style** (font Arial, highlight oranye), dan **Shorts-Style** (font rounded, highlight hijau lime).
   * Dilengkapi opsi **Tanpa Subtitle** (*No Subtitle*) jika pengguna ingin merekam suara mentah.
   * Menggunakan *Line Limiter* (maksimal 4 kata per baris) dan **UPPERCASE** otomatis untuk estetika premium.
4. **Encoding Berkualitas Tinggi (High-Fidelity Rendering)**
   * Pemotongan video primer diproses dengan kualitas **CRF 18** (kualitas *visually lossless* / sangat jernih).
   * Proses perbesaran resolusi (*upscaling*) horizontal ke vertikal di-render menggunakan filter interpolasi **Lanczos** untuk memastikan detail gambar tetap tajam.

---

## 🛠️ Arsitektur Proyek & Folder

Aplikasi ini dibagi menjadi dua bagian terpisah (Decoupled Architecture):

```
clipperai/
├── backend/
│   ├── main.py              # Entry point FastAPI & CORS Configuration
│   ├── requirements.txt     # Python dependencies (yt-dlp, opencv, whisper, etc.)
│   ├── models/
│   │   └── schemas.py       # Validasi tipe Pydantic (Request, Response, Enum)
│   ├── routers/
│   │   └── video.py         # Router REST API & Server-Sent Events (SSE)
│   ├── services/
│   │   ├── downloader.py    # Download stream video & audio terpisah (1080p maks)
│   │   ├── transcriber.py   # Transkripsi audio per kata menggunakan OpenAI Whisper
│   │   ├── analyzer.py      # LLM Prompt & Scoring untuk memilah momen terbaik
│   │   ├── clipper.py       # Core FFmpeg + OpenCV face detection & keyframe clustering
│   │   └── subtitle.py      # ASS script maker dengan style config & word grouping
│   └── utils/
│       └── job_manager.py   # In-memory storage & tracking state pipeline
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   │   ├── page.tsx              # Landing page (form input utama)
│   │   │   ├── process/[jobId]/      # Progress monitor real-time
│   │   │   └── results/[jobId]/      # Dashboard pemutar & download klip video
│   │   ├── components/
│   │   │   ├── URLInput.tsx          # Panel input URL YouTube + Advanced Settings
│   │   │   ├── ProgressTracker.tsx   # Visualisasi stepper progress proses backend
│   │   │   ├── ClipCard.tsx          # Card detail klip, preview video & tombol unduh
│   │   │   └── TranscriptViewer.tsx  # Viewer transkrip lengkap
│   │   └── lib/
│   │       └── api.ts                # Axios API Client & definisi tipe TypeScript
```

---

## 🔌 Integrasi Frontend & Backend

Hubungan interaksi data antara Frontend (Next.js) dan Backend (FastAPI) berjalan secara asinkronus menggunakan **REST API** dan **Server-Sent Events (SSE)**:

1. **Inisiasi Job (`POST /api/process`)**
   * Pengguna menempelkan URL YouTube dan menekan tombol *Clip It!*.
   * Frontend mengirimkan request POST yang berisi: `url`, `num_clips`, `max_duration`, `subtitle_style`, dan `add_music` ke `/api/process`.
   * Backend mengonfirmasi dengan langsung mengembalikan kode UUID `job_id` unik (misal: `6a3bdd71-8cea-483e...`) dan mendelegasikan proses pengolahan video ke **FastAPI Background Task** (agar browser pengguna tidak hang atau timeout selama rendering).

2. **Real-time Status Streaming (`GET /api/stream/{job_id}`)**
   * Setelah mendapatkan `job_id`, Frontend melakukan redirect ke halaman `/process/[jobId]` dan membuka koneksi streaming real-time menggunakan **Server-Sent Events (SSE)**.
   * Backend mengirimkan log status secara asinkron seperti persentase progress dan pesan saat ini (misal: *"🎙️ Melakukan transkripsi audio..."*).
   * Hubungan streaming ini menjaga koneksi tetap hidup dan memberikan feedback yang interaktif tanpa perlu melakukan polling HTTP terus-menerus.

3. **Pengambilan Klip Hasil (`GET /api/clips/{job_id}`)**
   * Ketika backend mengabarkan status `done` melalui stream, Frontend akan dialihkan ke `/results/[jobId]`.
   * Frontend mengirimkan request GET untuk mengambil daftar klip yang berisi metadata (judul klip, rentang waktu, skor viral, alasan AI, URL video preview, dan URL download).
   * File video disajikan secara streaming langsung dari direktori output backend menggunakan `FileResponse` FastAPI.

---

## ⚙️ Panduan Setup & Instalasi

### 1. Prasyarat Sistem
* **Python 3.10+**
* **Node.js 18+**
* **FFmpeg** (Dengan dukungan `libass` untuk membakar subtitle). Pada macOS, direkomendasikan menginstall via Homebrew:
  ```bash
  brew install ffmpeg
  ```

### 2. Setup Environment Variables
Salin contoh file environment ke root project dan isi variabelnya:
```bash
cp .env.example .env
```
Edit file `.env` dan masukkan API Key:
* `GEMINI_API_KEY`: Dapatkan gratis di [Google AI Studio](https://aistudio.google.com/app/apikey).
* `GROQ_API_KEY` *(opsional)*: Untuk alternatif analisis LLM yang lebih cepat.

### 3. Setup & Menjalankan Backend (Python FastAPI)
```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```
* Swagger API Documentation: http://localhost:8000/docs

### 4. Setup & Menjalankan Frontend (Next.js)
```bash
cd ../frontend
npm install
npm run dev
```
* Website dapat dibuka pada alamat: http://localhost:3000

---

## 🛠️ Pemecahan Masalah (Troubleshooting)

* **Subtitle Tidak Muncul di Video**
  FFmpeg bawaan sistem anda mungkin tidak dikompilasi dengan pustaka `libass` yang bertugas membakar (*burn*) file ASS subtitle ke dalam video. Pastikan Anda menginstall FFmpeg versi lengkap.
* **Goyangan Kamera (Micro-jitter)**
  Pastikan backend memanggil fungsi `_stabilize_keyframes` dengan parameter `threshold_x=150` pada file `clipper.py` untuk mengelompokkan wajah pembicara secara otomatis.
