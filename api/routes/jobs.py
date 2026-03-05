"""
岗位相关 API 路由
"""

import json
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from api.database import get_connection, dict_from_row
from api.models.schemas import (
    JobCreate, JobUpdate, JobResponse,
    CrawlLogResponse, PasteJobRequest,
)

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.get("", response_model=list[JobResponse])
def list_jobs(
    direction: Optional[str] = Query(None, description="岗位方向，逗号分隔多选"),
    city: Optional[str] = Query(None, description="城市，逗号分隔多选"),
    platform: Optional[str] = Query(None, description="来源平台，逗号分隔多选"),
    status: Optional[str] = Query(None, description="投递状态"),
    search: Optional[str] = Query(None, description="全文搜索关键词"),
    days: Optional[int] = Query(None, description="最近 N 天"),
    sort_by: Optional[str] = Query("crawl_time", description="排序字段"),
    sort_order: Optional[str] = Query("desc", description="排序方向 asc/desc"),
):
    conn = get_connection()
    conditions = []
    params = []

    if direction:
        dirs = [d.strip() for d in direction.split(",")]
        placeholders = ",".join(["?"] * len(dirs))
        conditions.append(f"job_direction IN ({placeholders})")
        params.extend(dirs)

    if city:
        cities = [c.strip() for c in city.split(",")]
        placeholders = ",".join(["?"] * len(cities))
        conditions.append(f"city IN ({placeholders})")
        params.extend(cities)

    if platform:
        platforms = [p.strip() for p in platform.split(",")]
        placeholders = ",".join(["?"] * len(platforms))
        conditions.append(f"platform IN ({placeholders})")
        params.extend(platforms)

    if status and status != "all":
        conditions.append("apply_status = ?")
        params.append(status)

    if search:
        conditions.append("(company LIKE ? OR title LIKE ? OR full_jd_text LIKE ?)")
        search_term = f"%{search}%"
        params.extend([search_term, search_term, search_term])

    if days:
        conditions.append(f"crawl_time >= datetime('now', 'localtime', '-{int(days)} days')")

    where_clause = " AND ".join(conditions) if conditions else "1=1"

    allowed_sort_fields = {"crawl_time", "salary", "match_score", "created_at", "updated_at"}
    if sort_by not in allowed_sort_fields:
        sort_by = "crawl_time"
    order = "DESC" if sort_order == "desc" else "ASC"

    query = f"SELECT * FROM jobs WHERE {where_clause} ORDER BY {sort_by} {order}"

    try:
        rows = conn.execute(query, params).fetchall()
        jobs = [dict_from_row(row) for row in rows]
        return jobs
    finally:
        conn.close()


@router.get("/{job_id}", response_model=JobResponse)
def get_job(job_id: str):
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="岗位不存在")
        return dict_from_row(row)
    finally:
        conn.close()


@router.patch("/{job_id}", response_model=JobResponse)
def update_job(job_id: str, data: JobUpdate):
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="岗位不存在")

        updates = {}
        update_data = data.model_dump(exclude_none=True)

        if "apply_status" in update_data:
            updates["apply_status"] = update_data["apply_status"]
            updates["status_updated_at"] = datetime.now().isoformat()
            if update_data["apply_status"] == "applied":
                updates["apply_date"] = datetime.now().strftime("%Y-%m-%d")

        if "interest_level" in update_data:
            updates["interest_level"] = update_data["interest_level"]

        if "reject_stage" in update_data:
            updates["reject_stage"] = update_data["reject_stage"]

        if "reject_reason" in update_data:
            updates["reject_reason"] = update_data["reject_reason"]

        if "notes" in update_data:
            updates["notes"] = update_data["notes"]

        if updates:
            updates["updated_at"] = datetime.now().isoformat()
            set_clause = ", ".join([f"{k} = ?" for k in updates.keys()])
            values = list(updates.values()) + [job_id]
            conn.execute(f"UPDATE jobs SET {set_clause} WHERE id = ?", values)
            conn.commit()

        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return dict_from_row(row)
    finally:
        conn.close()


