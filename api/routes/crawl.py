"""
采集相关 API 路由
"""

import asyncio
import json
import sys
import threading
import traceback
import uuid
from datetime import datetime
from typing import Optional

from loguru import logger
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
                confidence, evidence, raw_html,
                company_size, industry, education_req,
                crawl_time,
                apply_status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'new', ?, ?)""",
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
                job_data.get("company_size"),
                job_data.get("industry"),
                job_data.get("education_req"),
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


@router.post("/stop")
def stop_crawl():
    """强制停止采集 / 重置状态"""
    global crawl_status
    crawl_status = {
        "running": False,
        "platform": "",
        "keyword": "",
        "progress": "",
        "jobs_found": 0,
        "errors": [],
    }
    return {"message": "已停止"}


@router.post("/start")
async def start_crawl(request: CrawlRequest, background_tasks: BackgroundTasks):
    """一键采集入口"""
    if crawl_status["running"]:
        raise HTTPException(status_code=409, detail="采集正在进行中")

    # Playwright 需要独立的事件循环，用线程避免和 FastAPI 事件循环冲突
    filters = {
        "publish_days": request.publish_days,
        "company_scale": request.company_scale,
        "experience": request.experience,
    }
    thread = threading.Thread(
        target=_run_crawl_in_thread,
        args=(request.platforms, request.keywords, request.cities, request.max_jobs, filters),
        daemon=True,
    )
    crawl_status.update({
        "running": True,
        "platform": "",
        "keyword": "",
        "progress": "初始化中...",
        "jobs_found": 0,
        "errors": [],
    })
    thread.start()
    return {"message": "采集任务已启动", "platforms": request.platforms}


def _run_crawl_in_thread(
    platforms: list[str],
    keywords: Optional[list[str]] = None,
    cities: Optional[list[str]] = None,
    max_jobs: int = 50,
    filters: Optional[dict] = None,
):
    """在独立线程中运行 Playwright 爬虫，Windows 需要 ProactorEventLoop"""
    global crawl_status
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    try:
        asyncio.run(run_crawl_task(platforms, keywords, cities, max_jobs, filters))
    except Exception as e:
        logger.error(f"[采集线程] 异常: {type(e).__name__}: {e}")
        crawl_status["errors"].append(f"{type(e).__name__}: {e}")
        crawl_status["progress"] = f"采集出错: {e}"
        crawl_status["running"] = False


# 前端发送 "career_site"（无 s），配置中是 "career_sites"
_PLATFORM_ALIAS = {
    "career_site": "career_sites",
}


async def run_crawl_task(
    platforms: list[str],
    keywords: Optional[list[str]] = None,
    cities: Optional[list[str]] = None,
    max_jobs: int = 50,
    filters: Optional[dict] = None,
):
    """后台采集任务"""
    global crawl_status

    try:
        from crawlers.config import CRAWL_CONFIG

        total_new = 0
        total_found = 0
        reached_limit = False

        for platform_name in platforms:
            if reached_limit:
                break

            config_key = _PLATFORM_ALIAS.get(platform_name, platform_name)
            if config_key not in CRAWL_CONFIG:
                logger.warning(f"[采集] 未知平台 '{platform_name}'，跳过")
                continue

            crawl_status["platform"] = platform_name
            crawl_status["progress"] = f"正在采集 {platform_name}..."

            config = dict(CRAWL_CONFIG[config_key])
            kw_list = keywords or config.get("keywords", [])
            if cities:
                config["cities"] = cities
            if filters:
                config["filters"] = {k: v for k, v in filters.items() if v is not None}

            # 根据剩余配额调整爬虫配置
            remaining = max_jobs - total_found
            if remaining <= 0:
                break
            config["max_jobs"] = remaining
            jobs_per_page = 20
            needed_pages = max(1, (remaining + jobs_per_page - 1) // jobs_per_page)
            config["max_pages"] = min(config.get("max_pages", 5), needed_pages)

            crawler = None
            try:
                if config_key == "boss":
                    from pathlib import Path
                    cookie_file = Path(config.get("cookie_path", "./data/cookies/boss.json"))
                    if not cookie_file.exists():
                        err_msg = "Boss直聘需要登录，请先点击「登录 Boss」按钮完成登录"
                        crawl_status["errors"].append(err_msg)
                        crawl_status["progress"] = f"[boss] {err_msg}"
                        logger.warning(f"[采集] {err_msg}")
                        continue

                if config_key == "boss":
                    from crawlers.boss import BossCrawler
                    crawler = BossCrawler(config)
                elif config_key == "shixiseng":
                    from crawlers.shixiseng import ShixisengCrawler
                    crawler = ShixisengCrawler(config)
                elif config_key == "career_sites":
                    from crawlers.career_sites import CareerSiteCrawler
                    crawler = CareerSiteCrawler(config)

                if crawler:
                    def on_progress(keyword="", detail="", jobs_found=0):
                        if keyword:
                            crawl_status["keyword"] = keyword
                        if detail:
                            crawl_status["progress"] = f"[{platform_name}] {detail}"
                        if jobs_found:
                            crawl_status["jobs_found"] = total_found + jobs_found

                    crawler.set_progress_callback(on_progress)
                    jobs, stats_list = await crawler.run(kw_list)

                    for job in jobs:
                        if total_found >= max_jobs:
                            reached_limit = True
                            logger.info(f"[采集] 已达到上限 {max_jobs} 条，停止入库")
                            break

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
                            "company_size": getattr(job, "company_size", ""),
                            "industry": getattr(job, "industry", ""),
                            "education_req": getattr(job, "education_req", ""),
                        }
                        is_new, _ = save_job_to_db(job_dict)
                        if is_new:
                            total_new += 1
                        total_found += 1

                    for stats in stats_list:
                        stats.jobs_new = total_new
                        save_crawl_log(stats.to_log_dict())
                        if stats.errors:
                            for err in stats.errors:
                                if err not in crawl_status["errors"]:
                                    crawl_status["errors"].append(err)

                    crawl_status["jobs_found"] = total_found

            except Exception as e:
                tb = traceback.format_exc()
                logger.error(f"[采集] 平台 {platform_name} 采集异常: {type(e).__name__}: {e}\n{tb}")
                err_msg = str(e) if isinstance(e, RuntimeError) else f"{type(e).__name__}: {e}"
                crawl_status["errors"].append(err_msg)

        crawl_status["progress"] = f"采集完成！新增 {total_new} 条，共 {total_found} 条"

    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"[采集] 采集任务异常: {type(e).__name__}: {e}\n{tb}")
        crawl_status["errors"].append(str(e))
        crawl_status["progress"] = f"采集出错: {type(e).__name__}: {e}"
    finally:
        crawl_status["running"] = False


boss_login_status: dict = {
    "running": False,
    "status": "",
}


@router.post("/boss-login")
def start_boss_login():
    """
    打开可见的 Edge 浏览器让用户手动登录 Boss 直聘，
    登录成功后自动保存 Cookie。
    """
    if boss_login_status["running"]:
        raise HTTPException(409, "Boss 登录窗口已打开")

    boss_login_status["running"] = True
    boss_login_status["status"] = "opening"

    def _boss_login_thread():
        import asyncio as _asyncio
        if sys.platform == "win32":
            _asyncio.set_event_loop_policy(_asyncio.WindowsProactorEventLoopPolicy())
        try:
            _asyncio.run(_do_boss_login())
        except Exception as e:
            logger.error(f"[Boss登录] 异常: {e}")
            boss_login_status["status"] = f"登录失败: {e}"
        finally:
            boss_login_status["running"] = False

    t = threading.Thread(target=_boss_login_thread, daemon=True)
    t.start()
    return {"message": "已打开 Edge 浏览器，请在弹出的窗口中登录 Boss 直聘"}


async def _do_boss_login():
    """打开可见浏览器，等待用户登录 Boss 直聘，成功后保存 Cookie。"""
    import json as _json
    import os
    from pathlib import Path
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            channel="msedge",
            headless=False,
        )
        context = await browser.new_context(
            viewport={"width": 1280, "height": 800},
            locale="zh-CN",
            timezone_id="Asia/Shanghai",
        )

        cookie_path = Path("./data/cookies/boss.json")
        if cookie_path.exists():
            try:
                cookies = _json.loads(cookie_path.read_text(encoding="utf-8"))
                await context.add_cookies(cookies)
            except Exception:
                pass

        page = await context.new_page()
        boss_login_status["status"] = "waiting_login"
        await page.goto("https://www.zhipin.com/web/user/?ka=header-login", wait_until="domcontentloaded")

        logger.info("[Boss登录] 等待用户在浏览器中登录...")

        try:
            for _ in range(300):
                await page.wait_for_timeout(2000)
                current_url = page.url
                cookies = await context.cookies()
                has_token = any(c["name"] in ("wt2", "token", "bst") for c in cookies)
                if has_token or "/web/geek" in current_url:
                    logger.info("[Boss登录] 检测到登录成功！保存 Cookie")
                    boss_login_status["status"] = "saving"
                    cookie_path.parent.mkdir(parents=True, exist_ok=True)
                    cookie_path.write_text(
                        _json.dumps(cookies, ensure_ascii=False, indent=2),
                        encoding="utf-8",
                    )
                    boss_login_status["status"] = "success"
                    logger.info(f"[Boss登录] Cookie 已保存到 {cookie_path}，共 {len(cookies)} 条")
                    await page.wait_for_timeout(3000)
                    break
            else:
                boss_login_status["status"] = "timeout"
                logger.warning("[Boss登录] 等待超时（10分钟），关闭浏览器")
        finally:
            await browser.close()


@router.get("/boss-login-status")
def get_boss_login_status():
    return boss_login_status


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
