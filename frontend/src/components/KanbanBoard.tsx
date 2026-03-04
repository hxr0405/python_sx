"use client";

import { useState, useEffect } from "react";
import { AlertTriangle, MoreHorizontal, Eye, EyeOff } from "lucide-react";
import {
  Job,
  getJobs,
  updateJob,
  PLATFORM_LABELS,
  STATUS_LABELS,
} from "@/lib/api";

const KANBAN_COLUMNS = [
  { key: "new", label: "🆕 待筛选", color: "border-gray-300" },
  { key: "interested", label: "⭐ 有意向", color: "border-amber-400" },
  { key: "applied", label: "📤 已投递", color: "border-blue-400" },
  { key: "written_test", label: "📝 笔试中", color: "border-indigo-400" },
  { key: "interview_1", label: "💬 一面中", color: "border-pink-400" },
  { key: "interview_2", label: "💬 二面中", color: "border-orange-400" },
  { key: "hr_interview", label: "💬 HR面", color: "border-emerald-400" },
  { key: "offer", label: "🎉 Offer", color: "border-green-500" },
];

const REJECT_STAGES = ["简历筛选", "笔试", "一面", "二面", "HR面"];
const REJECT_REASONS = ["技术不匹配", "经验不足", "竞争激烈", "其他"];

