const API_BASE = "/api";

export interface Job {
  id: string;
  company: string;
  title: string;
  city: string;
  salary: string | null;
  platform: string;
  source_url: string;
  jd_responsibility: string | null;
  jd_requirement: string | null;
  full_jd_text: string | null;
  skill_tags: string[];
  job_direction: string | null;
  experience_req: string | null;
  bonus_items: string | null;
  match_score: number | null;
  match_detail: Record<string, number> | null;
  gap_hint: string | null;
  confidence: string | null;
  evidence: Record<string, { value: string; quote: string }> | null;
  company_size: string | null;
  industry: string | null;
  education_req: string | null;
  interest_level: string | null;
  apply_status: string;
  status_updated_at: string | null;
  apply_date: string | null;
  reject_stage: string | null;
  reject_reason: string | null;
  notes: string | null;
  crawl_time: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface OverviewStats {
  total: number;
  by_status: Record<string, number>;
  by_direction: Record<string, number>;
  by_platform: Record<string, number>;
  by_city: Record<string, number>;
}

export interface SkillStats {
  skills: { name: string; count: number }[];
  total_jobs: number;
}

export interface CrawlStatus {
  running: boolean;
  platform: string;
  keyword: string;
  progress: string;
  jobs_found: number;
  errors: string[];
}

export const DIRECTION_LABELS: Record<string, string> = {
  llm_product: "大模型产品",
  ai_app: "AI应用产品",
  data_product: "数据产品",
  ai_strategy: "AI策略",
  other: "其他",
};

export const STATUS_LABELS: Record<string, string> = {
  new: "待筛选",
  interested: "有意向",
  applied: "已投递",
  written_test: "笔试中",
  interview_1: "一面中",
  interview_2: "二面中",
  hr_interview: "HR面中",
  offer: "Offer",
  rejected: "已挂",
};

export const PLATFORM_LABELS: Record<string, string> = {
  boss: "Boss直聘",
  shixiseng: "实习僧",
  career_site: "企业官网",
  other: "其他",
};

async function fetchAPI<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    throw new Error(`API Error: ${res.status} ${res.statusText}`);
  }
  return res.json();
}

export async function getJobs(params?: Record<string, string>): Promise<Job[]> {
  const query = params ? "?" + new URLSearchParams(params).toString() : "";
  return fetchAPI<Job[]>(`/jobs${query}`);
}

export async function getJob(id: string): Promise<Job> {
  return fetchAPI<Job>(`/jobs/${id}`);
}

export async function updateJob(
  id: string,
  data: Partial<Job>
): Promise<Job> {
  return fetchAPI<Job>(`/jobs/${id}`, {
    method: "PATCH",
    body: JSON.stringify(data),
  });
}

export async function deleteJob(id: string): Promise<void> {
  return fetchAPI(`/jobs/${id}`, { method: "DELETE" });
}

export async function batchDeleteJobs(ids: string[]): Promise<{ deleted: number }> {
  return fetchAPI("/jobs/batch/delete", {
    method: "DELETE",
    body: JSON.stringify(ids),
  });
}

export async function getOverviewStats(): Promise<OverviewStats> {
  return fetchAPI<OverviewStats>("/jobs/stats/overview");
}

export async function getSkillStats(): Promise<SkillStats> {
  return fetchAPI<SkillStats>("/jobs/stats/skills");
}

export interface DistributionItem {
  label: string;
  count: number;
}

export interface SalaryStats {
  buckets: DistributionItem[];
  sample_count: number;
}

export async function getSalaryStats(): Promise<SalaryStats> {
  return fetchAPI<SalaryStats>("/jobs/stats/salary");
}

export async function getCompanySizeStats(): Promise<{ items: DistributionItem[] }> {
  return fetchAPI("/jobs/stats/company-size");
}

export async function getIndustryStats(): Promise<{ items: DistributionItem[] }> {
  return fetchAPI("/jobs/stats/industry");
}

export async function getEducationStats(): Promise<{ items: DistributionItem[] }> {
  return fetchAPI("/jobs/stats/education");
}

export interface CrawlOptions {
  platforms?: string[];
  maxJobs?: number;
  keywords?: string[];
  cities?: string[];
  publishDays?: number | null;
  companyScale?: string[];
  experience?: string | null;
}

export async function startCrawl(opts?: CrawlOptions): Promise<{ message: string }> {
  const { platforms, maxJobs, keywords, cities, publishDays, companyScale, experience } = opts || {};
  const body: Record<string, unknown> = {
    platforms: platforms || ["shixiseng"],
    max_jobs: maxJobs || 50,
  };
  if (keywords && keywords.length > 0) body.keywords = keywords;
  if (cities && cities.length > 0) body.cities = cities;
  if (publishDays) body.publish_days = publishDays;
  if (companyScale && companyScale.length > 0) body.company_scale = companyScale;
  if (experience) body.experience = experience;
  return fetchAPI("/crawl/start", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function getCrawlStatus(): Promise<CrawlStatus> {
  return fetchAPI<CrawlStatus>("/crawl/status");
}

export async function stopCrawl(): Promise<{ message: string }> {
  return fetchAPI("/crawl/stop", { method: "POST" });
}

export async function startBossLogin(): Promise<{ message: string }> {
  return fetchAPI("/crawl/boss-login", { method: "POST" });
}

export interface BossLoginStatus {
  running: boolean;
  status: string;
}

export async function getBossLoginStatus(): Promise<BossLoginStatus> {
  return fetchAPI<BossLoginStatus>("/crawl/boss-login-status");
}

// AI 分析
export interface AnalyzeStatus {
  running: boolean;
  total: number;
  done: number;
  errors: number;
  progress: string;
}

export async function startAIAnalyze(batchSize: number = 20): Promise<{ message: string; count: number }> {
  return fetchAPI(`/ai/analyze?batch_size=${batchSize}`, { method: "POST" });
}

export async function getAnalyzeStatus(): Promise<AnalyzeStatus> {
  return fetchAPI<AnalyzeStatus>("/ai/analyze-status");
}

export async function generateInsight(): Promise<{ insights: string[]; sample_count: number }> {
  return fetchAPI("/ai/insight", { method: "POST" });
}

export function formatRelativeTime(dateStr: string | null): string {
  if (!dateStr) return "—";
  const date = new Date(dateStr);
  const now = new Date();
  const diff = now.getTime() - date.getTime();
  const minutes = Math.floor(diff / 60000);
  const hours = Math.floor(diff / 3600000);
  const days = Math.floor(diff / 86400000);

  if (minutes < 1) return "刚刚";
  if (minutes < 60) return `${minutes}分钟前`;
  if (hours < 24) return `${hours}小时前`;
  if (days < 7) return `${days}天前`;
  return date.toLocaleDateString("zh-CN");
}
