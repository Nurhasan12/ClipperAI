"""
Analisis konten video menggunakan Google Gemini API / Groq.
Menemukan segmen paling menarik, memotong di batas alami bicara.
"""
import os
import json
import re
from typing import List, Optional, Tuple
import google.generativeai as genai
from models.schemas import TranscriptSegment

# Toleransi ±30 detik dari range yang dipilih user
RANGE_TOLERANCE = 30
# Jeda tambahan setelah titik potong agar tidak terasa tiba-tiba
CUT_PADDING_SECONDS = 1.0


def _find_best_cut_point(
    segments: List[TranscriptSegment],
    start: float,
    min_dur: int,
    max_dur: int,
    ai_hint_end: Optional[float] = None,
) -> float:
    """
    Cari titik potong terbaik berdasarkan batas alami bicara dalam transkrip.

    Sistem scoring:
    - +10: dalam range ideal user
    - +6 : kalimat diakhiri tanda baca selesai (. ! ? …)
    - +5 : ada jeda ≥ 0.8 detik ke segmen berikutnya (natural pause panjang)
    - +3 : ada jeda ≥ 0.3 detik (pause singkat)
    - +3 : dekat dengan hint AI
    - +2 : dekat dengan tengah range

    Kemudian ditambah CUT_PADDING_SECONDS (1 detik) agar tidak terasa abrupt.

    Batas: [start + max(5, min_dur - TOLERANCE), start + max_dur + TOLERANCE]
    """
    tolerance = RANGE_TOLERANCE
    hard_min = start + max(5.0, min_dur - tolerance)
    hard_max = start + max_dur + tolerance

    candidates: List[Tuple[float, float, float]] = []  # (score, seg_end, gap_after)

    for i, seg in enumerate(segments):
        seg_end = seg.end
        if seg_end <= hard_min:
            continue
        if seg_end > hard_max:
            break

        score = 0.0

        # +10: dalam range ideal user
        if start + min_dur <= seg_end <= start + max_dur:
            score += 10.0

        # Poin untuk akhir kalimat
        text = seg.text.strip()
        if text:
            last_char = text[-1]
            if last_char in ".!?":
                score += 6.0
            elif text.endswith("..."):
                score += 4.0
            elif last_char in "…,;":
                score += 2.0
            else:
                score -= 3.0  # penalize mid-sentence cut

        # Poin untuk jeda (gap) ke segmen berikutnya
        gap_after = 0.0
        if i + 1 < len(segments):
            gap_after = segments[i + 1].start - seg_end
            if gap_after >= 0.8:
                score += 5.0
            elif gap_after >= 0.3:
                score += 3.0
            elif gap_after >= 0.1:
                score += 1.0

        # Poin jika dekat dengan estimasi AI
        if ai_hint_end is not None:
            dist = abs(seg_end - ai_hint_end)
            score += max(0.0, 3.0 - dist / 10.0)

        # Poin jika dekat dengan tengah range ideal
        mid_target = start + (min_dur + max_dur) / 2.0
        dist_mid = abs(seg_end - mid_target)
        score += max(0.0, 2.0 - dist_mid / 20.0)

        candidates.append((score, seg_end, gap_after))

    if not candidates:
        # Tidak ada kandidat — ambil segmen pertama setelah hard_min
        for seg in segments:
            if seg.end >= hard_min:
                return seg.end + CUT_PADDING_SECONDS
        return start + max_dur + CUT_PADDING_SECONDS

    # Pilih kandidat dengan skor tertinggi
    candidates.sort(key=lambda x: -x[0])
    best_score, best_end, best_gap = candidates[0]

    # Tambahkan padding 1 detik setelah titik potong
    # Gunakan actual gap jika ada, tapi minimal CUT_PADDING_SECONDS
    padding = min(best_gap * 0.8, 2.0) if best_gap > 0.3 else CUT_PADDING_SECONDS
    final_end = best_end + padding

    print(
        f"[Analyzer]   Cut: seg_end={best_end:.1f}s + padding={padding:.1f}s → {final_end:.1f}s "
        f"(score={best_score:.1f}, gap_after={best_gap:.2f}s, {len(candidates)} kandidat)"
    )
    return final_end


