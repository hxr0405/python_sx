"""
Boss直聘爬虫 - 按 PRD 4.1 + PRD 9.2 (S1c/S1d) 设计
参考开源项目: IcingTomato/BOSS_ZHIPIN-Spider, yoval/BossZhipin, a951273629/boss

核心策略（基于开源项目验证）：
1. 使用 Playwright 全渲染模式（Boss 页面高度依赖 JS）
2. 首次需要手动登录获取 Cookie，后续复用
3. 搜索页 URL: https://www.zhipin.com/web/geek/job?query={kw}&city=100010000
4. 列表页 job-card-wrapper 包含基础信息
5. 详情页通过 .job-sec-text 获取 JD 全文

反爬重点（参考开源项目经验）：
- __zp_stoken__ 需要 JS 生成，用 Playwright 渲染自动处理
- 频率控制：随机延时 3-8 秒（过快会触发滑块验证）
- Cookie 过期后需重新手动登录
- 每次 run 不超过 5 页，避免触发风控
"""

import asyncio
import random
from datetime import datetime

from loguru import logger

from crawlers.base import CrawlerBase, RawJob, RawJobDetail
from crawlers.config import USER_AGENTS

# Boss 城市编码映射
CITY_CODES = {
    "全国": "100010000",
    "北京": "101010100",
    "上海": "101020100",
    "深圳": "101280600",
    "杭州": "101210100",
    "广州": "101280100",
    "成都": "101270100",
}


