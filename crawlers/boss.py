"""
Boss直聘爬虫 - 按 PRD 4.1 + PRD 9.2 (S1c/S1d) 设计

核心策略：
1. 使用 Playwright 全渲染模式（Boss 页面高度依赖 JS）
2. Cookie 已有则复用，无 Cookie 则跳过（不阻塞服务）
3. 搜索页 URL: https://www.zhipin.com/web/geek/job?query={kw}&city=100010000
4. 列表页 job-card-wrapper 包含基础信息
5. 详情页通过 .job-sec-text 获取 JD 全文

反爬重点：
- __zp_stoken__ 需要 JS 生成，用 Playwright 渲染自动处理
- 反检测：移除 navigator.webdriver 标记
- 频率控制：随机延时 3-8 秒
- Cookie 过期后跳过并提示用户
"""

import asyncio
import random
from datetime import datetime

from loguru import logger

from crawlers.base import CrawlerBase, RawJob, RawJobDetail
from crawlers.config import USER_AGENTS

CITY_CODES = {
    "全国": "100010000",
    "北京": "101010100",
    "上海": "101020100",
    "深圳": "101280600",
    "杭州": "101210100",
    "广州": "101280100",
    "成都": "101270100",
}

# Boss 公司规模 URL 参数映射
SCALE_CODES = {
    "0-20": "301",
    "20-99": "302",
    "100-499": "303",
    "500-999": "304",
    "1000-9999": "305",
    "10000+": "306",
}

# Boss 经验要求 URL 参数映射
EXPERIENCE_CODES = {
    "实习": "108",
    "应届": "102",
    "1年以内": "103",
    "1-3年": "104",
    "3-5年": "105",
    "5-10年": "106",
}


