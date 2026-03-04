"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import { X, ClipboardPaste, CheckCircle } from "lucide-react";

interface PasteModalProps {
  onClose: () => void;
  onComplete: () => void;
}

export function PasteModal({ onClose, onComplete }: PasteModalProps) {
  const [content, setContent] = useState("");
  const [contentType, setContentType] = useState<"text" | "url">("text");
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<string | null>(null);

  const handleSubmit = async () => {
    if (!content.trim()) return;

    setSubmitting(true);
    try {
      const res = await fetch("/api/jobs/paste", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ content: content.trim(), content_type: contentType }),
      });
      const data = await res.json();
      setResult(data.message || "已提交处理");
      onComplete();
    } catch {
      setResult("提交失败，请重试");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div
        className="absolute inset-0 bg-black/30 backdrop-blur-sm"
        onClick={onClose}
      />
      <motion.div
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        className="relative bg-white rounded-card shadow-float w-[520px] overflow-hidden"
      >
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-border">
          <h2 className="text-base font-semibold text-gray-900 flex items-center gap-2">
            <ClipboardPaste size={18} className="text-primary" />
            手动粘贴
          </h2>
          <button
            onClick={onClose}
            className="p-1.5 hover:bg-gray-100 rounded-lg"
          >
            <X size={18} className="text-gray-400" />
          </button>
        </div>

        {/* Content */}
        <div className="px-6 py-5 space-y-4">
          {/* Type Toggle */}
          <div className="flex items-center gap-1 bg-gray-100 rounded-button p-0.5 w-fit">
            <button
              onClick={() => setContentType("text")}
              className={`px-4 py-1.5 text-xs font-medium rounded-[6px] transition-colors ${
                contentType === "text"
                  ? "bg-white text-primary shadow-sm"
                  : "text-gray-text"
              }`}
            >
              JD 文本
            </button>
            <button
              onClick={() => setContentType("url")}
              className={`px-4 py-1.5 text-xs font-medium rounded-[6px] transition-colors ${
                contentType === "url"
                  ? "bg-white text-primary shadow-sm"
                  : "text-gray-text"
              }`}
            >
              岗位链接
            </button>
          </div>

          {/* Input */}
          <textarea
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder={
              contentType === "text"
                ? "粘贴 JD 文本内容...\n\n支持批量粘贴多条 JD（用空行分隔）"
                : "粘贴岗位链接...\n\n每行一条链接"
            }
            className="w-full h-48 text-sm border border-gray-border rounded-lg px-4 py-3 focus:outline-none focus:ring-2 focus:ring-primary/20 resize-none"
          />

          {/* Result */}
          {result && (
            <div className="flex items-center gap-2 text-sm text-green-600 bg-green-50 rounded-lg px-3 py-2">
              <CheckCircle size={14} />
              {result}
            </div>
          )}

          {/* Submit */}
          <button
            onClick={handleSubmit}
            disabled={!content.trim() || submitting}
            className="w-full py-2.5 bg-primary text-white text-sm font-medium rounded-button hover:bg-blue-600 disabled:opacity-50 transition-colors"
          >
            {submitting ? "处理中..." : "提交结构化"}
          </button>
        </div>
      </motion.div>
    </div>
  );
}