def _snap_start_to_segment(
    segments: List[TranscriptSegment],
    ai_start: float,
) -> float:
    """
    Snap start_time ke awal segmen transkrip yang paling dekat sebelum/di ai_start.
    Ini memastikan klip dimulai tepat saat pembicara mulai berbicara, bukan di tengah kata.
    Juga mundur sedikit (0.5 detik) untuk memberi konteks pembukaan.
    """
    LOOKBACK = 0.5  # detik mundur dari awal segmen untuk breathing room

    best_seg = None
    for seg in segments:
        # Cari segmen yang sedang berjalan saat ai_start
        if seg.start <= ai_start <= seg.end:
            best_seg = seg
            break
        # Atau segmen yang paling dekat sebelum ai_start
        if seg.start <= ai_start:
            best_seg = seg

    if best_seg is None:
        # Jika AI minta lebih awal dari semua segmen, gunakan segmen pertama
        if segments:
            return max(0.0, segments[0].start - LOOKBACK)
        return ai_start

    # Mundur ke awal segmen ini (minus breathing room)
    prev_end = 0.0
    for seg in segments:
        if seg == best_seg:
            break
        prev_end = seg.end

    actual_gap = best_seg.start - prev_end
    safe_lookback = min(LOOKBACK, actual_gap * 0.8)  # jangan melebihi 80% gap
    natural_start = max(0.0, best_seg.start - safe_lookback)
    return natural_start


