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


def chat_with_context(message: str, job_summaries: list[dict], history: list[dict]) -> str:
    """
    AI 对话助手 - 基于岗位数据上下文的智能问答
    """
    job_context = ""
    if job_summaries:
        lines = []
        for j in job_summaries[:20]:
            line = f"- {j.get('title','')} @ {j.get('company','')} | {j.get('city','')} | {j.get('salary','未知')} | 方向:{j.get('job_direction','未分类')} | 状态:{j.get('apply_status','new')}"
            if j.get("skill_tags"):
                tags = j["skill_tags"] if isinstance(j["skill_tags"], list) else []
                if tags:
                    line += f" | 技能:{','.join(tags[:5])}"
            lines.append(line)
        job_context = "\n".join(lines)

    system_prompt = f"""你是 JobCopilot 智能求职助手。用户正在找 AI 产品方向的实习/工作。
你可以帮助用户分析岗位、对比不同岗位、给出投递建议、生成面试准备要点等。

当前用户的岗位数据（共 {len(job_summaries)} 条）：
{job_context if job_context else "暂无岗位数据"}

请基于以上数据回答用户问题。回答要简洁、有见地、实用。如果数据不足以回答，坦诚说明。"""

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
            max_tokens=1500,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.error(f"[AI] 对话调用失败: {e}")
        raise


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