@router.patch("/batch/update")
def batch_update_jobs(job_ids: list[str], data: JobUpdate):
    conn = get_connection()
    try:
        update_data = data.model_dump(exclude_none=True)
        if not update_data:
            return {"updated": 0}

        updates = dict(update_data)
        updates["updated_at"] = datetime.now().isoformat()
        if "apply_status" in updates:
            updates["status_updated_at"] = datetime.now().isoformat()

        set_clause = ", ".join([f"{k} = ?" for k in updates.keys()])
        placeholders = ",".join(["?"] * len(job_ids))
        values = list(updates.values()) + job_ids

        conn.execute(
            f"UPDATE jobs SET {set_clause} WHERE id IN ({placeholders})",
            values,
        )
        conn.commit()
        return {"updated": len(job_ids)}
    finally:
        conn.close()


@router.delete("/{job_id}")
def delete_job(job_id: str):
    conn = get_connection()
    try:
        result = conn.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
        conn.commit()
        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail="岗位不存在")
        return {"deleted": True}
    finally:
        conn.close()


@router.delete("/batch/delete")
def batch_delete_jobs(job_ids: list[str]):
    conn = get_connection()
    try:
        placeholders = ",".join(["?"] * len(job_ids))
        conn.execute(f"DELETE FROM jobs WHERE id IN ({placeholders})", job_ids)
        conn.commit()
        return {"deleted": len(job_ids)}
    finally:
        conn.close()


@router.get("/stats/overview")
def get_overview_stats():
    """获取概览统计数据"""
    conn = get_connection()
    try:
        total = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
        by_status = conn.execute(
            "SELECT apply_status, COUNT(*) as cnt FROM jobs GROUP BY apply_status"
        ).fetchall()
        by_direction = conn.execute(
            "SELECT job_direction, COUNT(*) as cnt FROM jobs GROUP BY job_direction"
        ).fetchall()
        by_platform = conn.execute(
            "SELECT platform, COUNT(*) as cnt FROM jobs GROUP BY platform"
        ).fetchall()
        by_city = conn.execute(
            "SELECT city, COUNT(*) as cnt FROM jobs GROUP BY city ORDER BY cnt DESC"
        ).fetchall()

        return {
            "total": total,
            "by_status": {row["apply_status"]: row["cnt"] for row in by_status},
            "by_direction": {row["job_direction"]: row["cnt"] for row in by_direction if row["job_direction"]},
            "by_platform": {row["platform"]: row["cnt"] for row in by_platform},
            "by_city": {row["city"]: row["cnt"] for row in by_city},
        }
    finally:
        conn.close()


@router.get("/stats/skills")
def get_skill_stats():
    """技能标签统计 - 用于市场洞察"""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT skill_tags FROM jobs WHERE confidence != 'low' OR confidence IS NULL"
        ).fetchall()

        skill_counter: dict[str, int] = {}
        for row in rows:
            tags = row["skill_tags"]
            if tags:
                try:
                    tag_list = json.loads(tags) if isinstance(tags, str) else tags
                    for tag in tag_list:
                        skill_counter[tag] = skill_counter.get(tag, 0) + 1
                except (json.JSONDecodeError, TypeError):
                    pass

        sorted_skills = sorted(skill_counter.items(), key=lambda x: x[1], reverse=True)
        return {
            "skills": [{"name": k, "count": v} for k, v in sorted_skills[:15]],
            "total_jobs": len(rows),
        }
    finally:
        conn.close()


