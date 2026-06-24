"use client";

import { useEffect, useState, useRef } from "react";
import { useParams, useRouter } from "next/navigation";
import { motion, AnimatePresence } from "framer-motion";
import { Scissors, Home, RefreshCw, AlertCircle } from "lucide-react";
import Link from "next/link";
import { toast } from "react-hot-toast";
import ProgressTracker from "@/components/ProgressTracker";
import { getJobStatus, cleanupJob, type JobStatus } from "@/lib/api";

export default function ProcessPage() {
  const params = useParams();
  const router = useRouter();
  const jobId = params.jobId as string;

  const [job, setJob] = useState<JobStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const intervalRef = useRef<NodeJS.Timeout | null>(null);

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

  const fetchStatus = async () => {
    try {
      const data = await getJobStatus(jobId);
      setJob(data);

      if (data.status === "done") {
        // Selesai → redirect ke halaman hasil
        clearInterval(intervalRef.current!);
        toast.success("🎉 Semua klip berhasil dibuat!");
        setTimeout(() => router.push(`/results/${jobId}`), 1000);
      } else if (data.status === "error") {
        clearInterval(intervalRef.current!);
        toast.error(`Error: ${data.error || "Pipeline gagal"}`);
      }
    } catch (err: any) {
      setError(err?.message || "Gagal mengambil status job");
    }
  };

  useEffect(() => {
    if (!jobId) return;

    // Fetch pertama kali
    fetchStatus();

    // Poll setiap 3 detik
    intervalRef.current = setInterval(fetchStatus, 3000);

    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [jobId]);

  const fun_messages = [
    "AI sedang mencari momen epik di video kamu... 🔍",
    "Whisper sedang mendengarkan dengan seksama... 🎧",
    "Gemini sedang menganalisis konten yang paling viral... 🧠",
    "FFmpeg sedang bekerja keras memotong video... ✂️",
    "Hampir selesai! Klip-klip terbaik sedang diproses... 🎬",
  ];

  const [msgIdx, setMsgIdx] = useState(0);
  useEffect(() => {
    const t = setInterval(() => {
      setMsgIdx((i) => (i + 1) % fun_messages.length);
    }, 4000);
    return () => clearInterval(t);
  }, []);

  return (
    <main className="min-h-screen bg-animated flex flex-col">
      {/* Header */}
      <header className="px-6 py-5 flex items-center justify-between">
        <button
          onClick={handleGoHome}
          className="flex items-center gap-2 text-white/70 hover:text-white transition-colors"
        >
          <div
            className="w-8 h-8 rounded-xl flex items-center justify-center"
            style={{ background: "linear-gradient(135deg, #7c3aed, #2563eb)" }}
          >
            <Scissors size={16} className="text-white" />
          </div>
          <span className="font-black text-lg">
            Clipper<span className="gradient-text">AI</span>
          </span>
        </button>

        <button
          onClick={handleGoHome}
          className="flex items-center gap-1.5 text-sm text-white/40 hover:text-white/80 transition-colors"
        >
          <Home size={14} />
          Beranda
        </button>
      </header>

      {/* Main */}
      <div className="flex-1 flex flex-col items-center justify-center px-6 py-12 gap-10">
        {/* Title */}
        <motion.div
          initial={{ opacity: 0, y: -20 }}
          animate={{ opacity: 1, y: 0 }}
          className="text-center space-y-2"
        >
          <h1 className="text-2xl font-black text-white">
            Memproses Video Kamu
          </h1>
          <AnimatePresence mode="wait">
            <motion.p
              key={msgIdx}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              className="text-sm text-white/50"
            >
              {fun_messages[msgIdx]}
            </motion.p>
          </AnimatePresence>
        </motion.div>

        {/* Job ID */}
        <div className="glass rounded-xl px-4 py-2">
          <p className="text-xs font-mono text-white/30">
            Job ID: <span className="text-white/60">{jobId}</span>
          </p>
        </div>

        {/* Progress Tracker */}
        <motion.div
          initial={{ opacity: 0, scale: 0.95 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ delay: 0.2 }}
          className="w-full max-w-2xl"
        >
          {error ? (
            <div className="glass rounded-2xl p-8 text-center space-y-4">
              <AlertCircle size={40} className="text-red-400 mx-auto" />
              <p className="text-red-300 font-semibold">{error}</p>
              <button
                onClick={fetchStatus}
                className="flex items-center gap-2 mx-auto px-4 py-2 rounded-xl text-sm btn-secondary"
              >
                <RefreshCw size={14} />
                Coba lagi
              </button>
            </div>
          ) : job ? (
            <ProgressTracker job={job} />
          ) : (
            <div className="flex items-center justify-center gap-3 py-12">
              <div className="w-6 h-6 border-2 border-brand-400/30 border-t-brand-400 rounded-full animate-spin" />
              <span className="text-white/40 text-sm">Menghubungkan...</span>
            </div>
          )}
        </motion.div>

        {/* Fun Loading Animation */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.5 }}
          className="flex gap-2"
        >
          {[0, 1, 2, 3, 4].map((i) => (
            <motion.div
              key={i}
              className="w-1.5 h-6 rounded-full"
              style={{
                background: "linear-gradient(180deg, #7c3aed, #06b6d4)",
              }}
              animate={{
                scaleY: [1, 2.5, 1],
                opacity: [0.4, 1, 0.4],
              }}
              transition={{
                duration: 1.2,
                repeat: Infinity,
                delay: i * 0.2,
                ease: "easeInOut",
              }}
            />
          ))}
        </motion.div>

        <p className="text-xs text-white/25 text-center max-w-sm">
          Proses ini bisa memakan waktu beberapa menit tergantung panjang video.
          Jangan tutup halaman ini.
        </p>
      </div>
    </main>
  );
}
