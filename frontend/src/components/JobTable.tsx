"use client";

import { useState, useEffect, useMemo, useCallback } from "react";
import {
  useReactTable,
  getCoreRowModel,
  getSortedRowModel,
  getFilteredRowModel,
  flexRender,
  createColumnHelper,
  type SortingState,
} from "@tanstack/react-table";
import { ArrowUpDown, ExternalLink, Star, Trash2 } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Job,
  getJobs,
  updateJob,
  deleteJob,
  batchDeleteJobs,
  DIRECTION_LABELS,
  STATUS_LABELS,
  PLATFORM_LABELS,
  formatRelativeTime,
} from "@/lib/api";
import { FilterBar, type FilterState } from "./FilterBar";
import { DetailDrawer } from "./DetailDrawer";

const columnHelper = createColumnHelper<Job>();

const INTEREST_OPTIONS = [
  { value: "high", label: "⭐高", className: "text-amber-500" },
  { value: "medium", label: "中", className: "text-blue-500" },
  { value: "low", label: "低", className: "text-gray-400" },
  { value: "skip", label: "不考虑", className: "text-red-400" },
];

const STATUS_OPTIONS = [
  "new", "interested", "applied", "written_test",
  "interview_1", "interview_2", "hr_interview", "offer", "rejected",
];

interface JobTableProps {
  onAskAI?: (job: Job, prompt?: string) => void;
}

