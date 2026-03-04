"""
一键采集脚本 - PRD 5.4 流程 1
运行: python -m scripts.crawl

流程：
1. 读取 config.py 配置
2. 启动 Boss/实习僧/企业官网 采集
3. 汇总原始数据
4. 分层结构化处理
5. 去重 + 写入数据库
6. 输出采集报告
"""

import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from loguru import logger
from api.database import init_db
from api.routes.crawl import save_job_to_db, save_crawl_log
from crawlers.config import CRAWL_CONFIG


async def main():
    logger.info("=" * 60)
    logger.info("JobCopilot - 一键采集")
    logger.info("=" * 60)

    init_db()

    total_found = 0
    total_new = 0
    total_errors = []

    platforms_to_crawl = ["boss", "shixiseng", "career_sites"]

    for platform_name in platforms_to_crawl:
        config = CRAWL_CONFIG.get(platform_name)
        if not config:
            continue

        logger.info(f"\n{'='*40}")
        logger.info(f"开始采集平台: {platform_name}")
        logger.info(f"{'='*40}")

        crawler = None
        try:
            if platform_name == "boss":
                from crawlers.boss import BossCrawler
                crawler = BossCrawler(config)
            elif platform_name == "shixiseng":
                from crawlers.shixiseng import ShixisengCrawler
                crawler = ShixisengCrawler(config)
            elif platform_name == "career_sites":
                from crawlers.career_sites import CareerSiteCrawler
                crawler = CareerSiteCrawler(config)
        except ImportError as e:
            logger.error(f"导入爬虫模块失败: {e}")
            continue

        if not crawler:
            continue

        jobs, stats_list = await crawler.run()

        platform_new = 0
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

            try:
                from ai.extractor import extract_enhanced_fields, merge_extracted_fields
                jd_text = job.full_jd_text or job.jd_responsibility or job.jd_requirement
                if jd_text and len(jd_text) >= 20:
                    llm_result = await extract_enhanced_fields(jd_text)
                    if llm_result:
                        job_dict = merge_extracted_fields(job_dict, llm_result)
            except Exception as e:
                logger.warning(f"LLM 增强抽取跳过: {e}")

            is_new, job_id = save_job_to_db(job_dict)
            if is_new:
                platform_new += 1

        total_found += len(jobs)
        total_new += platform_new

        for stats in stats_list:
            stats.jobs_new = platform_new
            log_dict = stats.to_log_dict()
            save_crawl_log(log_dict)
            if stats.errors:
                total_errors.extend(stats.errors)

        logger.info(f"[{platform_name}] 采集完成: 找到 {len(jobs)} 条, 新增 {platform_new} 条")

    logger.info(f"\n{'='*60}")
    logger.info(f"采集报告")
    logger.info(f"{'='*60}")
    logger.info(f"  总找到: {total_found} 条")
    logger.info(f"  新增:   {total_new} 条")
    logger.info(f"  重复:   {total_found - total_new} 条")
    logger.info(f"  错误:   {len(total_errors)} 个")
    if total_errors:
        for err in total_errors[:5]:
            logger.info(f"    - {err}")
    logger.info(f"{'='*60}")


if __name__ == "__main__":
    asyncio.run(main())
