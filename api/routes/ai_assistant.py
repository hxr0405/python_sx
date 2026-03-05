"""
AI 助手 API 路由
- /api/ai/chat        对话式问答
- /api/ai/insight     生成市场洞察
- /api/ai/analyze     批量 JD 结构化抽取
- /api/ai/analyze-status  分析进度查询
"""

import json
import logging
import threading
from typing import Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from api.database import get_connection, dict_from_row
from api.services.ai_service import analyze_jd, chat_with_context, chat_stream, decode_jd_stream, generate_market_insight

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/ai", tags=["ai"])

analyze_status = {
    "running": False,
    "total": 0,
    "done": 0,
    "errors": 0,
    "progress": "",
}


class AIChatRequest(BaseModel):
    message: str
    current_job_id: Optional[str] = None
    context_job_ids: list[str] = []
    conversation_history: list[dict] = []


class AIChatResponse(BaseModel):
    reply: str
    suggestions: list[str] = []


def _load_chat_context(request: AIChatRequest):
    """加载对话上下文所需的岗位数据"""
    conn = get_connection()
    try:
        current_job = None
        if request.current_job_id:
            row = conn.execute(
                "SELECT * FROM jobs WHERE id = ?", (request.current_job_id,)
            ).fetchone()
            if row:
                current_job = dict_from_row(row)

        if request.context_job_ids:
            placeholders = ",".join(["?"] * len(request.context_job_ids))
            rows = conn.execute(
                f"SELECT * FROM jobs WHERE id IN ({placeholders})",
                request.context_job_ids,
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM jobs ORDER BY crawl_time DESC LIMIT 50"
            ).fetchall()
        job_summaries = [dict_from_row(r) for r in rows]
        return job_summaries, current_job
    finally:
        conn.close()


@router.post("/chat", response_model=AIChatResponse)
async def ai_chat(request: AIChatRequest):
    """AI 助手对话（非流式，兜底）"""
    job_summaries, current_job = _load_chat_context(request)
    try:
        reply = chat_with_context(
            request.message, job_summaries, request.conversation_history, current_job
        )
        return AIChatResponse(reply=reply, suggestions=[])
    except Exception as e:
        logger.error(f"[AI Chat] 失败: {e}")
        return AIChatResponse(reply=f"AI 服务暂时不可用：{e}", suggestions=[])


@router.post("/chat/stream")
async def ai_chat_stream(request: AIChatRequest):
    """AI 助手对话 - 流式 SSE 输出"""
    job_summaries, current_job = _load_chat_context(request)

    def event_generator():
        try:
            for token in chat_stream(
                request.message, job_summaries, request.conversation_history, current_job
            ):
                escaped = token.replace("\n", "\\n")
                yield f"data: {escaped}\n\n"
            yield "data: [DONE]\n\n"
        except Exception as e:
            logger.error(f"[AI Stream] 失败: {e}")
            yield f"data: \n\nAI 服务出错：{e}\n\n"
            yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


class DecodeJDRequest(BaseModel):
    job_id: str


@router.post("/decode-jd")
async def decode_jd_endpoint(request: DecodeJDRequest):
    """JD 黑话翻译 - 流式 SSE 输出"""
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (request.job_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="岗位不存在")
        job_data = dict_from_row(row)
    finally:
        conn.close()

    def event_generator():
        try:
            for token in decode_jd_stream(job_data):
                escaped = token.replace("\n", "\\n")
                yield f"data: {escaped}\n\n"
            yield "data: [DONE]\n\n"
        except Exception as e:
            logger.error(f"[AI Decode] 失败: {e}")
            yield f"data: 分析出错：{e}\n\n"
            yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/insight")
