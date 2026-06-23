"""
Analisis konten video menggunakan Google Gemini API (free tier).
Menemukan segmen paling menarik dan memberi skor BERVARIASI.
"""
import os
import json
import re
from typing import List
import google.generativeai as genai
from models.schemas import TranscriptSegment


def analyze_transcript(
    segments: List[TranscriptSegment],
    video_title: str,
    num_clips: int = 5,
    max_duration_range: str = "30-60",
) -> List[dict]:
    groq_api_key = os.getenv("GROQ_API_KEY")
    gemini_api_key = os.getenv("GEMINI_API_KEY")

    if not groq_api_key and not gemini_api_key:
        raise ValueError(
            "API Key tidak ditemukan! Harap masukkan GROQ_API_KEY atau GEMINI_API_KEY di file .env"
        )

    min_dur, max_dur = map(int, max_duration_range.split("-"))

    # Format transkrip
    transcript_text = ""
    for seg in segments:
        transcript_text += f"[{seg.start:.1f}s - {seg.end:.1f}s] {seg.text}\n"

    if len(transcript_text) > 50000:
        transcript_text = transcript_text[:50000] + "\n... (terpotong)"

    prompt = f"""Kamu adalah editor video viral profesional yang sangat selektif. Tugasmu: temukan {num_clips} segmen TERBAIK dari video ini.

**Judul Video**: {video_title}

**Transkrip**:
{transcript_text}

---

## PANDUAN SCORING (WAJIB DIIKUTI):

Berikan skor 0.0–10.0 untuk setiap dimensi. PERBEDAAN skor antar klip HARUS SIGNIFIKAN:

**engagement** (seberapa kuat menarik penonton untuk terus nonton):
- 9-10: Hook luar biasa, opening yang bikin penasaran, pertanyaan yang belum terjawab
- 7-8: Bagus, ada momentum, tapi bisa lebih baik
- 5-6: Cukup, tidak membosankan tapi tidak memukau
- 3-4: Agak membosankan, pacing lambat
- 1-2: Sangat membosankan, tidak ada value

**emotion** (intensitas emosi yang dipicu):
- 9-10: Tawa keras / kejutan besar / menginspirasi sangat dalam / kontroversial tinggi
- 7-8: Ada emosi yang terasa jelas
- 5-6: Emosi ringan, biasa saja
- 3-4: Hampir tidak ada emosi
- 1-2: Datar sama sekali

**information** (nilai informasi / insight yang diberikan):
- 9-10: Fakta mengejutkan, insight unik yang jarang diketahui, tips sangat praktis
- 7-8: Informasi berguna dan relevan
- 5-6: Informasi umum, tidak terlalu baru
- 3-4: Informasi repetitif atau sudah umum diketahui
- 1-2: Tidak ada informasi bermanfaat

**viral_potential** (kemungkinan dishare / trending):
- 9-10: Sangat layak viral — ada hook, twist, atau momen "wow"
- 7-8: Berpotensi dishare jika audiensnya cocok
- 5-6: Standar, tidak akan viral tapi oke
- 3-4: Kecil kemungkinan dishare
- 1-2: Tidak ada potensi viral

---

## ATURAN PENTING:
1. Setiap klip HARUS memiliki skor yang BERBEDA — jangan semua 7.0!
2. Minimal ada 1 klip dengan total skor > 8.5 (klip terbaik)
3. Minimal ada 1 klip dengan total skor < 6.0 (klip terlemah)
4. Durasi setiap klip: {min_dur}–{max_dur} detik
5. Klip tidak boleh overlapping
6. Mulai dan akhiri di kalimat penuh

---

Berikan respons HANYA berupa JSON array (tanpa markdown):
[
  {{
    "title": "Judul menarik dan spesifik untuk klip ini (bukan generic)",
    "start_time": 12.5,
    "end_time": 45.0,
    "transcript_text": "Teks transkrip segmen ini secara lengkap...",
    "reason": "Alasan SPESIFIK mengapa segmen ini dipilih dan apa yang membuatnya menarik",
    "scores": {{
      "engagement": 8.5,
      "emotion": 6.0,
      "information": 9.2,
      "viral_potential": 7.8
    }}
  }}
]

Berikan tepat {num_clips} segmen. PASTIKAN skornya BERVARIASI dan BERBEDA antar klip!"""

    response_text = ""
    try:
        if groq_api_key:
            print(f"[Analyzer] Mengirim ke Groq (llama-3.3-70b-versatile) untuk analisis {num_clips} klip...")
            import httpx
            url = "https://api.groq.com/openai/v1/chat/completions"
            headers = {
                "Authorization": f"Bearer {groq_api_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": "llama-3.3-70b-versatile",
                "messages": [
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.3
            }
            response = httpx.post(url, json=payload, headers=headers, timeout=60.0)
            response.raise_for_status()
            res_data = response.json()
            response_text = res_data["choices"][0]["message"]["content"].strip()
        else:
            print(f"[Analyzer] Mengirim ke Gemini (gemini-1.5-flash) untuk analisis {num_clips} klip...")
            genai.configure(api_key=gemini_api_key)
            model = genai.GenerativeModel("gemini-1.5-flash")
            response = model.generate_content(prompt)
            response_text = response.text.strip()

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
            start = float(clip["start_time"])
            end = float(clip["end_time"])
            duration = end - start

            # Paksa durasi dalam range
            if duration < min_dur:
                end = start + min_dur
            elif duration > max_dur:
                end = start + max_dur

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
                "duration": end - start,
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

        # Log summary skor
        for v in validated:
            s = v["score"]
            print(f"[Analyzer]   '{v['title'][:40]}' → total={s['total']} (E:{s['engagement']} Em:{s['emotion']} I:{s['information']} V:{s['viral_potential']})")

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
    """Fallback: bagi video merata dengan skor bervariasi."""
    print("[Analyzer] Menggunakan fallback segmentasi...")
    if not segments:
        return []

    total_duration = segments[-1].end
    clip_duration = min(max_dur, max(min_dur, int(total_duration / num_clips)))

    clips = []
    current_time = segments[0].start

    # Skor bervariasi untuk fallback (bukan semua 7.0)
    fallback_scores = [
        {"engagement": 8.5, "emotion": 7.0, "information": 9.0, "viral_potential": 8.0},
        {"engagement": 6.5, "emotion": 8.5, "information": 6.0, "viral_potential": 7.5},
        {"engagement": 7.5, "emotion": 5.5, "information": 8.5, "viral_potential": 6.5},
        {"engagement": 5.0, "emotion": 7.0, "information": 5.5, "viral_potential": 5.0},
        {"engagement": 9.0, "emotion": 8.0, "information": 7.5, "viral_potential": 9.5},
    ]

    for i in range(num_clips):
        start = current_time
        end = min(start + clip_duration, total_duration)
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
        current_time = end

    clips.sort(key=lambda x: x["score"]["total"], reverse=True)
    return clips
