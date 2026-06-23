"""
Transkripsi audio menggunakan OpenAI Whisper.
Menghasilkan teks dengan word-level timestamps.
"""
import os
import whisper
from typing import List, Optional
from models.schemas import TranscriptSegment, WordTimestamp


def transcribe_audio(audio_path: str, model_size: str = "base") -> List[TranscriptSegment]:
    """
    Transkripsi audio menggunakan Whisper.
    
    Args:
        audio_path: Path ke file audio (.wav)
        model_size: Ukuran model Whisper (tiny, base, small, medium, large)
        
    Returns:
        List of TranscriptSegment dengan timestamps
    """
    print(f"[Transcriber] Loading Whisper model '{model_size}'...")
    model = whisper.load_model(model_size)

    print(f"[Transcriber] Transcribing {audio_path}...")
    result = model.transcribe(
        audio_path,
        word_timestamps=True,
        verbose=False,
        language=None,  # auto-detect language
    )

    segments: List[TranscriptSegment] = []

    for seg in result.get("segments", []):
        words: List[WordTimestamp] = []
        
        # Extract word-level timestamps jika tersedia
        if "words" in seg:
            for w in seg["words"]:
                words.append(
                    WordTimestamp(
                        word=w.get("word", "").strip(),
                        start=float(w.get("start", seg["start"])),
                        end=float(w.get("end", seg["end"])),
                    )
                )

        segments.append(
            TranscriptSegment(
                start=float(seg["start"]),
                end=float(seg["end"]),
                text=seg["text"].strip(),
                words=words,
            )
        )

    print(f"[Transcriber] Transkripsi selesai: {len(segments)} segmen ditemukan.")
    return segments


def segments_to_full_text(segments: List[TranscriptSegment]) -> str:
    """Gabungkan semua segmen menjadi teks lengkap."""
    return " ".join(seg.text for seg in segments)


def get_words_in_range(
    segments: List[TranscriptSegment], start: float, end: float
) -> List[WordTimestamp]:
    """Ambil semua kata dalam rentang waktu tertentu."""
    words = []
    for seg in segments:
        if seg.end < start or seg.start > end:
            continue
        for w in (seg.words or []):
            if w.start >= start and w.end <= end:
                words.append(w)
    return words
