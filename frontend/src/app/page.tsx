"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import {
  Scissors,
  Sparkles,
  Zap,
  Shield,
  Clock,
  TrendingUp,
  Star,
  ChevronRight,
  Video,
  Mic2,
  Brain,
  Download,
} from "lucide-react";
import { toast } from "react-hot-toast";
import URLInput from "@/components/URLInput";
import { processVideo, type ProcessRequest } from "@/lib/api";

const FEATURES = [
  {
    icon: Mic2,
    title: "Transkripsi Whisper",
    desc: "Transkripsi akurat dengan word-level timestamps",
    color: "#7c3aed",
  },
  {
    icon: Brain,
    title: "Analisis Gemini AI",
    desc: "AI menemukan momen paling menarik & viral",
    color: "#2563eb",
  },
  {
    icon: Video,
    title: "Format 9:16 Vertikal",
    desc: "Auto-reframe dengan face tracking OpenCV",
    color: "#06b6d4",
  },
  {
    icon: Zap,
    title: "Subtitle Highlight",
    desc: "Efek kata-per-kata seperti CapCut & Submagic",
    color: "#ec4899",
  },
];

const STATS = [
  { value: "99%", label: "Akurasi Transkripsi" },
  { value: "<5 min", label: "Waktu Proses" },
  { value: "9:16", label: "Format TikTok/Reels" },
  { value: "Free", label: "Gratis Selamanya" },
];

