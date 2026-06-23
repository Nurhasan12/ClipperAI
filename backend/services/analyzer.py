"""
Analisis konten video menggunakan Google Gemini API (free tier).
Menemukan segmen paling menarik dan memberi skor.
"""
import os
import json
import re
from typing import List, Tuple
import google.generativeai as genai
from models.schemas import TranscriptSegment, ClipResult, ClipScore


def setup_gemini():
    """Inisialisasi Gemini API."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError(
            "GEMINI_API_KEY tidak ditemukan! "
            "Dapatkan API key gratis di: https://aistudio.google.com/app/apikey"
        )
    genai.configure(api_key=api_key)
    return genai.GenerativeModel("gemini-1.5-flash")


def analyze_transcript(
    segments: List[TranscriptSegment],
    video_title: str,
    num_clips: int = 5,
    max_duration_range: str = "30-60",
) -> List[dict]:
    """
    Analisis transkrip menggunakan Gemini untuk menemukan segmen terbaik.
    
    Args:
        segments: List segmen transkrip dengan timestamps
        video_title: Judul video
        num_clips: Jumlah klip yang diinginkan
        max_duration_range: Rentang durasi klip ("15-30", "30-60", "60-90")
        
    Returns:
        List dict dengan info segmen terpilih + skor
    """
    model = setup_gemini()

    # Parse durasi
    min_dur, max_dur = map(int, max_duration_range.split("-"))

    # Format transkrip untuk prompt
    transcript_text = ""
    for i, seg in enumerate(segments):
        transcript_text += f"[{seg.start:.1f}s - {seg.end:.1f}s] {seg.text}\n"

    # Batasi panjang transkrip (Gemini flash max ~1M tokens, tapi kita batasi 50K chars)
    if len(transcript_text) > 50000:
        transcript_text = transcript_text[:50000] + "\n... (terpotong)"

    prompt = f"""Kamu adalah seorang editor video profesional yang ahli dalam membuat konten viral di TikTok, Instagram Reels, dan YouTube Shorts.

Analisis transkrip video berikut dan temukan {num_clips} segmen TERBAIK yang memiliki potensi viral tinggi.

**Judul Video**: {video_title}

**Transkrip** (format: [waktu_mulai - waktu_akhir] teks):
{transcript_text}

**Kriteria segmen yang bagus**:
1. Momen mengejutkan, lucu, atau kontroversial
2. Insight atau informasi yang sangat bernilai
3. Hook yang kuat (kalimat pembuka yang menarik)
4. Emosi tinggi (tawa, keterkejutan, inspirasi)
5. Satu ide lengkap yang bisa berdiri sendiri
6. Durasi ideal: {min_dur}-{max_dur} detik

**PENTING**: 
- Setiap segmen HARUS memiliki durasi antara {min_dur} hingga {max_dur} detik
- Pilih segmen yang tidak tumpang tindih (tidak overlapping)
- Pastikan setiap segmen dimulai dari awal kalimat dan berakhir di akhir kalimat

Berikan respons dalam format JSON VALID berikut (tanpa markdown, langsung JSON array):
[
  {{
    "title": "Judul singkat dan menarik untuk klip ini",
    "start_time": 10.5,
    "end_time": 45.2,
    "transcript_text": "Teks transkrip segmen ini...",
    "reason": "Alasan singkat mengapa segmen ini menarik",
    "scores": {{
      "engagement": 8.5,
      "emotion": 7.0,
      "information": 9.0,
      "viral_potential": 8.0
    }}
  }}
]

Semua skor dalam skala 0-10. Berikan tepat {num_clips} segmen. Respons HANYA berupa JSON array, tidak ada teks lain."""

    print(f"[Analyzer] Mengirim transkrip ke Gemini untuk analisis {num_clips} klip terbaik...")
    
    try:
        response = model.generate_content(prompt)
        response_text = response.text.strip()
        
        # Bersihkan markdown jika ada
        if response_text.startswith("```"):
            response_text = re.sub(r"```(?:json)?\n?", "", response_text)
            response_text = response_text.rstrip("`").strip()

        clips_data = json.loads(response_text)
        
        # Validasi dan normalisasi
        validated_clips = []
        for clip in clips_data:
            start = float(clip["start_time"])
            end = float(clip["end_time"])
            duration = end - start

            # Pastikan durasi dalam range
            if duration < min_dur:
                # Extend end time
                end = start + min_dur
            elif duration > max_dur:
                # Trim end time
                end = start + max_dur

            scores = clip.get("scores", {})
            engagement = float(scores.get("engagement", 7.0))
            emotion = float(scores.get("emotion", 7.0))
            information = float(scores.get("information", 7.0))
            viral = float(scores.get("viral_potential", 7.0))
            total = (engagement + emotion + information + viral) / 4

            validated_clips.append({
                "title": clip.get("title", f"Klip #{len(validated_clips)+1}"),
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

        # Sort by total score (tertinggi dulu)
        validated_clips.sort(key=lambda x: x["score"]["total"], reverse=True)
        
        print(f"[Analyzer] Ditemukan {len(validated_clips)} klip terbaik.")
        return validated_clips

    except json.JSONDecodeError as e:
        print(f"[Analyzer] Error parsing JSON dari Gemini: {e}")
        print(f"[Analyzer] Response: {response_text[:500]}")
        # Fallback: buat segmen otomatis berdasarkan durasi
        return _fallback_segments(segments, num_clips, min_dur, max_dur)
    except Exception as e:
        print(f"[Analyzer] Error saat analisis: {e}")
        return _fallback_segments(segments, num_clips, min_dur, max_dur)


def _fallback_segments(
    segments: List[TranscriptSegment],
    num_clips: int,
    min_dur: int,
    max_dur: int,
) -> List[dict]:
    """
    Fallback: bagi video menjadi segmen merata jika analisis AI gagal.
    """
    print("[Analyzer] Menggunakan fallback segmentasi merata...")
    
    if not segments:
        return []

    total_duration = segments[-1].end
    clip_duration = min(max_dur, max(min_dur, int(total_duration / num_clips)))
    
    clips = []
    current_time = segments[0].start
    
    for i in range(num_clips):
        start = current_time
        end = min(start + clip_duration, total_duration)
        
        if end <= start:
            break

        # Ambil teks dari segmen yang overlap
        texts = [seg.text for seg in segments if seg.start >= start and seg.end <= end]
        text = " ".join(texts) or f"Segmen {i+1}"

        clips.append({
            "title": f"Klip Menarik #{i+1}",
            "start_time": start,
            "end_time": end,
            "duration": end - start,
            "transcript_text": text,
            "reason": "Segmen dipilih secara otomatis",
            "score": {
                "engagement": 7.0,
                "emotion": 7.0,
                "information": 7.0,
                "viral_potential": 7.0,
                "total": 7.0,
                "reason": "Segmen dipilih secara otomatis",
            },
        })
        current_time = end

    return clips
