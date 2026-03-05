"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import {
  X,
  ExternalLink,
  Star,
  Send,
  ChevronDown,
  ChevronRight,
  Shield,
  AlertCircle,
  Bot,
} from "lucide-react";
import {
  Job,
  DIRECTION_LABELS,
  STATUS_LABELS,
  PLATFORM_LABELS,
  formatRelativeTime,
} from "@/lib/api";

interface DetailDrawerProps {
  job: Job;
  onClose: () => void;
  onUpdate: (id: string, data: Partial<Job>) => void;
  onAskAI?: (job: Job, prompt?: string) => void;
}

const INTEREST_OPTIONS = [
  { value: "high", label: "⭐ 高意向", color: "text-amber-500 bg-amber-50" },
  { value: "medium", label: "中意向", color: "text-blue-500 bg-blue-50" },
  { value: "low", label: "低意向", color: "text-gray-500 bg-gray-50" },
  { value: "skip", label: "不考虑", color: "text-red-500 bg-red-50" },
];

export function DetailDrawer({ job, onClose, onUpdate, onAskAI }: DetailDrawerProps) {
  const [showJdResp, setShowJdResp] = useState(true);
  const [showJdReq, setShowJdReq] = useState(true);
  const [showEvidence, setShowEvidence] = useState(false);
  const [notes, setNotes] = useState(job.notes || "");

  const confidenceConfig = {
    high: { label: "高", color: "text-green-600 bg-green-50", icon: Shield },
    medium: { label: "中", color: "text-amber-600 bg-amber-50", icon: AlertCircle },
    low: { label: "低", color: "text-red-600 bg-red-50", icon: AlertCircle },
  };

  const conf = job.confidence
    ? confidenceConfig[job.confidence as keyof typeof confidenceConfig]
    : null;

  return (
    <motion.div
      initial={{ x: "100%" }}
      animate={{ x: 0 }}
      exit={{ x: "100%" }}
      transition={{ type: "spring", stiffness: 300, damping: 30 }}
      className="fixed right-0 top-0 bottom-0 w-[420px] bg-white shadow-float z-50 flex flex-col"
    >
      {/* Header */}
      <div className="px-6 py-5 border-b border-gray-border">
        <div className="flex items-start justify-between">
          <div className="flex-1 min-w-0">
            <h2 className="text-lg font-semibold text-gray-900 truncate">
              {job.title}
            </h2>
            <p className="text-sm text-gray-500 mt-0.5">{job.company}</p>
            <div className="flex items-center gap-3 mt-2 text-xs text-gray-text flex-wrap">
              <span>{job.city}</span>
              {job.salary && (
                <>
                  <span>·</span>
                  <span className="font-medium text-gray-700">{job.salary}</span>
                </>
              )}
              <span>·</span>
              <span>{PLATFORM_LABELS[job.platform] || job.platform}</span>
            </div>
            {(job.company_size || job.industry || job.education_req) && (
              <div className="flex items-center gap-2 mt-2 flex-wrap">
                {job.company_size && (
                  <span className="inline-flex items-center px-2 py-0.5 text-xs rounded-full bg-slate-100 text-slate-600">
                    {job.company_size}
                  </span>
                )}
                {job.industry && (
                  <span className="inline-flex items-center px-2 py-0.5 text-xs rounded-full bg-violet-50 text-violet-600">
                    {job.industry}
                  </span>
                )}
                {job.education_req && (
                  <span className="inline-flex items-center px-2 py-0.5 text-xs rounded-full bg-cyan-50 text-cyan-600">
                    {job.education_req}
                  </span>
                )}
              </div>
            )}
          </div>
          <button
            onClick={onClose}
            className="p-1.5 hover:bg-gray-100 rounded-lg transition-colors"
          >
            <X size={18} className="text-gray-400" />
          </button>
        </div>

        {/* Action Buttons */}
        <div className="flex items-center gap-2 mt-4">
          {INTEREST_OPTIONS.map((opt) => (
            <button
              key={opt.value}
              onClick={() =>
                onUpdate(job.id, { interest_level: opt.value } as Partial<Job>)
              }
              className={`px-3 py-1.5 text-xs font-medium rounded-button transition-colors ${
                job.interest_level === opt.value
                  ? opt.color
                  : "bg-gray-50 text-gray-500 hover:bg-gray-100"
              }`}
            >
              {opt.label}
            </button>
          ))}
          <div className="ml-auto flex items-center gap-1">
            {onAskAI && (
              <button
                onClick={() => onAskAI(job, "__decode_jd__")}
                className="flex items-center gap-1 px-2.5 py-1.5 text-xs font-medium bg-gradient-to-r from-orange-50 to-red-50 text-orange-600 rounded-button hover:from-orange-100 hover:to-red-100 border border-orange-200 transition-all"
              >
                <Bot size={13} />
                黑话翻译
              </button>
            )}
            {job.source_url && (
              <a
                href={job.source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="p-2 hover:bg-gray-100 rounded-button transition-colors"
              >
                <ExternalLink size={16} className="text-gray-400" />
              </a>
            )}
          </div>
        </div>
      </div>

      {/* Scrollable Content */}
      <div className="flex-1 overflow-y-auto px-6 py-5 space-y-5">
        {/* Direction + Confidence */}
        <div className="flex items-center gap-3 flex-wrap">
          {job.job_direction && (
            <span
              className={`badge-${job.job_direction} px-3 py-1 text-xs rounded-badge font-medium`}
            >
              {DIRECTION_LABELS[job.job_direction] || job.job_direction}
            </span>
          )}
          {conf && (
            <span className={`${conf.color} px-2.5 py-1 text-xs rounded-badge font-medium flex items-center gap-1`}>
              <conf.icon size={12} />
              置信度: {conf.label}
            </span>
          )}
        </div>

        {/* Skill Tags */}
        {job.skill_tags && job.skill_tags.length > 0 && (
          <div>
            <h3 className="text-xs font-medium text-gray-text mb-2">技能标签</h3>
            <div className="flex flex-wrap gap-1.5">
              {job.skill_tags.map((tag) => (
                <span
                  key={tag}
                  className="px-2.5 py-1 bg-blue-50 text-blue-600 text-xs rounded-badge font-medium"
                >
                  {tag}
                </span>
              ))}
            </div>
          </div>
        )}

        {/* Experience */}
        {job.experience_req && (
          <div>
            <h3 className="text-xs font-medium text-gray-text mb-1">经验要求</h3>
            <p className="text-sm text-gray-700">{job.experience_req}</p>
          </div>
        )}

        {/* Bonus Items */}
        {job.bonus_items && (
          <div>
            <h3 className="text-xs font-medium text-gray-text mb-1">加分项</h3>
            <p className="text-sm text-green-700 bg-green-50 rounded-lg px-3 py-2">
              {job.bonus_items}
            </p>
          </div>
        )}

        {/* JD - Responsibility */}
        {job.jd_responsibility && (
          <div>
            <button
              onClick={() => setShowJdResp(!showJdResp)}
              className="flex items-center gap-1.5 text-xs font-medium text-gray-text mb-2 hover:text-gray-700"
            >
              {showJdResp ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
              岗位职责
            </button>
            {showJdResp && (
              <div className="text-sm text-gray-700 whitespace-pre-wrap leading-relaxed bg-gray-50 rounded-lg px-4 py-3">
                {job.jd_responsibility}
              </div>
            )}
          </div>
        )}

        {/* JD - Requirement */}
        {job.jd_requirement && (
          <div>
            <button
              onClick={() => setShowJdReq(!showJdReq)}
              className="flex items-center gap-1.5 text-xs font-medium text-gray-text mb-2 hover:text-gray-700"
            >
              {showJdReq ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
              任职要求
            </button>
            {showJdReq && (
              <div className="text-sm text-gray-700 whitespace-pre-wrap leading-relaxed bg-gray-50 rounded-lg px-4 py-3">
                {job.jd_requirement}
              </div>
            )}
          </div>
        )}

        {/* Full JD fallback */}
        {!job.jd_responsibility && !job.jd_requirement && job.full_jd_text && (
          <div>
            <h3 className="text-xs font-medium text-gray-text mb-2">JD 原文</h3>
            <div className="text-sm text-gray-700 whitespace-pre-wrap leading-relaxed bg-gray-50 rounded-lg px-4 py-3 max-h-[300px] overflow-y-auto">
              {job.full_jd_text}
            </div>
          </div>
        )}

        {/* Evidence */}
        {job.evidence && Object.keys(job.evidence).length > 0 && (
          <div>
            <button
              onClick={() => setShowEvidence(!showEvidence)}
              className="flex items-center gap-1.5 text-xs font-medium text-gray-text mb-2 hover:text-gray-700"
            >
              {showEvidence ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
              Evidence 溯源
            </button>
            {showEvidence && (
              <div className="space-y-2">
                {Object.entries(job.evidence).map(([field, data]) => (
                  <div key={field} className="bg-gray-50 rounded-lg px-3 py-2">
                    <span className="text-xs font-medium text-gray-500">
                      {field}
                    </span>
                    {data.quote && (
                      <blockquote className="mt-1 text-xs text-gray-600 border-l-2 border-gray-300 pl-2 italic">
                        &quot;{data.quote}&quot;
                      </blockquote>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Notes */}
        <div>
          <h3 className="text-xs font-medium text-gray-text mb-2">备注</h3>
          <div className="flex gap-2">
            <input
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="添加备注..."
              className="flex-1 text-sm border border-gray-border rounded-button px-3 py-2 focus:outline-none focus:ring-2 focus:ring-primary/20"
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  onUpdate(job.id, { notes } as Partial<Job>);
                }
              }}
            />
            <button
              onClick={() => onUpdate(job.id, { notes } as Partial<Job>)}
              className="p-2 bg-primary text-white rounded-button hover:bg-blue-600 transition-colors"
            >
              <Send size={14} />
            </button>
          </div>
        </div>
      </div>

      {/* Footer */}
      <div className="px-6 py-3 border-t border-gray-border text-xs text-gray-text flex justify-between">
        <span>采集于 {formatRelativeTime(job.crawl_time)}</span>
        <span>更新于 {formatRelativeTime(job.updated_at)}</span>
      </div>
    </motion.div>
  );
}
