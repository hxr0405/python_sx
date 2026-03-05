"""
爬虫基类 - 按 PRD 4.1 设计
统一频率控制、异常处理、日志记录、Cookie 管理
所有平台爬虫继承此基类
"""

import asyncio
import json
import random
import time
import traceback
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

from loguru import logger


@dataclass
class RawJob:
    """列表页采集到的原始岗位数据"""
    title: str
    company: str
    city: str = ""
    salary: str = ""
    source_url: str = ""
    detail_url: str = ""
    platform: str = ""
    company_size: str = ""
    industry: str = ""
    education_req: str = ""
    experience_req: str = ""


@dataclass
class RawJobDetail:
    """详情页采集到的完整数据"""
    title: str
    company: str
    city: str = ""
    salary: str = ""
    source_url: str = ""
    jd_responsibility: str = ""
    jd_requirement: str = ""
    full_jd_text: str = ""
    raw_html: str = ""
    platform: str = ""
    crawl_time: str = field(default_factory=lambda: datetime.now().isoformat())
    company_size: str = ""
    industry: str = ""
    education_req: str = ""


@dataclass
class CrawlStats:
    """单次采集统计"""
    platform: str = ""
    keyword: str = ""
    pages_crawled: int = 0
    jobs_found: int = 0
    jobs_new: int = 0
    errors: list = field(default_factory=list)
    start_time: float = field(default_factory=time.time)
    duration_seconds: int = 0

    def finish(self):
        self.duration_seconds = int(time.time() - self.start_time)

    def to_log_dict(self) -> dict:
        return {
            "id": str(uuid.uuid4()),
            "platform": self.platform,
            "keyword": self.keyword,
            "pages_crawled": self.pages_crawled,
            "jobs_found": self.jobs_found,
            "jobs_new": self.jobs_new,
            "errors": json.dumps(self.errors, ensure_ascii=False),
            "crawl_time": datetime.now().isoformat(),
            "duration_seconds": self.duration_seconds,
        }


