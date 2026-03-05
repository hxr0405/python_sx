"use client";

import { useState, useEffect, useRef } from "react";
import { motion } from "framer-motion";
import { X, RefreshCw, CheckCircle, AlertCircle } from "lucide-react";
import {
  startCrawl,
  getCrawlStatus,
  stopCrawl,
  startBossLogin,
  getBossLoginStatus,
  type CrawlStatus,
  PLATFORM_LABELS,
} from "@/lib/api";

interface CrawlModalProps {
  onClose: () => void;
  onComplete: () => void;
}

const PLATFORM_OPTIONS = [
  { id: "shixiseng", label: "实习僧", color: "green" },
  { id: "boss", label: "Boss直聘", color: "blue" },
  { id: "career_site", label: "企业官网", color: "purple" },
] as const;

const COLOR_MAP: Record<string, { bg: string; text: string; ring: string }> = {
  green: { bg: "bg-green-50", text: "text-green-600", ring: "ring-green-500" },
  blue: { bg: "bg-blue-50", text: "text-blue-600", ring: "ring-blue-500" },
  purple: { bg: "bg-purple-50", text: "text-purple-600", ring: "ring-purple-500" },
};

export function CrawlModal({ onClose, onComplete }: CrawlModalProps) {
  const [status, setStatus] = useState<CrawlStatus | null>(null);
  const [started, setStarted] = useState(false);
  const [error, setError] = useState("");
  const [selectedPlatforms, setSelectedPlatforms] = useState<string[]>(["shixiseng"]);
  const [maxJobs, setMaxJobs] = useState(50);
  const [keywordInput, setKeywordInput] = useState("");
  const [selectedCities, setSelectedCities] = useState<string[]>([]);
  const [publishDays, setPublishDays] = useState<number | null>(null);
  const [companyScale, setCompanyScale] = useState<string[]>([]);
  const [experience, setExperience] = useState<string | null>(null);
  const [bossLoginLoading, setBossLoginLoading] = useState(false);
  const [bossLoginMsg, setBossLoginMsg] = useState("");
  const pollingRef = useRef<NodeJS.Timeout | null>(null);
  const bossLoginRef = useRef<NodeJS.Timeout | null>(null);

  const togglePlatform = (id: string) => {
    setSelectedPlatforms((prev) => {
      if (prev.includes(id)) {
        if (prev.length === 1) return prev;
        return prev.filter((p) => p !== id);
      }
      return [...prev, id];
    });
  };

  const CITY_OPTIONS = ["北京", "上海", "深圳", "杭州", "广州", "成都"];
  const PUBLISH_OPTIONS = [
    { label: "不限", value: null },
    { label: "今天", value: 1 },
    { label: "3天内", value: 3 },
    { label: "一周内", value: 7 },
  ] as const;
  const SCALE_OPTIONS = [
    { label: "0-99人", value: "0-20,20-99", keys: ["0-20", "20-99"] },
    { label: "100-499人", value: "100-499", keys: ["100-499"] },
    { label: "500-9999人", value: "500-999,1000-9999", keys: ["500-999", "1000-9999"] },
    { label: "10000人+", value: "10000+", keys: ["10000+"] },
  ];
  const EXP_OPTIONS = [
    { label: "不限", value: null },
    { label: "实习", value: "实习" },
    { label: "应届", value: "应届" },
    { label: "1-3年", value: "1-3年" },
  ] as const;

  const toggleCity = (city: string) => {
    setSelectedCities((prev) =>
      prev.includes(city) ? prev.filter((c) => c !== city) : [...prev, city]
    );
  };

  const toggleScale = (keys: string[]) => {
    setCompanyScale((prev) => {
      const allPresent = keys.every((k) => prev.includes(k));
      if (allPresent) return prev.filter((k) => !keys.includes(k));
      return [...prev.filter((k) => !keys.includes(k)), ...keys];
    });
  };

  const handleBossLogin = async () => {
    try {
      setBossLoginLoading(true);
      setBossLoginMsg("正在打开浏览器...");
      await startBossLogin();
      setBossLoginMsg("请在弹出的 Edge 窗口中登录 Boss 直聘");

      bossLoginRef.current = setInterval(async () => {
        try {
          const s = await getBossLoginStatus();
          if (s.status === "success") {
            setBossLoginMsg("登录成功！Cookie 已保存");
            setBossLoginLoading(false);
            clearInterval(bossLoginRef.current!);
          } else if (s.status === "timeout") {
            setBossLoginMsg("登录超时，请重试");
            setBossLoginLoading(false);
            clearInterval(bossLoginRef.current!);
          } else if (s.status.startsWith("登录失败")) {
            setBossLoginMsg(s.status);
            setBossLoginLoading(false);
            clearInterval(bossLoginRef.current!);
          }
        } catch {
          // ignore polling errors
        }
      }, 2000);
    } catch (e) {
      setBossLoginMsg(e instanceof Error && e.message.includes("409")
        ? "Boss 登录窗口已打开，请在 Edge 中完成登录"
        : "打开登录窗口失败");
      setBossLoginLoading(false);
    }
  };

  const handleStart = async () => {
    if (selectedPlatforms.length === 0) {
      setError("请至少选择一个平台");
      return;
    }
    try {
      setStarted(true);
      setError("");

      const keywords = keywordInput
        .split(/[,，、\n]/)
        .map((s) => s.trim())
        .filter(Boolean);
      const crawlOpts = {
        platforms: selectedPlatforms,
        maxJobs,
        keywords: keywords.length > 0 ? keywords : undefined,
        cities: selectedCities.length > 0 ? selectedCities : undefined,
        publishDays,
        companyScale: companyScale.length > 0 ? companyScale : undefined,
        experience,
      };

      try {
        await startCrawl(crawlOpts);
      } catch (e) {
        if (e instanceof Error && e.message.includes("409")) {
          await stopCrawl();
          await startCrawl(crawlOpts);
        } else {
          throw e;
        }
      }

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
      }, 2000);
    } catch (e) {
      setError(e instanceof Error ? e.message : "启动失败");
      setStarted(false);
    }
  };

  useEffect(() => {
    return () => {
      if (pollingRef.current) clearInterval(pollingRef.current);
      if (bossLoginRef.current) clearInterval(bossLoginRef.current);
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
        className="relative bg-white rounded-card shadow-float w-[480px] max-h-[85vh] overflow-y-auto"
      >
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-border">
          <h2 className="text-base font-semibold text-gray-900">一键采集</h2>
          <button
            onClick={onClose}
            className="p-1.5 hover:bg-gray-100 rounded-lg"
          >
            <X size={18} className="text-gray-400" />
          </button>
        </div>

        <div className="px-6 py-5">
          {!started ? (
            <div className="space-y-5">
              {/* Platform selection */}
              <div>
                <p className="text-sm font-medium text-gray-700 mb-3">
                  选择采集平台
                </p>
                <div className="flex gap-2">
                  {PLATFORM_OPTIONS.map((p) => {
                    const selected = selectedPlatforms.includes(p.id);
                    const c = COLOR_MAP[p.color];
                    return (
                      <button
                        key={p.id}
                        onClick={() => togglePlatform(p.id)}
                        className={`
                          px-4 py-2 text-sm rounded-lg font-medium transition-all
                          ${selected
                            ? `${c.bg} ${c.text} ring-2 ${c.ring}`
                            : "bg-gray-50 text-gray-400 hover:bg-gray-100"
                          }
                        `}
                      >
                        {p.label}
                      </button>
                    );
                  })}
                </div>

                {selectedPlatforms.includes("boss") && (
                  <div className="mt-3 p-3 bg-blue-50 rounded-lg">
                    <div className="flex items-center justify-between">
                      <p className="text-xs text-blue-600">
                        Boss 直聘需要登录后才能采集
                      </p>
                      <button
                        onClick={handleBossLogin}
                        disabled={bossLoginLoading}
                        className="px-3 py-1 text-xs font-medium bg-blue-500 text-white rounded-md hover:bg-blue-600 disabled:opacity-50 transition-colors"
                      >
                        {bossLoginLoading ? "等待登录..." : "登录 Boss"}
                      </button>
                    </div>
                    {bossLoginMsg && (
                      <p className={`text-xs mt-2 ${
                        bossLoginMsg.includes("成功") ? "text-green-600" : "text-blue-500"
                      }`}>
                        {bossLoginMsg}
                      </p>
                    )}
                  </div>
                )}
              </div>

              {/* Keywords */}
              <div>
                <p className="text-sm font-medium text-gray-700 mb-1">
                  搜索关键词
                </p>
                <p className="text-xs text-gray-400 mb-2">
                  留空则使用默认关键词，多个用逗号分隔
                </p>
                <input
                  type="text"
                  value={keywordInput}
                  onChange={(e) => setKeywordInput(e.target.value)}
                  placeholder="如：AI产品经理, 大模型, 数据分析实习"
                  className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary/30 placeholder:text-gray-300"
                />
              </div>

              {/* Cities */}
              <div>
                <p className="text-sm font-medium text-gray-700 mb-1">
                  采集城市
                </p>
                <p className="text-xs text-gray-400 mb-2">
                  不选则使用默认城市
                </p>
                <div className="flex gap-2 flex-wrap">
                  {CITY_OPTIONS.map((city) => (
                    <button
                      key={city}
                      onClick={() => toggleCity(city)}
                      className={`
                        px-3 py-1.5 text-xs rounded-lg font-medium transition-all
                        ${selectedCities.includes(city)
                          ? "bg-gray-700 text-white"
                          : "bg-gray-50 text-gray-400 hover:bg-gray-100"
                        }
                      `}
                    >
                      {city}
                    </button>
                  ))}
                </div>
              </div>

              {/* Filters */}
              <div className="space-y-3">
                <p className="text-sm font-medium text-gray-700">采集筛选</p>

                {/* Publish time */}
                <div className="flex items-center gap-2">
                  <span className="text-xs text-gray-400 w-16 shrink-0">发布时间</span>
                  <div className="flex gap-1.5 flex-wrap">
                    {PUBLISH_OPTIONS.map((opt) => (
                      <button
                        key={opt.label}
                        onClick={() => setPublishDays(opt.value)}
                        className={`px-2.5 py-1 text-xs rounded-md transition-all ${
                          publishDays === opt.value
                            ? "bg-primary/10 text-primary font-medium ring-1 ring-primary/30"
                            : "bg-gray-50 text-gray-400 hover:bg-gray-100"
                        }`}
                      >
                        {opt.label}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Company scale */}
                <div className="flex items-center gap-2">
                  <span className="text-xs text-gray-400 w-16 shrink-0">公司规模</span>
                  <div className="flex gap-1.5 flex-wrap">
                    {SCALE_OPTIONS.map((opt) => {
                      const active = opt.keys.every((k) => companyScale.includes(k));
                      return (
                        <button
                          key={opt.label}
                          onClick={() => toggleScale(opt.keys)}
                          className={`px-2.5 py-1 text-xs rounded-md transition-all ${
                            active
                              ? "bg-primary/10 text-primary font-medium ring-1 ring-primary/30"
                              : "bg-gray-50 text-gray-400 hover:bg-gray-100"
                          }`}
                        >
                          {opt.label}
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Experience - only show when Boss is selected */}
                {selectedPlatforms.includes("boss") && (
                  <div className="flex items-center gap-2">
                    <span className="text-xs text-gray-400 w-16 shrink-0">经验要求</span>
                    <div className="flex gap-1.5 flex-wrap">
                      {EXP_OPTIONS.map((opt) => (
                        <button
                          key={opt.label}
                          onClick={() => setExperience(opt.value)}
                          className={`px-2.5 py-1 text-xs rounded-md transition-all ${
                            experience === opt.value
                              ? "bg-primary/10 text-primary font-medium ring-1 ring-primary/30"
                              : "bg-gray-50 text-gray-400 hover:bg-gray-100"
                          }`}
                        >
                          {opt.label}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {/* Max jobs */}
              <div>
                <p className="text-sm font-medium text-gray-700 mb-2">
                  最大采集数量
                </p>
                <div className="flex items-center gap-3">
                  {[20, 50, 100].map((n) => (
                    <button
                      key={n}
                      onClick={() => setMaxJobs(n)}
                      className={`
                        px-4 py-1.5 text-sm rounded-lg font-medium transition-all
                        ${maxJobs === n
                          ? "bg-primary/10 text-primary ring-2 ring-primary"
                          : "bg-gray-50 text-gray-500 hover:bg-gray-100"
                        }
                      `}
                    >
                      {n} 条
                    </button>
                  ))}
                  <div className="flex items-center gap-1.5 ml-1">
                    <input
                      type="number"
                      value={maxJobs}
                      onChange={(e) => {
                        const v = parseInt(e.target.value) || 50;
                        setMaxJobs(Math.max(1, Math.min(500, v)));
                      }}
                      className="w-16 px-2 py-1.5 text-sm text-center border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary/30"
                    />
                    <span className="text-xs text-gray-400">条</span>
                  </div>
                </div>
              </div>

              {error && (
                <p className="text-sm text-red-500 flex items-center gap-1">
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

              {status && (
                <div className="bg-gray-50 rounded-lg p-4 space-y-2">
                  <div className="flex justify-between text-sm">
                    <span className="text-gray-text">当前平台</span>
                    <span className="font-medium">
                      {PLATFORM_LABELS[status.platform] || status.platform || "—"}
                    </span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-gray-text">已找到岗位</span>
                    <span className="font-medium">{status.jobs_found} 条</span>
                  </div>
                  {!isComplete && (
                    <div className="flex justify-between text-sm">
                      <span className="text-gray-text">采集上限</span>
                      <span className="text-gray-400">{maxJobs} 条</span>
                    </div>
                  )}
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
