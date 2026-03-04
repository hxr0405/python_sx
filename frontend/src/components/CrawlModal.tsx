"use client";

import { useState, useEffect, useRef } from "react";
import { motion } from "framer-motion";
import { X, RefreshCw, CheckCircle, AlertCircle } from "lucide-react";
import { startCrawl, getCrawlStatus, type CrawlStatus } from "@/lib/api";

interface CrawlModalProps {
  onClose: () => void;
  onComplete: () => void;
}

export function CrawlModal({ onClose, onComplete }: CrawlModalProps) {
  const [status, setStatus] = useState<CrawlStatus | null>(null);
  const [started, setStarted] = useState(false);
  const [error, setError] = useState("");
  const pollingRef = useRef<NodeJS.Timeout | null>(null);

  const handleStart = async () => {
    try {
      setStarted(true);
      setError("");
      await startCrawl(["boss", "shixiseng", "career_site"]);

      pollingRef.current = setInterval(async () => {
        try {
          const s = await getCrawlStatus();
          setStatus(s);
          if (!s.running) {
            clearInterval(pollingRef.current!);
            onComplete();
          }
        } catch {
          // polling error, ignore
        }
      }, 3000);
    } catch (e) {
      setError(e instanceof Error ? e.message : "启动失败");
      setStarted(false);
    }
  };

  useEffect(() => {
    return () => {
      if (pollingRef.current) clearInterval(pollingRef.current);
    };
  }, []);

  const isComplete = started && status && !status.running;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div
        className="absolute inset-0 bg-black/30 backdrop-blur-sm"
        onClick={onClose}
      />
      <motion.div
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        className="relative bg-white rounded-card shadow-float w-[480px] overflow-hidden"
      >
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-border">
          <h2 className="text-base font-semibold text-gray-900">一键采集</h2>
          <button
            onClick={onClose}
            className="p-1.5 hover:bg-gray-100 rounded-lg"
          >
            <X size={18} className="text-gray-400" />
          </button>
        </div>

        {/* Content */}
        <div className="px-6 py-5">
          {!started ? (
            <div className="text-center space-y-4">
              <div className="w-16 h-16 bg-primary/10 rounded-full flex items-center justify-center mx-auto">
                <RefreshCw size={28} className="text-primary" />
              </div>
              <div>
                <p className="text-sm text-gray-700">
                  将从以下平台采集 AI 产品相关岗位：
                </p>
                <div className="flex justify-center gap-2 mt-3">
                  <span className="px-3 py-1 bg-blue-50 text-blue-600 text-xs rounded-badge font-medium">
                    Boss直聘
                  </span>
                  <span className="px-3 py-1 bg-green-50 text-green-600 text-xs rounded-badge font-medium">
                    实习僧
                  </span>
                  <span className="px-3 py-1 bg-purple-50 text-purple-600 text-xs rounded-badge font-medium">
                    企业官网
                  </span>
                </div>
              </div>
              {error && (
                <p className="text-sm text-red-500 flex items-center gap-1 justify-center">
                  <AlertCircle size={14} /> {error}
                </p>
              )}
              <button
                onClick={handleStart}
                className="w-full py-2.5 bg-primary text-white text-sm font-medium rounded-button hover:bg-blue-600 transition-colors"
              >
                开始采集
              </button>
            </div>
          ) : (
            <div className="space-y-4">
              {/* Progress */}
              <div className="flex items-center gap-3">
                {isComplete ? (
                  <CheckCircle size={20} className="text-green-500" />
                ) : (
                  <RefreshCw size={20} className="text-primary animate-spin" />
                )}
                <span className="text-sm text-gray-700">
                  {status?.progress || "初始化中..."}
                </span>
              </div>

              {/* Stats */}
              {status && (
                <div className="bg-gray-50 rounded-lg p-4 space-y-2">
                  <div className="flex justify-between text-sm">
                    <span className="text-gray-text">当前平台</span>
                    <span className="font-medium">{status.platform || "—"}</span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-gray-text">已找到岗位</span>
                    <span className="font-medium">{status.jobs_found} 条</span>
                  </div>
                  {status.errors.length > 0 && (
                    <div className="text-xs text-red-500 mt-2">
                      {status.errors.map((err, i) => (
                        <p key={i}>⚠ {err}</p>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {isComplete && (
                <button
                  onClick={onClose}
                  className="w-full py-2.5 bg-primary text-white text-sm font-medium rounded-button hover:bg-blue-600 transition-colors"
                >
                  关闭
                </button>
              )}
            </div>
          )}
        </div>
      </motion.div>
    </div>
  );
}
