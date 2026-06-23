"use client";

import { motion } from "framer-motion";
import {
  Download,
  Clock,
  Wifi,
  Mic2,
  Brain,
  Scissors,
  CheckCircle2,
  AlertCircle,
  Loader2,
} from "lucide-react";
import type { JobStatus } from "@/lib/api";
import { STATUS_LABELS, STEP_ORDER } from "@/lib/api";

interface ProgressTrackerProps {
  job: JobStatus;
}

const STEPS = [
  {
    key: "downloading",
    icon: Download,
    label: "Download Video",
    desc: "Mengunduh video dari YouTube",
    color: "#7c3aed",
  },
  {
    key: "transcribing",
    icon: Mic2,
    label: "Transkripsi Audio",
    desc: "Whisper AI mentranskripsi audio",
    color: "#2563eb",
  },
  {
    key: "analyzing",
    icon: Brain,
    label: "Analisis AI",
    desc: "Gemini menemukan momen terbaik",
    color: "#06b6d4",
  },
  {
    key: "clipping",
    icon: Scissors,
    label: "Potong Video",
    desc: "FFmpeg memproses klip 9:16",
    color: "#ec4899",
  },
];

export default function ProgressTracker({ job }: ProgressTrackerProps) {
  const currentStepIndex = STEP_ORDER.indexOf(job.status);
  const isDone = job.status === "done";
  const isError = job.status === "error";

  return (
    <div className="w-full max-w-2xl mx-auto space-y-6">
      {/* Video Info */}
      {job.video_title && (
        <motion.div
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          className="glass rounded-2xl p-4 flex items-center gap-4"
        >
          {job.video_thumbnail && (
            <img
              src={job.video_thumbnail}
              alt={job.video_title}
              className="w-16 h-12 rounded-xl object-cover flex-shrink-0"
            />
          )}
          <div className="min-w-0">
            <p className="font-semibold text-white text-sm line-clamp-1">
              {job.video_title}
            </p>
            {job.video_duration && (
              <p className="text-xs text-white/40 mt-0.5 flex items-center gap-1">
                <Clock size={11} />
                {Math.floor(job.video_duration / 60)} menit{" "}
                {Math.floor(job.video_duration % 60)} detik
              </p>
            )}
          </div>
        </motion.div>
      )}

      {/* Status Message */}
      <motion.div
        key={job.message}
        initial={{ opacity: 0, x: -10 }}
        animate={{ opacity: 1, x: 0 }}
        className={`flex items-center gap-3 px-4 py-3 rounded-xl ${
          isError
            ? "bg-red-500/10 border border-red-500/20"
            : isDone
            ? "bg-emerald-500/10 border border-emerald-500/20"
            : "bg-white/[0.04] border border-white/[0.08]"
        }`}
      >
        {isError ? (
          <AlertCircle size={16} className="text-red-400 flex-shrink-0" />
        ) : isDone ? (
          <CheckCircle2 size={16} className="text-emerald-400 flex-shrink-0" />
        ) : (
          <Loader2
            size={16}
            className="text-brand-400 animate-spin flex-shrink-0"
          />
        )}
        <p
          className={`text-sm font-medium ${
            isError
              ? "text-red-300"
              : isDone
              ? "text-emerald-300"
              : "text-white/80"
          }`}
        >
          {job.message}
        </p>
      </motion.div>

      {/* Overall Progress Bar */}
      <div className="space-y-2">
        <div className="flex justify-between text-xs text-white/50">
          <span>Progress keseluruhan</span>
          <span className="font-semibold text-white/80">{job.progress}%</span>
        </div>
        <div className="h-2 rounded-full bg-white/[0.06] overflow-hidden">
          <motion.div
            className="h-full rounded-full"
            style={{
              background: isError
                ? "#ef4444"
                : isDone
                ? "linear-gradient(90deg, #059669, #10b981)"
                : "linear-gradient(90deg, #7c3aed, #2563eb, #06b6d4)",
            }}
            initial={{ width: 0 }}
            animate={{ width: `${job.progress}%` }}
            transition={{ duration: 0.8, ease: "easeOut" }}
          />
        </div>
      </div>

      {/* Steps */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        {STEPS.map((step, i) => {
          const stepIndex = STEP_ORDER.indexOf(step.key);
          const isCompleted = currentStepIndex > stepIndex || isDone;
          const isActive =
            job.status === step.key ||
            (job.status === "queued" && i === 0);
          const isPending = !isCompleted && !isActive;

          const Icon = step.icon;

          return (
            <motion.div
              key={step.key}
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ delay: i * 0.1 }}
              className="relative flex flex-col items-center gap-2 p-3 rounded-xl transition-all"
              style={{
                background: isCompleted
                  ? "rgba(5, 150, 105, 0.1)"
                  : isActive
                  ? `${step.color}18`
                  : "rgba(255,255,255,0.03)",
                border: isCompleted
                  ? "1px solid rgba(5, 150, 105, 0.25)"
                  : isActive
                  ? `1px solid ${step.color}40`
                  : "1px solid rgba(255,255,255,0.06)",
              }}
            >
              {/* Icon */}
              <div
                className="w-10 h-10 rounded-xl flex items-center justify-center"
                style={{
                  background: isCompleted
                    ? "linear-gradient(135deg, #059669, #10b981)"
                    : isActive
                    ? `linear-gradient(135deg, ${step.color}, ${step.color}aa)`
                    : "rgba(255,255,255,0.06)",
                  boxShadow: isActive
                    ? `0 0 20px ${step.color}50`
                    : "none",
                }}
              >
                {isCompleted ? (
                  <CheckCircle2 size={18} className="text-white" />
                ) : isActive ? (
                  <motion.div
                    animate={{ rotate: 360 }}
                    transition={{ duration: 2, repeat: Infinity, ease: "linear" }}
                  >
                    <Icon size={18} className="text-white" />
                  </motion.div>
                ) : (
                  <Icon size={18} className="text-white/30" />
                )}
              </div>

              {/* Label */}
              <div className="text-center">
                <p
                  className="text-xs font-semibold leading-tight"
                  style={{
                    color: isCompleted
                      ? "#10b981"
                      : isActive
                      ? step.color
                      : "rgba(255,255,255,0.3)",
                  }}
                >
                  {step.label}
                </p>
              </div>

              {/* Active Pulse */}
              {isActive && !isError && (
                <motion.div
                  className="absolute inset-0 rounded-xl"
                  animate={{ opacity: [0.3, 0.7, 0.3] }}
                  transition={{ duration: 2, repeat: Infinity }}
                  style={{
                    background: `radial-gradient(circle, ${step.color}20 0%, transparent 70%)`,
                  }}
                />
              )}
            </motion.div>
          );
        })}
      </div>

      {/* Error Detail */}
      {isError && job.error && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="px-4 py-3 rounded-xl bg-red-500/5 border border-red-500/15"
        >
          <p className="text-xs text-red-400 font-mono">{job.error}</p>
        </motion.div>
      )}
    </div>
  );
}
