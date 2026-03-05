"""
Pydantic 模型定义 - 用于 API 请求/响应 和 LLM 结构化抽取
按 PRD 4.2 抽取字段定义
"""

from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from enum import Enum


class Platform(str, Enum):
    BOSS = "boss"
    SHIXISENG = "shixiseng"
    CAREER_SITE = "career_site"
    OTHER = "other"


class JobDirection(str, Enum):
    LLM_PRODUCT = "llm_product"
    AI_APP = "ai_app"
    DATA_PRODUCT = "data_product"
    AI_STRATEGY = "ai_strategy"
    OTHER = "other"


class Confidence(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class InterestLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    SKIP = "skip"


class ApplyStatus(str, Enum):
    NEW = "new"
    INTERESTED = "interested"
    APPLIED = "applied"
    WRITTEN_TEST = "written_test"
    INTERVIEW_1 = "interview_1"
    INTERVIEW_2 = "interview_2"
    HR_INTERVIEW = "hr_interview"
    OFFER = "offer"
    REJECTED = "rejected"


APPLY_STATUS_LABELS = {
    "new": "待筛选",
    "interested": "有意向",
    "applied": "已投递",
    "written_test": "笔试中",
    "interview_1": "一面中",
    "interview_2": "二面中",
    "hr_interview": "HR面中",
    "offer": "Offer",
    "rejected": "已挂",
}


class EvidenceItem(BaseModel):
    value: Optional[str] = None
    quote: Optional[str] = None


class JobCreate(BaseModel):
    company: str
    title: str
    city: str
    salary: Optional[str] = None
    platform: Platform
    source_url: str
    jd_responsibility: Optional[str] = None
    jd_requirement: Optional[str] = None
    full_jd_text: Optional[str] = None
    skill_tags: list[str] = Field(default_factory=list)
    job_direction: Optional[JobDirection] = None
    experience_req: Optional[str] = None
    bonus_items: Optional[str] = None
    confidence: Optional[Confidence] = None
    evidence: Optional[dict[str, EvidenceItem]] = None
    raw_html: Optional[str] = None
    company_size: Optional[str] = None
    industry: Optional[str] = None
    education_req: Optional[str] = None
    crawl_time: Optional[str] = None


class JobUpdate(BaseModel):
    interest_level: Optional[InterestLevel] = None
    apply_status: Optional[ApplyStatus] = None
    reject_stage: Optional[str] = None
    reject_reason: Optional[str] = None
    notes: Optional[str] = None


class JobResponse(BaseModel):
    id: str
    company: str
    title: str
    city: str
    salary: Optional[str] = None
    platform: str
    source_url: str
    jd_responsibility: Optional[str] = None
    jd_requirement: Optional[str] = None
    full_jd_text: Optional[str] = None
    skill_tags: list[str] = Field(default_factory=list)
    job_direction: Optional[str] = None
    experience_req: Optional[str] = None
    bonus_items: Optional[str] = None
    match_score: Optional[int] = None
    match_detail: Optional[dict] = None
    gap_hint: Optional[str] = None
    confidence: Optional[str] = None
    evidence: Optional[dict] = None
    company_size: Optional[str] = None
    industry: Optional[str] = None
    education_req: Optional[str] = None
    interest_level: Optional[str] = None
    apply_status: str = "new"
    status_updated_at: Optional[str] = None
    apply_date: Optional[str] = None
    reject_stage: Optional[str] = None
    reject_reason: Optional[str] = None
    notes: Optional[str] = None
    crawl_time: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class CrawlLogResponse(BaseModel):
    id: str
    platform: str
    keyword: str
    pages_crawled: int
    jobs_found: int
    jobs_new: int
    errors: list = Field(default_factory=list)
    crawl_time: str
    duration_seconds: int


class PasteJobRequest(BaseModel):
    """手动粘贴 JD 文本或链接"""
    content: str
    content_type: str = Field(default="text", description="text 或 url")


class CrawlRequest(BaseModel):
    """一键采集请求"""
    platforms: list[str] = Field(default_factory=lambda: ["boss", "shixiseng", "career_site"])
    keywords: Optional[list[str]] = None
    cities: Optional[list[str]] = None
    max_jobs: int = Field(default=50, ge=1, le=500, description="本次采集最大岗位数")
    publish_days: Optional[int] = Field(default=None, description="发布时间筛选：最近N天内")
    company_scale: Optional[list[str]] = Field(default=None, description="公司规模筛选")
    experience: Optional[str] = Field(default=None, description="经验要求筛选")
