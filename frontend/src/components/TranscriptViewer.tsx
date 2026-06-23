"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { ChevronDown, ChevronUp, Search, FileText } from "lucide-react";
import type { TranscriptSegment } from "@/lib/api";
import { formatDuration } from "@/lib/api";

interface TranscriptViewerProps {
  segments: TranscriptSegment[];
  selectedRanges?: Array<{ start: number; end: number }>;
}

export default function TranscriptViewer({
  segments,
  selectedRanges = [],
}: TranscriptViewerProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const [search, setSearch] = useState("");

  const isInSelectedRange = (seg: TranscriptSegment) =>
    selectedRanges.some((r) => seg.start >= r.start && seg.end <= r.end);

  const filteredSegments = search
    ? segments.filter((s) =>
        s.text.toLowerCase().includes(search.toLowerCase())
      )
    : segments;

  const displaySegments = isExpanded
    ? filteredSegments
    : filteredSegments.slice(0, 6);

  const fullText = segments.map((s) => s.text).join(" ");
  const wordCount = fullText.split(/\s+/).length;

  return (
    <div className="glass rounded-2xl overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between px-5 py-4 border-b border-white/[0.06]">
        <div className="flex items-center gap-2">
          <div
            className="w-8 h-8 rounded-lg flex items-center justify-center"
            style={{ background: "linear-gradient(135deg, #7c3aed, #2563eb)" }}
          >
            <FileText size={14} className="text-white" />
          </div>
          <div>
            <h3 className="font-semibold text-white text-sm">Transkrip Lengkap</h3>
            <p className="text-xs text-white/40">
              {segments.length} segmen · {wordCount.toLocaleString()} kata
            </p>
          </div>
        </div>

        <motion.button
          onClick={() => setIsExpanded(!isExpanded)}
          whileHover={{ scale: 1.05 }}
          className="flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs text-white/60 hover:text-white transition-colors"
          style={{ background: "rgba(255,255,255,0.05)" }}
        >
          {isExpanded ? (
            <>
              <ChevronUp size={13} /> Sembunyikan
            </>
          ) : (
            <>
              <ChevronDown size={13} /> Lihat semua
            </>
          )}
        </motion.button>
      </div>

      {/* Search (when expanded) */}
      <AnimatePresence>
        {isExpanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="px-4 py-3 border-b border-white/[0.06]"
          >
            <div className="relative">
              <Search
                size={14}
                className="absolute left-3 top-1/2 -translate-y-1/2 text-white/30"
              />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Cari dalam transkrip..."
                className="w-full pl-9 pr-4 py-2 rounded-lg text-sm input-primary"
              />
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Segments */}
      <div className="p-4 space-y-1 max-h-[400px] overflow-y-auto">
        {displaySegments.map((seg, i) => {
          const isHighlighted = isInSelectedRange(seg);
          const hasSearch =
            search && seg.text.toLowerCase().includes(search.toLowerCase());

          return (
            <motion.div
              key={`${seg.start}-${i}`}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ delay: i * 0.02 }}
              className="flex gap-3 px-3 py-2 rounded-xl transition-all"
              style={{
                background: isHighlighted
                  ? "rgba(124, 58, 237, 0.12)"
                  : hasSearch
                  ? "rgba(37, 99, 235, 0.1)"
                  : "transparent",
                border: isHighlighted
                  ? "1px solid rgba(124, 58, 237, 0.25)"
                  : "1px solid transparent",
              }}
            >
              {/* Timestamp */}
              <span className="text-[10px] font-mono text-white/30 flex-shrink-0 mt-0.5 w-[50px]">
                {formatDuration(seg.start)}
              </span>

              {/* Text */}
              <p
                className="text-sm leading-relaxed"
                style={{
                  color: isHighlighted ? "rgba(196, 181, 253, 0.9)" : "rgba(255,255,255,0.65)",
                }}
              >
                {highlightText(seg.text, search)}
              </p>

              {/* Highlight badge */}
              {isHighlighted && (
                <div className="flex-shrink-0 ml-auto">
                  <span
                    className="text-[9px] px-1.5 py-0.5 rounded-full font-semibold"
                    style={{
                      background: "rgba(124, 58, 237, 0.3)",
                      color: "#c4b5fd",
                    }}
                  >
                    ✂️ Klip
                  </span>
                </div>
              )}
            </motion.div>
          );
        })}

        {!isExpanded && filteredSegments.length > 6 && (
          <div className="text-center pt-2">
            <button
              onClick={() => setIsExpanded(true)}
              className="text-xs text-brand-400 hover:text-brand-300 transition-colors"
            >
              + {filteredSegments.length - 6} segmen lainnya
            </button>
          </div>
        )}

        {filteredSegments.length === 0 && (
          <p className="text-center text-sm text-white/30 py-4">
            Tidak ada segmen yang cocok dengan pencarian.
          </p>
        )}
      </div>
    </div>
  );
}

function highlightText(text: string, query: string): React.ReactNode {
  if (!query) return text;

  const parts = text.split(new RegExp(`(${query})`, "gi"));
  return parts.map((part, i) =>
    part.toLowerCase() === query.toLowerCase() ? (
      <mark
        key={i}
        className="bg-blue-500/30 text-blue-200 rounded px-0.5"
        style={{ background: "rgba(37, 99, 235, 0.3)" }}
      >
        {part}
      </mark>
    ) : (
      part
    )
  );
}
