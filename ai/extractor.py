"""
LLM 结构化抽取模块 - 按 PRD 4.2 设计
分两层处理：
  第一层：爬虫直提（准确率高、零成本）
  第二层：LLM 增强抽取（高阶字段：技能标签、岗位方向、经验要求、加分项）
"""

import json
import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from loguru import logger

load_dotenv()

PROMPTS_DIR = Path(__file__).parent / "prompts"


def load_prompt(name: str) -> str:
    path = PROMPTS_DIR / f"{name}.txt"
    return path.read_text(encoding="utf-8")


def get_skill_tags_text() -> str:
    from crawlers.config import SKILL_TAGS
    lines = []
    for category, tags in SKILL_TAGS.items():
        lines.append(f"【{category}】{', '.join(tags)}")
    return "\n".join(lines)


async def extract_enhanced_fields(jd_text: str) -> Optional[dict]:
    """
    第二层：LLM 增强抽取
    输入已有 JD 原文，抽取技能标签、岗位方向、经验要求、加分项
    """
    if not jd_text or len(jd_text.strip()) < 20:
        logger.warning("JD 文本过短，跳过 LLM 抽取")
        return None

    try:
        from openai import AsyncOpenAI

        client = AsyncOpenAI(
            api_key=os.getenv("LLM_API_KEY", ""),
            base_url=os.getenv("LLM_BASE_URL", "https://api.deepseek.com/v1"),
        )

        prompt_template = load_prompt("extract")
        prompt = prompt_template.format(
            skill_tags=get_skill_tags_text(),
            jd_text=jd_text,
        )

        response = await client.chat.completions.create(
            model=os.getenv("LLM_MODEL", "deepseek-chat"),
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            response_format={"type": "json_object"},
        )

        result_text = response.choices[0].message.content
        result = json.loads(result_text)
        logger.info(f"LLM 增强抽取成功，置信度: {result.get('confidence', 'unknown')}")
        return result

    except Exception as e:
        logger.error(f"LLM 增强抽取失败: {e}")
        return None


async def extract_full_fields(raw_text: str) -> Optional[dict]:
    """
    全量抽取：手动粘贴或官网回退时，全部字段经过 LLM
    """
    if not raw_text or len(raw_text.strip()) < 20:
        logger.warning("原文过短，跳过 LLM 全量抽取")
        return None

    try:
        from openai import AsyncOpenAI

        client = AsyncOpenAI(
            api_key=os.getenv("LLM_API_KEY", ""),
            base_url=os.getenv("LLM_BASE_URL", "https://api.deepseek.com/v1"),
        )

        prompt_template = load_prompt("extract_full")
        prompt = prompt_template.format(
            skill_tags=get_skill_tags_text(),
            raw_text=raw_text,
        )

        response = await client.chat.completions.create(
            model=os.getenv("LLM_MODEL", "deepseek-chat"),
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            response_format={"type": "json_object"},
        )

        result_text = response.choices[0].message.content
        result = json.loads(result_text)
        logger.info(f"LLM 全量抽取成功，置信度: {result.get('confidence', 'unknown')}")
        return result

    except Exception as e:
        logger.error(f"LLM 全量抽取失败: {e}")
        return None


def merge_extracted_fields(base_data: dict, llm_result: dict) -> dict:
    """
    合并爬虫直提数据 + LLM 增强抽取结果
    爬虫直提字段不被 LLM 覆盖（避免幻觉）
    """
    if not llm_result:
        return base_data

    evidence = {}

    for field_name in ("skill_tags", "job_direction", "experience_req", "bonus_items"):
        field_data = llm_result.get(field_name)
        if isinstance(field_data, dict):
            value = field_data.get("value")
            quote = field_data.get("quote")
            if value is not None:
                base_data[field_name] = value
            if quote:
                evidence[field_name] = {"value": value, "quote": quote}
        elif field_data is not None:
            base_data[field_name] = field_data

    confidence = llm_result.get("confidence", "medium")
    base_data["confidence"] = confidence
    base_data["evidence"] = evidence

    return base_data


def parse_full_extraction(llm_result: dict) -> dict:
    """将全量抽取结果转换为标准数据字典"""
    if not llm_result:
        return {}

    data = {}
    evidence = {}

    field_mapping = {
        "company": "company",
        "title": "title",
        "city": "city",
        "salary": "salary",
        "jd_responsibility": "jd_responsibility",
        "jd_requirement": "jd_requirement",
        "skill_tags": "skill_tags",
        "job_direction": "job_direction",
        "experience_req": "experience_req",
        "bonus_items": "bonus_items",
    }

    for src_field, dst_field in field_mapping.items():
        field_data = llm_result.get(src_field)
        if isinstance(field_data, dict):
            value = field_data.get("value")
            quote = field_data.get("quote")
            if value is not None:
                data[dst_field] = value
            if quote:
                evidence[src_field] = {"value": value, "quote": quote}
        elif field_data is not None:
            data[dst_field] = field_data

    data["confidence"] = llm_result.get("confidence", "medium")
    data["evidence"] = evidence

    return data
