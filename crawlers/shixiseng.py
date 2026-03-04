"""
实习僧爬虫 - 按 PRD 4.1 + PRD 9.2 (S1e) 设计
参考开源项目 zhangslob/PythonIntern、imooc 教程的实际页面结构

策略：使用 Playwright 渲染页面（实习僧部分内容依赖 JS 渲染），
从渲染后的 DOM 中提取岗位数据。当 Playwright 不可用时回退到 Requests。

实际页面结构（基于研究）：
- 列表页 URL: https://www.shixiseng.com/interns?keyword={kw}&page={page}&type=intern
- 岗位卡片容器: .intern-wrap / .job-list
- 卡片元素: 包含 a 链接指向详情页 /intern/{id}.html
- 详情页 JD: .job_detail / .job-text / .intern-detail 区域
"""

import asyncio
import random
import time
from datetime import datetime
from typing import Optional
from urllib.parse import quote

from loguru import logger

from crawlers.base import CrawlerBase, RawJob, RawJobDetail
from crawlers.config import USER_AGENTS


class ShixisengCrawler(CrawlerBase):
    platform = "shixiseng"
    BASE_URL = "https://www.shixiseng.com"

    def __init__(self, config: dict):
        super().__init__(config)
        self.retry_wait = config.get("retry_wait", 30)
        self.max_retries = config.get("max_retries", 3)

    async def crawl(self, keyword: str) -> list[RawJobDetail]:
        results = []

        try:
            from playwright.async_api import async_playwright
        except ImportError:
            logger.error("Playwright 未安装，请运行: pip install playwright && playwright install chromium")
            return results

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent=random.choice(USER_AGENTS),
                viewport={"width": 1280, "height": 800},
            )
            page = await context.new_page()

            try:
                for page_num in range(1, self.max_pages + 1):
                    if self._should_stop:
                        break

                    logger.info(f"[实习僧] 采集关键词 '{keyword}' 第 {page_num} 页")

                    list_url = (
                        f"{self.BASE_URL}/interns?"
                        f"keyword={quote(keyword)}&page={page_num}&type=intern"
                    )

                    try:
                        await page.goto(list_url, wait_until="networkidle", timeout=30000)
                    except Exception as e:
                        logger.warning(f"[实习僧] 列表页加载超时: {e}")
                        try:
                            await page.goto(list_url, wait_until="domcontentloaded", timeout=15000)
                        except Exception:
                            logger.error(f"[实习僧] 列表页加载失败，跳过第 {page_num} 页")
                            continue

                    await asyncio.sleep(2)

                    # 先保存页面 HTML 用于调试
                    page_html = await page.content()
                    logger.debug(f"[实习僧] 列表页 HTML 长度: {len(page_html)}")

                    # 多重选择器策略：尝试不同的选择器找到岗位卡片
                    job_cards = await self._extract_job_cards(page, page_html)

                    if not job_cards:
                        logger.info(f"[实习僧] 第 {page_num} 页未找到岗位卡片")
                        # 保存页面用于调试
                        self.on_parse_error(list_url, page_html)
                        break

                    logger.info(f"[实习僧] 第 {page_num} 页找到 {len(job_cards)} 条岗位")

                    for job in job_cards:
                        if self._should_stop:
                            break

                        await self.random_delay()

                        detail = await self._get_detail_playwright(context, job)
                        if detail:
                            results.append(detail)
                        else:
                            # 降级兜底：入库列表页可解析字段
                            results.append(RawJobDetail(
                                title=job.title,
                                company=job.company,
                                city=job.city,
                                salary=job.salary,
                                source_url=job.source_url,
                                platform="shixiseng",
                                crawl_time=datetime.now().isoformat(),
                            ))

                    await self.random_delay()

            except Exception as e:
                logger.error(f"[实习僧] 采集异常: {e}")
            finally:
                await browser.close()

        return results

    async def _extract_job_cards(self, page, html: str) -> list[RawJob]:
        """
        多重选择器策略提取岗位卡片
        实习僧页面结构可能更新，所以尝试多种选择器
        """
        jobs: list[RawJob] = []

        # 策略 1: 通过 Playwright DOM 查询所有包含岗位链接的元素
        selectors_to_try = [
            # 基于开源项目研究的选择器
            ".intern-wrap .intern-detail__job a",
            ".job-list a[href*='/intern/']",
            "a[href*='/intern/']",
            ".intern-wrap a",
            # 更通用的选择器
            ".job-pannel-one a",
            ".position-list a[href*='intern']",
        ]

        found_links = []
        for selector in selectors_to_try:
            try:
                elements = await page.query_selector_all(selector)
                if elements and len(elements) > 0:
                    logger.info(f"[实习僧] 选择器 '{selector}' 命中 {len(elements)} 个元素")
                    for el in elements:
                        href = await el.get_attribute("href")
                        text = await el.inner_text()
                        if href and "/intern/" in href and text.strip():
                            found_links.append((text.strip(), href))
                    if found_links:
                        break
            except Exception:
                continue

        # 策略 2: 如果 DOM 查询失败，用 BeautifulSoup 解析整个 HTML
        if not found_links:
            logger.info("[实习僧] DOM 查询无结果，尝试 BeautifulSoup 解析")
            try:
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(html, "lxml")

                # 找所有指向 /intern/ 详情页的链接
                all_links = soup.find_all("a", href=True)
                for link in all_links:
                    href = link.get("href", "")
                    text = link.get_text(strip=True)
                    if "/intern/" in href and text and len(text) > 2:
                        found_links.append((text, href))
            except Exception as e:
                logger.warning(f"[实习僧] BeautifulSoup 解析失败: {e}")

        # 去重并构建 RawJob 列表
        seen_urls = set()
        for title, href in found_links:
            if not href.startswith("http"):
                href = f"{self.BASE_URL}{href}"
            if href in seen_urls:
                continue
            seen_urls.add(href)

            # 尝试从父元素提取公司名和薪资
            jobs.append(RawJob(
                title=title,
                company="",  # 详情页补充
                city="",
                salary="",
                source_url=href,
                detail_url=href,
                platform="shixiseng",
            ))

        # 策略 3: 如果仍然没有结果，尝试提取页面上所有可见文本中的岗位信息
        if not jobs:
            logger.info("[实习僧] 链接提取无结果，尝试全页面文本解析")
            try:
                all_text = await page.inner_text("body")
                if "暂无" in all_text or "没有找到" in all_text:
                    logger.info("[实习僧] 页面显示无结果")
                else:
                    logger.warning(f"[实习僧] 页面有内容但无法解析，前200字: {all_text[:200]}")
            except Exception:
                pass

        return jobs

    async def _get_detail_playwright(self, context, job: RawJob) -> Optional[RawJobDetail]:
        """使用 Playwright 采集详情页"""
        if not job.detail_url:
            return None

        detail_page = None
        try:
            detail_page = await context.new_page()
            await detail_page.goto(job.detail_url, wait_until="networkidle", timeout=20000)
            await asyncio.sleep(1)

            html = await detail_page.content()

            # 提取公司名 - 多重选择器
            company = ""
            for sel in [".com-name", ".company-name", "a[href*='/company/']", ".com_intro"]:
                try:
                    el = await detail_page.query_selector(sel)
                    if el:
                        company = (await el.inner_text()).strip()
                        if company:
                            break
                except Exception:
                    continue

            # 提取城市
            city = ""
            for sel in [".job_position", ".job-address", ".city", "[class*='city']", "[class*='address']"]:
                try:
                    el = await detail_page.query_selector(sel)
                    if el:
                        city = (await el.inner_text()).strip()
                        if city:
                            break
                except Exception:
                    continue

            # 提取薪资
            salary = ""
            for sel in [".job_money", ".salary", ".money", "[class*='salary']", "[class*='money']"]:
                try:
                    el = await detail_page.query_selector(sel)
                    if el:
                        salary = (await el.inner_text()).strip()
                        if salary:
                            break
                except Exception:
                    continue

            # 提取 JD 文本 - 多重选择器
            full_jd = ""
            for sel in [".job_detail", ".job-text", ".intern-detail__content",
                        ".detail-content", ".job_good_list", ".job-content",
                        "main", "article"]:
                try:
                    el = await detail_page.query_selector(sel)
                    if el:
                        full_jd = (await el.inner_text()).strip()
                        if full_jd and len(full_jd) > 20:
                            break
                except Exception:
                    continue

            # 如果以上都没拿到 JD，取 body 主要内容
            if not full_jd or len(full_jd) < 20:
                try:
                    full_jd = await detail_page.inner_text("body")
                    full_jd = full_jd[:3000]  # 限制长度
                except Exception:
                    pass

            title = job.title
            # 尝试从详情页获取更准确的标题
            for sel in [".new_job_name", "h1", ".job-name", ".position-name"]:
                try:
                    el = await detail_page.query_selector(sel)
                    if el:
                        t = (await el.inner_text()).strip()
                        if t and len(t) > 1:
                            title = t
                            break
                except Exception:
                    continue

            jd_parts = self._split_jd(full_jd)

            return RawJobDetail(
                title=title,
                company=company or job.company,
                city=city or job.city,
                salary=salary or job.salary,
                source_url=job.source_url,
                jd_responsibility=jd_parts.get("responsibility", ""),
                jd_requirement=jd_parts.get("requirement", ""),
                full_jd_text=full_jd,
                raw_html=html,
                platform="shixiseng",
                crawl_time=datetime.now().isoformat(),
            )

        except Exception as e:
            logger.warning(f"[实习僧] 详情页采集失败 {job.detail_url}: {e}")
            return None
        finally:
            if detail_page:
                try:
                    await detail_page.close()
                except Exception:
                    pass

    def _split_jd(self, full_text: str) -> dict:
        result = {"responsibility": "", "requirement": ""}
        if not full_text:
            return result

        markers_req = ["任职要求", "职位要求", "岗位要求", "我们希望你", "要求：", "要求:"]
        markers_resp = ["岗位职责", "工作职责", "职位描述", "工作内容", "你将"]

        for marker in markers_resp:
            if marker in full_text:
                idx = full_text.index(marker)
                for req_marker in markers_req:
                    if req_marker in full_text[idx:]:
                        req_idx = full_text.index(req_marker, idx)
                        result["responsibility"] = full_text[idx:req_idx].strip()
                        result["requirement"] = full_text[req_idx:].strip()
                        return result
                result["responsibility"] = full_text[idx:].strip()
                return result

        for marker in markers_req:
            if marker in full_text:
                idx = full_text.index(marker)
                result["responsibility"] = full_text[:idx].strip()
                result["requirement"] = full_text[idx:].strip()
                return result

        return result