class BossCrawler(CrawlerBase):
    platform = "boss"

    def __init__(self, config: dict):
        super().__init__(config)
        self.cookie_path = config.get("cookie_path", "./data/cookies/boss.json")
        self.detail_fail_count = 0
        self.max_detail_fails = 3

        filters = config.get("filters", {})
        self.publish_days = filters.get("publish_days")
        self.filter_experience = filters.get("experience")
        self.filter_scales = filters.get("company_scale", [])

    def _build_search_url(self, keyword: str, city_code: str, page_num: int) -> str:
        url = (
            f"https://www.zhipin.com/web/geek/job"
            f"?query={keyword}&city={city_code}&page={page_num}"
        )
        if self.filter_experience and self.filter_experience in EXPERIENCE_CODES:
            url += f"&experience={EXPERIENCE_CODES[self.filter_experience]}"
        if self.filter_scales:
            codes = [SCALE_CODES[s] for s in self.filter_scales if s in SCALE_CODES]
            if codes:
                url += f"&scale={','.join(codes)}"
        return url

    async def crawl(self, keyword: str) -> list[RawJobDetail]:
        results = []

        try:
            from playwright.async_api import async_playwright
        except ImportError:
            logger.error("Playwright 未安装")
            return results

        cookies = self.load_cookies()
        if not cookies:
            err_msg = "Boss直聘需要登录，请先点击「登录 Boss」按钮完成登录"
            logger.warning(f"[Boss] {err_msg}")
            self._report_progress(detail=err_msg)
            raise RuntimeError(err_msg)

        async with async_playwright() as p:
            browser = await p.chromium.launch(
                channel="msedge",
                headless=False,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--window-position=-32000,-32000",
                ],
            )
            context = await browser.new_context(
                user_agent=random.choice(USER_AGENTS),
                viewport={"width": 1366, "height": 768},
                locale="zh-CN",
                timezone_id="Asia/Shanghai",
            )

            await context.add_init_script("""
                Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
                Object.defineProperty(navigator, 'plugins', {
                    get: () => [1, 2, 3, 4, 5],
                });
                Object.defineProperty(navigator, 'languages', {
                    get: () => ['zh-CN', 'zh', 'en'],
                });
                window.chrome = { runtime: {} };
            """)

            await context.add_cookies(cookies)
            logger.info("[Boss] 已加载保存的 Cookie")

            page = await context.new_page()
            # 最小化窗口，不干扰用户
            try:
                cdp = await page.context.new_cdp_session(page)
                await cdp.send("Browser.setWindowBounds", {
                    "windowId": (await cdp.send("Browser.getWindowForTarget"))["windowId"],
                    "bounds": {"windowState": "minimized"},
                })
            except Exception:
                pass

            # 拦截 Boss 内部 API 响应，获取明文薪资（Boss 前端用自定义字体加密数字）
            self._api_job_data: list[dict] = []

            async def _on_response(response):
                try:
                    url = response.url
                    if "/wapi/zpgeek/search/joblist" in url and response.status == 200:
                        data = await response.json()
                        job_list = data.get("zpData", {}).get("jobList", [])
                        self._api_job_data = job_list
                        logger.info(f"[Boss] API 拦截到 {len(job_list)} 条岗位数据")
                except Exception:
                    pass

            page.on("response", _on_response)

            try:
                cities = self.config.get("cities", ["全国"])
                for city_name in cities:
                    if self._should_stop or len(results) >= self.max_jobs:
                        break

                    city_code = CITY_CODES.get(city_name, "100010000")

                    for page_num in range(1, self.max_pages + 1):
                        if self._should_stop or len(results) >= self.max_jobs:
                            break

                        logger.info(f"[Boss] 采集 {city_name} - '{keyword}' 第 {page_num} 页")
                        self._report_progress(
                            detail=f"{city_name} 第{page_num}页 - '{keyword}'",
                        )

                        search_url = self._build_search_url(keyword, city_code, page_num)

                        try:
                            await page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
                        except Exception as e:
                            logger.warning(f"[Boss] 页面加载超时: {e}")
                            continue

                        await asyncio.sleep(2)

                        # 检测安全拦截（空白页 / _security_check 跳转）
                        current_url = page.url
                        if "_security_check" in current_url:
                            page_html = await page.content()
                            if len(page_html) < 500:
                                err_msg = "Boss直聘安全拦截（空白页），请重新登录"
                                logger.error(f"[Boss] {err_msg} (URL={current_url})")
                                self._report_progress(detail=err_msg)
                                raise RuntimeError(err_msg)

                        # 检测登录弹窗
                        if await self._check_login_required(page):
                            err_msg = "Boss直聘需要登录，请先点击「登录 Boss」"
                            logger.warning(f"[Boss] {err_msg}")
                            self._report_progress(detail=err_msg)
                            raise RuntimeError(err_msg)

                        # 检测验证码
                        if await self._check_captcha(page):
                            self.on_captcha()
                            logger.warning("[Boss] 检测到验证码，跳过")
                            if self.check_fail_fast():
                                break
                            continue

                        # 等待 Vue SPA 加载岗位数据（骨架屏消失 + 岗位卡片出现）
                        job_card_loaded = False
                        for wait_sel in [".job-card-wrapper", ".job-card-body", "[class*='job-card']"]:
                            try:
                                await page.wait_for_selector(wait_sel, timeout=15000)
                                job_card_loaded = True
                                logger.info(f"[Boss] 岗位卡片已加载 (selector={wait_sel})")
                                break
                            except Exception:
                                continue

                        if not job_card_loaded:
                            # 可能骨架屏卡住（API 被拦截），检查是否有 loading 占位符
                            loading_el = await page.query_selector(".job-rec-loading, .load_placeholder")
                            page_html = await page.content()
                            if loading_el:
                                logger.warning("[Boss] 页面停留在骨架屏加载状态，数据 API 可能被拦截")
                                self.on_parse_error(search_url, page_html)
                                err_msg = "Boss直聘数据加载失败（骨架屏），可能需要重新登录或触发了频率限制"
                                self._report_progress(detail=err_msg)
                                raise RuntimeError(err_msg)
                            else:
                                logger.info("[Boss] 未检测到岗位卡片，也无骨架屏")
                                self.on_parse_error(search_url, page_html)
                                break

                        await asyncio.sleep(1)
                        page_html = await page.content()
                        job_cards = await self._extract_job_cards(page, page_html)

                        if not job_cards:
                            logger.info(f"[Boss] 第 {page_num} 页未找到岗位，停止翻页")
                            self.on_parse_error(search_url, page_html)
                            break

                        logger.info(f"[Boss] 第 {page_num} 页找到 {len(job_cards)} 条岗位")

                        for job_idx, job in enumerate(job_cards):
                            if self._should_stop or len(results) >= self.max_jobs:
                                self._should_stop = True
                                break

                            self._report_progress(
                                detail=f"{city_name} 第{page_num}页 {job_idx+1}/{len(job_cards)} - {job.title}",
                            )
                            await self.random_delay()

                            detail = await self._get_detail(context, job)
                            if detail:
                                results.append(detail)
                                self.detail_fail_count = 0
                                self.on_success()
                            else:
                                self.detail_fail_count += 1
                                if self.detail_fail_count >= self.max_detail_fails:
                                    logger.warning("[Boss] 详情页连续失败，降级入库列表页字段")
                                    results.append(RawJobDetail(
                                        title=job.title,
                                        company=job.company,
                                        city=job.city,
                                        salary=job.salary,
                                        source_url=job.source_url,
                                        platform="boss",
                                        crawl_time=datetime.now().isoformat(),
                                        company_size=job.company_size,
                                        industry=job.industry,
                                        education_req=job.education_req,
                                    ))

                        if self._should_stop:
                            break
                        await self.random_delay()

                # 保存最新 Cookie
                try:
                    final_cookies = await context.cookies()
                    self.save_cookies(final_cookies)
                except Exception:
                    pass

            except RuntimeError:
                raise
            except Exception as e:
                logger.error(f"[Boss] 采集异常: {e}")
            finally:
                await browser.close()

        return results

    async def _check_login_required(self, page) -> bool:
        try:
            url = page.url
            if any(kw in url for kw in ("login", "signin", "/web/user/", "passport")):
                return True

            login_dialog = await page.query_selector(
                ".dialog-login, .sign-form, [class*='login-dialog'], [class*='sign-form']"
            )
            if login_dialog:
                visible = await login_dialog.is_visible()
                if visible:
                    return True

            content = await page.content()
            if "job-card" in content or "search-job-result" in content:
                return False

            body_text = await page.inner_text("body")
            if "登录" in body_text[:300] or "验证码登录" in body_text[:300]:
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

    def _clean_salary(self, raw: str) -> str:
        """清理 Boss 自定义字体加密的薪资文本，移除不可读字符"""
        import re
        if not raw:
            return ""
        cleaned = re.sub(r'[^\w\d\-·/\u4e00-\u9fff]', '', raw)
        if re.search(r'\d', cleaned):
            return cleaned
        return ""

    async def _extract_job_cards(self, page, html: str) -> list[RawJob]:
        jobs: list[RawJob] = []

        # 优先使用 API 拦截数据（薪资是明文，还有公司规模和时间信息）
        api_data = getattr(self, '_api_job_data', [])
        if api_data:
            logger.info(f"[Boss] 使用 API 拦截数据构建岗位列表 ({len(api_data)} 条)")
            skipped_time = 0
            for item in api_data:
                try:
                    # 发布时间后筛选
                    if self.publish_days:
                        last_modify = item.get("lastModifyTime")
                        if last_modify:
                            from datetime import timedelta
                            try:
                                modify_ts = int(last_modify) / 1000 if last_modify > 9999999999 else int(last_modify)
                                modify_dt = datetime.fromtimestamp(modify_ts)
                                cutoff = datetime.now() - timedelta(days=self.publish_days)
                                if modify_dt < cutoff:
                                    skipped_time += 1
                                    continue
                            except (ValueError, TypeError, OSError):
                                pass

                    title = item.get("jobName", "")
                    company = item.get("brandName", "")
                    salary = item.get("salaryDesc", "")
                    city = item.get("cityName", "")
                    company_size = item.get("brandScaleName", "")
                    industry = item.get("brandIndustry", "")
                    education = item.get("jobDegree", "")
                    experience = item.get("jobExperience", "")
                    enc_id = item.get("encryptJobId", "")
                    lid = item.get("lid", "")
                    sec_id = item.get("securityId", "")

                    detail_url = ""
                    if enc_id:
                        detail_url = f"https://www.zhipin.com/job_detail/{enc_id}.html"
                        if lid:
                            detail_url += f"?lid={lid}"
                        if sec_id:
                            detail_url += f"&securityId={sec_id}"

                    if title:
                        jobs.append(RawJob(
                            title=title,
                            company=company,
                            city=city,
                            salary=salary,
                            source_url=detail_url,
                            detail_url=detail_url,
                            platform="boss",
                            company_size=company_size,
                            industry=industry,
                            education_req=education,
                            experience_req=experience,
                        ))
                except Exception as e:
                    logger.debug(f"[Boss] API 数据解析失败: {e}")
            if skipped_time:
                logger.info(f"[Boss] 发布时间筛选过滤掉 {skipped_time} 条")
            self._api_job_data = []
            if jobs:
                return jobs

        # 回退：DOM 解析
        card_selectors = [
            ".job-card-wrapper",
            ".job-card-body",
            ".search-job-result .job-list-box li",
            "li.job-card-wrapper",
            "[class*='job-card']",
        ]

        cards = []
        for sel in card_selectors:
            try:
                found = await page.query_selector_all(sel)
                if found and len(found) > 0:
                    cards = found
                    logger.info(f"[Boss] 选择器 '{sel}' 命中 {len(found)} 个卡片")
                    break
            except Exception:
                continue

        if cards:
            for card in cards:
                try:
                    title = ""
                    for ts in [".job-name", ".job-title", "a span.job-name", "[class*='job-name']"]:
                        el = await card.query_selector(ts)
                        if el:
                            title = (await el.inner_text()).strip()
                            if title:
                                break

                    company = ""
                    for cs in [".company-name a", ".company-name", "[class*='company-name']"]:
                        el = await card.query_selector(cs)
                        if el:
                            company = (await el.inner_text()).strip()
                            if company:
                                break

                    salary = ""
                    for ss in [".salary", ".job-salary", "[class*='salary']"]:
                        el = await card.query_selector(ss)
                        if el:
                            raw_salary = (await el.inner_text()).strip()
                            salary = self._clean_salary(raw_salary)

                    city = ""
                    for cs in [".job-area", ".job-area-wrapper", "[class*='job-area']"]:
                        el = await card.query_selector(cs)
                        if el:
                            city_text = (await el.inner_text()).strip()
                            city = city_text.split("·")[0].strip() if city_text else ""
                            if city:
                                break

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

        if not jobs:
            logger.info("[Boss] DOM 查询无结果，尝试 BeautifulSoup")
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
        if not job.detail_url:
            return None

        detail_page = None
        try:
            detail_page = await context.new_page()
            await detail_page.goto(job.detail_url, wait_until="domcontentloaded", timeout=15000)
            await asyncio.sleep(2)

            if await self._check_captcha(detail_page):
                self.on_captcha()
                logger.warning(f"[Boss] 详情页验证码，跳过: {job.detail_url}")
                return None

            # 等待 JD 内容加载
            for jd_wait in [".job-sec-text", ".job-detail-section", ".job-detail"]:
                try:
                    await detail_page.wait_for_selector(jd_wait, timeout=8000)
                    break
                except Exception:
                    continue

            html = await detail_page.content()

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
                company_size=job.company_size,
                industry=job.industry,
                education_req=job.education_req,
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
