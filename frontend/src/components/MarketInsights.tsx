"use client";

import { useState, useEffect } from "react";
import { Bot, RefreshCw } from "lucide-react";
import {
  getOverviewStats,
  getSkillStats,
  getSalaryStats,
  type OverviewStats,
  type SkillStats,
  DIRECTION_LABELS,
} from "@/lib/api";

const DIRECTION_COLORS: Record<string, string> = {
  llm_product: "#4F46E5",
  ai_app: "#16A34A",
  data_product: "#EA580C",
  ai_strategy: "#DB2777",
  other: "#6B7280",
};

export function MarketInsights() {
  const [overview, setOverview] = useState<OverviewStats | null>(null);
  const [skills, setSkills] = useState<SkillStats | null>(null);
  const [salaries, setSalaries] = useState<{
    salaries: string[];
    sample_count: number;
  } | null>(null);
  const [loading, setLoading] = useState(true);
  const [insightText, setInsightText] = useState<string>("");
  const [generatingInsight, setGeneratingInsight] = useState(false);

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    setLoading(true);
    try {
      const [ov, sk, sal] = await Promise.all([
        getOverviewStats(),
        getSkillStats(),
        getSalaryStats(),
      ]);
      setOverview(ov);
      setSkills(sk);
      setSalaries(sal);
    } catch {
      console.error("Failed to fetch stats");
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateInsight = async () => {
    setGeneratingInsight(true);
    try {
      const res = await fetch("/api/ai/insight", { method: "POST" });
      const data = await res.json();
      setInsightText(
        data.insights?.join("\n\n") || "暂无足够数据生成洞察。请先采集更多岗位。"
      );
    } catch {
      setInsightText("生成失败，请重试。");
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

  const maxSkillCount = Math.max(
    ...(skills?.skills.map((s) => s.count) || [1]),
    1
  );

  const directionEntries = Object.entries(overview?.by_direction || {});
  const totalDirectionJobs = directionEntries.reduce(
    (sum, [, count]) => sum + count,
    0
  );

  const cityEntries = Object.entries(overview?.by_city || {}).slice(0, 10);
  const maxCityCount = Math.max(...cityEntries.map(([, c]) => c), 1);

  return (
    <div className="space-y-6">
      {/* Summary Cards */}
      <div className="grid grid-cols-4 gap-4">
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
          value={salaries?.sample_count || 0}
          suffix="条"
        />
      </div>

      {/* Charts Grid 2x2 */}
      <div className="grid grid-cols-2 gap-4">
        {/* Skills Top 15 */}
        <div className="bg-white rounded-card shadow-card p-5">
          <h3 className="text-sm font-medium text-gray-700 mb-4">
            技能需求 Top 15
          </h3>
          {skills && skills.skills.length > 0 ? (
            <div className="space-y-2">
              {skills.skills.map((skill) => (
                <div key={skill.name} className="flex items-center gap-3">
                  <span className="text-xs text-gray-600 w-28 truncate text-right">
                    {skill.name}
                  </span>
                  <div className="flex-1 bg-gray-100 rounded-full h-5 overflow-hidden">
                    <div
                      className="h-full bg-primary rounded-full flex items-center justify-end pr-2 transition-all"
                      style={{
                        width: `${(skill.count / maxSkillCount) * 100}%`,
                        minWidth: "24px",
                      }}
                    >
                      <span className="text-[10px] text-white font-medium">
                        {skill.count}
                      </span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-gray-text text-center py-8">
              暂无数据
            </p>
          )}
          {skills && (
            <p className="text-[10px] text-gray-400 mt-3 text-right">
              基于 {skills.total_jobs} 条岗位样本
            </p>
          )}
        </div>

        {/* Direction Distribution */}
        <div className="bg-white rounded-card shadow-card p-5">
          <h3 className="text-sm font-medium text-gray-700 mb-4">
            岗位方向分布
          </h3>
          {directionEntries.length > 0 ? (
            <div className="space-y-3">
              {directionEntries.map(([dir, count]) => {
                const pct = totalDirectionJobs > 0
                  ? ((count / totalDirectionJobs) * 100).toFixed(1)
                  : "0";
                return (
                  <div key={dir} className="flex items-center gap-3">
                    <div
                      className="w-3 h-3 rounded-full flex-shrink-0"
                      style={{
                        backgroundColor: DIRECTION_COLORS[dir] || "#6B7280",
                      }}
                    />
                    <span className="text-xs text-gray-600 flex-1">
                      {DIRECTION_LABELS[dir] || dir}
                    </span>
                    <span className="text-xs font-medium text-gray-700">
                      {count} 条
                    </span>
                    <span className="text-xs text-gray-400 w-12 text-right">
                      {pct}%
                    </span>
                  </div>
                );
              })}

              {/* Simple Donut Visualization */}
              <div className="flex justify-center mt-4">
                <svg width="120" height="120" viewBox="0 0 120 120">
                  {(() => {
                    let cumAngle = 0;
                    return directionEntries.map(([dir, count]) => {
                      const pct = count / totalDirectionJobs;
                      const angle = pct * 360;
                      const startAngle = cumAngle;
                      cumAngle += angle;
                      const startRad = ((startAngle - 90) * Math.PI) / 180;
                      const endRad =
                        ((startAngle + angle - 90) * Math.PI) / 180;
                      const x1 = 60 + 50 * Math.cos(startRad);
                      const y1 = 60 + 50 * Math.sin(startRad);
                      const x2 = 60 + 50 * Math.cos(endRad);
                      const y2 = 60 + 50 * Math.sin(endRad);
                      const largeArc = angle > 180 ? 1 : 0;
                      return (
                        <path
                          key={dir}
                          d={`M 60 60 L ${x1} ${y1} A 50 50 0 ${largeArc} 1 ${x2} ${y2} Z`}
                          fill={DIRECTION_COLORS[dir] || "#6B7280"}
                          opacity="0.85"
                        />
                      );
                    });
                  })()}
                  <circle cx="60" cy="60" r="30" fill="white" />
                  <text
                    x="60"
                    y="58"
                    textAnchor="middle"
                    className="text-lg font-semibold"
                    fill="#1d1d1f"
                  >
                    {totalDirectionJobs}
                  </text>
                  <text
                    x="60"
                    y="72"
                    textAnchor="middle"
                    className="text-[10px]"
                    fill="#8E8E93"
                  >
                    岗位
                  </text>
                </svg>
              </div>
            </div>
          ) : (
            <p className="text-sm text-gray-text text-center py-8">暂无数据</p>
          )}
        </div>

        {/* Salary Distribution - placeholder */}
        <div className="bg-white rounded-card shadow-card p-5">
          <h3 className="text-sm font-medium text-gray-700 mb-4">
            薪资区间分布
          </h3>
          {salaries && salaries.sample_count > 0 ? (
            <div className="text-center py-8">
              <p className="text-2xl font-semibold text-primary">
                {salaries.sample_count}
              </p>
              <p className="text-xs text-gray-text mt-1">有薪资数据的岗位</p>
              <div className="mt-4 space-y-1 text-xs text-gray-600 text-left max-h-[200px] overflow-y-auto">
                {salaries.salaries.slice(0, 20).map((s, i) => (
                  <div
                    key={i}
                    className="px-3 py-1.5 bg-gray-50 rounded"
                  >
                    {s}
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <p className="text-sm text-gray-text text-center py-8">暂无数据</p>
          )}
        </div>

        {/* City Distribution */}
        <div className="bg-white rounded-card shadow-card p-5">
          <h3 className="text-sm font-medium text-gray-700 mb-4">城市分布</h3>
          {cityEntries.length > 0 ? (
            <div className="space-y-2">
              {cityEntries.map(([city, count]) => (
                <div key={city} className="flex items-center gap-3">
                  <span className="text-xs text-gray-600 w-16 truncate text-right">
                    {city}
                  </span>
                  <div className="flex-1 bg-gray-100 rounded-full h-5 overflow-hidden">
                    <div
                      className="h-full bg-emerald-500 rounded-full flex items-center justify-end pr-2 transition-all"
                      style={{
                        width: `${(count / maxCityCount) * 100}%`,
                        minWidth: "24px",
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
            <p className="text-sm text-gray-text text-center py-8">暂无数据</p>
          )}
        </div>
      </div>

      {/* AI Insight */}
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
            <RefreshCw
              size={12}
              className={generatingInsight ? "animate-spin" : ""}
            />
            {generatingInsight ? "生成中..." : "生成市场洞察"}
          </button>
        </div>
        {insightText ? (
          <div className="text-sm text-gray-700 whitespace-pre-wrap leading-relaxed bg-blue-50/50 rounded-lg px-4 py-3">
            {insightText}
            <p className="text-[10px] text-gray-400 mt-3">
              ⚠️ 以上分析基于 {overview?.total || 0} 条岗位样本，仅供参考
            </p>
          </div>
        ) : (
          <p className="text-sm text-gray-text text-center py-6">
            点击「生成市场洞察」按钮，AI 将基于当前岗位数据生成分析报告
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
        {value}
        <span className="text-sm font-normal text-gray-text ml-1">
          {suffix}
        </span>
      </p>
    </div>
  );
}
