"""
Subtitle generator dengan efek highlight kata per kata (TikTok-style).
Menghasilkan subtitle yang diburn ke dalam video menggunakan FFmpeg drawtext.
"""
import os
import re
from typing import List, Optional
from models.schemas import WordTimestamp, TranscriptSegment


def generate_ass_subtitle(
    words: List[WordTimestamp],
    clip_start: float,
    output_path: str,
    style: str = "tiktok",
    custom_margin_v: Optional[int] = None,
) -> str:
    """
    Generate file ASS subtitle dengan efek highlight kata per kata.
    
    Args:
        words: List kata dengan timestamps
        clip_start: Waktu mulai klip (untuk offset timestamps)
        output_path: Path output file .ass
        style: Gaya subtitle ('tiktok', 'reels', 'shorts')
        custom_margin_v: Custom margin vertical untuk subtitle
        
    Returns:
        Path ke file ASS yang dibuat
    """
    # Style configurations (ditingkatkan untuk resolusi 1080x1920)
    styles = {
        "tiktok": {
            "fontname": "Montserrat Bold",
            "fontsize": 90,
            "primary_color": "&H00FFFFFF",      # Putih (Opaque)
            "highlight_color": "&H0066E0FF",    # Kuning Pastel (#FFE066 -> BGR: 66E0FF)
            "outline_color": "&H7F000000",      # Hitam tipis (50% opacity)
            "shadow_color": "&H7F000000",       # Hitam tipis (50% opacity)
            "bold": 1,
            "outline_width": 1.5,
            "shadow_width": 1.0,
            "margin_v": 350,                    # Batas bawah layar
        },
        "reels": {
            "fontname": "Helvetica Neue",
            "fontsize": 80,
            "primary_color": "&H00FFFFFF",      # Putih
            "highlight_color": "&H00B2E98A",    # Hijau Neon Soft (#8AE9B2 -> BGR: B2E98A)
            "outline_color": "&H7F000000",      # Hitam tipis
            "shadow_color": "&H7F000000",
            "bold": 1,
            "outline_width": 1.5,
            "shadow_width": 1.0,
            "margin_v": 380,
        },
        "shorts": {
            "fontname": "Arial Rounded MT Bold",
            "fontsize": 95,
            "primary_color": "&H00FFFFFF",      # Putih
            "highlight_color": "&H0066E0FF",    # Kuning Pastel
            "outline_color": "&H7F000000",      # Hitam tipis
            "shadow_color": "&H7F000000",
            "bold": 1,
            "outline_width": 1.5,
            "shadow_width": 1.0,
            "margin_v": 320,
        },
    }

    s = styles.get(style, styles["tiktok"])
    margin_v = custom_margin_v if custom_margin_v is not None else s["margin_v"]

    # Header ASS
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes
Timer: 100.0000

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{s['fontname']},{s['fontsize']},{s['primary_color']},&H000000FF,{s['outline_color']},{s['shadow_color']},{s['bold']},0,0,0,100,100,0,0,1,{s['outline_width']},{s['shadow_width']},2,10,10,{margin_v},1
Style: Highlight,{s['fontname']},{s['fontsize']},{s['highlight_color']},&H000000FF,{s['outline_color']},{s['shadow_color']},{s['bold']},0,0,0,100,100,0,0,1,{s['outline_width']},{s['shadow_width']},2,10,10,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    events = []

    # Kelompokkan kata dalam baris (max ~4 kata per baris atau ~3.5 detik)
    if not words:
        return output_path

    # Buat grup kata (baris - kurangi max_words menjadi 4 agar tidak overflow karena font besar)
    groups = _group_words(words, max_words=4, max_duration=3.5)

    for group in groups:
        if not group:
            continue

        group_start = group[0].start - clip_start
        group_end = group[-1].end - clip_start

        # Tampilkan baris penuh dengan satu kata di-highlight
        for i, word in enumerate(group):
            word_start = word.start - clip_start
            word_end = word.end - clip_start
            word_dur = max(0.1, word_end - word_start)
            
            # Durasi animasi pop-in: 100ms atau 50% dari durasi kata (tergantung mana yang lebih cepat)
            pop_dur_ms = min(100, int(word_dur * 500))

            # Bangun teks dengan highlighting (ubah teks ke UPPERCASE agar premium tiktok-style)
            parts = []
            for j, w in enumerate(group):
                word_txt = w.word.upper()
                if j == i:
                    # Kata yang sedang aktif diberi efek pop-in responsif (zoom cepat ke 108% lalu kembali ke 100%)
                    parts.append(f"{{\\rHighlight\\fscx108\\fscy108\\t(0,{pop_dur_ms},\\fscx100\\fscy100)}}{word_txt}{{\\rDefault}}")
                else:
                    parts.append(word_txt)

            line_text = " ".join(parts)

            # Format waktu ASS: H:MM:SS.cc
            start_str = _seconds_to_ass_time(max(0, word_start))
            end_str = _seconds_to_ass_time(max(0, word_end))

            events.append(
                f"Dialogue: 0,{start_str},{end_str},Default,,0,0,0,,{line_text}"
            )

    ass_content = header + "\n".join(events)

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(ass_content)

    return output_path


def _group_words(
    words: List[WordTimestamp], max_words: int = 6, max_duration: float = 3.5
) -> List[List[WordTimestamp]]:
    """Kelompokkan kata-kata dalam baris berdasarkan max_words dan max_duration."""
    groups = []
    current_group = []
    group_start = words[0].start if words else 0

    for word in words:
        current_group.append(word)
        duration = word.end - group_start

        if len(current_group) >= max_words or duration >= max_duration:
            groups.append(current_group[:])
            current_group = []
            if words:
                group_start = word.end

    if current_group:
        groups.append(current_group)

    return groups


def _seconds_to_ass_time(seconds: float) -> str:
    """Convert detik ke format waktu ASS (H:MM:SS.cc)."""
    seconds = max(0, seconds)
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = int((seconds % 1) * 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def generate_srt_subtitle(
    segments: List[TranscriptSegment],
    clip_start: float,
    clip_end: float,
    output_path: str,
) -> str:
    """
    Generate file SRT subtitle sederhana (fallback).
    
    Args:
        segments: List TranscriptSegment
        clip_start: Waktu mulai klip
        clip_end: Waktu akhir klip
        output_path: Path output .srt
        
    Returns:
        Path ke file SRT
    """
    srt_lines = []
    idx = 1

    for seg in segments:
        if seg.end < clip_start or seg.start > clip_end:
            continue

        start_offset = max(0, seg.start - clip_start)
        end_offset = min(clip_end - clip_start, seg.end - clip_start)

        start_str = _seconds_to_srt_time(start_offset)
        end_str = _seconds_to_srt_time(end_offset)

        srt_lines.append(f"{idx}")
        srt_lines.append(f"{start_str} --> {end_str}")
        srt_lines.append(seg.text.strip())
        srt_lines.append("")
        idx += 1

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(srt_lines))

    return output_path


def _seconds_to_srt_time(seconds: float) -> str:
    """Convert detik ke format SRT (HH:MM:SS,mmm)."""
    seconds = max(0, seconds)
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds % 1) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def get_words_in_range_from_segments(
    segments: List[TranscriptSegment], start: float, end: float
) -> List[WordTimestamp]:
    """Ambil semua words dari segmen transkrip dalam rentang waktu tertentu."""
    words = []
    for seg in segments:
        if seg.end < start - 0.5 or seg.start > end + 0.5:
            continue
        for w in (seg.words or []):
            if w.start >= start - 0.5 and w.end <= end + 0.5:
                words.append(w)
    return words