export function JobTable({ onAskAI }: JobTableProps = {}) {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [sorting, setSorting] = useState<SortingState>([
    { id: "crawl_time", desc: true },
  ]);
  const [selectedJob, setSelectedJob] = useState<Job | null>(null);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [filters, setFilters] = useState<FilterState>({
    direction: [],
    city: [],
    platform: [],
    status: "all",
    search: "",
    days: null,
  });

  const fetchJobs = useCallback(async () => {
    setLoading(true);
    try {
      const params: Record<string, string> = {};
      if (filters.direction.length) params.direction = filters.direction.join(",");
      if (filters.city.length) params.city = filters.city.join(",");
      if (filters.platform.length) params.platform = filters.platform.join(",");
      if (filters.status && filters.status !== "all") params.status = filters.status;
      if (filters.search) params.search = filters.search;
      if (filters.days) params.days = String(filters.days);
      const data = await getJobs(params);
      setJobs(data);
    } catch {
      console.error("Failed to fetch jobs");
    } finally {
      setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    fetchJobs();
  }, [fetchJobs]);

  const handleUpdateJob = async (id: string, data: Partial<Job>) => {
    try {
      const updated = await updateJob(id, data);
      setJobs((prev) => prev.map((j) => (j.id === id ? updated : j)));
      if (selectedJob?.id === id) setSelectedJob(updated);
    } catch {
      console.error("Failed to update job");
    }
  };

  const handleDeleteJob = async (id: string) => {
    if (!confirm("确定要删除这条岗位吗？")) return;
    try {
      await deleteJob(id);
      setJobs((prev) => prev.filter((j) => j.id !== id));
      if (selectedJob?.id === id) setSelectedJob(null);
    } catch {
      console.error("Failed to delete job");
    }
  };

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const toggleSelectAll = () => {
    if (selectedIds.size === jobs.length) {
      setSelectedIds(new Set());
    } else {
      setSelectedIds(new Set(jobs.map((j) => j.id)));
    }
  };

  const columns = useMemo(
    () => [
      columnHelper.display({
        id: "select",
        header: () => (
          <input
            type="checkbox"
            checked={jobs.length > 0 && selectedIds.size === jobs.length}
            onChange={toggleSelectAll}
            className="rounded border-gray-300"
          />
        ),
        cell: ({ row }) => (
          <input
            type="checkbox"
            checked={selectedIds.has(row.original.id)}
            onChange={() => toggleSelect(row.original.id)}
            className="rounded border-gray-300"
            onClick={(e) => e.stopPropagation()}
          />
        ),
        size: 40,
      }),
      columnHelper.accessor("title", {
        header: "岗位名称",
        cell: ({ row }) => (
          <div className="flex items-center gap-2 group">
            <span className="font-medium text-sm text-gray-900 truncate max-w-[180px]">
              {row.original.title}
            </span>
            {row.original.source_url && (
              <a
                href={row.original.source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="opacity-0 group-hover:opacity-100 transition-opacity text-gray-400 hover:text-primary"
                onClick={(e) => e.stopPropagation()}
              >
                <ExternalLink size={14} />
              </a>
            )}
          </div>
        ),
        size: 200,
      }),
      columnHelper.accessor("company", {
        header: "公司",
        cell: ({ getValue }) => (
          <span className="text-sm text-gray-700">{getValue()}</span>
        ),
        size: 140,
      }),
      columnHelper.accessor("company_size", {
        header: "规模",
        cell: ({ getValue }) => (
          <span className="text-xs text-gray-500">{getValue() || "—"}</span>
        ),
        size: 90,
      }),
      columnHelper.accessor("city", {
        header: "城市",
        cell: ({ getValue }) => (
          <span className="text-sm text-gray-600">{getValue()}</span>
        ),
        size: 80,
      }),
      columnHelper.accessor("salary", {
        header: ({ column }) => (
          <button
            className="flex items-center gap-1 text-xs"
            onClick={() => column.toggleSorting()}
          >
            薪资 <ArrowUpDown size={12} />
          </button>
        ),
        cell: ({ getValue }) => (
          <span className="text-sm font-medium text-gray-800">
            {getValue() || "—"}
          </span>
        ),
        size: 100,
      }),
      columnHelper.accessor("job_direction", {
        header: "方向",
        cell: ({ getValue }) => {
          const dir = getValue();
          if (!dir) return <span className="text-gray-400 text-xs">—</span>;
          return (
            <span className={`badge-${dir} px-2 py-0.5 text-xs rounded-badge font-medium`}>
              {DIRECTION_LABELS[dir] || dir}
            </span>
          );
        },
        size: 100,
      }),
      columnHelper.accessor("interest_level", {
        header: ({ column }) => (
          <button
            className="flex items-center gap-1 text-xs"
            onClick={() => column.toggleSorting()}
          >
            意向 <ArrowUpDown size={12} />
          </button>
        ),
        cell: ({ row }) => (
          <select
            value={row.original.interest_level || ""}
            onChange={(e) =>
              handleUpdateJob(row.original.id, {
                interest_level: e.target.value || null,
              } as Partial<Job>)
            }
            onClick={(e) => e.stopPropagation()}
            className="text-xs border border-gray-200 rounded px-1.5 py-1 bg-white focus:ring-1 focus:ring-primary/20"
          >
            <option value="">未标记</option>
            {INTEREST_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        ),
        size: 80,
      }),
      columnHelper.accessor("apply_status", {
        header: "状态",
        cell: ({ row }) => (
          <select
            value={row.original.apply_status}
            onChange={(e) =>
              handleUpdateJob(row.original.id, {
                apply_status: e.target.value,
              } as Partial<Job>)
            }
            onClick={(e) => e.stopPropagation()}
            className={`text-xs border-0 rounded-badge px-2 py-1 font-medium status-${row.original.apply_status} focus:ring-1 focus:ring-primary/20`}
          >
            {STATUS_OPTIONS.map((s) => (
              <option key={s} value={s}>
                {STATUS_LABELS[s]}
              </option>
            ))}
          </select>
        ),
        size: 100,
      }),
      columnHelper.accessor("platform", {
        header: "来源",
        cell: ({ getValue }) => (
          <span className="text-xs text-gray-500">
            {PLATFORM_LABELS[getValue()] || getValue()}
          </span>
        ),
        size: 80,
      }),
      columnHelper.accessor("crawl_time", {
        header: ({ column }) => (
          <button
            className="flex items-center gap-1 text-xs"
            onClick={() => column.toggleSorting()}
          >
            采集时间 <ArrowUpDown size={12} />
          </button>
        ),
        cell: ({ getValue }) => (
          <span className="text-xs text-gray-text">
            {formatRelativeTime(getValue())}
          </span>
        ),
        size: 100,
      }),
    ],
    [jobs.length, selectedIds]
  );

  const table = useReactTable({
    data: jobs,
    columns,
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
  });

  return (
    <div className="space-y-4">
      <FilterBar
        filters={filters}
        onChange={setFilters}
        totalCount={jobs.length}
      />

      {/* Table */}
      <div className="bg-white rounded-card shadow-card overflow-hidden">
        {loading ? (
          <div className="flex items-center justify-center py-20">
            <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary border-t-transparent" />
          </div>
        ) : jobs.length === 0 ? (
          <div className="text-center py-20">
            <p className="text-gray-text text-sm">
              暂无岗位数据，点击右上角「一键采集」开始获取岗位
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                {table.getHeaderGroups().map((headerGroup) => (
                  <tr key={headerGroup.id} className="border-b border-gray-border">
                    {headerGroup.headers.map((header) => (
                      <th
                        key={header.id}
                        className="px-4 py-3 text-left text-xs font-medium text-gray-text uppercase tracking-wider"
                        style={{ width: header.getSize() }}
                      >
                        {header.isPlaceholder
                          ? null
                          : flexRender(header.column.columnDef.header, header.getContext())}
                      </th>
                    ))}
                  </tr>
                ))}
              </thead>
              <tbody>
                {table.getRowModel().rows.map((row) => (
                  <tr
                    key={row.id}
                    onClick={() => setSelectedJob(row.original)}
                    className="border-b border-gray-100 hover:bg-blue-50/30 cursor-pointer transition-colors group"
                  >
                    {row.getVisibleCells().map((cell) => (
                      <td key={cell.id} className="px-4 py-3">
                        {flexRender(cell.column.columnDef.cell, cell.getContext())}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Batch Actions */}
      <AnimatePresence>
        {selectedIds.size > 0 && (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 20 }}
            className="fixed bottom-6 left-1/2 -translate-x-1/2 z-30 bg-gray-900 text-white rounded-xl shadow-float px-6 py-3 flex items-center gap-4"
          >
            <span className="text-sm">已选 {selectedIds.size} 条</span>
            <div className="h-4 w-px bg-gray-600" />
            <button
              onClick={() => {
                const level = prompt("输入意向等级 (high/medium/low/skip):");
                if (level) {
                  selectedIds.forEach((id) =>
                    handleUpdateJob(id, { interest_level: level } as Partial<Job>)
                  );
                }
              }}
              className="text-sm hover:text-primary transition-colors flex items-center gap-1"
            >
              <Star size={14} /> 批量标意向
            </button>
            <button
              onClick={async () => {
                if (!confirm(`确定删除 ${selectedIds.size} 条岗位？`)) return;
                try {
                  await batchDeleteJobs(Array.from(selectedIds));
                  setJobs((prev) => prev.filter((j) => !selectedIds.has(j.id)));
                  if (selectedJob && selectedIds.has(selectedJob.id)) setSelectedJob(null);
                  setSelectedIds(new Set());
                } catch {
                  console.error("Failed to batch delete");
                }
              }}
              className="text-sm hover:text-red-400 transition-colors flex items-center gap-1"
            >
              <Trash2 size={14} /> 批量删除
            </button>
            <button
              onClick={() => setSelectedIds(new Set())}
              className="text-sm text-gray-400 hover:text-white transition-colors"
            >
              取消
            </button>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Detail Drawer */}
      <AnimatePresence>
        {selectedJob && (
          <DetailDrawer
            onAskAI={onAskAI}
            job={selectedJob}
            onClose={() => setSelectedJob(null)}
            onUpdate={handleUpdateJob}
          />
        )}
      </AnimatePresence>
    </div>
  );
}
