"use client";

import { useState, useEffect } from "react";
import { RefreshCw, Bot, Sparkles, Loader2 } from "lucide-react";
import {
  getOverviewStats,
  getSkillStats,
  getSalaryStats,
  getCompanySizeStats,
  getIndustryStats,
  getEducationStats,
  startAIAnalyze,
  getAnalyzeStatus,
  generateInsight,
  type OverviewStats,
  type SkillStats,
  type SalaryStats,
  type DistributionItem,
  type AnalyzeStatus,
  DIRECTION_LABELS,
  PLATFORM_LABELS,
  STATUS_LABELS,
} from "@/lib/api";

const DIRECTION_COLORS: Record<string, string> = {
  llm_product: "#4F46E5",
  ai_app: "#16A34A",
  data_product: "#EA580C",
  ai_strategy: "#DB2777",
  other: "#6B7280",
};

const PLATFORM_COLORS: Record<string, string> = {
  boss: "#00BFA5",
  shixiseng: "#FF6D00",
  career_site: "#5C6BC0",
  other: "#9E9E9E",
};

const BAR_COLORS = [
  "#4F46E5", "#3B82F6", "#06B6D4", "#10B981", "#22C55E",
  "#84CC16", "#EAB308", "#F59E0B", "#F97316", "#EF4444",
  "#EC4899", "#A855F7", "#8B5CF6", "#6366F1", "#14B8A6",
];

