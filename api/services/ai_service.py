"""
AI 服务层 - 基于通义千问 API（OpenAI 兼容格式）
功能：JD 结构化抽取、AI 对话、市场洞察
"""

import json
import logging
from typing import Optional
from openai import OpenAI

logger = logging.getLogger(__name__)

QWEN_API_KEY = "sk-55c7f3bb8a784ecdbd19ea4809d9f5fc"
QWEN_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
DEFAULT_MODEL = "qwen-turbo"

_client: Optional[OpenAI] = None


def get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=QWEN_API_KEY, base_url=QWEN_BASE_URL)
    return _client


def analyze_jd(jd_text: str, title: str = "", company: str = "") -> dict:
    """
    用 LLM 结构化抽取 JD 信息。
    返回: { skill_tags, job_direction, experience_req, bonus_items, confidence }
    """
    if not jd_text or len(jd_text.strip()) < 20:
        return {}

    system_prompt = """你是一个专业的岗位分析助手。请根据 JD 原文抽取以下结构化字段，以 JSON 格式返回：

{
  "skill_tags": ["技能1", "技能2", ...],      // 提取 JD 中提到的关键技能/工具/能力（5-10个）
  "job_direction": "分类",                     // 从以下选一个：llm_product(大模型产品), ai_app(AI应用产品), data_product(数据产品), ai_strategy(AI策略), other(其他)
  "experience_req": "经验要求描述",             // 如"实习"、"应届"、"1-3年"等
  "bonus_items": "加分项描述",                  // JD 中提到的加分项/优先条件，没有则为空字符串
  "confidence": "置信度"                        // high(JD信息完整清晰) / medium(信息一般) / low(信息模糊或太短)
}

注意：
- skill_tags 只提取具体的技能/工具/方法论，不要提取软性素质（如"沟通能力"）
- job_direction 重点看岗位是否涉及大模型/AI/数据方面
- 只返回 JSON，不要其他文字"""

    user_prompt = f"岗位名称：{title}\n公司：{company}\n\nJD 原文：\n{jd_text[:3000]}"

    try:
        client = get_client()
        response = client.chat.completions.create(
            model=DEFAULT_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.1,
            max_tokens=800,
        )
        content = response.choices[0].message.content.strip()
        if content.startswith("```"):
            content = content.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
        result = json.loads(content)
        valid_dirs = {"llm_product", "ai_app", "data_product", "ai_strategy", "other"}
        if result.get("job_direction") not in valid_dirs:
            result["job_direction"] = "other"
        valid_conf = {"high", "medium", "low"}
        if result.get("confidence") not in valid_conf:
            result["confidence"] = "medium"
        if not isinstance(result.get("skill_tags"), list):
            result["skill_tags"] = []
        return result
    except json.JSONDecodeError as e:
        logger.warning(f"[AI] JD 分析 JSON 解析失败: {e}")
        return {}
    except Exception as e:
        logger.error(f"[AI] JD 分析调用失败: {e}")
        raise


