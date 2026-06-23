Saya ingin membuat sebuah aplikasi web berbasis AI yang dapat mengubah video YouTube panjang menjadi beberapa video pendek (short-form content) secara otomatis.

Tujuan Utama

Pengguna cukup menempelkan URL video YouTube, lalu sistem akan:

1. Mengambil video dari URL YouTube.
2. Melakukan transkripsi audio menjadi teks secara otomatis.
3. Menganalisis isi video menggunakan AI untuk menemukan bagian-bagian paling menarik, seperti:
   - Momen viral
   - Kalimat penting
   - Insight bernilai tinggi
   - Emosi tinggi (lucu, mengejutkan, kontroversial, inspiratif)
   - Hook yang kuat
4. Memotong video menjadi beberapa klip pendek dengan durasi:
   - 15–30 detik
   - 30–60 detik
   - 60–90 detik
5. Mengubah format video menjadi vertikal (9:16) untuk TikTok, Reels, dan Shorts.
6. Menambahkan subtitle otomatis yang sinkron dengan audio.
7. Memberikan efek highlight pada kata yang sedang diucapkan (seperti CapCut atau Submagic).
8. Menambahkan background music bebas copyright secara otomatis.
9. Menambahkan zoom, crop, dan auto-reframe pada wajah pembicara agar video lebih menarik.
10. Menampilkan preview hasil edit di website.
11. Memungkinkan pengguna mengunduh hasil video dalam format MP4.

Teknologi yang Diinginkan

Gunakan library dan framework open-source serta gratis.

Backend

- Python
- FastAPI

AI dan Video Processing

- OpenAI Whisper (transkripsi)
- FFmpeg (editing video)
- MoviePy
- OpenCV
- PySceneDetect
- WhisperX (subtitle lebih akurat)
- PyTorch

Analisis Konten

- LLM lokal atau API untuk menentukan bagian paling menarik dari video.
- Berikan skor untuk setiap segmen berdasarkan:
  - Engagement
  - Emosi
  - Informasi penting
  - Potensi viral

Frontend

- Next.js atau React
- Tailwind CSS

Database

- PostgreSQL

Output

Setelah URL YouTube dimasukkan:

- Transkrip lengkap
- Daftar klip terbaik yang direkomendasikan AI
- Preview setiap klip
- Subtitle otomatis
- Musik latar otomatis
- Tombol download MP4

Fitur Tambahan

- Pilihan jumlah klip yang ingin dibuat.
- Pilihan durasi maksimal per klip.
- Pilihan gaya subtitle:
  - TikTok
  - Reels
  - Shorts
- Pilihan musik otomatis atau tanpa musik.
- Riwayat hasil clipping pengguna.

Prioritas Pengembangan

MVP pertama:

1. Input URL YouTube
2. Download video
3. Transkripsi Whisper
4. Deteksi segmen menarik menggunakan AI
5. Potong video otomatis
6. Tambahkan subtitle otomatis
7. Download hasil MP4
