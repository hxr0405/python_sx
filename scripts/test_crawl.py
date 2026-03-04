"""
快速测试脚本 - 验证爬虫是否能采集到数据
只采集 1 页，打印结果用于调试
"""

import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from loguru import logger


async def test_shixiseng():
    """测试实习僧爬虫"""
    logger.info("=" * 50)
    logger.info("测试实习僧爬虫")
    logger.info("=" * 50)

    from crawlers.shixiseng import ShixisengCrawler

    config = {
        "keywords": ["AI产品"],
        "max_pages": 1,
        "delay_range": (2, 4),
        "retry_wait": 10,
        "max_retries": 2,
    }

    crawler = ShixisengCrawler(config)
    jobs, stats = await crawler.run(["AI产品"])

    logger.info(f"\n采集结果: {len(jobs)} 条")
    for i, job in enumerate(jobs[:5]):
        logger.info(f"  [{i+1}] {job.title} @ {job.company} | {job.city} | {job.salary}")
        logger.info(f"       URL: {job.source_url}")
        logger.info(f"       JD长度: {len(job.full_jd_text or '')} 字")

    return len(jobs)


async def test_boss():
    """测试 Boss 直聘爬虫（需要登录）"""
    logger.info("=" * 50)
    logger.info("测试 Boss 直聘爬虫")
    logger.info("=" * 50)

    from crawlers.boss import BossCrawler

    config = {
        "keywords": ["AI产品经理"],
        "cities": ["北京"],
        "max_pages": 1,
        "delay_range": (3, 6),
        "cookie_path": "./data/cookies/boss.json",
        "fail_fast_captcha": 2,
        "fail_fast_http_error": 5,
    }

    crawler = BossCrawler(config)
    jobs, stats = await crawler.run(["AI产品经理"])

    logger.info(f"\n采集结果: {len(jobs)} 条")
    for i, job in enumerate(jobs[:5]):
        logger.info(f"  [{i+1}] {job.title} @ {job.company} | {job.city} | {job.salary}")
        logger.info(f"       URL: {job.source_url}")
        logger.info(f"       JD长度: {len(job.full_jd_text or '')} 字")

    return len(jobs)


async def main():
    platform = sys.argv[1] if len(sys.argv) > 1 else "shixiseng"

    if platform == "shixiseng":
        count = await test_shixiseng()
    elif platform == "boss":
        count = await test_boss()
    elif platform == "all":
        count = await test_shixiseng()
        count += await test_boss()
    else:
        logger.error(f"未知平台: {platform}")
        logger.info("用法: python scripts/test_crawl.py [shixiseng|boss|all]")
        return

    logger.info(f"\n总计采集: {count} 条")


if __name__ == "__main__":
    asyncio.run(main())
