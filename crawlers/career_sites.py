"""
企业官网招聘页爬虫 - 按 PRD 4.1 设计
per-site 适配器架构，每家公司继承 BaseSiteAdapter

MVP 覆盖 5 家头部 AI 公司：字节跳动/阿里巴巴/百度/美团/快手

适配策略：
- per-site 适配器：每家公司写一个适配器，定义 URL 模板、搜索参数、字段选择器
- 通用回退：若适配器失效，回退到全页面文本 → LLM 全量抽取
- 新站点扩展：新增公司只需写一个适配器配置文件
"""

import asyncio
import random
from datetime import datetime
from typing import Optional

from loguru import logger

from crawlers.base import CrawlerBase, BaseSiteAdapter, RawJob, RawJobDetail
from crawlers.config import USER_AGENTS


class BytedanceAdapter(BaseSiteAdapter):
    """字节跳动招聘页适配器"""
    site_name = "字节跳动"
    base_url = "https://jobs.bytedance.com"

    async def list_jobs(self, keyword: str, page: int = 1) -> list[RawJob]:
        jobs = []
        try:
            import requests
            api_url = f"{self.base_url}/api/v1/search/job/posts"
            params = {
                "keyword": keyword,
                "limit": 10,
                "offset": (page - 1) * 10,
            }
            headers = {"User-Agent": random.choice(USER_AGENTS)}
            resp = requests.get(api_url, params=params, headers=headers, timeout=30)

            if resp.status_code == 200:
                data = resp.json()
                for item in data.get("data", {}).get("job_post_list", []):
                    jobs.append(RawJob(
                        title=item.get("title", ""),
                        company="字节跳动",
                        city=item.get("city_name", ""),
                        salary="",
                        source_url=f"{self.base_url}/position/{item.get('id', '')}",
                        detail_url=f"{self.base_url}/position/{item.get('id', '')}",
                        platform="career_site",
                    ))
        except Exception as e:
            logger.warning(f"[字节跳动] 列表页采集失败: {e}")
        return jobs

    async def get_detail(self, job_url: str) -> RawJobDetail:
        try:
            import requests
            headers = {"User-Agent": random.choice(USER_AGENTS)}
            resp = requests.get(job_url, headers=headers, timeout=30)
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(resp.text, "lxml")
            content = soup.select_one(".job-detail, .position-content, main")
            full_text = content.get_text(separator="\n", strip=True) if content else ""

            return RawJobDetail(
                title="",
                company="字节跳动",
                source_url=job_url,
                full_jd_text=full_text,
                raw_html=resp.text,
                platform="career_site",
                crawl_time=datetime.now().isoformat(),
            )
        except Exception as e:
            logger.warning(f"[字节跳动] 详情页采集失败: {e}")
            return RawJobDetail(title="", company="字节跳动", platform="career_site")


class GenericSiteAdapter(BaseSiteAdapter):
    """通用官网适配器 - 使用 Playwright 渲染"""

    def __init__(self, site_config: dict):
        self.site_name = site_config["name"]
        self.base_url = site_config["url"]
        self.search_path = site_config.get("search_path", "")

    async def list_jobs(self, keyword: str, page: int = 1) -> list[RawJob]:
        jobs = []
        try:
            from playwright.async_api import async_playwright

            search_url = f"{self.base_url}{self.search_path.format(kw=keyword)}"

            async with async_playwright() as p:
                browser = await p.chromium.launch(channel="msedge", headless=True)
                page_obj = await browser.new_page(user_agent=random.choice(USER_AGENTS))

                await page_obj.goto(search_url, wait_until="networkidle", timeout=30000)
                await asyncio.sleep(2)

                content = await page_obj.content()
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(content, "lxml")

                links = soup.select("a[href*='job'], a[href*='position'], a[href*='detail']")
                for link in links[:20]:
                    title = link.get_text(strip=True)
                    href = link.get("href", "")
                    if title and len(title) > 2:
                        if not href.startswith("http"):
                            href = f"{self.base_url}{href}"
                        jobs.append(RawJob(
                            title=title,
                            company=self.site_name,
                            source_url=href,
                            detail_url=href,
                            platform="career_site",
                        ))

                await browser.close()

        except Exception as e:
            logger.warning(f"[{self.site_name}] 列表页采集失败: {e}")

        return jobs

    async def get_detail(self, job_url: str) -> RawJobDetail:
        try:
            from playwright.async_api import async_playwright

            async with async_playwright() as p:
                browser = await p.chromium.launch(channel="msedge", headless=True)
                page = await browser.new_page(user_agent=random.choice(USER_AGENTS))

                await page.goto(job_url, wait_until="networkidle", timeout=30000)
                await asyncio.sleep(2)

                content = await page.content()
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(content, "lxml")

                body = soup.select_one("main, .content, .job-detail, article, .detail")
                full_text = body.get_text(separator="\n", strip=True) if body else ""

                await browser.close()

                return RawJobDetail(
                    title="",
                    company=self.site_name,
                    source_url=job_url,
                    full_jd_text=full_text,
                    raw_html=content,
                    platform="career_site",
                    crawl_time=datetime.now().isoformat(),
                )

        except Exception as e:
            logger.warning(f"[{self.site_name}] 详情页采集失败，回退到 LLM 全量抽取: {e}")
            return RawJobDetail(
                title="", company=self.site_name, platform="career_site",
                source_url=job_url,
            )


class CareerSiteCrawler(CrawlerBase):
    """企业官网采集总控"""
    platform = "career_site"

    def __init__(self, config: dict):
        super().__init__(config)
        self.sites = config.get("sites", [])

    async def crawl(self, keyword: str) -> list[RawJobDetail]:
        results = []

        for site_config in self.sites:
            if self._should_stop:
                break

            site_name = site_config["name"]
            logger.info(f"[企业官网] 开始采集 {site_name}，关键词: {keyword}")

            if site_name == "字节跳动":
                adapter = BytedanceAdapter()
            else:
                adapter = GenericSiteAdapter(site_config)

            try:
                for page_num in range(1, self.max_pages + 1):
                    job_list = await adapter.list_jobs(keyword, page_num)
                    if not job_list:
                        break

                    for job in job_list:
                        if self._should_stop:
                            break

                        await self.random_delay()

                        detail = await adapter.get_detail(job.detail_url)
                        if detail:
                            if not detail.title:
                                detail.title = job.title
                            if not detail.city:
                                detail.city = job.city
                            results.append(detail)

                    await self.random_delay()

            except Exception as e:
                logger.error(f"[企业官网] {site_name} 采集异常: {e}")
                continue

        return results