JD_DECODE_SYSTEM_PROMPT = """你是一位资深互联网HR内部人士 + 求职导师，专门帮实习生"翻译"岗位JD里的行业黑话，识别岗位的真实含义和潜在风险。

你的分析必须犀利、真实、有干货，像小红书上最火的"JD避坑帖"那样说人话。不要说空话套话。

请严格按照以下结构输出分析（使用 Markdown 格式）：

---

## 🏢 第一层：这个岗位的"底色"

分析岗位所在的**部门/团队**、**业务方向**和**核心程度**：

- **猜测所在部门**：根据职责关键词判断（如"用户增长"→增长团队、"数据报表"→BI团队、"竞品调研"→战略/市场部）
- **业务核心度**：这个岗位对公司来说是核心业务（💰赚钱的）、支撑性业务（⚙️服务核心的）、还是边缘/探索性业务（🧪试水的）？
- **团队成熟度**：从JD措辞判断团队是成熟稳定的、还是新组建的、还是一人多岗的"草台班子"

---

## 🔍 第二层：逐句黑话翻译

把 JD 中每一条关键描述翻译成大白话。格式：

> **原文**："协助团队完成日常运营工作"
> **翻译**：打杂，什么活都干，没有固定职责
> **信号**：🔴 警惕

每条用以下信号标记：
- 🟢 **正面信号**：有实际产出、能学到东西、有成长空间
- 🟡 **中性/模糊**：看团队具体安排，可能好可能差
- 🔴 **警惕信号**：大概率打杂、加班多、成长性差

常见黑话翻译知识库（你应该熟练运用但不限于此）：
- "抗压能力强" → 加班多、节奏快、压力大
- "弹性工作制" → 不定时加班，没有明确下班时间
- "扁平化管理" → 没有成熟的管理体系，老板直接指挥
- "有创业精神/Ownership" → 一个人干多个人的活
- "协助/配合完成..." → 打杂，没有主导权
- "工作内容多元/丰富" → 什么都要做，职责不清晰
- "快速成长的团队" → 团队新、不成熟、流程混乱
- "独立工作能力" → 没人带你，自生自灭
- "能接受高强度工作" → 996 或更多
- "参与项目全流程" → 可能只是旁观跑腿
- "数据敏感度高" → 大量拉数据、做表格
- "沟通协调能力" → 对接多方，可能被多头管理
- "负责日常运营" → 重复性工作为主
- "灵活应对需求" → 随时被插活

---

## 📊 第三层：成长性评估

给出以下量化判断：

- **🎯 打杂指数**：X/10（1=几乎不打杂，纯核心工作；10=纯打杂）
- **📈 成长价值**：X/10（1=学不到东西；10=简历闪光点）
- **⏰ 加班风险**：X/10（1=正常下班；10=996常态）
- **🎓 转正可能**：高/中/低/未知

然后用 1-2 段话说明：
- 能积累什么技能/经验？这些经验写在简历上含金量如何？
- 对未来找全职工作是否有帮助？帮助在哪？

---

## 💡 第四层：面试验证清单

列出 4-5 个面试时可以问的问题，帮助验证JD中的模糊信息：
- 这些问题要**聪明但不冒犯**，既能挖到真相又不让面试官反感
- 每个问题后面注明"想验证什么"

---

## ✅ 最终结论

用一句话总结：这个岗位 **值得投 / 谨慎投 / 建议跳过**，理由是什么。

---

注意事项：
- 分析要具体，结合JD原文，不要泛泛而谈
- 如果JD写得很模糊，这本身就是一个🔴信号，要指出来
- 如果是知名大厂，适当考虑品牌背书价值
- 语气要真诚直接，像一个有经验的学长学姐在私下给你说实话"""