def analyze_transcript(
    segments: List[TranscriptSegment],
    video_title: str,
    num_clips: int = 5,
    max_duration_range: str = "30-60",
    content_type: str = "podcast",
) -> List[dict]:
    groq_api_key = os.getenv("GROQ_API_KEY")
    gemini_api_key = os.getenv("GEMINI_API_KEY")

    if not groq_api_key and not gemini_api_key:
        raise ValueError(
            "API Key tidak ditemukan! Harap masukkan GROQ_API_KEY atau GEMINI_API_KEY di file .env"
        )

    min_dur, max_dur = map(int, max_duration_range.split("-"))
    num_candidates = num_clips + 4

    # Format transkrip dengan nomor segmen agar AI lebih mudah merujuk
    transcript_text = ""
    for idx, seg in enumerate(segments):
        transcript_text += f"[{seg.start:.1f}s] {seg.text}\n"

    if len(transcript_text) > 15000:
        transcript_text = transcript_text[:15000] + "\n... (terpotong)"

    if content_type == "sports":
        framework_text = f"""## FRAMEWORK MEMILIH KLIP VIRAL (TIPE: OLAHRAGA / PERTANDINGAN / SEPAK BOLA)

### A. POLA KONTEN YANG TERBUKTI VIRAL & CARA MEMOTONG:
Prioritaskan gameplay bagus, freekick cantik, tendangan goal indah, blunder fatal, skill individu tak terduga, pelanggaran keras, kartu merah, atau reaksi emosional pelatih/pemain.

**1. Penentuan HOOK di Awal Klip (3-5 DETIK PERTAMA):**
   - **Wajib Hook Instan**: Cari momen puncak (climax) dan atur `start_time` tepat **3 detik** sebelum momen klimaks tersebut terjadi (misal: 3 detik sebelum kata "gol" diteriakkan, 3 detik sebelum kata "pelanggaran" diucapkan, atau 3 detik sebelum kiper menepis bola).
   - **Tujuan**: Penonton langsung disajikan aksi dengan intensitas tinggi dalam 3-5 detik pertama. DILARANG memulai dengan tayangan ulang lambat (slow replay) atau build-up yang terlalu panjang dan membosankan.

**2. Gol & Selebrasinya (Wajib Utuh)**
   - **start_time**: 3 detik sebelum tendangan/gol terjadi (jangan ada build-up serangan terlalu panjang).
   - **end_time**: Wajib diselesaikan setelah selebrasi gol selesai (saat komentator berteriak heboh dan sebelum siaran ulang berjalan terlalu lama).

**3. Pelanggaran Keras & Kartu Merah**
   - **start_time**: 3 detik sebelum benturan fisik atau tekel terjadi.
   - **end_time**: Setelah kartu diberikan oleh wasit dan emosi mereda.

**4. Gameplay Bagus, Freekick Cantik, atau Skill Individu**
   - **start_time**: 3 detik sebelum aksi individu atau eksekusi tendangan bebas dilakukan.
   - **end_time**: Setelah bola masuk gawang, diselamatkan kiper, atau aksi tersebut berakhir sepenuhnya.

### B. KATA KUNCI TRANSKRIP YANG WAJIB DICARI (PENTING):
Gunakan kata kunci berikut di dalam transkrip untuk menemukan momen krusial:
- **Momen Gol**: "gol", "goal", "skor", "menang", "bobol", "masuk", "gawang", "tembakan", "shooting", "shoot", "jebol", "eksekusi".
- **Tendangan Bebas / Freekick**: "free kick", "tendangan bebas", "pelanggaran", "foul", "dijatuhkan", "tackle", "kartu", "wasit", "pelanggar".
- **Gameplay & Penyelamatan**: "selamatkan", "kiper", "tepis", "blok", "penyelamatan", "hebat", "dihalau", "umpan", "assist".
- **Komentator Heboh**: Teriakan heboh komentator seperti "Ooo", "Ah", "Ya ampun", "Luar biasa", "Aduhai", "Gila".

### C. REKOMENDASI DURASI & AUDIO:
- Target durasi klip berkisar antara {min_dur}–{max_dur} detik.
- Pertahankan audio asli komentator yang heboh/spontan sebagai prioritas utama.
- Jangan memotong di tengah-tengah teriakan komentator atau di tengah selebrasi aktif.
- Jika satu kejadian/gol diulang beberapa kali, pilih momen pertama yang paling natural (live)."""

    elif content_type == "general":
        framework_text = f"""## FRAMEWORK MEMILIH KLIP VIRAL (TIPE: FILM / DRAMA)

### A. POLA KONTEN YANG TERBUKTI VIRAL:
Fokus pada adegan dengan tensi dialog tinggi, plot twist menarik, konflik antar karakter, atau aksi visual yang intens.

**1. Penentuan HOOK di Awal Klip (3-5 DETIK PERTAMA):**
   - Cari adegan pembuka yang memiliki tensi dialog tinggi (teriakan, konfrontasi, atau pernyataan tajam), plot twist mengejutkan, atau aksi visual berkecepatan tinggi.
   - 3-5 detik pertama wajib langsung menyajikan klimaks konflik/aksi tersebut agar penonton langsung terpikat.

**2. Cara Menentukan start_time:**
   - Mulai tepat saat konflik memuncak atau kalimat konfrontatif pertama diucapkan (misal: tepat sebelum teriakan atau pernyataan kaget dimulai).
   - Hindari basa-basi sunyi atau transisi pemandangan yang lambat di awal klip.

**3. Cara Menentukan end_time:**
   - Potong tepat di akhir kalimat utuh (dialog selesai sepenuhnya) setelah reaksi mengejutkan dari karakter terlihat.
   - Jangan memotong di tengah-tengah kata atau saat karakter sedang menarik napas untuk berbicara kembali.

### B. KATA KUNCI & INDIKATOR DI TRANSKRIP (PENTING):
Gunakan indikator ini untuk menemukan momen terbaik:
- **Tensi Tinggi / Konflik**: "apa", "kenapa", "pergi", "bohong", "siapa", "kamu", "benci", "kurang ajar", "diam", tanda seru (!), atau tanda tanya (?) berulang.
- **Plot Twist / Kejutan**: "ternyata", "sebenarnya", "bukan", "rahasia", "membunuh", "mati", "hilang", "menemukan".

### C. REKOMENDASI DURASI:
- Target durasi klip berkisar antara {min_dur}–{max_dur} detik."""

    else:
        framework_text = f"""## FRAMEWORK MEMILIH KLIP VIRAL (TIPE: PODCAST / TALKSHOW)

### A. POLA KONTEN YANG TERBUKTI VIRAL:
Fokus pada cerita menarik, sedih, emosional, motivasi, perjuangan hidup, pengalaman berharga, kontras pendapat, pernyataan kontroversial, atau kesimpulan mengejutkan.

**1. Penentuan HOOK di Awal Klip (3-5 DETIK PERTAMA):**
   - Cari kalimat pembuka yang mengandung kontras ("Banyak orang salah kaprah..."), pernyataan kontroversial, pertanyaan retoris yang memancing rasa penasaran, atau kesimpulan mengejutkan.
   - Kalimat pembuka ini harus disajikan langsung di 3 detik pertama klip sebagai penarik perhatian. DILARANG memulai dengan basa-basi.

**2. Cara Menentukan start_time:**
   - Mulai tepat di mana kalimat hook dimulai. Jangan ada jeda hening atau basa-basi "ehm", "jadi begini" di awal.

**3. Cara Menentukan end_time:**
   - Potong tepat di akhir kalimat utuh setelah poin utama tersampaikan secara lengkap dan beresonansi kuat.
   - DILARANG memotong menggantung di tengah kalimat.

### B. KATA KUNCI & INDIKATOR EMOSI DI TRANSKRIP (PENTING):
Gunakan indikator ini untuk menemukan momen terbaik:
- **Cerita Perjuangan / Motivasi / Emosi**: "perjuangan", "gagal", "sukses", "belajar", "menangis", "sedih", "susah", "miskin", "kaya", "kerja keras", "bangkit", "pengalaman", "hidup", "motivasi", "emosi".
- **Pernyataan Kontroversial / Kontras**: "sebenarnya", "faktanya", "bohong", "salah", "jangan", "rahasia", "tidak tahu", "ternyata", "kontroversi".
- **Kata Seru / Penekanan**: "bayangkan", "dengar", "ingat", "penting", "kuncinya".

### C. REKOMENDASI DURASI:
- Target durasi klip berkisar antara {min_dur}–{max_dur} detik, menyesuaikan batas alami pembicaraan pembicara."""

    prompt = f"""Kamu adalah seorang editor video profesional yang sangat berpengalaman dalam membuat konten viral di TikTok, YouTube Shorts, dan Instagram Reels. Tugasmu: pilih {num_candidates} segmen TERBAIK dari video ini yang paling berpotensi viral jika dijadikan short clip.

**Judul Video**: {video_title}

**Transkrip** (format: [detik_mulai] teks):
{transcript_text}

---

{framework_text}

### D. TANDA KONTEN TIDAK BAGUS (hindari):
- Basa-basi atau intro panjang tanpa isi
- Transisi antar topik yang membingungkan
- Penjelasan teknis yang terlalu detail tanpa konteks
- Momen di mana pembicara ragu-ragu atau berulang-ulang

---

## SCORING — WAJIB BERBEDA ANTAR KLIP:

**engagement** (daya tarik untuk lanjut nonton):
- 9–10: Kalimat pertama langsung hook, ada rasa penasaran yang kuat
- 7–8: Menarik tapi perlu beberapa detik untuk "nyangkut"
- 5–6: Oke, tidak membosankan tapi tidak memukau
- 3–4: Monoton, tidak ada yang menarik perhatian
- 1–2: Sangat membosankan

**emotion** (intensitas emosi yang dipancing):
- 9–10: Tawa keras, kejutan besar, haru, atau marah (emosi kuat)
- 7–8: Ada emosi yang terasa jelas
- 5–6: Sedikit emosi
- 3–4: Hampir datar
- 1–2: Tidak ada emosi sama sekali

**information** (nilai pengetahuan / insight):
- 9–10: Fakta mengejutkan, data unik, insight yang jarang diketahui orang
- 7–8: Informasi berguna dan relevan
- 5–6: Informasi umum
- 3–4: Repetitif atau sudah sangat diketahui umum
- 1–2: Tidak ada value informasi

**viral_potential** (kemungkinan dishare / trending):
- 9–10: Penonton pasti share, ada hook kuat, relatable, atau kontroversial
- 7–8: Berpotensi dishare ke komunitas tertentu
- 5–6: Mungkin di-like tapi jarang dishare
- 3–4: Kecil kemungkinan dishare
- 1–2: Tidak ada potensi viral

---

## ATURAN WAJIB:
1. Pilih {num_candidates} segmen yang BENAR-BENAR berbeda topiknya — jangan pilih bagian yang mirip
2. Skor HARUS bervariasi: minimal 1 klip total > 8.0 dan minimal 1 klip total < 6.0
3. Klip TIDAK BOLEH overlapping
4. Utamakan segmen yang MEMILIKI HOOK KUAT di detik-detik pertama
5. transcript_text harus berisi TEKS LENGKAP dari transkrip segmen tersebut

---

Respons HANYA berupa JSON array (tanpa markdown, tanpa komentar, tanpa teks lain di luar JSON):
[
  {{
    "title": "Judul pendek yang menarik dan spesifik (bukan generic seperti 'Highlight 1')",
    "start_time": 12.5,
    "end_time": 52.0,
    "transcript_text": "Teks transkrip LENGKAP dari segmen ini, salin persis dari transkrip di atas...",
    "reason": "Jelaskan: (1) pola viral apa yang ada di sini, (2) mengapa start_time ini adalah hook terbaik, (3) mengapa end_time ini adalah penutup yang tepat",
    "scores": {{
      "engagement": 8.5,
      "emotion": 6.0,
      "information": 9.2,
      "viral_potential": 7.8
    }}
  }}
]"""

    response_text = ""
    try:
        if groq_api_key:
            groq_models = ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"]
            groq_success = False
            
            for model_name in groq_models:
                try:
                    print(f"[Analyzer] Mengirim ke Groq ({model_name}) untuk analisis {num_candidates} klip...")
                    import httpx
                    url = "https://api.groq.com/openai/v1/chat/completions"
                    headers = {
                        "Authorization": f"Bearer {groq_api_key}",
                        "Content-Type": "application/json"
                    }
                    payload = {
                        "model": model_name,
                        "messages": [
                            {"role": "user", "content": prompt}
                        ],
                        "temperature": 0.4,
                        "max_tokens": 4096,
                    }
                    response = httpx.post(url, json=payload, headers=headers, timeout=90.0)
                    response.raise_for_status()
                    res_data = response.json()
                    response_text = res_data["choices"][0]["message"]["content"].strip()
                    groq_success = True
                    print(f"[Analyzer] Sukses menggunakan model Groq: {model_name}")
                    break
                except Exception as model_err:
                    print(f"[Analyzer] Model Groq {model_name} gagal: {model_err}")
                    continue
            
            if not groq_success:
                if gemini_api_key:
                    print("[Analyzer] Semua model Groq gagal. Mencoba fallback ke Gemini...")
                    groq_api_key = None
                else:
                    raise RuntimeError("Semua model Groq gagal dan Gemini API Key tidak terkonfigurasi.")

        if not groq_api_key:
            gemini_models = ["gemini-1.5-flash", "gemini-1.5-flash-latest", "gemini-1.5-pro", "gemini-pro"]
            gemini_success = False
            
            for model_name in gemini_models:
                try:
                    print(f"[Analyzer] Mengirim ke Gemini ({model_name}) untuk analisis {num_candidates} klip...")
                    genai.configure(api_key=gemini_api_key)
                    model = genai.GenerativeModel(model_name)
                    response = model.generate_content(prompt)
                    response_text = response.text.strip()
                    gemini_success = True
                    print(f"[Analyzer] Sukses menggunakan model Gemini: {model_name}")
                    break
                except Exception as model_err:
                    print(f"[Analyzer] Model Gemini {model_name} gagal: {model_err}")
                    continue
            
            if not gemini_success:
                print("[Analyzer] Semua model Gemini gagal. Daftar model yang di-support oleh API Key Anda:")
                try:
                    for m in genai.list_models():
                        if 'generateContent' in m.supported_generation_methods:
                            print(f"  - {m.name}")
                except Exception as list_err:
                    print(f"  (Gagal mengambil daftar model: {list_err})")
                raise RuntimeError("Semua model Gemini gagal dihubungi. Silakan cek API Key Anda.")

        # Bersihkan markdown
        response_text = re.sub(r"```(?:json)?\n?", "", response_text).rstrip("`").strip()

        # Cari array JSON
        match = re.search(r"\[.*\]", response_text, re.DOTALL)
        if match:
            response_text = match.group(0)

        clips_data = json.loads(response_text)
        print(f"[Analyzer] Berhasil parse {len(clips_data)} klip dari AI")

        validated = []
        for i, clip in enumerate(clips_data):
            ai_start = float(clip["start_time"])
            ai_end = float(clip["end_time"])

            # Snap start ke awal segmen bicara yang natural (+ breathing room 0.5s)
            start = _snap_start_to_segment(segments, ai_start)

            # Snap end ke titik potong terbaik + padding 1 detik
            end = _find_best_cut_point(
                segments=segments,
                start=start,
                min_dur=min_dur,
                max_dur=max_dur,
                ai_hint_end=ai_end,
            )

            duration = end - start
            print(
                f"[Analyzer]   Klip #{i+1}: "
                f"AI({ai_start:.1f}s→{ai_end:.1f}s) → "
                f"natural({start:.1f}s→{end:.1f}s) dur={duration:.1f}s"
            )

            scores = clip.get("scores", {})
            engagement = min(10.0, max(0.0, float(scores.get("engagement", 7.0))))
            emotion = min(10.0, max(0.0, float(scores.get("emotion", 7.0))))
            information = min(10.0, max(0.0, float(scores.get("information", 7.0))))
            viral = min(10.0, max(0.0, float(scores.get("viral_potential", 7.0))))
            total = round((engagement + emotion + information + viral) / 4, 2)

            validated.append({
                "title": clip.get("title", f"Klip #{i+1}"),
                "start_time": start,
                "end_time": end,
                "duration": duration,
                "transcript_text": clip.get("transcript_text", ""),
                "reason": clip.get("reason", ""),
                "score": {
                    "engagement": engagement,
                    "emotion": emotion,
                    "information": information,
                    "viral_potential": viral,
                    "total": total,
                    "reason": clip.get("reason", ""),
                },
            })

        # Sort by total score
        validated.sort(key=lambda x: x["score"]["total"], reverse=True)

        # Filter duplicates/overlaps
        unique_clips = []
        for clip in validated:
            overlap = False
            for accepted in unique_clips:
                # Hitung irisan waktu antara kedua klip
                intersection = min(clip["end_time"], accepted["end_time"]) - max(clip["start_time"], accepted["start_time"])
                if intersection > 0:
                    overlap_ratio_clip = intersection / clip["duration"]
                    overlap_ratio_accepted = intersection / accepted["duration"]
                    # Jika irisan > 30% dari salah satu klip atau irisan > 10 detik, abaikan sebagai duplikat
                    if intersection > 10 or overlap_ratio_clip > 0.3 or overlap_ratio_accepted > 0.3:
                        overlap = True
                        print(f"[Analyzer] Mengabaikan klip '{clip['title']}' ({clip['start_time']:.1f}s-{clip['end_time']:.1f}s) karena overlap/duplikat dengan '{accepted['title']}' ({accepted['start_time']:.1f}s-{accepted['end_time']:.1f}s)")
                        break
            if not overlap:
                unique_clips.append(clip)

        # Ambil hanya sebanyak num_clips terbaik yang unik
        validated = unique_clips[:num_clips]

        # Log summary
        for v in validated:
            s = v["score"]
            print(
                f"[Analyzer]   '{v['title'][:45]}' "
                f"total={s['total']} dur={v['duration']:.1f}s "
                f"(E:{s['engagement']} Em:{s['emotion']} I:{s['information']} V:{s['viral_potential']})"
            )

        return validated

    except json.JSONDecodeError as e:
        print(f"[Analyzer] JSON parse error: {e}")
        print(f"[Analyzer] Response: {response_text[:300]}")
        return _fallback_segments(segments, num_clips, min_dur, max_dur)
    except Exception as e:
        print(f"[Analyzer] Error: {e}")
        return _fallback_segments(segments, num_clips, min_dur, max_dur)


