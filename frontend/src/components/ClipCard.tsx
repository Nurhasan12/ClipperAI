"use client";

import { motion } from "framer-motion";
import {
  Download,
  Clock,
  Play,
  Star,
  TrendingUp,
  Heart,
  Lightbulb,
  Zap,
  CheckCircle2,
  XCircle,
  Loader2,
} from "lucide-react";
import type { ClipResult } from "@/lib/api";
import { getPreviewUrl, getDownloadUrl, formatDuration, formatScore } from "@/lib/api";

interface ClipCardProps {
  clip: ClipResult;
  index: number;
  jobId: string;
}

const SCORE_ICONS = {
  engagement: TrendingUp,
  emotion: Heart,
  information: Lightbulb,
  viral_potential: Zap,
};

const SCORE_COLORS = {
  engagement: "#7c3aed",
  emotion: "#ec4899",
  information: "#2563eb",
  viral_potential: "#06b6d4",
};

const SCORE_LABELS = {
  engagement: "Engagement",
  emotion: "Emosi",
  information: "Informasi",
  viral_potential: "Viral",
};

export default function ClipCard({ clip, index, jobId }: ClipCardProps) {
  const previewUrl = getPreviewUrl(jobId, clip.clip_id);
  const downloadUrl = getDownloadUrl(jobId, clip.clip_id);
  const thumbnailUrl = `http://localhost:8000/api/thumbnail/${jobId}/${clip.clip_id}`;

  const totalPercent = Math.round((clip.score.total / 10) * 100);

  const handleDownload = () => {
    const link = document.createElement("a");
    link.href = downloadUrl;
    link.download = `clip_${clip.clip_id.slice(0, 8)}.mp4`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 30 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, delay: index * 0.1 }}
      className="glass rounded-2xl overflow-hidden hover:border-white/15 transition-all duration-300 group"
      style={{ border: "1px solid rgba(255,255,255,0.08)" }}
    >
      <div className="flex flex-col lg:flex-row gap-0">
        {/* Video Preview (9:16) */}
        <div className="lg:w-[180px] flex-shrink-0 flex flex-col justify-center">
          <div className="clip-preview w-full bg-black/50 relative">
            {clip.status === "done" ? (
              <video
                src={previewUrl}
                className="w-full h-full object-cover"
                controls
                preload="metadata"
                poster={thumbnailUrl}
                style={{ aspectRatio: "9/16" }}
              />
            ) : clip.status === "error" ? (
              <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 text-red-400">
                <XCircle size={32} />
                <span className="text-xs">Gagal diproses</span>
              </div>
            ) : (
              <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 text-white/40">
                <Loader2 size={32} className="animate-spin" />
                <span className="text-xs">Memproses...</span>
              </div>
            )}

            {/* Rank Badge */}
            <div
              className="absolute top-2 left-2 w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold text-white"
              style={{
                background:
                  index === 0
                    ? "linear-gradient(135deg, #f59e0b, #d97706)"
                    : index === 1
                    ? "linear-gradient(135deg, #94a3b8, #64748b)"
                    : index === 2
                    ? "linear-gradient(135deg, #b45309, #92400e)"
                    : "rgba(0,0,0,0.6)",
              }}
            >
              #{index + 1}
            </div>

            {/* Duration Badge */}
            <div className="absolute bottom-2 right-2 glass px-2 py-0.5 rounded-full text-xs text-white/80 flex items-center gap-1">
              <Clock size={10} />
              {formatDuration(clip.duration)}
            </div>
          </div>
        </div>

        {/* Content */}
        <div className="flex-1 p-5 flex flex-col gap-4">
          {/* Header */}
          <div className="flex items-start justify-between gap-3">
            <div className="flex-1 min-w-0">
              <h3 className="font-bold text-white text-base leading-tight line-clamp-2 group-hover:text-brand-300 transition-colors">
                {clip.title}
              </h3>
              <p className="mt-1 text-xs text-white/50">
                {formatDuration(clip.start_time)} – {formatDuration(clip.end_time)}
              </p>
            </div>

            {/* Total Score */}
            <div className="flex-shrink-0 text-center">
              <div
                className="w-12 h-12 rounded-xl flex items-center justify-center font-black text-lg"
                style={{
                  background:
                    totalPercent >= 80
                      ? "linear-gradient(135deg, #7c3aed, #06b6d4)"
                      : totalPercent >= 60
                      ? "linear-gradient(135deg, #2563eb, #7c3aed)"
                      : "rgba(255,255,255,0.08)",
                  color: "white",
                  boxShadow:
                    totalPercent >= 80
                      ? "0 4px 15px rgba(124,58,237,0.4)"
                      : "none",
                }}
              >
                {totalPercent}
              </div>
              <p className="text-[10px] text-white/40 mt-1">skor AI</p>
            </div>
          </div>

          {/* Score Bars */}
          <div className="grid grid-cols-2 gap-2">
            {(
              Object.entries(SCORE_LABELS) as [
                keyof typeof SCORE_LABELS,
                string
              ][]
            ).map(([key, label]) => {
              const Icon = SCORE_ICONS[key];
              const color = SCORE_COLORS[key];
              const val = clip.score[key];
              const pct = Math.round((val / 10) * 100);

              return (
                <div key={key} className="space-y-1">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-1">
                      <Icon size={11} style={{ color }} />
                      <span className="text-[10px] text-white/50">{label}</span>
                    </div>
                    <span className="text-[10px] font-semibold" style={{ color }}>
                      {pct}%
                    </span>
                  </div>
                  <div className="score-bar">
                    <motion.div
                      className="score-fill"
                      initial={{ width: 0 }}
                      animate={{ width: `${pct}%` }}
                      transition={{ duration: 1, delay: 0.3 + index * 0.1 }}
                      style={{ background: `linear-gradient(90deg, ${color}99, ${color})` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>

          {/* AI Reason */}
          {clip.reason && (
            <div className="flex items-start gap-2 px-3 py-2 rounded-xl bg-white/[0.03] border border-white/[0.06]">
              <Star size={12} className="text-yellow-400 mt-0.5 flex-shrink-0" />
              <p className="text-xs text-white/60 leading-relaxed">{clip.reason}</p>
            </div>
          )}

          {/* Transcript Preview */}
          {clip.transcript_text && (
            <p className="text-xs text-white/40 line-clamp-2 italic">
              &ldquo;{clip.transcript_text}&rdquo;
            </p>
          )}

          {/* Actions */}
          <div className="flex items-center gap-2 mt-auto pt-2">
            {clip.status === "done" && (
              <>
                <motion.button
                  onClick={handleDownload}
                  whileHover={{ scale: 1.03 }}
                  whileTap={{ scale: 0.97 }}
                  className="flex-1 flex items-center justify-center gap-2 py-2.5 rounded-xl text-sm font-semibold text-white transition-all"
                  style={{
                    background: "linear-gradient(135deg, #7c3aed 0%, #2563eb 100%)",
                    boxShadow: "0 4px 15px rgba(124, 58, 237, 0.35)",
                  }}
                  id={`download-clip-${clip.clip_id}`}
                >
                  <Download size={15} />
                  Download MP4
                </motion.button>

                <a
                  href={previewUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl text-sm font-medium text-white/70 hover:text-white transition-all"
                  style={{
                    background: "rgba(255,255,255,0.06)",
                    border: "1px solid rgba(255,255,255,0.1)",
                  }}
                >
                  <Play size={13} />
                  Preview
                </a>
              </>
            )}

            {clip.status === "error" && (
              <div className="flex items-center gap-2 text-sm text-red-400">
                <XCircle size={14} />
                <span>Klip gagal dibuat</span>
              </div>
            )}

            {clip.status === "pending" && (
              <div className="flex items-center gap-2 text-sm text-white/40">
                <Loader2 size={14} className="animate-spin" />
                <span>Sedang diproses...</span>
              </div>
            )}
          </div>
        </div>
      </div>
    </motion.div>
  );
}