class BossCrawler(CrawlerBase):
    platform = "boss"

    def __init__(self, config: dict):
        super().__init__(config)
        self.cookie_path = config.get("cookie_path", "./data/cookies/boss.json")
        self.detail_fail_count = 0
        self.max_detail_fails = 3

    async def crawl(self, keyword: str) -> list[RawJobDetail]:
        results = []

        try:
            from playwright.async_api import async_playwright
        except ImportError:
            logger.error("Playwright 未安装，请运行: pip install playwright && playwright install chromium")
            return results

        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=False,  # Boss 需要非无头模式避免检测
            )
            context = await browser.new_context(
                user_agent=random.choice(USER_AGENTS),
                viewport={"width": 1366, "height": 768},
            )

            # 加载已保存的 Cookie
            cookies = self.load_cookies()
            if cookies:
                await context.add_cookies(cookies)
                logger.info("[Boss] 已加载保存的 Cookie")

            page = await context.new_page()

            try:
                cities = self.config.get("cities", ["全国"])
                for city_name in cities:
                    if self._should_stop:
                        break

                    city_code = CITY_CODES.get(city_name, "100010000")

                    for page_num in range(1, self.max_pages + 1):
                        if self._should_stop:
                            break

                        logger.info(f"[Boss] 采集 {city_name} - '{keyword}' 第 {page_num} 页")

                        search_url = (
                            f"https://www.zhipin.com/web/geek/job"
                            f"?query={keyword}&city={city_code}&page={page_num}"
                        )

                        try:
                            await page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
                        except Exception as e:
                            logger.warning(f"[Boss] 页面加载超时: {e}")
                            continue

                        # 等待页面内容渲染
                        await asyncio.sleep(3)

                        # 检测登录状态
                        if await self._check_login_required(page):
                            logger.warning("[Boss] 需要登录，请在浏览器中手动登录...")
                            print("\n" + "=" * 50)
                            print("[Boss] 请在弹出的浏览器中完成登录")
                            print("登录完成后按 Enter 继续...")
                            print("=" * 50)
                            input()
                            cookies = await context.cookies()
                            self.save_cookies(cookies)
                            # 重新加载搜索页
                            await page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
                            await asyncio.sleep(3)

                        # 检测验证码
                        if await self._check_captcha(page):
                            self.on_captcha()
                            if self.check_fail_fast():
                                logger.error("[Boss] 验证码 Fail Fast，退出采集")
                                break
                            print("\n[Boss] 检测到验证码，请在浏览器中手动完成后按 Enter...")
                            input()
                            await asyncio.sleep(2)

                        # 提取岗位卡片
                        page_html = await page.content()
                        job_cards = await self._extract_job_cards(page, page_html)

                        if not job_cards:
                            logger.info(f"[Boss] 第 {page_num} 页未找到岗位，停止翻页")
                            self.on_parse_error(search_url, page_html)
                            break

                        logger.info(f"[Boss] 第 {page_num} 页找到 {len(job_cards)} 条岗位")

                        # 采集详情页
                        for job in job_cards:
                            if self._should_stop:
                                break

                            await self.random_delay()

                            detail = await self._get_detail(context, job)
                            if detail:
                                results.append(detail)
                                self.detail_fail_count = 0
                                self.on_success()
                            else:
                                self.detail_fail_count += 1
                                if self.detail_fail_count >= self.max_detail_fails:
                                    logger.warning("[Boss] 详情页连续失败 3 次，降级入库列表页字段")
                                    results.append(RawJobDetail(
                                        title=job.title,
                                        company=job.company,
                                        city=job.city,
                                        salary=job.salary,
                                        source_url=job.source_url,
                                        platform="boss",
                                        crawl_time=datetime.now().isoformat(),
                                    ))

                        await self.random_delay()

                # 保存最新 Cookie
                final_cookies = await context.cookies()
                self.save_cookies(final_cookies)

            except Exception as e:
                logger.error(f"[Boss] 采集异常: {e}")
            finally:
                await browser.close()

        return results

    async def _check_login_required(self, page) -> bool:
        try:
            # Boss 未登录时会显示登录弹窗或跳转登录页
            url = page.url
            if "login" in url or "signin" in url:
                return True

            login_dialog = await page.query_selector(
                ".dialog-login, .sign-form, [class*='login-dialog']"
            )
            if login_dialog:
                visible = await login_dialog.is_visible()
                if visible:
                    return True

            # 检测页面是否有岗位列表（有的话说明已登录或不需要登录）
            content = await page.content()
            if "job-card" in content or "search-job-result" in content:
                return False

            # 检测是否需要登录才能查看
            body_text = await page.inner_text("body")
            if "登录" in body_text[:200] and "查看" in body_text[:200]:
                return True

            return False
        except Exception:
            return False

    async def _check_captcha(self, page) -> bool:
        try:
            captcha_selectors = [
                ".geetest_panel",
                ".captcha-container",
                "#captcha",
                ".slide-captcha",
                "[class*='verify']",
                ".geetest_holder",
            ]
            for sel in captcha_selectors:
                el = await page.query_selector(sel)
                if el:
                    visible = await el.is_visible()
                    if visible:
                        return True
            return False
        except Exception:
            return False

    async def _extract_job_cards(self, page, html: str) -> list[RawJob]:
        """
        从列表页提取岗位卡片
        参考 Boss 页面实际 DOM 结构
        """
        jobs: list[RawJob] = []

        # 策略 1: 通过 Playwright 查询 DOM
        card_selectors = [
            ".job-card-wrapper",
            ".job-card-body",
            ".search-job-result .job-list-box li",
            "li.job-card-wrapper",
            "[class*='job-card']",
        ]

        cards = []
        used_selector = ""
        for sel in card_selectors:
            try:
                found = await page.query_selector_all(sel)
                if found and len(found) > 0:
                    cards = found
                    used_selector = sel
                    logger.info(f"[Boss] 选择器 '{sel}' 命中 {len(found)} 个卡片")
                    break
            except Exception:
                continue

        if cards:
            for card in cards:
                try:
                    # 标题
                    title = ""
                    for ts in [".job-name", ".job-title", "a span.job-name", "[class*='job-name']"]:
                        el = await card.query_selector(ts)
                        if el:
                            title = (await el.inner_text()).strip()
                            if title:
                                break

                    # 公司
                    company = ""
                    for cs in [".company-name a", ".company-name", "[class*='company-name']"]:
                        el = await card.query_selector(cs)
                        if el:
                            company = (await el.inner_text()).strip()
                            if company:
                                break

                    # 薪资
                    salary = ""
                    for ss in [".salary", ".job-salary", "[class*='salary']"]:
                        el = await card.query_selector(ss)
                        if el:
                            salary = (await el.inner_text()).strip()
                            if salary:
                                break

                    # 城市
                    city = ""
                    for cs in [".job-area", ".job-area-wrapper", "[class*='job-area']"]:
                        el = await card.query_selector(cs)
                        if el:
                            city_text = (await el.inner_text()).strip()
                            city = city_text.split("·")[0].strip() if city_text else ""
                            if city:
                                break

                    # 链接
                    href = ""
                    for ls in ["a", ".job-card-left a", "a[href*='/job_detail']"]:
                        el = await card.query_selector(ls)
                        if el:
                            href = await el.get_attribute("href")
                            if href and "/job_detail" in href:
                                break
                            href = ""

                    if not href:
                        link_el = await card.query_selector("a[href]")
                        if link_el:
                            href = await link_el.get_attribute("href") or ""

                    source_url = href
                    if href and not href.startswith("http"):
                        source_url = f"https://www.zhipin.com{href}"

                    if title:
                        jobs.append(RawJob(
                            title=title,
                            company=company,
                            city=city,
                            salary=salary,
                            source_url=source_url,
                            detail_url=source_url,
                            platform="boss",
                        ))

                except Exception as e:
                    logger.debug(f"[Boss] 解析卡片失败: {e}")
                    continue

        # 策略 2: BeautifulSoup 回退
        if not jobs:
            logger.info("[Boss] Playwright DOM 查询无结果，尝试 BeautifulSoup")
            try:
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(html, "lxml")

                for a_tag in soup.find_all("a", href=True):
                    href = a_tag.get("href", "")
                    if "/job_detail/" in href:
                        text = a_tag.get_text(strip=True)
                        if text and len(text) > 2:
                            full_url = href if href.startswith("http") else f"https://www.zhipin.com{href}"
                            if full_url not in [j.source_url for j in jobs]:
                                jobs.append(RawJob(
                                    title=text,
                                    company="",
                                    source_url=full_url,
                                    detail_url=full_url,
                                    platform="boss",
                                ))
            except Exception as e:
                logger.warning(f"[Boss] BeautifulSoup 回退失败: {e}")

        return jobs

    async def _get_detail(self, context, job: RawJob) -> RawJobDetail | None:
        """采集详情页"""
        if not job.detail_url:
            return None

        detail_page = None
        try:
            detail_page = await context.new_page()
            await detail_page.goto(job.detail_url, wait_until="domcontentloaded", timeout=20000)
            await asyncio.sleep(2)

            # 验证码检测
            if await self._check_captcha(detail_page):
                self.on_captcha()
                if self.check_fail_fast():
                    return None
                print("[Boss] 详情页验证码，请手动完成后按 Enter...")
                input()
                await asyncio.sleep(1)

            html = await detail_page.content()

            # 提取 JD 文本 - 多重选择器
            jd_text = ""
            for sel in [".job-sec-text", ".job-detail-section .text",
                        ".job-detail .text", ".job-detail-body",
                        ".detail-content", ".job-box .text"]:
                try:
                    el = await detail_page.query_selector(sel)
                    if el:
                        jd_text = (await el.inner_text()).strip()
                        if jd_text and len(jd_text) > 20:
                            break
                except Exception:
                    continue

            if not jd_text:
                try:
                    body_text = await detail_page.inner_text("body")
                    jd_text = body_text[:3000]
                except Exception:
                    pass

            # 尝试获取更精确的标题/公司/城市/薪资
            title = job.title
            company = job.company
            city = job.city
            salary = job.salary

            for sel in [".name h1", ".job-banner .name", "h1"]:
                try:
                    el = await detail_page.query_selector(sel)
                    if el:
                        t = (await el.inner_text()).strip()
                        if t:
                            title = t
                            break
                except Exception:
                    continue

            if not company:
                for sel in [".company-info a", ".company-name", ".sider-company .name"]:
                    try:
                        el = await detail_page.query_selector(sel)
                        if el:
                            company = (await el.inner_text()).strip()
                            if company:
                                break
                    except Exception:
                        continue

            jd_parts = self._split_jd(jd_text)

            return RawJobDetail(
                title=title,
                company=company,
                city=city,
                salary=salary,
                source_url=job.source_url,
                jd_responsibility=jd_parts.get("responsibility", ""),
                jd_requirement=jd_parts.get("requirement", ""),
                full_jd_text=jd_text,
                raw_html=html,
                platform="boss",
                crawl_time=datetime.now().isoformat(),
            )

        except Exception as e:
            logger.warning(f"[Boss] 详情页采集失败 {job.detail_url}: {e}")
            self.on_http_error(0, job.detail_url)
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
