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
    """薪资分布统计"""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT salary FROM jobs WHERE salary IS NOT NULL AND salary != ''"
        ).fetchall()

        return {
            "salaries": [row["salary"] for row in rows],
            "sample_count": len(rows),
        }
    finally:
        conn.close()