export function MarketInsights() {
  const [overview, setOverview] = useState<OverviewStats | null>(null);
  const [skills, setSkills] = useState<SkillStats | null>(null);
  const [salary, setSalary] = useState<SalaryStats | null>(null);
  const [companySize, setCompanySize] = useState<DistributionItem[]>([]);
  const [industry, setIndustry] = useState<DistributionItem[]>([]);
  const [education, setEducation] = useState<DistributionItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [aiStatus, setAiStatus] = useState<AnalyzeStatus | null>(null);
  const [insightTexts, setInsightTexts] = useState<string[]>([]);
  const [generatingInsight, setGeneratingInsight] = useState(false);

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    setLoading(true);
    try {
      const [ov, sk, sal, cs, ind, edu] = await Promise.all([
        getOverviewStats(),
        getSkillStats(),
        getSalaryStats(),
        getCompanySizeStats(),
        getIndustryStats(),
        getEducationStats(),
      ]);
      setOverview(ov);
      setSkills(sk);
      setSalary(sal);
      setCompanySize(cs.items);
      setIndustry(ind.items);
      setEducation(edu.items);
    } catch {
      console.error("Failed to fetch stats");
    } finally {
      setLoading(false);
    }
  };

  const handleStartAnalyze = async () => {
    try {
      const res = await startAIAnalyze(30);
      if (res.count === 0) {
        alert(res.message);
        return;
      }
      pollAnalyzeStatus();
    } catch (e: unknown) {
      if (e instanceof Error && e.message.includes("409")) {
        pollAnalyzeStatus();
      } else {
        alert("启动分析失败");
      }
    }
  };

  const pollAnalyzeStatus = () => {
    const timer = setInterval(async () => {
      try {
        const status = await getAnalyzeStatus();
        setAiStatus(status);
        if (!status.running) {
          clearInterval(timer);
          fetchData();
        }
      } catch {
        clearInterval(timer);
      }
    }, 1500);
    getAnalyzeStatus().then(setAiStatus);
  };

  const handleGenerateInsight = async () => {
    setGeneratingInsight(true);
    try {
      const res = await generateInsight();
      setInsightTexts(res.insights || []);
    } catch {
      setInsightTexts(["生成失败，请重试。"]);
    } finally {
      setGeneratingInsight(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary border-t-transparent" />
      </div>
    );
  }

  const cityEntries = Object.entries(overview?.by_city || {}).slice(0, 12);
  const maxCityCount = Math.max(...cityEntries.map(([, c]) => c), 1);

  const platformEntries = Object.entries(overview?.by_platform || {});
  const totalPlatformJobs = platformEntries.reduce((s, [, c]) => s + c, 0);

  const statusEntries = Object.entries(overview?.by_status || {});
  const totalStatusJobs = statusEntries.reduce((s, [, c]) => s + c, 0);

  const directionEntries = Object.entries(overview?.by_direction || {});
  const totalDirectionJobs = directionEntries.reduce((s, [, c]) => s + c, 0);

  const maxSkillCount = Math.max(...(skills?.skills.map((s) => s.count) || [1]), 1);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-gray-900">市场洞察</h2>
        <div className="flex items-center gap-2">
          <button
            onClick={handleStartAnalyze}
            disabled={aiStatus?.running}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-white bg-violet-500 rounded-button hover:bg-violet-600 disabled:opacity-50 transition-colors"
          >
            {aiStatus?.running ? (
              <Loader2 size={12} className="animate-spin" />
            ) : (
              <Sparkles size={12} />
            )}
            {aiStatus?.running ? `分析中 ${aiStatus.done}/${aiStatus.total}` : "AI 分析岗位"}
          </button>
          <button
            onClick={fetchData}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-gray-600 bg-gray-100 rounded-button hover:bg-gray-200 transition-colors"
          >
            <RefreshCw size={12} />
            刷新
          </button>
        </div>
      </div>

      {/* AI Analyze Progress */}
      {aiStatus?.running && (
        <div className="bg-violet-50 border border-violet-200 rounded-card px-4 py-3">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-medium text-violet-700">AI 正在分析岗位 JD...</span>
            <span className="text-xs text-violet-500">{aiStatus.done}/{aiStatus.total}</span>
          </div>
          <div className="w-full bg-violet-100 rounded-full h-1.5">
            <div
              className="bg-violet-500 h-1.5 rounded-full transition-all duration-300"
              style={{ width: `${aiStatus.total > 0 ? (aiStatus.done / aiStatus.total) * 100 : 0}%` }}
            />
          </div>
          <p className="text-[10px] text-violet-500 mt-1">{aiStatus.progress}</p>
        </div>
      )}

      {/* Summary Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <SummaryCard label="岗位总数" value={overview?.total || 0} />
        <SummaryCard
          label="平台覆盖"
          value={Object.keys(overview?.by_platform || {}).length}
          suffix="个"
        />
        <SummaryCard
          label="城市覆盖"
          value={Object.keys(overview?.by_city || {}).length}
          suffix="个"
        />
        <SummaryCard
          label="薪资样本"
          value={salary?.sample_count || 0}
          suffix="条"
        />
      </div>

      {/* Row 1: Salary + Platform */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Salary Distribution */}
        <div className="lg:col-span-2 bg-white rounded-card shadow-card p-5">
          <h3 className="text-sm font-medium text-gray-700 mb-4">薪资区间分布</h3>
          {salary && salary.buckets.length > 0 ? (
            <div className="space-y-2">
              {salary.buckets.map((bucket, i) => {
                const maxCount = Math.max(...salary.buckets.map((b) => b.count), 1);
                return (
                  <div key={bucket.label} className="flex items-center gap-3">
                    <span className="text-xs text-gray-600 w-24 text-right flex-shrink-0">
                      {bucket.label}
                    </span>
                    <div className="flex-1 bg-gray-100 rounded-full h-6 overflow-hidden">
                      <div
                        className="h-full rounded-full flex items-center justify-end pr-2 transition-all duration-500"
                        style={{
                          width: `${Math.max((bucket.count / maxCount) * 100, 5)}%`,
                          backgroundColor: BAR_COLORS[i % BAR_COLORS.length],
                        }}
                      >
                        <span className="text-[10px] text-white font-medium">
                          {bucket.count}
                        </span>
                      </div>
                    </div>
                  </div>
                );
              })}
              <p className="text-[10px] text-gray-400 mt-3 text-right">
                基于 {salary.sample_count} 条有薪资数据的岗位
              </p>
            </div>
          ) : (
            <EmptyState />
          )}
        </div>

        {/* Platform Distribution */}
        <div className="bg-white rounded-card shadow-card p-5">
          <h3 className="text-sm font-medium text-gray-700 mb-4">来源平台分布</h3>
          {platformEntries.length > 0 ? (
            <div>
              <div className="flex justify-center mb-4">
                <DonutChart
                  entries={platformEntries.map(([key, count]) => ({
                    key,
                    count,
                    label: PLATFORM_LABELS[key] || key,
                    color: PLATFORM_COLORS[key] || "#9E9E9E",
                  }))}
                  total={totalPlatformJobs}
                  centerLabel="岗位"
                />
              </div>
              <div className="space-y-2">
                {platformEntries.map(([key, count]) => (
                  <div key={key} className="flex items-center gap-2">
                    <div
                      className="w-2.5 h-2.5 rounded-full flex-shrink-0"
                      style={{ backgroundColor: PLATFORM_COLORS[key] || "#9E9E9E" }}
                    />
                    <span className="text-xs text-gray-600 flex-1">
                      {PLATFORM_LABELS[key] || key}
                    </span>
                    <span className="text-xs font-medium text-gray-700">{count}</span>
                    <span className="text-xs text-gray-400 w-10 text-right">
                      {totalPlatformJobs > 0 ? ((count / totalPlatformJobs) * 100).toFixed(0) : 0}%
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <EmptyState />
          )}
        </div>
      </div>

      {/* Row 2: City + Company Size */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* City Distribution */}
        <div className="bg-white rounded-card shadow-card p-5">
          <h3 className="text-sm font-medium text-gray-700 mb-4">
            城市分布 Top 12
          </h3>
          {cityEntries.length > 0 ? (
            <div className="space-y-2">
              {cityEntries.map(([city, count], i) => (
                <div key={city} className="flex items-center gap-3">
                  <span className="text-xs text-gray-500 w-5 text-right flex-shrink-0">
                    {i + 1}
                  </span>
                  <span className="text-xs text-gray-600 w-16 truncate text-right flex-shrink-0">
                    {city}
                  </span>
                  <div className="flex-1 bg-gray-100 rounded-full h-5 overflow-hidden">
                    <div
                      className="h-full bg-emerald-500 rounded-full flex items-center justify-end pr-2 transition-all"
                      style={{
                        width: `${Math.max((count / maxCityCount) * 100, 5)}%`,
                      }}
                    >
                      <span className="text-[10px] text-white font-medium">
                        {count}
                      </span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <EmptyState />
          )}
        </div>

        {/* Company Size Distribution */}
        <div className="bg-white rounded-card shadow-card p-5">
          <h3 className="text-sm font-medium text-gray-700 mb-4">公司规模分布</h3>
          {companySize.length > 0 ? (
            <DistributionBarList items={companySize} color="#8B5CF6" />
          ) : (
            <EmptyState hint="采集时抓取的公司规模数据将在此展示" />
          )}
        </div>
      </div>

      {/* Row 3: Industry + Education */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Industry Distribution */}
        <div className="bg-white rounded-card shadow-card p-5">
          <h3 className="text-sm font-medium text-gray-700 mb-4">行业分布 Top 15</h3>
          {industry.length > 0 ? (
            <DistributionBarList items={industry} color="#F59E0B" />
          ) : (
            <EmptyState hint="采集时抓取的行业数据将在此展示" />
          )}
        </div>

        {/* Education Requirement */}
        <div className="bg-white rounded-card shadow-card p-5">
          <h3 className="text-sm font-medium text-gray-700 mb-4">学历要求分布</h3>
          {education.length > 0 ? (
            <div>
              <div className="flex justify-center mb-4">
                <DonutChart
                  entries={education.map((item, i) => ({
                    key: item.label,
                    count: item.count,
                    label: item.label,
                    color: BAR_COLORS[i % BAR_COLORS.length],
                  }))}
                  total={education.reduce((s, e) => s + e.count, 0)}
                  centerLabel="岗位"
                />
              </div>
              <div className="space-y-2">
                {education.map((item, i) => (
                  <div key={item.label} className="flex items-center gap-2">
                    <div
                      className="w-2.5 h-2.5 rounded-full flex-shrink-0"
                      style={{ backgroundColor: BAR_COLORS[i % BAR_COLORS.length] }}
                    />
                    <span className="text-xs text-gray-600 flex-1">{item.label}</span>
                    <span className="text-xs font-medium text-gray-700">{item.count}</span>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <EmptyState hint="采集时抓取的学历要求数据将在此展示" />
          )}
        </div>
      </div>

      {/* Row 4: Status Pipeline + Direction */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Apply Status */}
        <div className="bg-white rounded-card shadow-card p-5">
          <h3 className="text-sm font-medium text-gray-700 mb-4">投递状态分布</h3>
          {statusEntries.length > 0 ? (
            <div className="space-y-2">
              {statusEntries.map(([status, count]) => {
                const pct = totalStatusJobs > 0 ? (count / totalStatusJobs) * 100 : 0;
                return (
                  <div key={status} className="flex items-center gap-3">
                    <span className="text-xs text-gray-600 w-16 text-right flex-shrink-0">
                      {STATUS_LABELS[status] || status}
                    </span>
                    <div className="flex-1 bg-gray-100 rounded-full h-5 overflow-hidden">
                      <div
                        className="h-full bg-blue-500 rounded-full transition-all"
                        style={{ width: `${Math.max(pct, 2)}%` }}
                      />
                    </div>
                    <span className="text-xs font-medium text-gray-700 w-10 text-right">
                      {count}
                    </span>
                  </div>
                );
              })}
            </div>
          ) : (
            <EmptyState />
          )}
        </div>

        {/* Direction Distribution */}
        <div className="bg-white rounded-card shadow-card p-5">
          <h3 className="text-sm font-medium text-gray-700 mb-4">岗位方向分布</h3>
          {directionEntries.length > 0 ? (
            <div>
              <div className="flex justify-center mb-4">
                <DonutChart
                  entries={directionEntries.map(([key, count]) => ({
                    key,
                    count,
                    label: DIRECTION_LABELS[key] || key,
                    color: DIRECTION_COLORS[key] || "#6B7280",
                  }))}
                  total={totalDirectionJobs}
                  centerLabel="岗位"
                />
              </div>
              <div className="space-y-2">
                {directionEntries.map(([dir, count]) => (
                  <div key={dir} className="flex items-center gap-2">
                    <div
                      className="w-2.5 h-2.5 rounded-full flex-shrink-0"
                      style={{ backgroundColor: DIRECTION_COLORS[dir] || "#6B7280" }}
                    />
                    <span className="text-xs text-gray-600 flex-1">
                      {DIRECTION_LABELS[dir] || dir}
                    </span>
                    <span className="text-xs font-medium text-gray-700">{count}</span>
                    <span className="text-xs text-gray-400 w-10 text-right">
                      {totalDirectionJobs > 0 ? ((count / totalDirectionJobs) * 100).toFixed(0) : 0}%
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <EmptyState hint="点击上方「AI 分析岗位」按钮后，将自动分类岗位方向" />
          )}
        </div>
      </div>

      {/* Row 5: Skills Top 15 (full width) */}
      <div className="bg-white rounded-card shadow-card p-5">
        <h3 className="text-sm font-medium text-gray-700 mb-4">技能需求 Top 15</h3>
        {skills && skills.skills.length > 0 ? (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-x-8 gap-y-2">
            {skills.skills.map((skill, i) => (
              <div key={skill.name} className="flex items-center gap-3">
                <span className="text-xs text-gray-500 w-5 text-right flex-shrink-0">
                  {i + 1}
                </span>
                <span className="text-xs text-gray-600 w-24 truncate text-right flex-shrink-0">
                  {skill.name}
                </span>
                <div className="flex-1 bg-gray-100 rounded-full h-5 overflow-hidden">
                  <div
                    className="h-full bg-primary rounded-full flex items-center justify-end pr-2 transition-all"
                    style={{
                      width: `${Math.max((skill.count / maxSkillCount) * 100, 5)}%`,
                    }}
                  >
                    <span className="text-[10px] text-white font-medium">
                      {skill.count}
                    </span>
                  </div>
                </div>
              </div>
            ))}
            <p className="text-[10px] text-gray-400 mt-2 col-span-full text-right">
              基于 {skills.total_jobs} 条岗位样本
            </p>
          </div>
        ) : (
          <EmptyState hint="点击上方「AI 分析岗位」按钮后，将自动提取技能标签" />
        )}
      </div>

      {/* Row 6: AI Market Insight */}
      <div className="bg-white rounded-card shadow-card p-5">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-medium text-gray-700 flex items-center gap-2">
            <Bot size={16} className="text-primary" />
            AI 市场洞察
          </h3>
          <button
            onClick={handleGenerateInsight}
            disabled={generatingInsight}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-primary text-white rounded-button hover:bg-blue-600 disabled:opacity-50 transition-colors"
          >
            {generatingInsight ? (
              <Loader2 size={12} className="animate-spin" />
            ) : (
              <Sparkles size={12} />
            )}
            {generatingInsight ? "生成中..." : "生成洞察报告"}
          </button>
        </div>
        {insightTexts.length > 0 ? (
          <div className="space-y-3">
            {insightTexts.map((text, i) => (
              <div
                key={i}
                className="text-sm text-gray-700 leading-relaxed bg-blue-50/50 rounded-lg px-4 py-3"
              >
                {text}
              </div>
            ))}
            <p className="text-[10px] text-gray-400 text-right">
              以上分析基于 {overview?.total || 0} 条岗位样本，由 AI 生成，仅供参考
            </p>
          </div>
        ) : (
          <p className="text-sm text-gray-400 text-center py-6">
            点击「生成洞察报告」，AI 将基于当前岗位数据生成市场分析
          </p>
        )}
      </div>
    </div>
  );
}

function SummaryCard({
  label,
  value,
  suffix = "条",
}: {
  label: string;
  value: number;
  suffix?: string;
}) {
  return (
    <div className="bg-white rounded-card shadow-card p-5">
      <p className="text-xs text-gray-text">{label}</p>
      <p className="text-2xl font-semibold text-gray-900 mt-1">
        {value.toLocaleString()}
        <span className="text-sm font-normal text-gray-text ml-1">{suffix}</span>
      </p>
    </div>
  );
}

function EmptyState({ hint }: { hint?: string }) {
  return (
    <div className="text-center py-8">
      <p className="text-sm text-gray-400">{hint || "暂无数据"}</p>
    </div>
  );
}

function DistributionBarList({
  items,
  color,
}: {
  items: DistributionItem[];
  color: string;
}) {
  const maxCount = Math.max(...items.map((i) => i.count), 1);
  return (
    <div className="space-y-2">
      {items.map((item, i) => (
        <div key={item.label} className="flex items-center gap-3">
          <span className="text-xs text-gray-500 w-5 text-right flex-shrink-0">
            {i + 1}
          </span>
          <span className="text-xs text-gray-600 w-24 truncate text-right flex-shrink-0">
            {item.label}
          </span>
          <div className="flex-1 bg-gray-100 rounded-full h-5 overflow-hidden">
            <div
              className="h-full rounded-full flex items-center justify-end pr-2 transition-all"
              style={{
                width: `${Math.max((item.count / maxCount) * 100, 5)}%`,
                backgroundColor: color,
              }}
            >
              <span className="text-[10px] text-white font-medium">
                {item.count}
              </span>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}

interface DonutEntry {
  key: string;
  count: number;
  label: string;
  color: string;
}

function DonutChart({
  entries,
  total,
  centerLabel,
}: {
  entries: DonutEntry[];
  total: number;
  centerLabel: string;
}) {
  let cumAngle = 0;
  return (
    <svg width="130" height="130" viewBox="0 0 130 130">
      {entries.map((entry) => {
        const pct = total > 0 ? entry.count / total : 0;
        const angle = pct * 360;
        if (angle === 0) return null;

        const startAngle = cumAngle;
        cumAngle += angle;

        if (pct >= 0.999) {
          return (
            <circle
              key={entry.key}
              cx="65"
              cy="65"
              r="52"
              fill={entry.color}
              opacity="0.85"
            />
          );
        }

        const startRad = ((startAngle - 90) * Math.PI) / 180;
        const endRad = ((startAngle + angle - 90) * Math.PI) / 180;
        const x1 = 65 + 52 * Math.cos(startRad);
        const y1 = 65 + 52 * Math.sin(startRad);
        const x2 = 65 + 52 * Math.cos(endRad);
        const y2 = 65 + 52 * Math.sin(endRad);
        const largeArc = angle > 180 ? 1 : 0;

        return (
          <path
            key={entry.key}
            d={`M 65 65 L ${x1} ${y1} A 52 52 0 ${largeArc} 1 ${x2} ${y2} Z`}
            fill={entry.color}
            opacity="0.85"
          />
        );
      })}
      <circle cx="65" cy="65" r="32" fill="white" />
      <text x="65" y="62" textAnchor="middle" className="text-lg font-semibold" fill="#1d1d1f">
        {total.toLocaleString()}
      </text>
      <text x="65" y="78" textAnchor="middle" className="text-[10px]" fill="#8E8E93">
        {centerLabel}
      </text>
    </svg>
  );
}
