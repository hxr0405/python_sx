"""
采集相关 API 路由
"""

import asyncio
import json
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException

from api.database import get_connection
from api.models.schemas import CrawlRequest, CrawlLogResponse

router = APIRouter(prefix="/api/crawl", tags=["crawl"])

crawl_status: dict = {
    "running": False,
    "platform": "",
    "keyword": "",
    "progress": "",
    "jobs_found": 0,
    "errors": [],
}


def save_job_to_db(job_data: dict) -> tuple[bool, str]:
    """
    保存岗位到数据库，处理去重逻辑
    去重规则（PRD 4.2）：公司名 + 岗位名 + 城市 三元组去重
    冲突策略：以 crawl_time 最新为准
    返回 (is_new, job_id)
    """
    conn = get_connection()
    try:
        existing = conn.execute(
            "SELECT id, crawl_time FROM jobs WHERE company = ? AND title = ? AND city = ?",
            (job_data["company"], job_data["title"], job_data["city"]),
        ).fetchone()

        if existing:
            job_id = existing["id"]
            old_time = existing["crawl_time"] or ""
            new_time = job_data.get("crawl_time", "")
            if new_time >= old_time:
                update_fields = {k: v for k, v in job_data.items()
                                 if k not in ("id", "created_at", "apply_status",
                                              "interest_level", "notes")}
                update_fields["updated_at"] = datetime.now().isoformat()
                if "skill_tags" in update_fields and isinstance(update_fields["skill_tags"], list):
                    update_fields["skill_tags"] = json.dumps(update_fields["skill_tags"], ensure_ascii=False)
                if "evidence" in update_fields and isinstance(update_fields["evidence"], dict):
                    update_fields["evidence"] = json.dumps(update_fields["evidence"], ensure_ascii=False)

                set_clause = ", ".join([f"{k} = ?" for k in update_fields.keys()])
                conn.execute(
                    f"UPDATE jobs SET {set_clause} WHERE id = ?",
                    list(update_fields.values()) + [job_id],
                )
                conn.commit()
            return False, job_id

        job_id = str(uuid.uuid4())
        now = datetime.now().isoformat()

        if isinstance(job_data.get("skill_tags"), list):
            job_data["skill_tags"] = json.dumps(job_data["skill_tags"], ensure_ascii=False)
        if isinstance(job_data.get("evidence"), dict):
            job_data["evidence"] = json.dumps(job_data["evidence"], ensure_ascii=False)

        conn.execute(
            """INSERT INTO jobs (
                id, company, title, city, salary, platform, source_url,
                jd_responsibility, jd_requirement, full_jd_text,
                skill_tags, job_direction, experience_req, bonus_items,
                confidence, evidence, raw_html, crawl_time,
                apply_status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'new', ?, ?)""",
            (
                job_id,
                job_data.get("company", ""),
                job_data.get("title", ""),
                job_data.get("city", ""),
                job_data.get("salary"),
                job_data.get("platform", "other"),
                job_data.get("source_url", ""),
                job_data.get("jd_responsibility"),
                job_data.get("jd_requirement"),
                job_data.get("full_jd_text"),
                job_data.get("skill_tags", "[]"),
                job_data.get("job_direction"),
                job_data.get("experience_req"),
                job_data.get("bonus_items"),
                job_data.get("confidence"),
                job_data.get("evidence"),
                job_data.get("raw_html"),
                job_data.get("crawl_time", now),
                now, now,
            ),
        )
        conn.commit()
        return True, job_id
    finally:
        conn.close()


def save_crawl_log(stats_dict: dict):
    conn = get_connection()
    try:
        conn.execute(
            """INSERT INTO crawl_logs (id, platform, keyword, pages_crawled,
               jobs_found, jobs_new, errors, crawl_time, duration_seconds)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                stats_dict["id"],
                stats_dict["platform"],
                stats_dict["keyword"],
                stats_dict["pages_crawled"],
                stats_dict["jobs_found"],
                stats_dict["jobs_new"],
                stats_dict["errors"],
                stats_dict["crawl_time"],
                stats_dict["duration_seconds"],
            ),
        )
        conn.commit()
    finally:
        conn.close()


@router.get("/status")
def get_crawl_status():
    """获取采集进度（前端轮询）"""
    return crawl_status


@router.post("/start")
async def start_crawl(request: CrawlRequest, background_tasks: BackgroundTasks):
    """一键采集入口"""
    if crawl_status["running"]:
        raise HTTPException(status_code=409, detail="采集正在进行中")

    background_tasks.add_task(run_crawl_task, request.platforms, request.keywords)
    return {"message": "采集任务已启动", "platforms": request.platforms}


async def run_crawl_task(platforms: list[str], keywords: Optional[list[str]] = None):
    """后台采集任务"""
    global crawl_status
    crawl_status = {
        "running": True,
        "platform": "",
        "keyword": "",
        "progress": "初始化中...",
        "jobs_found": 0,
        "errors": [],
    }

    try:
        from crawlers.config import CRAWL_CONFIG

        total_new = 0
        total_found = 0

        for platform_name in platforms:
            if platform_name not in CRAWL_CONFIG:
                continue

            crawl_status["platform"] = platform_name
            crawl_status["progress"] = f"正在采集 {platform_name}..."

            config = CRAWL_CONFIG[platform_name]
            kw_list = keywords or config.get("keywords", [])

            crawler = None
            if platform_name == "boss":
                from crawlers.boss import BossCrawler
                crawler = BossCrawler(config)
            elif platform_name == "shixiseng":
                from crawlers.shixiseng import ShixisengCrawler
                crawler = ShixisengCrawler(config)
            elif platform_name == "career_sites":
                from crawlers.career_sites import CareerSiteCrawler
                crawler = CareerSiteCrawler(config)

            if crawler:
                jobs, stats_list = await crawler.run(kw_list)

                for job in jobs:
                    job_dict = {
                        "company": job.company,
                        "title": job.title,
                        "city": job.city,
                        "salary": job.salary,
                        "platform": job.platform or platform_name,
                        "source_url": job.source_url,
                        "jd_responsibility": job.jd_responsibility,
                        "jd_requirement": job.jd_requirement,
                        "full_jd_text": job.full_jd_text,
                        "raw_html": job.raw_html,
                        "crawl_time": job.crawl_time,
                    }
                    is_new, _ = save_job_to_db(job_dict)
                    if is_new:
                        total_new += 1
                    total_found += 1

                for stats in stats_list:
                    stats.jobs_new = total_new
                    save_crawl_log(stats.to_log_dict())

                crawl_status["jobs_found"] = total_found

        crawl_status["progress"] = f"采集完成！新增 {total_new} 条，共 {total_found} 条"

    except Exception as e:
        crawl_status["errors"].append(str(e))
        crawl_status["progress"] = f"采集出错: {e}"
    finally:
        crawl_status["running"] = False


@router.get("/logs", response_model=list[CrawlLogResponse])
def get_crawl_logs(limit: int = 20):
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM crawl_logs ORDER BY crawl_time DESC LIMIT ?",
            (limit,),
        ).fetchall()
        results = []
        for row in rows:
            d = dict(row)
            if isinstance(d.get("errors"), str):
                try:
                    d["errors"] = json.loads(d["errors"])
                except (json.JSONDecodeError, TypeError):
                    d["errors"] = []
            results.append(d)
        return results
    finally:
        conn.close()
