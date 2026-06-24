"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { motion, AnimatePresence } from "framer-motion";
import {
  Scissors,
  Home,
  Download,
  FileText,
  Sparkles,
  AlertCircle,
  RefreshCw,
  Trophy,
  Clock,
  BarChart2,
} from "lucide-react";
import Link from "next/link";
import { toast } from "react-hot-toast";
import ClipCard from "@/components/ClipCard";
import TranscriptViewer from "@/components/TranscriptViewer";
import { getJobStatus, cleanupJob, type JobStatus, type ClipResult, formatDuration } from "@/lib/api";

type Tab = "clips" | "transcript";

export default function ResultsPage() {
  const params = useParams();
  const router = useRouter();
  const jobId = params.jobId as string;

  const [job, setJob] = useState<JobStatus | null>(null);
  const [activeTab, setActiveTab] = useState<Tab>("clips");
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const handleGoHome = async (e?: React.MouseEvent) => {
    if (e) e.preventDefault();
    if (jobId) {
      try {
        cleanupJob(jobId).catch((err) => console.error("Gagal membersihkan job:", err));
      } catch (err) {
        console.error(err);
      }
    }
    router.push("/");
  };

  useEffect(() => {
    if (!jobId) return;
    loadResults();
  }, [jobId]);

  const loadResults = async () => {
    try {
      setIsLoading(true);
      const data = await getJobStatus(jobId);

      if (data.status !== "done" && data.status !== "error") {
        // Belum selesai, redirect ke process page
        router.push(`/process/${jobId}`);
        return;
      }

      setJob(data);
    } catch (err: any) {
      setError(err?.message || "Gagal memuat hasil");
    } finally {
      setIsLoading(false);
    }
  };

  const handleDownloadAll = async () => {
    if (!job?.clips) return;
    const doneCLips = job.clips.filter((c) => c.status === "done");
    if (doneCLips.length === 0) {
      toast.error("Tidak ada klip yang siap didownload");
      return;
    }

    toast.success(`Mengunduh ${doneCLips.length} klip...`);
    doneCLips.forEach((clip, i) => {
      setTimeout(() => {
        const link = document.createElement("a");
        link.href = `http://localhost:8000/api/download/${jobId}/${clip.clip_id}`;
        link.download = `clip_${i + 1}_${clip.title.replace(/\s+/g, "_")}.mp4`;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
      }, i * 500);
    });
  };

  const clips = job?.clips || [];
  const doneClips = clips.filter((c) => c.status === "done");
  const avgScore =
    clips.length > 0
      ? Math.round(
          (clips.reduce((s, c) => s + (c.score?.total || 0), 0) / clips.length) * 10
        )
      : 0;

  const clipRanges = clips.map((c) => ({
    start: c.start_time,
    end: c.end_time,
  }));

  if (isLoading) {
    return (
      <main className="min-h-screen bg-animated flex items-center justify-center">
        <div className="flex flex-col items-center gap-4">
          <div className="w-10 h-10 border-2 border-brand-400/30 border-t-brand-400 rounded-full animate-spin" />
          <p className="text-white/40">Memuat hasil...</p>
        </div>
      </main>
    );
  }

  if (error || !job) {
    return (
      <main className="min-h-screen bg-animated flex items-center justify-center px-6">
        <div className="glass rounded-2xl p-8 text-center space-y-4 max-w-sm w-full">
          <AlertCircle size={40} className="text-red-400 mx-auto" />
          <p className="text-red-300">{error || "Job tidak ditemukan"}</p>
          <div className="flex gap-3 justify-center">
            <button
              onClick={loadResults}
              className="flex items-center gap-2 px-4 py-2 rounded-xl text-sm btn-secondary"
            >
              <RefreshCw size={14} />
              Coba Lagi
            </button>
            <button
              onClick={handleGoHome}
              className="flex items-center gap-2 px-4 py-2 rounded-xl text-sm btn-primary"
            >
              <Home size={14} />
              Beranda
            </button>
          </div>
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-animated">
      {/* Header */}
      <header className="sticky top-0 z-50 px-6 py-4 glass border-b border-white/[0.06]">
        <div className="max-w-6xl mx-auto flex items-center justify-between gap-4">
          <button
            onClick={handleGoHome}
            className="flex items-center gap-2 text-white/70 hover:text-white transition-colors flex-shrink-0"
          >
            <div
              className="w-8 h-8 rounded-xl flex items-center justify-center"
              style={{ background: "linear-gradient(135deg, #7c3aed, #2563eb)" }}
            >
              <Scissors size={16} className="text-white" />
            </div>
            <span className="font-black text-lg hidden sm:block">
              Clipper<span className="gradient-text">AI</span>
            </span>
          </button>

          {/* Video Title */}
          {job.video_title && (
            <div className="flex-1 min-w-0 text-center">
              <p className="text-sm font-semibold text-white/80 truncate">
                {job.video_title}
              </p>
            </div>
          )}

          <div className="flex items-center gap-2 flex-shrink-0">
            {doneClips.length > 0 && (
              <motion.button
                onClick={handleDownloadAll}
                whileHover={{ scale: 1.03 }}
                whileTap={{ scale: 0.97 }}
                className="flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold text-white btn-primary"
              >
                <Download size={14} />
                <span className="hidden sm:inline">Download Semua</span>
                <span className="sm:hidden">Semua</span>
              </motion.button>
            )}
            <button
              onClick={handleGoHome}
              className="flex items-center gap-1.5 px-3 py-2 rounded-xl text-sm text-white/50 hover:text-white btn-secondary"
            >
              <Home size={14} />
              <span className="hidden sm:inline">Baru</span>
            </button>
          </div>
        </div>
      </header>

      <div className="max-w-6xl mx-auto px-6 py-8 space-y-8">
        {/* Stats Cards */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="grid grid-cols-2 sm:grid-cols-4 gap-3"
        >
          {[
            {
              icon: Trophy,
              label: "Klip Dihasilkan",
              value: `${doneClips.length}/${clips.length}`,
              color: "#f59e0b",
            },
            {
              icon: Sparkles,
              label: "Rata-rata Skor AI",
              value: `${avgScore}%`,
              color: "#7c3aed",
            },
            {
              icon: Clock,
              label: "Durasi Video",
              value: job.video_duration ? formatDuration(job.video_duration) : "—",
              color: "#2563eb",
            },
            {
              icon: FileText,
              label: "Segmen Transkrip",
              value: `${job.transcript?.length || 0}`,
              color: "#06b6d4",
            },
          ].map((stat) => {
            const Icon = stat.icon;
            return (
              <div
                key={stat.label}
                className="glass rounded-2xl p-4 flex items-center gap-3"
              >
                <div
                  className="w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0"
                  style={{ background: `${stat.color}20`, border: `1px solid ${stat.color}30` }}
                >
                  <Icon size={18} style={{ color: stat.color }} />
                </div>
                <div className="min-w-0">
                  <p className="text-lg font-black text-white">{stat.value}</p>
                  <p className="text-xs text-white/40 leading-tight">{stat.label}</p>
                </div>
              </div>
            );
          })}
        </motion.div>

        {/* Tabs */}
        <div className="flex gap-1 p-1 glass rounded-xl w-fit">
          {([
            { key: "clips" as Tab, label: "Klip Video", icon: Scissors, count: clips.length },
            { key: "transcript" as Tab, label: "Transkrip", icon: FileText, count: job.transcript?.length },
          ]).map((tab) => {
            const Icon = tab.icon;
            return (
              <button
                key={tab.key}
                onClick={() => setActiveTab(tab.key)}
                className="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all"
                style={{
                  background:
                    activeTab === tab.key
                      ? "linear-gradient(135deg, #7c3aed, #2563eb)"
                      : "transparent",
                  color: activeTab === tab.key ? "white" : "rgba(255,255,255,0.4)",
                  boxShadow:
                    activeTab === tab.key
                      ? "0 4px 12px rgba(124, 58, 237, 0.4)"
                      : "none",
                }}
              >
                <Icon size={14} />
                {tab.label}
                {tab.count !== undefined && (
                  <span
                    className="text-xs px-1.5 py-0.5 rounded-full"
                    style={{
                      background: activeTab === tab.key
                        ? "rgba(255,255,255,0.2)"
                        : "rgba(255,255,255,0.08)",
                    }}
                  >
                    {tab.count}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        {/* Content */}
        <AnimatePresence mode="wait">
          {activeTab === "clips" ? (
            <motion.div
              key="clips"
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              className="space-y-4"
            >
              {clips.length === 0 ? (
                <div className="glass rounded-2xl p-12 text-center space-y-3">
                  <AlertCircle size={40} className="text-white/20 mx-auto" />
                  <p className="text-white/50">Tidak ada klip yang berhasil dibuat</p>
                </div>
              ) : (
                clips.map((clip, i) => (
                  <ClipCard
                    key={clip.clip_id}
                    clip={clip}
                    index={i}
                    jobId={jobId}
                  />
                ))
              )}
            </motion.div>
          ) : (
            <motion.div
              key="transcript"
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
            >
              {job.transcript && job.transcript.length > 0 ? (
                <TranscriptViewer
                  segments={job.transcript}
                  selectedRanges={clipRanges}
                />
              ) : (
                <div className="glass rounded-2xl p-12 text-center">
                  <p className="text-white/50">Transkrip tidak tersedia</p>
                </div>
              )}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </main>
  );
}
