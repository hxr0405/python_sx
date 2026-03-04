"""
AI 助手 API 路由
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

router = APIRouter(prefix="/api/ai", tags=["ai"])


class AIChatRequest(BaseModel):
    message: str
    context_job_ids: list[str] = []
    conversation_history: list[dict] = []


class AIChatResponse(BaseModel):
    reply: str
    suggestions: list[str] = []


@router.post("/chat", response_model=AIChatResponse)
async def ai_chat(request: AIChatRequest):
    """AI 助手对话（Day 5-6 实现 LLM 调用）"""
    return AIChatResponse(
        reply="AI 助手功能将在后续迭代中实现。",
        suggestions=[
            "对比这 3 条高意向岗位的核心差异",
            "根据这条 JD 帮我生成可能的面试题",
            "总结当前 AI 产品岗市场趋势",
        ],
    )


@router.post("/insight")
async def generate_market_insight():
    """生成市场洞察文字（Day 11-12 实现）"""
    return {
        "insights": [
            "市场洞察功能将在后续迭代中实现。"
        ],
        "sample_count": 0,
    }