async def generate_insight():
    """生成市场洞察文字报告"""
    conn = get_connection()
    try:
        total = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
        if total == 0:
            return {"insights": ["暂无岗位数据，请先采集一些岗位再生成洞察。"], "sample_count": 0}

        by_platform = conn.execute(
            "SELECT platform, COUNT(*) as cnt FROM jobs GROUP BY platform"
        ).fetchall()
        by_city = conn.execute(
            "SELECT city, COUNT(*) as cnt FROM jobs GROUP BY city ORDER BY cnt DESC LIMIT 10"
        ).fetchall()
        by_direction = conn.execute(
            "SELECT job_direction, COUNT(*) as cnt FROM jobs WHERE job_direction IS NOT NULL GROUP BY job_direction"
        ).fetchall()

        salary_rows = conn.execute(
            "SELECT salary FROM jobs WHERE salary IS NOT NULL AND salary != ''"
        ).fetchall()
        salaries = [r["salary"] for r in salary_rows]

        skill_rows = conn.execute(
            "SELECT skill_tags FROM jobs WHERE skill_tags IS NOT NULL AND skill_tags != '[]'"
        ).fetchall()
        skill_counter: dict[str, int] = {}
        for row in skill_rows:
            try:
                tags = json.loads(row["skill_tags"]) if isinstance(row["skill_tags"], str) else row["skill_tags"]
                for tag in (tags or []):
                    skill_counter[tag] = skill_counter.get(tag, 0) + 1
            except Exception:
                pass
        top_skills = sorted(skill_counter.items(), key=lambda x: x[1], reverse=True)[:10]

        company_size_rows = conn.execute(
            "SELECT company_size, COUNT(*) as cnt FROM jobs WHERE company_size IS NOT NULL AND company_size != '' GROUP BY company_size ORDER BY cnt DESC"
        ).fetchall()

        stats = {
            "total_jobs": total,
            "by_platform": {r["platform"]: r["cnt"] for r in by_platform},
            "top_cities": {r["city"]: r["cnt"] for r in by_city},
            "by_direction": {r["job_direction"]: r["cnt"] for r in by_direction},
            "salary_samples": salaries[:30],
            "top_skills": [{"name": k, "count": v} for k, v in top_skills],
            "company_sizes": {r["company_size"]: r["cnt"] for r in company_size_rows},
        }
    finally:
        conn.close()

    try:
        insights = generate_market_insight(stats)
        return {"insights": insights, "sample_count": total}
    except Exception as e:
        logger.error(f"[AI Insight] 失败: {e}")
        return {"insights": [f"生成失败：{e}"], "sample_count": total}


@router.post("/analyze")
async def start_analyze(batch_size: int = 20):
    """批量分析未处理的岗位 JD，提取结构化字段"""
    global analyze_status

    if analyze_status["running"]:
        raise HTTPException(status_code=409, detail="分析任务正在运行中")

    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT id FROM jobs WHERE "
            "(job_direction IS NULL OR skill_tags = '[]' OR skill_tags IS NULL) "
            "AND (full_jd_text IS NOT NULL AND full_jd_text != '') "
            "ORDER BY crawl_time DESC LIMIT ?",
            (batch_size,),
        ).fetchall()
        job_ids = [r["id"] for r in rows]
    finally:
        conn.close()

    if not job_ids:
        return {"message": "没有需要分析的岗位（所有岗位已分析或缺少 JD 文本）", "count": 0}

    analyze_status = {
        "running": True,
        "total": len(job_ids),
        "done": 0,
        "errors": 0,
        "progress": f"开始分析 {len(job_ids)} 条岗位...",
    }

    thread = threading.Thread(target=_run_analyze, args=(job_ids,), daemon=True)
    thread.start()

    return {"message": f"开始分析 {len(job_ids)} 条岗位", "count": len(job_ids)}


def _run_analyze(job_ids: list[str]):
    global analyze_status
    try:
        for i, job_id in enumerate(job_ids):
            conn = get_connection()
            try:
                row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
                if not row:
                    continue
                job = dict_from_row(row)
            finally:
                conn.close()

            jd_text = job.get("full_jd_text") or ""
            if job.get("jd_responsibility"):
                jd_text = job["jd_responsibility"] + "\n" + (job.get("jd_requirement") or "")

            analyze_status["progress"] = f"分析中 ({i+1}/{len(job_ids)})：{job.get('title', '')}"

            try:
                result = analyze_jd(jd_text, title=job.get("title", ""), company=job.get("company", ""))
                if not result:
                    analyze_status["errors"] += 1
                    continue

                conn = get_connection()
                try:
                    updates = {}
                    if result.get("skill_tags"):
                        updates["skill_tags"] = json.dumps(result["skill_tags"], ensure_ascii=False)
                    if result.get("job_direction"):
                        updates["job_direction"] = result["job_direction"]
                    if result.get("experience_req") and not job.get("experience_req"):
                        updates["experience_req"] = result["experience_req"]
                    if result.get("bonus_items"):
                        updates["bonus_items"] = result["bonus_items"]
                    if result.get("confidence"):
                        updates["confidence"] = result["confidence"]

                    if updates:
                        set_clause = ", ".join([f"{k} = ?" for k in updates.keys()])
                        conn.execute(
                            f"UPDATE jobs SET {set_clause} WHERE id = ?",
                            list(updates.values()) + [job_id],
                        )
                        conn.commit()
                finally:
                    conn.close()

                analyze_status["done"] += 1
            except Exception as e:
                logger.error(f"[AI Analyze] 岗位 {job_id} 分析失败: {e}")
                analyze_status["errors"] += 1

        analyze_status["progress"] = f"分析完成：成功 {analyze_status['done']} 条，失败 {analyze_status['errors']} 条"
    except Exception as e:
        logger.error(f"[AI Analyze] 批量分析异常: {e}")
        analyze_status["progress"] = f"分析出错: {e}"
    finally:
        analyze_status["running"] = False


@router.get("/analyze-status")
async def get_analyze_status():
    """获取 JD 分析进度"""
    return analyze_status