def decode_jd_stream(job_data: dict):
    """JD 黑话翻译 - 流式输出"""
    jd = job_data.get("jd_responsibility") or ""
    req = job_data.get("jd_requirement") or ""
    full_jd = job_data.get("full_jd_text") or ""
    jd_text = ""
    if jd:
        jd_text += f"【岗位职责】\n{jd}\n\n"
    if req:
        jd_text += f"【任职要求】\n{req}\n\n"
    if not jd_text.strip() and full_jd:
        jd_text = full_jd[:3000]

    if not jd_text.strip():
        yield "这个岗位没有详细的 JD 文本，无法进行黑话翻译分析。建议点击原始链接查看完整 JD 后再分析。"
        return

    user_prompt = (
        f"请帮我翻译分析以下岗位的 JD：\n\n"
        f"**岗位**：{job_data.get('title', '未知')}\n"
        f"**公司**：{job_data.get('company', '未知')}\n"
        f"**城市**：{job_data.get('city', '未知')}\n"
        f"**薪资**：{job_data.get('salary', '未知')}\n"
        f"**公司规模**：{job_data.get('company_size', '未知')}\n"
        f"**行业**：{job_data.get('industry', '未知')}\n\n"
        f"JD 原文：\n{jd_text[:3000]}"
    )

    client = get_client()
    response = client.chat.completions.create(
        model="qwen-plus",
        messages=[
            {"role": "system", "content": JD_DECODE_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.6,
        max_tokens=3000,
        stream=True,
    )
    for chunk in response:
        delta = chunk.choices[0].delta
        if delta.content:
            yield delta.content


def _build_job_line(j: dict) -> str:
    parts = [f"- **{j.get('title','')}** @ {j.get('company','')}"]
    if j.get("city"):
        parts.append(j["city"])
    if j.get("salary"):
        parts.append(j["salary"])
    if j.get("company_size"):
        parts.append(j["company_size"])
    if j.get("industry"):
        parts.append(j["industry"])
    tags = j.get("skill_tags")
    if isinstance(tags, list) and tags:
        parts.append(f"技能:{','.join(tags[:5])}")
    return " | ".join(parts)


def _build_system_prompt(
    job_summaries: list[dict],
    current_job: Optional[dict] = None,
) -> str:
    sections = []
    sections.append(
        "你是 **JobCopilot** 智能求职助手，专为 AI/产品方向求职者设计。\n"
        "你擅长：岗位深度分析、多岗位对比、面试题预测、求职信撰写、技能差距分析、投递策略建议。\n\n"
        "回答规则：\n"
        "- 使用 Markdown 格式（加粗、列表、标题等）让内容清晰易读\n"
        "- 给出具体、可执行的建议，不要泛泛而谈\n"
        "- 如果涉及具体岗位，引用岗位名称和公司\n"
        "- 适度使用 emoji 让内容更生动"
    )

    if current_job:
        jd = current_job.get("jd_responsibility") or current_job.get("full_jd_text") or ""
        req = current_job.get("jd_requirement") or ""
        sections.append(
            f"\n---\n**用户当前正在查看的岗位：**\n"
            f"- 职位：{current_job.get('title','')}\n"
            f"- 公司：{current_job.get('company','')}\n"
            f"- 城市：{current_job.get('city','')}\n"
            f"- 薪资：{current_job.get('salary','未知')}\n"
            f"- 规模：{current_job.get('company_size','未知')}\n"
            f"- 行业：{current_job.get('industry','未知')}\n"
            f"- 学历：{current_job.get('education_req','未知')}\n"
            f"- 岗位职责：\n{jd[:1500]}\n"
            f"- 任职要求：\n{req[:1000]}"
        )

    if job_summaries:
        lines = [_build_job_line(j) for j in job_summaries[:30]]
        sections.append(f"\n---\n**用户的岗位库（共 {len(job_summaries)} 条，展示前 {len(lines)} 条）：**\n" + "\n".join(lines))

    return "\n".join(sections)


def chat_with_context(
    message: str,
    job_summaries: list[dict],
    history: list[dict],
    current_job: Optional[dict] = None,
) -> str:
    system_prompt = _build_system_prompt(job_summaries, current_job)

    messages = [{"role": "system", "content": system_prompt}]
    for h in history[-10:]:
        if h.get("role") in ("user", "assistant"):
            messages.append({"role": h["role"], "content": h["content"]})
    messages.append({"role": "user", "content": message})

    try:
        client = get_client()
        response = client.chat.completions.create(
            model=DEFAULT_MODEL,
            messages=messages,
            temperature=0.7,
            max_tokens=2000,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.error(f"[AI] 对话调用失败: {e}")
        raise


def chat_stream(
    message: str,
    job_summaries: list[dict],
    history: list[dict],
    current_job: Optional[dict] = None,
):
    """流式对话 - 返回 generator，逐 token 输出"""
    system_prompt = _build_system_prompt(job_summaries, current_job)

    messages = [{"role": "system", "content": system_prompt}]
    for h in history[-10:]:
        if h.get("role") in ("user", "assistant"):
            messages.append({"role": h["role"], "content": h["content"]})
    messages.append({"role": "user", "content": message})

    client = get_client()
    response = client.chat.completions.create(
        model=DEFAULT_MODEL,
        messages=messages,
        temperature=0.7,
        max_tokens=2000,
        stream=True,
    )
    for chunk in response:
        delta = chunk.choices[0].delta
        if delta.content:
            yield delta.content


def generate_market_insight(stats: dict) -> list[str]:
    """
    基于统计数据生成市场洞察文字报告
    """
    system_prompt = """你是一个专业的求职市场分析师。请根据提供的岗位数据统计信息，生成 3-5 条简洁的市场洞察。
每条洞察应该包含：观察到的趋势/现象 + 对求职者的具体建议。
直接返回洞察内容，每条之间用换行分隔，不要编号。"""

    stats_text = json.dumps(stats, ensure_ascii=False, indent=2)
    user_prompt = f"以下是当前采集到的岗位数据统计：\n\n{stats_text}\n\n请基于以上数据生成市场洞察分析。"

    try:
        client = get_client()
        response = client.chat.completions.create(
            model=DEFAULT_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.7,
            max_tokens=1500,
        )
        content = response.choices[0].message.content.strip()
        insights = [p.strip() for p in content.split("\n\n") if p.strip()]
        if len(insights) <= 1:
            insights = [p.strip() for p in content.split("\n") if p.strip()]
        return insights
    except Exception as e:
        logger.error(f"[AI] 市场洞察生成失败: {e}")
        raise
