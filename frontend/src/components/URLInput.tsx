"use client";

import { useState, useRef, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Scissors, Sparkles, ArrowRight, Link, AlertCircle, ChevronDown } from "lucide-react";
import type { ProcessRequest } from "@/lib/api";

interface URLInputProps {
  onSubmit: (request: ProcessRequest) => void;
  isLoading?: boolean;
}

const YOUTUBE_REGEX =
  /^(https?:\/\/)?(www\.)?(youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/shorts\/)[\w-]+/;

const EXAMPLE_URLS = [
  "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
  "https://www.youtube.com/watch?v=jNQXAC9IVRw",
];

export default function URLInput({ onSubmit, isLoading = false }: URLInputProps) {
  const [url, setUrl] = useState("");
  const [isValid, setIsValid] = useState<boolean | null>(null);
  const [showSettings, setShowSettings] = useState(false);
  const [settings, setSettings] = useState<Omit<ProcessRequest, "url">>({
    num_clips: 5,
    max_duration: "30-60",
    subtitle_style: "tiktok",
    add_music: false,
    video_format: "9:16",
    content_type: "podcast",
  });
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (url.length > 10) {
      setIsValid(YOUTUBE_REGEX.test(url));
    } else {
      setIsValid(null);
    }
  }, [url]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!url || !isValid || isLoading) return;
    onSubmit({ url, ...settings });
  };

  const handlePaste = async () => {
    try {
      const text = await navigator.clipboard.readText();
      setUrl(text);
    } catch {
      inputRef.current?.focus();
    }
  };

  return (
    <div className="w-full max-w-3xl mx-auto">
      <motion.form
        onSubmit={handleSubmit}
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, delay: 0.2 }}
      >
        {/* Main Input Area */}
        <div className="glass gradient-border p-1 rounded-2xl">
          <div className="flex items-center gap-3 p-4 bg-[rgba(255,255,255,0.02)] rounded-xl">
            {/* URL Icon */}
            <div className="flex-shrink-0">
              <div
                className="w-10 h-10 rounded-xl flex items-center justify-center"
                style={{
                  background: isValid === true
                    ? "linear-gradient(135deg, #059669, #10b981)"
                    : isValid === false
                    ? "linear-gradient(135deg, #dc2626, #ef4444)"
                    : "linear-gradient(135deg, #7c3aed, #2563eb)",
                }}
              >
                {isValid === false ? (
                  <AlertCircle size={18} className="text-white" />
                ) : (
                  <Link size={18} className="text-white" />
                )}
              </div>
            </div>

            {/* Input */}
            <input
              ref={inputRef}
              type="url"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="Tempel URL YouTube di sini..."
              className="flex-1 bg-transparent text-white placeholder-white/30 text-base outline-none"
              disabled={isLoading}
              id="youtube-url-input"
              autoFocus
            />

            {/* Paste Button */}
            {!url && (
              <motion.button
                type="button"
                onClick={handlePaste}
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                className="flex-shrink-0 px-3 py-2 rounded-lg text-sm font-medium text-white/60 hover:text-white/90 hover:bg-white/10 transition-all"
              >
                Tempel
              </motion.button>
            )}

            {/* Clear Button */}
            {url && !isLoading && (
              <motion.button
                type="button"
                onClick={() => setUrl("")}
                initial={{ opacity: 0, scale: 0.8 }}
                animate={{ opacity: 1, scale: 1 }}
                className="flex-shrink-0 text-white/40 hover:text-white/80 transition-colors text-xl leading-none"
              >
                ×
              </motion.button>
            )}

            {/* Submit Button */}
            <motion.button
              type="submit"
              disabled={!isValid || isLoading}
              whileHover={isValid && !isLoading ? { scale: 1.05 } : {}}
              whileTap={isValid && !isLoading ? { scale: 0.95 } : {}}
              className="flex-shrink-0 flex items-center gap-2 px-5 py-2.5 rounded-xl font-semibold text-sm transition-all disabled:opacity-40 disabled:cursor-not-allowed"
              style={{
                background:
                  isValid && !isLoading
                    ? "linear-gradient(135deg, #7c3aed 0%, #2563eb 100%)"
                    : "rgba(255,255,255,0.08)",
                color: "white",
                boxShadow:
                  isValid && !isLoading
                    ? "0 4px 20px rgba(124, 58, 237, 0.5)"
                    : "none",
              }}
            >
              {isLoading ? (
                <>
                  <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                  <span>Memproses...</span>
                </>
              ) : (
                <>
                  <Scissors size={16} />
                  <span>Clip It!</span>
                  <ArrowRight size={14} />
                </>
              )}
            </motion.button>
          </div>
        </div>

        {/* Validation Message */}
        <AnimatePresence>
          {isValid === false && (
            <motion.p
              initial={{ opacity: 0, y: -5 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              className="mt-2 ml-2 text-sm text-red-400 flex items-center gap-1.5"
            >
              <AlertCircle size={13} />
              URL YouTube tidak valid. Pastikan format: youtube.com/watch?v=...
            </motion.p>
          )}
        </AnimatePresence>

        {/* Settings Toggle */}
        <div className="mt-4 flex justify-center">
          <motion.button
            type="button"
            onClick={() => setShowSettings(!showSettings)}
            className="flex items-center gap-1.5 text-sm text-white/50 hover:text-white/80 transition-colors"
            whileHover={{ scale: 1.02 }}
          >
            <Sparkles size={13} />
            <span>Pengaturan lanjutan</span>
            <motion.div
              animate={{ rotate: showSettings ? 180 : 0 }}
              transition={{ duration: 0.2 }}
            >
              <ChevronDown size={13} />
            </motion.div>
          </motion.button>
        </div>

        {/* Settings Panel */}
        <AnimatePresence>
          {showSettings && (
            <motion.div
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={{ opacity: 0, height: 0 }}
              transition={{ duration: 0.3 }}
              className="overflow-hidden"
            >
              <div className="mt-4 glass rounded-2xl p-5 grid grid-cols-3 gap-2 sm:grid-cols-3">
                {/* Jumlah Klip */}
                <div className="space-y-2 col-span-2 sm:col-span-1">
                  <label className="text-xs font-medium text-white/60 uppercase tracking-wider">
                    Jumlah Klip
                  </label>
                  <select
                    value={settings.num_clips}
                    onChange={(e) =>
                      setSettings({ ...settings, num_clips: Number(e.target.value) })
                    }
                    className="w-full input-primary text-sm py-2"
                  >
                    {[3, 5, 7, 10].map((n) => (
                      <option key={n} value={n} className="bg-gray-900">
                        {n} klip
                      </option>
                    ))}
                  </select>
                </div>

                {/* Durasi */}
                <div className="space-y-2 col-span-2 sm:col-span-1">
                  <label className="text-xs font-medium text-white/60 uppercase tracking-wider">
                    Durasi Klip
                  </label>
                  <select
                    value={settings.max_duration}
                    onChange={(e) =>
                      setSettings({
                        ...settings,
                        max_duration: e.target.value as ProcessRequest["max_duration"],
                      })
                    }
                    className="w-full input-primary text-sm py-2"
                  >
                    <option value="15-30" className="bg-gray-900">15–30 detik</option>
                    <option value="30-60" className="bg-gray-900">30–60 detik</option>
                    <option value="60-90" className="bg-gray-900">60–90 detik</option>
                  </select>
                </div>

                {/* Gaya Subtitle */}
                <div className="space-y-2 col-span-2 sm:col-span-1">
                  <label className="text-xs font-medium text-white/60 uppercase tracking-wider">
                    Gaya Subtitle
                  </label>
                  <div className="flex gap-1">
                    {(["tiktok", "reels", "shorts", "none"] as const).map((style) => (
                      <button
                        key={style}
                        type="button"
                        onClick={() =>
                          setSettings({ ...settings, subtitle_style: style })
                        }
                        className="flex-1 py-2 rounded-lg text-xs font-medium transition-all"
                        style={{
                          background:
                            settings.subtitle_style === style
                              ? "linear-gradient(135deg, #7c3aed, #2563eb)"
                              : "rgba(255,255,255,0.06)",
                          color: settings.subtitle_style === style ? "white" : "rgba(255,255,255,0.5)",
                          border: "1px solid rgba(255,255,255,0.08)",
                        }}
                      >
                        {style === "none" ? "Tanpa Subtitle" : style.charAt(0).toUpperCase() + style.slice(1)}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Tipe Konten */}
                <div className="space-y-2 col-span-3 mt-4 pt-4 border-t border-white/[0.06]">
                  <label className="text-xs font-medium text-white/60 uppercase tracking-wider">
                    Tipe Konten Video
                  </label>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        setSettings({ ...settings, content_type: "podcast" })
                      }
                      className="py-3 px-4 rounded-xl text-xs font-medium transition-all flex flex-col items-center justify-center gap-1 cursor-pointer"
                      style={{
                        background:
                          settings.content_type === "podcast"
                            ? "linear-gradient(135deg, #7c3aed, #2563eb)"
                            : "rgba(255,255,255,0.06)",
                        color: settings.content_type === "podcast" ? "white" : "rgba(255,255,255,0.5)",
                        border: "1px solid rgba(255,255,255,0.08)",
                      }}
                    >
                      <span className="font-bold text-sm">Podcast / Talkshow</span>
                      <span className="text-[10px] text-white/40 text-center">Cerita menarik, sedih, emosi, motivasi, perjuangan, pengalaman</span>
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        setSettings({ ...settings, content_type: "sports" })
                      }
                      className="py-3 px-4 rounded-xl text-xs font-medium transition-all flex flex-col items-center justify-center gap-1 cursor-pointer"
                      style={{
                        background:
                          settings.content_type === "sports"
                            ? "linear-gradient(135deg, #7c3aed, #2563eb)"
                            : "rgba(255,255,255,0.06)",
                        color: settings.content_type === "sports" ? "white" : "rgba(255,255,255,0.5)",
                        border: "1px solid rgba(255,255,255,0.08)",
                      }}
                    >
                      <span className="font-bold text-sm">Olahraga / Pertandingan</span>
                      <span className="text-[10px] text-white/40 text-center">Gameplay bagus, freekick cantik, tendangan gol indah</span>
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        setSettings({ ...settings, content_type: "general" })
                      }
                      className="py-3 px-4 rounded-xl text-xs font-medium transition-all flex flex-col items-center justify-center gap-1 cursor-pointer"
                      style={{
                        background:
                          settings.content_type === "general"
                            ? "linear-gradient(135deg, #7c3aed, #2563eb)"
                            : "rgba(255,255,255,0.06)",
                        color: settings.content_type === "general" ? "white" : "rgba(255,255,255,0.5)",
                        border: "1px solid rgba(255,255,255,0.08)",
                      }}
                    >
                      <span className="font-bold text-sm">Film / Drama</span>
                      <span className="text-[10px] text-white/40 text-center">Fokus ke tensi dialog tinggi, plot twist, & aksi intens</span>
                    </button>
                  </div>
                </div>

                {/* Format Video */}
                <div className="space-y-2 col-span-3 mt-4 pt-4 border-t border-white/[0.06]">
                  <label className="text-xs font-medium text-white/60 uppercase tracking-wider">
                    Format Video
                  </label>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        setSettings({ ...settings, video_format: "9:16" })
                      }
                      className="py-3 px-4 rounded-xl text-xs font-medium transition-all flex flex-col items-center justify-center gap-1 cursor-pointer"
                      style={{
                        background:
                          settings.video_format === "9:16"
                            ? "linear-gradient(135deg, #7c3aed, #2563eb)"
                            : "rgba(255,255,255,0.06)",
                        color: settings.video_format === "9:16" ? "white" : "rgba(255,255,255,0.5)",
                        border: "1px solid rgba(255,255,255,0.08)",
                      }}
                    >
                      <span className="font-bold text-sm">Portrait 9:16 (Auto Crop)</span>
                      <span className="text-[10px] text-white/40 text-center">Deteksi & ikuti wajah pembicara aktif</span>
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        setSettings({ ...settings, video_format: "original" })
                      }
                      className="py-3 px-4 rounded-xl text-xs font-medium transition-all flex flex-col items-center justify-center gap-1 cursor-pointer"
                      style={{
                        background:
                          settings.video_format === "original"
                            ? "linear-gradient(135deg, #7c3aed, #2563eb)"
                            : "rgba(255,255,255,0.06)",
                        color: settings.video_format === "original" ? "white" : "rgba(255,255,255,0.5)",
                        border: "1px solid rgba(255,255,255,0.08)",
                      }}
                    >
                      <span className="font-bold text-sm">Default (Original + Letterbox)</span>
                      <span className="text-[10px] text-white/40 text-center">Video asli utuh dengan subtitle di bawah hitam</span>
                    </button>
                  </div>
                </div>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </motion.form>

      {/* Example URLs */}
      {!url && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.5 }}
          className="mt-5 flex flex-wrap items-center justify-center gap-2"
        >
          <span className="text-xs text-white/30">Contoh:</span>
          {EXAMPLE_URLS.map((exUrl, i) => (
            <button
              key={i}
              type="button"
              onClick={() => setUrl(exUrl)}
              className="text-xs text-brand-400 hover:text-brand-300 underline underline-offset-2 transition-colors truncate max-w-[200px]"
            >
              {exUrl.replace("https://www.youtube.com/watch?v=", "youtu.be/")}
            </button>
          ))}
        </motion.div>
      )}
    </div>
  );
}
