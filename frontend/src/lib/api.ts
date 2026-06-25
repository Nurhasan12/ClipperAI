import axios from "axios";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export const api = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
});

export interface ProcessRequest {
  url: string;
  num_clips: number;
  max_duration: "15-30" | "30-60" | "60-90";
  subtitle_style: "tiktok" | "reels" | "shorts" | "none";
  add_music: boolean;
  video_format: "9:16" | "original";
  content_type: "podcast" | "sports" | "general";
}

export interface WordTimestamp {
  word: string;
  start: number;
  end: number;
}

export interface TranscriptSegment {
  start: number;
  end: number;
  text: string;
  words: WordTimestamp[];
}

export interface ClipScore {
  engagement: number;
  emotion: number;
  information: number;
  viral_potential: number;
  total: number;
  reason: string;
}

export interface ClipResult {
  clip_id: string;
  job_id: string;
  title: string;
  start_time: number;
  end_time: number;
  duration: number;
  transcript_text: string;
  reason: string;
  score: ClipScore;
  output_path: string | null;
  preview_url: string | null;
  download_url: string | null;
  thumbnail_url: string | null;
  status: "pending" | "processing" | "done" | "error";
}

export interface JobStatus {
  job_id: string;
  status:
    | "queued"
    | "downloading"
    | "transcribing"
    | "analyzing"
    | "clipping"
    | "done"
    | "error";
  progress: number;
  message: string;
  video_title?: string;
  video_duration?: number;
  video_thumbnail?: string;
  transcript?: TranscriptSegment[];
  clips?: ClipResult[];
  error?: string;
}

// ── API Functions ──

export async function processVideo(request: ProcessRequest): Promise<{ job_id: string }> {
  const res = await api.post("/api/process", request);
  return res.data;
}

export async function getJobStatus(jobId: string): Promise<JobStatus> {
  const res = await api.get(`/api/status/${jobId}`);
  return res.data;
}

export async function getClips(jobId: string): Promise<{ clips: ClipResult[] }> {
  const res = await api.get(`/api/clips/${jobId}`);
  return res.data;
}

export async function cleanupJob(jobId: string): Promise<any> {
  const res = await api.post(`/api/cleanup/${jobId}`);
  return res.data;
}

export function getPreviewUrl(jobId: string, clipId: string): string {
  return `${API_BASE}/api/preview/${jobId}/${clipId}`;
}

export function getDownloadUrl(jobId: string, clipId: string): string {
  return `${API_BASE}/api/download/${jobId}/${clipId}`;
}

export function getThumbnailUrl(jobId: string, clipId: string): string {
  return `${API_BASE}/api/thumbnail/${jobId}/${clipId}`;
}

export function formatDuration(seconds: number): string {
  const m = Math.floor(seconds / 60);
  const s = Math.floor(seconds % 60);
  return `${m}:${s.toString().padStart(2, "0")}`;
}

export function formatScore(score: number): string {
  return (score * 10).toFixed(0) + "%";
}

export const STATUS_LABELS: Record<string, string> = {
  queued: "Menunggu antrian",
  downloading: "Mengunduh video",
  transcribing: "Transkripsi audio",
  analyzing: "Analisis AI",
  clipping: "Memotong video",
  done: "Selesai",
  error: "Error",
};

export const STEP_ORDER = [
  "queued",
  "downloading",
  "transcribing",
  "analyzing",
  "clipping",
  "done",
];
