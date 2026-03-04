"use client";

import { useState } from "react";
import { Search, RotateCcw } from "lucide-react";
import { DIRECTION_LABELS, STATUS_LABELS, PLATFORM_LABELS } from "@/lib/api";

export interface FilterState {
  direction: string[];
  city: string[];
  platform: string[];
  status: string;
  search: string;
  days: number | null;
}

const CITIES = ["北京", "上海", "深圳", "杭州", "广州"];
const DIRECTION_OPTIONS = Object.entries(DIRECTION_LABELS);
const PLATFORM_OPTIONS = Object.entries(PLATFORM_LABELS);
const STATUS_OPTIONS = [
  ["all", "全部"],
  ...Object.entries(STATUS_LABELS).filter(([k]) => k !== "rejected"),
];
const DAYS_OPTIONS = [
  { label: "全部", value: null },
  { label: "最近1天", value: 1 },
  { label: "最近3天", value: 3 },
  { label: "最近7天", value: 7 },
];

interface FilterBarProps {
  filters: FilterState;
  onChange: (filters: FilterState) => void;
  totalCount: number;
}

export function FilterBar({ filters, onChange, totalCount }: FilterBarProps) {
  const toggleArrayFilter = (
    key: "direction" | "city" | "platform",
    value: string
  ) => {
    const arr = filters[key];
    const next = arr.includes(value)
      ? arr.filter((v) => v !== value)
      : [...arr, value];
    onChange({ ...filters, [key]: next });
  };

  const resetFilters = () => {
    onChange({
      direction: [],
      city: [],
      platform: [],
      status: "all",
      search: "",
      days: null,
    });
  };

  const hasActiveFilters =
    filters.direction.length > 0 ||
    filters.city.length > 0 ||
    filters.platform.length > 0 ||
    filters.status !== "all" ||
    filters.search !== "" ||
    filters.days !== null;

  return (
    <div className="bg-white rounded-card shadow-card p-5 space-y-4">
      {/* Row 1: Search + Status + Days */}
      <div className="flex items-center gap-4 flex-wrap">
        {/* Search */}
        <div className="relative flex-1 min-w-[240px]">
          <Search
            size={16}
            className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-text"
          />
          <input
            type="text"
            placeholder="搜索公司名、岗位名、JD关键词..."
            value={filters.search}
            onChange={(e) => onChange({ ...filters, search: e.target.value })}
            className="w-full pl-10 pr-4 py-2 text-sm border border-gray-border rounded-button focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-colors"
          />
        </div>

        {/* Status Tabs */}
        <div className="flex items-center gap-1 bg-[#F5F5F7] rounded-button p-0.5">
          {STATUS_OPTIONS.map(([value, label]) => (
            <button
              key={value}
              onClick={() => onChange({ ...filters, status: value })}
              className={`px-3 py-1.5 text-xs font-medium rounded-[6px] transition-colors ${
                filters.status === value
                  ? "bg-white text-primary shadow-sm"
                  : "text-gray-text hover:text-gray-700"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {/* Days */}
        <div className="flex items-center gap-1 bg-[#F5F5F7] rounded-button p-0.5">
          {DAYS_OPTIONS.map((opt) => (
            <button
              key={opt.label}
              onClick={() => onChange({ ...filters, days: opt.value })}
              className={`px-3 py-1.5 text-xs font-medium rounded-[6px] transition-colors ${
                filters.days === opt.value
                  ? "bg-white text-primary shadow-sm"
                  : "text-gray-text hover:text-gray-700"
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {/* Row 2: Direction + City + Platform */}
      <div className="flex items-center gap-6 flex-wrap">
        {/* Direction */}
        <div className="flex items-center gap-2">
          <span className="text-xs text-gray-text font-medium whitespace-nowrap">
            方向
          </span>
          <div className="flex items-center gap-1.5 flex-wrap">
            {DIRECTION_OPTIONS.map(([value, label]) => (
              <button
                key={value}
                onClick={() => toggleArrayFilter("direction", value)}
                className={`px-2.5 py-1 text-xs rounded-badge transition-colors ${
                  filters.direction.length === 0 ||
                  filters.direction.includes(value)
                    ? `badge-${value} font-medium`
                    : "bg-gray-100 text-gray-400"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        {/* City */}
        <div className="flex items-center gap-2">
          <span className="text-xs text-gray-text font-medium whitespace-nowrap">
            城市
          </span>
          <div className="flex items-center gap-1.5 flex-wrap">
            {CITIES.map((city) => (
              <button
                key={city}
                onClick={() => toggleArrayFilter("city", city)}
                className={`px-2.5 py-1 text-xs rounded-badge transition-colors ${
                  filters.city.length === 0 || filters.city.includes(city)
                    ? "bg-gray-100 text-gray-700 font-medium"
                    : "bg-gray-50 text-gray-400"
                }`}
              >
                {city}
              </button>
            ))}
          </div>
        </div>

        {/* Platform */}
        <div className="flex items-center gap-2">
          <span className="text-xs text-gray-text font-medium whitespace-nowrap">
            平台
          </span>
          <div className="flex items-center gap-1.5 flex-wrap">
            {PLATFORM_OPTIONS.map(([value, label]) => (
              <button
                key={value}
                onClick={() => toggleArrayFilter("platform", value)}
                className={`px-2.5 py-1 text-xs rounded-badge transition-colors ${
                  filters.platform.length === 0 ||
                  filters.platform.includes(value)
                    ? "bg-blue-50 text-blue-600 font-medium"
                    : "bg-gray-50 text-gray-400"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        {/* Count + Reset */}
        <div className="ml-auto flex items-center gap-3">
          <span className="text-xs text-gray-text">共 {totalCount} 条结果</span>
          {hasActiveFilters && (
            <button
              onClick={resetFilters}
              className="flex items-center gap-1 text-xs text-primary hover:text-blue-600"
            >
              <RotateCcw size={12} />
              重置筛选
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