export function KanbanBoard() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [showRejected, setShowRejected] = useState(false);
  const [dragTarget, setDragTarget] = useState<string | null>(null);
  const [contextMenu, setContextMenu] = useState<{
    jobId: string;
    x: number;
    y: number;
  } | null>(null);

  useEffect(() => {
    fetchJobs();
  }, []);

  const fetchJobs = async () => {
    setLoading(true);
    try {
      const data = await getJobs();
      setJobs(data);
    } catch {
      console.error("Failed to fetch jobs");
    } finally {
      setLoading(false);
    }
  };

  const handleStatusChange = async (jobId: string, newStatus: string) => {
    try {
      const updated = await updateJob(jobId, {
        apply_status: newStatus,
      } as Partial<Job>);
      setJobs((prev) => prev.map((j) => (j.id === jobId ? updated : j)));
    } catch {
      console.error("Failed to update job status");
    }
  };

  const handleReject = async (
    jobId: string,
    stage: string,
    reason: string
  ) => {
    try {
      const updated = await updateJob(jobId, {
        apply_status: "rejected",
        reject_stage: stage,
        reject_reason: reason,
      } as Partial<Job>);
      setJobs((prev) => prev.map((j) => (j.id === jobId ? updated : j)));
    } catch {
      console.error("Failed to reject job");
    }
  };

  const getStayDays = (job: Job): number => {
    if (!job.status_updated_at) return 0;
    const updated = new Date(job.status_updated_at);
    const now = new Date();
    return Math.floor((now.getTime() - updated.getTime()) / 86400000);
  };

  const getColumnJobs = (status: string) =>
    jobs.filter((j) => j.apply_status === status);

  const rejectedJobs = jobs.filter((j) => j.apply_status === "rejected");

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary border-t-transparent" />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Controls */}
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-medium text-gray-text">
          投递看板 · 共 {jobs.length} 条岗位
        </h2>
        <button
          onClick={() => setShowRejected(!showRejected)}
          className="flex items-center gap-1.5 text-xs text-gray-text hover:text-gray-700"
        >
          {showRejected ? <EyeOff size={14} /> : <Eye size={14} />}
          {showRejected ? "隐藏已挂" : `显示已挂 (${rejectedJobs.length})`}
        </button>
      </div>

      {/* Kanban Grid */}
      <div className="flex gap-3 overflow-x-auto pb-4">
        {KANBAN_COLUMNS.map((col) => {
          const colJobs = getColumnJobs(col.key);
          return (
            <div
              key={col.key}
              className={`flex-shrink-0 w-[220px] bg-[#F5F5F7] rounded-card p-3 border-t-2 ${col.color} ${
                dragTarget === col.key ? "bg-blue-50" : ""
              }`}
              onDragOver={(e) => {
                e.preventDefault();
                setDragTarget(col.key);
              }}
              onDragLeave={() => setDragTarget(null)}
              onDrop={(e) => {
                e.preventDefault();
                const jobId = e.dataTransfer.getData("jobId");
                if (jobId) handleStatusChange(jobId, col.key);
                setDragTarget(null);
              }}
            >
              {/* Column Header */}
              <div className="flex items-center justify-between mb-3">
                <span className="text-sm font-medium">{col.label}</span>
                <span className="text-xs text-gray-text bg-white rounded-full px-2 py-0.5">
                  {colJobs.length}
                </span>
              </div>

              {/* Cards */}
              <div className="space-y-2 min-h-[100px]">
                {colJobs.map((job) => {
                  const stayDays = getStayDays(job);
                  const isOverdue = stayDays >= 7;
                  return (
                    <div
                      key={job.id}
                      draggable
                      onDragStart={(e) => {
                        e.dataTransfer.setData("jobId", job.id);
                      }}
                      className={`bg-white rounded-lg p-3 shadow-sm cursor-grab active:cursor-grabbing hover:shadow-md transition-shadow ${
                        isOverdue ? "ring-1 ring-red-300" : ""
                      }`}
                    >
                      <div className="flex items-start justify-between">
                        <div className="min-w-0 flex-1">
                          <p className="text-sm font-semibold text-gray-900 truncate">
                            {job.company}
                          </p>
                          <p className="text-xs text-gray-500 truncate mt-0.5">
                            {job.title}
                          </p>
                        </div>
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            setContextMenu({
                              jobId: job.id,
                              x: e.clientX,
                              y: e.clientY,
                            });
                          }}
                          className="p-0.5 hover:bg-gray-100 rounded opacity-0 group-hover:opacity-100"
                        >
                          <MoreHorizontal size={14} className="text-gray-400" />
                        </button>
                      </div>
                      <div className="flex items-center justify-between mt-2">
                        <span
                          className={`text-xs ${
                            isOverdue
                              ? "text-red-500 font-medium"
                              : "text-gray-text"
                          }`}
                        >
                          {isOverdue && (
                            <AlertTriangle size={10} className="inline mr-0.5" />
                          )}
                          {stayDays > 0 ? `${stayDays}天` : "今天"}
                        </span>
                        <span className="text-[10px] text-gray-400">
                          {PLATFORM_LABELS[job.platform] || job.platform}
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>

      {/* Rejected Cards */}
      {showRejected && rejectedJobs.length > 0 && (
        <div className="bg-white rounded-card shadow-card p-4">
          <h3 className="text-sm font-medium text-gray-700 mb-3">
            ❌ 已挂 ({rejectedJobs.length})
          </h3>
          <div className="grid grid-cols-4 gap-2">
            {rejectedJobs.map((job) => (
              <div
                key={job.id}
                className="bg-red-50 rounded-lg p-3 border border-red-100"
              >
                <p className="text-sm font-medium text-gray-700 truncate">
                  {job.company}
                </p>
                <p className="text-xs text-gray-500 truncate">{job.title}</p>
                {job.reject_stage && (
                  <p className="text-xs text-red-500 mt-1">
                    挂在: {job.reject_stage}
                  </p>
                )}
                {job.reject_reason && (
                  <p className="text-xs text-red-400 mt-0.5">
                    原因: {job.reject_reason}
                  </p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Funnel Stats */}
      <div className="bg-white rounded-card shadow-card p-5">
        <h3 className="text-sm font-medium text-gray-700 mb-4">投递转化漏斗</h3>
        <div className="flex items-end gap-1 h-32">
          {KANBAN_COLUMNS.map((col) => {
            const count = getColumnJobs(col.key).length;
            const maxCount = Math.max(
              ...KANBAN_COLUMNS.map((c) => getColumnJobs(c.key).length),
              1
            );
            const height = Math.max((count / maxCount) * 100, 8);
            return (
              <div key={col.key} className="flex-1 flex flex-col items-center gap-1">
                <span className="text-xs font-medium text-gray-700">{count}</span>
                <div
                  className="w-full bg-primary/20 rounded-t-md transition-all"
                  style={{ height: `${height}%` }}
                >
                  <div
                    className="w-full bg-primary rounded-t-md"
                    style={{ height: "100%" }}
                  />
                </div>
                <span className="text-[10px] text-gray-text text-center leading-tight">
                  {col.label.split(" ")[1] || col.label}
                </span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