export default function HomePage() {
  const router = useRouter();
  const [isLoading, setIsLoading] = useState(false);

  const handleSubmit = async (request: ProcessRequest) => {
    setIsLoading(true);

    try {
      const { job_id } = await processVideo(request);
      toast.success("Video sedang diproses! 🎬");
      router.push(`/process/${job_id}`);
    } catch (error: any) {
      console.error(error);
      const msg =
        error?.response?.data?.detail ||
        error?.message ||
        "Gagal memulai proses. Coba lagi.";
      toast.error(msg);
      setIsLoading(false);
    }
  };

  return (
    <main className="min-h-screen bg-animated">
      {/* ── Header ── */}
      <header className="fixed top-0 left-0 right-0 z-50 px-6 py-4">
        <div className="max-w-6xl mx-auto flex items-center justify-between">
          <motion.div
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
            className="flex items-center gap-2"
          >
            <div
              className="w-9 h-9 rounded-xl flex items-center justify-center"
              style={{
                background: "linear-gradient(135deg, #7c3aed, #2563eb)",
                boxShadow: "0 4px 15px rgba(124,58,237,0.4)",
              }}
            >
              <Scissors size={18} className="text-white" />
            </div>
            <span className="font-black text-xl text-white tracking-tight">
              Clipper<span className="gradient-text">AI</span>
            </span>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, x: 20 }}
            animate={{ opacity: 1, x: 0 }}
            className="flex items-center gap-2"
          >
            <span className="text-xs text-white/40 hidden sm:block">
              Powered by Gemini + Whisper
            </span>
            <div className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
          </motion.div>
        </div>
      </header>

      {/* ── Hero Section ── */}
      <section className="pt-32 pb-20 px-6">
        <div className="max-w-4xl mx-auto text-center space-y-8">
          {/* Badge */}
          <motion.div
            initial={{ opacity: 0, y: -20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-full text-sm font-medium"
            style={{
              background: "rgba(124, 58, 237, 0.15)",
              border: "1px solid rgba(124, 58, 237, 0.3)",
              color: "#c4b5fd",
            }}
          >
            <Sparkles size={14} />
            AI-Powered YouTube Clipper
            <span className="w-1.5 h-1.5 rounded-full bg-brand-400 animate-pulse" />
          </motion.div>

          {/* Headline */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.1 }}
            className="space-y-3"
          >
            <h1 className="text-5xl sm:text-6xl md:text-7xl font-black leading-tight tracking-tight">
              Ubah Video YouTube
              <br />
              <span className="gradient-text">Jadi Konten Viral</span>
            </h1>
            <p className="text-lg text-white/60 max-w-2xl mx-auto leading-relaxed">
              Tempel URL YouTube — AI secara otomatis menemukan momen terbaik,
              memotong video ke format <strong className="text-white/80">9:16</strong>,
              menambah subtitle highlight, dan siap diupload ke TikTok, Reels & Shorts.
            </p>
          </motion.div>

          {/* URL Input */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.2 }}
          >
            <URLInput onSubmit={handleSubmit} isLoading={isLoading} />
          </motion.div>

          {/* Stats */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.5 }}
            className="flex flex-wrap items-center justify-center gap-8 pt-4"
          >
            {STATS.map((stat) => (
              <div key={stat.label} className="text-center">
                <p className="text-2xl font-black gradient-text">{stat.value}</p>
                <p className="text-xs text-white/40 mt-0.5">{stat.label}</p>
              </div>
            ))}
          </motion.div>
        </div>
      </section>

      {/* ── Features ── */}
      <section className="py-16 px-6">
        <div className="max-w-5xl mx-auto">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center mb-12"
          >
            <h2 className="text-3xl font-bold text-white">
              Satu URL, Semua yang Kamu Butuhkan
            </h2>
            <p className="mt-2 text-white/50">
              Pipeline AI end-to-end dari download hingga MP4 siap upload
            </p>
          </motion.div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {FEATURES.map((feature, i) => {
              const Icon = feature.icon;
              return (
                <motion.div
                  key={feature.title}
                  initial={{ opacity: 0, y: 30 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true }}
                  transition={{ delay: i * 0.1 }}
                  whileHover={{ y: -5, scale: 1.02 }}
                  className="glass rounded-2xl p-5 text-center space-y-3 cursor-default transition-all"
                >
                  <div
                    className="w-12 h-12 rounded-2xl flex items-center justify-center mx-auto animate-float"
                    style={{
                      background: `${feature.color}25`,
                      border: `1px solid ${feature.color}40`,
                      animationDelay: `${i * 0.5}s`,
                    }}
                  >
                    <Icon size={22} style={{ color: feature.color }} />
                  </div>
                  <h3 className="font-bold text-white text-sm">{feature.title}</h3>
                  <p className="text-xs text-white/50 leading-relaxed">{feature.desc}</p>
                </motion.div>
              );
            })}
          </div>
        </div>
      </section>

      {/* ── How it Works ── */}
      <section className="py-16 px-6">
        <div className="max-w-4xl mx-auto">
          <motion.div
            initial={{ opacity: 0 }}
            whileInView={{ opacity: 1 }}
            viewport={{ once: true }}
            className="glass-strong rounded-3xl p-8 space-y-6"
          >
            <h2 className="text-2xl font-bold text-center gradient-text">
              Cara Kerja ClipperAI
            </h2>

            <div className="space-y-4">
              {[
                {
                  step: "01",
                  title: "Tempel URL YouTube",
                  desc: "Copy URL video YouTube dan paste di kolom input",
                  color: "#7c3aed",
                },
                {
                  step: "02",
                  title: "AI Menganalisis Video",
                  desc: "Whisper transkripsi audio, lalu Gemini AI menemukan momen paling menarik",
                  color: "#2563eb",
                },
                {
                  step: "03",
                  title: "Video Otomatis Dipotong",
                  desc: "FFmpeg memotong, mengconvert ke 9:16, face-tracking, dan burn subtitle",
                  color: "#06b6d4",
                },
                {
                  step: "04",
                  title: "Download & Upload",
                  desc: "Preview semua klip, pilih yang terbaik, download MP4 langsung",
                  color: "#ec4899",
                },
              ].map((item, i) => (
                <motion.div
                  key={item.step}
                  initial={{ opacity: 0, x: -20 }}
                  whileInView={{ opacity: 1, x: 0 }}
                  viewport={{ once: true }}
                  transition={{ delay: i * 0.15 }}
                  className="flex items-start gap-4"
                >
                  <div
                    className="w-10 h-10 rounded-xl flex items-center justify-center font-black text-sm text-white flex-shrink-0"
                    style={{
                      background: `linear-gradient(135deg, ${item.color}, ${item.color}aa)`,
                      boxShadow: `0 4px 15px ${item.color}40`,
                    }}
                  >
                    {item.step}
                  </div>
                  <div>
                    <h3 className="font-semibold text-white">{item.title}</h3>
                    <p className="text-sm text-white/50 mt-0.5">{item.desc}</p>
                  </div>
                </motion.div>
              ))}
            </div>
          </motion.div>
        </div>
      </section>

      {/* ── CTA ── */}
      <section className="py-16 px-6 text-center">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true }}
          className="max-w-xl mx-auto space-y-4"
        >
          <h2 className="text-3xl font-bold text-white">Siap Buat Konten Viral?</h2>
          <p className="text-white/50">Gratis, tanpa daftar, langsung pakai.</p>
          <motion.button
            onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            className="inline-flex items-center gap-2 px-8 py-4 rounded-2xl font-bold text-white text-lg btn-primary"
          >
            <Scissors size={20} />
            Mulai Sekarang
            <ChevronRight size={18} />
          </motion.button>
        </motion.div>
      </section>

      {/* ── Footer ── */}
      <footer className="py-8 px-6 border-t border-white/[0.06]">
        <div className="max-w-6xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <Scissors size={16} className="text-brand-400" />
            <span className="text-sm font-bold text-white/70">ClipperAI</span>
          </div>
          <p className="text-xs text-white/30">
            Dibangun dengan Whisper · Gemini · FFmpeg · Next.js
          </p>
        </div>
      </footer>
    </main>
  );
}