class CrawlerBase(ABC):
    """
    爬虫基类

    异常处理策略（PRD 4.1 采集异常处理总表）：
    - 触发验证码 → 暂停脚本 + 终端提醒
    - Cookie 过期 → 提示重新登录
    - IP 被封 (403/429) → 等待后重试 / Fail Fast 退出
    - 页面结构变动 → 保留原始 HTML，标记待修复
    - 网络超时 → 重试 3 次后跳过
    """

    platform: str = ""

    def __init__(self, config: dict):
        self.config = config
        self.delay_range = config.get("delay_range", (2, 5))
        self.max_pages = config.get("max_pages", 5)
        self.max_jobs = config.get("max_jobs", 200)
        self.request_timeout = config.get("request_timeout", 30)
        self.consecutive_errors = 0
        self.captcha_count = 0
        self._should_stop = False
        self._progress_callback = None
        self._jobs_collected = 0

    def set_progress_callback(self, callback):
        """设置进度回调，用于实时更新前端状态"""
        self._progress_callback = callback

    def _report_progress(self, keyword: str = "", detail: str = "", jobs_found: int = 0):
        if self._progress_callback:
            self._progress_callback(keyword=keyword, detail=detail, jobs_found=jobs_found)

    async def random_delay(self):
        delay = random.uniform(*self.delay_range)
        logger.debug(f"[{self.platform}] 延时 {delay:.1f}s")
        await asyncio.sleep(delay)

    def check_fail_fast(self) -> bool:
        """
        Fail Fast 退出条件（PRD）：
        验证码连续 2 次 或 403/429 连续 5 次 → 终止本次 run
        """
        captcha_limit = self.config.get("fail_fast_captcha", 2)
        http_error_limit = self.config.get("fail_fast_http_error", 5)

        if self.captcha_count >= captcha_limit:
            logger.error(f"[{self.platform}] 验证码连续出现 {self.captcha_count} 次，Fail Fast 退出")
            self._should_stop = True
            return True

        if self.consecutive_errors >= http_error_limit:
            logger.error(f"[{self.platform}] HTTP 错误连续 {self.consecutive_errors} 次，Fail Fast 退出")
            self._should_stop = True
            return True

        return False

    def on_success(self):
        self.consecutive_errors = 0
        self.captcha_count = 0

    def on_http_error(self, status_code: int, url: str):
        self.consecutive_errors += 1
        logger.warning(f"[{self.platform}] HTTP {status_code} @ {url} (连续 {self.consecutive_errors} 次)")

    def on_captcha(self):
        self.captcha_count += 1
        logger.warning(f"[{self.platform}] 检测到验证码 (连续 {self.captcha_count} 次)")

    def on_timeout(self, url: str):
        logger.warning(f"[{self.platform}] 请求超时: {url}")

    def on_parse_error(self, url: str, raw_html: str = ""):
        """页面结构变动 → 保留原始 HTML，标记待修复"""
        logger.warning(f"[{self.platform}] 解析失败（页面结构可能变动）: {url}")
        if raw_html:
            error_dir = Path("data/parse_errors")
            error_dir.mkdir(parents=True, exist_ok=True)
            filename = f"{self.platform}_{int(time.time())}.html"
            (error_dir / filename).write_text(raw_html, encoding="utf-8")
            logger.info(f"已保存原始 HTML: {error_dir / filename}")

    def load_cookies(self) -> Optional[list[dict]]:
        cookie_path = self.config.get("cookie_path")
        if not cookie_path:
            return None
        path = Path(cookie_path)
        if not path.exists():
            logger.warning(f"[{self.platform}] Cookie 文件不存在: {cookie_path}")
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                cookies = json.load(f)
            logger.info(f"[{self.platform}] 已加载 {len(cookies)} 个 Cookie")
            return cookies
        except Exception as e:
            logger.error(f"[{self.platform}] Cookie 加载失败: {e}")
            return None

    def save_cookies(self, cookies: list[dict]):
        cookie_path = self.config.get("cookie_path")
        if not cookie_path:
            return
        path = Path(cookie_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(cookies, f, ensure_ascii=False, indent=2)
        logger.info(f"[{self.platform}] Cookie 已保存到 {cookie_path}")

    @abstractmethod
    async def crawl(self, keyword: str) -> list[RawJobDetail]:
        """
        采集主入口：给定关键词，返回采集到的岗位详情列表
        子类必须实现
        """
        ...

    async def run(self, keywords: Optional[list[str]] = None) -> tuple[list[RawJobDetail], list[CrawlStats]]:
        """
        运行采集：遍历所有关键词，汇总结果
        返回 (岗位列表, 采集日志列表)
        """
        if keywords is None:
            keywords = self.config.get("keywords", [])

        all_jobs: list[RawJobDetail] = []
        all_stats: list[CrawlStats] = []

        for kw_idx, kw in enumerate(keywords):
            if self._should_stop:
                logger.warning(f"[{self.platform}] 已触发 Fail Fast，跳过剩余关键词")
                break

            logger.info(f"[{self.platform}] 开始采集关键词: {kw}")
            self._report_progress(
                keyword=kw,
                detail=f"关键词 '{kw}' ({kw_idx+1}/{len(keywords)})",
            )
            stats = CrawlStats(platform=self.platform, keyword=kw)

            try:
                jobs = await self.crawl(kw)
                stats.jobs_found = len(jobs)
                all_jobs.extend(jobs)
                self._jobs_collected = len(all_jobs)
                self._report_progress(jobs_found=self._jobs_collected)
                logger.info(f"[{self.platform}] 关键词 '{kw}' 采集到 {len(jobs)} 条岗位 (累计 {self._jobs_collected})")

                if self._jobs_collected >= self.max_jobs:
                    logger.info(f"[{self.platform}] 已达到上限 {self.max_jobs} 条，停止采集")
                    self._should_stop = True
            except RuntimeError as e:
                logger.error(f"[{self.platform}] 关键词 '{kw}' 致命错误: {e}")
                stats.errors.append(str(e))
                self._should_stop = True
            except Exception as e:
                tb = traceback.format_exc()
                logger.error(f"[{self.platform}] 关键词 '{kw}' 采集异常: {type(e).__name__}: {e}\n{tb}")
                stats.errors.append(f"{type(e).__name__}: {e}")
            finally:
                stats.finish()
                all_stats.append(stats)

        logger.info(f"[{self.platform}] 采集完成，共 {len(all_jobs)} 条岗位")
        return all_jobs, all_stats


class BaseSiteAdapter(ABC):
    """
    企业官网适配器最小接口（PRD 4.1 定义）
    每家公司继承此接口，避免写成一次性脚本
    """

    site_name: str = ""
    base_url: str = ""

    @abstractmethod
    async def list_jobs(self, keyword: str, page: int = 1) -> list[RawJob]:
        """列表页采集"""
        ...

    @abstractmethod
    async def get_detail(self, job_url: str) -> RawJobDetail:
        """详情页采集"""
        ...

    def normalize(self, raw: RawJobDetail) -> dict:
        """字段归一化，子类可覆盖"""
        return {
            "company": raw.company or self.site_name,
            "title": raw.title,
            "city": raw.city,
            "salary": raw.salary,
            "platform": "career_site",
            "source_url": raw.source_url,
            "jd_responsibility": raw.jd_responsibility,
            "jd_requirement": raw.jd_requirement,
            "full_jd_text": raw.full_jd_text,
            "raw_html": raw.raw_html,
            "crawl_time": raw.crawl_time,
        }