@router.get("/stats/salary")
def get_salary_stats():
    """薪资分布统计 - 解析为日薪/月薪分桶"""
    import re
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT salary FROM jobs WHERE salary IS NOT NULL AND salary != ''"
        ).fetchall()

        buckets: dict[str, int] = {}
        for row in rows:
            raw = (row["salary"] or "").strip()
            if not raw or "面议" in raw:
                buckets["面议"] = buckets.get("面议", 0) + 1
                continue

            daily_match = re.search(r'(\d+)\s*[-~～至到]\s*(\d+)\s*/\s*天', raw)
            if not daily_match:
                daily_match = re.search(r'(\d+)\s*/\s*天', raw)
            if daily_match:
                groups = daily_match.groups()
                avg = int(groups[0]) if len(groups) == 1 else (int(groups[0]) + int(groups[1])) // 2
                if avg < 100:
                    buckets["<100/天"] = buckets.get("<100/天", 0) + 1
                elif avg < 200:
                    buckets["100-200/天"] = buckets.get("100-200/天", 0) + 1
                elif avg < 300:
                    buckets["200-300/天"] = buckets.get("200-300/天", 0) + 1
                elif avg < 500:
                    buckets["300-500/天"] = buckets.get("300-500/天", 0) + 1
                else:
                    buckets["500+/天"] = buckets.get("500+/天", 0) + 1
                continue

            k_match = re.search(r'(\d+)\s*[-~～至到]\s*(\d+)\s*[Kk千]', raw)
            if not k_match:
                k_match = re.search(r'(\d+)\s*[Kk千]', raw)
            if k_match:
                groups = k_match.groups()
                avg = int(groups[0]) if len(groups) == 1 else (int(groups[0]) + int(groups[1])) // 2
                if avg < 5:
                    buckets["<5K/月"] = buckets.get("<5K/月", 0) + 1
                elif avg < 10:
                    buckets["5-10K/月"] = buckets.get("5-10K/月", 0) + 1
                elif avg < 15:
                    buckets["10-15K/月"] = buckets.get("10-15K/月", 0) + 1
                elif avg < 25:
                    buckets["15-25K/月"] = buckets.get("15-25K/月", 0) + 1
                else:
                    buckets["25K+/月"] = buckets.get("25K+/月", 0) + 1
                continue

            buckets["其他"] = buckets.get("其他", 0) + 1

        daily_order = ["<100/天", "100-200/天", "200-300/天", "300-500/天", "500+/天"]
        monthly_order = ["<5K/月", "5-10K/月", "10-15K/月", "15-25K/月", "25K+/月"]
        other_keys = ["面议", "其他"]
        ordered = []
        for key in daily_order + monthly_order + other_keys:
            if key in buckets:
                ordered.append({"label": key, "count": buckets[key]})

        return {
            "buckets": ordered,
            "sample_count": len(rows),
        }
    finally:
        conn.close()


@router.get("/stats/company-size")
def get_company_size_stats():
    """公司规模分布统计"""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT company_size, COUNT(*) as cnt FROM jobs "
            "WHERE company_size IS NOT NULL AND company_size != '' "
            "GROUP BY company_size ORDER BY cnt DESC"
        ).fetchall()
        return {"items": [{"label": row["company_size"], "count": row["cnt"]} for row in rows]}
    finally:
        conn.close()


@router.get("/stats/industry")
def get_industry_stats():
    """行业分布统计"""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT industry, COUNT(*) as cnt FROM jobs "
            "WHERE industry IS NOT NULL AND industry != '' "
            "GROUP BY industry ORDER BY cnt DESC LIMIT 15"
        ).fetchall()
        return {"items": [{"label": row["industry"], "count": row["cnt"]} for row in rows]}
    finally:
        conn.close()


@router.get("/stats/education")
def get_education_stats():
    """学历要求分布统计"""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT education_req, COUNT(*) as cnt FROM jobs "
            "WHERE education_req IS NOT NULL AND education_req != '' "
            "GROUP BY education_req ORDER BY cnt DESC"
        ).fetchall()
        return {"items": [{"label": row["education_req"], "count": row["cnt"]} for row in rows]}
    finally:
        conn.close()
