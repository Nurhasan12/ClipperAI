from pydantic import BaseModel, HttpUrl
from typing import Optional, List
from enum import Enum


class SubtitleStyle(str, Enum):
    tiktok = "tiktok"
    reels = "reels"
    shorts = "shorts"
    none = "none"


class ClipDuration(str, Enum):
    short = "15-30"
    medium = "30-60"
    long = "60-90"


class VideoFormat(str, Enum):
    portrait = "9:16"
    original = "original"


class ContentType(str, Enum):
    podcast = "podcast"
    sports = "sports"
    general = "general"


class ProcessRequest(BaseModel):
    url: str
    num_clips: int = 5
    max_duration: ClipDuration = ClipDuration.medium
    subtitle_style: SubtitleStyle = SubtitleStyle.tiktok
    video_format: VideoFormat = VideoFormat.portrait
    content_type: ContentType = ContentType.podcast
    add_music: bool = False


class WordTimestamp(BaseModel):
    word: str
    start: float
    end: float


class TranscriptSegment(BaseModel):
    start: float
    end: float
    text: str
    words: Optional[List[WordTimestamp]] = []


class ClipScore(BaseModel):
    engagement: float
    emotion: float
    information: float
    viral_potential: float
    total: float
    reason: str


class ClipResult(BaseModel):
    clip_id: str
    job_id: str
    title: str
    start_time: float
    end_time: float
    duration: float
    score: ClipScore
    transcript_text: str
    output_path: Optional[str] = None
    preview_url: Optional[str] = None
    download_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    status: str = "pending"  # pending | processing | done | error


class JobStatus(BaseModel):
    job_id: str
    status: str  # queued | downloading | transcribing | analyzing | clipping | done | error
    progress: int  # 0-100
    message: str
    video_title: Optional[str] = None
    video_duration: Optional[float] = None
    video_thumbnail: Optional[str] = None
    transcript: Optional[List[TranscriptSegment]] = None
    clips: Optional[List[ClipResult]] = None
    error: Optional[str] = None


class DownloadResult(BaseModel):
    video_path: str
    audio_path: str
    title: str
    duration: float
    thumbnail_url: Optional[str] = None
    channel: Optional[str] = None
