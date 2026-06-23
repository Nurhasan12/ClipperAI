# ClipperAI — Panduan Setup & Instalasi

## Prasyarat

Pastikan sudah terinstall:
- Python 3.10+ ([python.org](https://python.org))
- Node.js 18+ ([nodejs.org](https://nodejs.org))
- FFmpeg (wajib untuk video processing)
- Git

---

## 1. Install FFmpeg

```bash
# macOS
brew install ffmpeg

# Ubuntu/Debian
sudo apt install ffmpeg

# Windows
# Download dari https://ffmpeg.org/download.html
# Tambahkan ke PATH
```

---

## 2. Setup Backend (Python + FastAPI)

```bash
# Masuk ke folder backend
cd backend

# Buat virtual environment
python -m venv venv

# Aktifkan virtual environment
# macOS/Linux:
source venv/bin/activate
# Windows:
venv\Scripts\activate

# Install semua dependensi
pip install -r requirements.txt
```

> **Catatan**: `torch` dan `openai-whisper` bisa memakan waktu lama saat download pertama kali.

---

## 3. Setup Environment Variables

```bash
# Di root folder project
cp .env.example .env
```

Edit file `.env` dan isi:
- `GEMINI_API_KEY`: Dapatkan GRATIS di [Google AI Studio](https://aistudio.google.com/app/apikey)

---

## 4. Setup Frontend (Next.js)

```bash
# Masuk ke folder frontend
cd frontend

# Install dependensi Node.js
npm install
```

---

## 5. Jalankan Aplikasi

### Terminal 1 — Backend:
```bash
cd backend
source venv/bin/activate  # macOS/Linux
uvicorn main:app --reload --port 8000
```

Backend akan berjalan di: http://localhost:8000
Swagger API docs: http://localhost:8000/docs

### Terminal 2 — Frontend:
```bash
cd frontend
npm run dev
```

Frontend akan berjalan di: http://localhost:3000

---

## 6. Cara Penggunaan

1. Buka http://localhost:3000
2. Paste URL YouTube di kolom input
3. Atur pengaturan (jumlah klip, durasi, gaya subtitle)
4. Klik "Clip It!"
5. Tunggu proses selesai (beberapa menit tergantung panjang video)
6. Preview dan download klip MP4 hasilnya

---

## Troubleshooting

### FFmpeg not found
```bash
which ffmpeg  # Pastikan output berisi path
# Jika tidak ada, install dulu dengan brew install ffmpeg
```

### CUDA / GPU (opsional untuk Whisper lebih cepat)
Jika punya GPU NVIDIA, install PyTorch dengan CUDA:
```bash
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118
```

### Whisper model download
Model Whisper akan otomatis didownload saat pertama digunakan (~140MB untuk "base").
Lokasi: `~/.cache/whisper/`

### Error "GEMINI_API_KEY not found"
Pastikan file `.env` ada di folder `backend/` dan berisi API key yang valid.

---

## Struktur Folder

```
clipperai/
├── backend/
│   ├── main.py              # FastAPI entry point
│   ├── requirements.txt     # Python dependencies
│   ├── .env                 # Environment variables
│   ├── models/
│   │   └── schemas.py       # Pydantic models
│   ├── routers/
│   │   └── video.py         # API endpoints
│   ├── services/
│   │   ├── downloader.py    # yt-dlp download
│   │   ├── transcriber.py   # Whisper transcription
│   │   ├── analyzer.py      # Gemini AI analysis
│   │   ├── clipper.py       # FFmpeg + OpenCV clipping
│   │   └── subtitle.py      # ASS subtitle generator
│   └── utils/
│       └── job_manager.py   # In-memory job tracking
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   │   ├── page.tsx              # Landing page
│   │   │   ├── process/[jobId]/      # Processing status
│   │   │   └── results/[jobId]/      # Results & downloads
│   │   ├── components/
│   │   │   ├── URLInput.tsx          # URL input + settings
│   │   │   ├── ProgressTracker.tsx   # Progress steps
│   │   │   ├── ClipCard.tsx          # Clip preview card
│   │   │   └── TranscriptViewer.tsx  # Transcript display
│   │   └── lib/
│   │       └── api.ts                # API client
│   └── package.json
├── .env.example
└── README_SETUP.md
```

---

## Tech Stack

| Komponen | Teknologi |
|----------|-----------|
| Backend | Python, FastAPI, Uvicorn |
| Download | yt-dlp |
| Transkripsi | OpenAI Whisper |
| AI Analysis | Google Gemini 1.5 Flash |
| Video Processing | FFmpeg, OpenCV |
| Frontend | Next.js 14, TypeScript |
| Styling | Tailwind CSS, Framer Motion |
| Icons | Lucide React |