def _fallback_segments(
    segments: List[TranscriptSegment],
    num_clips: int,
    min_dur: int,
    max_dur: int,
) -> List[dict]:
    """Fallback: bagi video merata dengan cut point natural."""
    print("[Analyzer] Menggunakan fallback segmentasi...")
    if not segments:
        return []

    total_duration = segments[-1].end
    step = total_duration / num_clips

    fallback_scores = [
        {"engagement": 8.5, "emotion": 7.0, "information": 9.0, "viral_potential": 8.0},
        {"engagement": 6.5, "emotion": 8.5, "information": 6.0, "viral_potential": 7.5},
        {"engagement": 7.5, "emotion": 5.5, "information": 8.5, "viral_potential": 6.5},
        {"engagement": 5.0, "emotion": 7.0, "information": 5.5, "viral_potential": 5.0},
        {"engagement": 9.0, "emotion": 8.0, "information": 7.5, "viral_potential": 9.5},
    ]

    clips = []
    for i in range(num_clips):
        ai_start = segments[0].start + i * step
        start = _snap_start_to_segment(segments, ai_start)
        end = _find_best_cut_point(segments, start, min_dur, max_dur)
        if end <= start:
            break

        texts = [seg.text for seg in segments if seg.start >= start and seg.end <= end]
        text = " ".join(texts) or f"Segmen {i+1}"

        sc = fallback_scores[i % len(fallback_scores)]
        total = round((sc["engagement"] + sc["emotion"] + sc["information"] + sc["viral_potential"]) / 4, 2)

        clips.append({
            "title": f"Highlight #{i+1}",
            "start_time": start,
            "end_time": end,
            "duration": end - start,
            "transcript_text": text,
            "reason": "Segmen dipilih otomatis (AI tidak tersedia)",
            "score": {**sc, "total": total, "reason": "Fallback segmentation"},
        })

    clips.sort(key=lambda x: x["score"]["total"], reverse=True)
    return clips
