"""
SQLite 数据库初始化与连接管理
按 PRD 5.2 定义数据模型：jobs / crawl_logs
"""

import sqlite3
import os
import json
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "data" / "jobs.db"


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def dict_from_row(row: sqlite3.Row) -> dict:
    d = dict(row)
    for key in ("skill_tags", "match_detail", "evidence", "errors"):
        if key in d and d[key] is not None:
            try:
                d[key] = json.loads(d[key])
            except (json.JSONDecodeError, TypeError):
                pass
    return d


def init_db():
    """创建所有表结构"""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY,
            company TEXT NOT NULL,
            title TEXT NOT NULL,
            city TEXT NOT NULL,
            salary TEXT,
            platform TEXT NOT NULL CHECK(platform IN ('boss', 'shixiseng', 'career_site', 'other')),
            source_url TEXT NOT NULL,
            jd_responsibility TEXT,
            jd_requirement TEXT,
            full_jd_text TEXT,
            skill_tags TEXT DEFAULT '[]',
            job_direction TEXT CHECK(job_direction IN ('llm_product', 'ai_app', 'data_product', 'ai_strategy', 'other')),
            experience_req TEXT,
            bonus_items TEXT,
            match_score INTEGER,
            match_detail TEXT,
            gap_hint TEXT,
            confidence TEXT CHECK(confidence IN ('high', 'medium', 'low')),
            evidence TEXT,

            raw_html TEXT,
            company_size TEXT,
            industry TEXT,
            education_req TEXT,
            crawl_time TEXT NOT NULL,

            interest_level TEXT CHECK(interest_level IN ('high', 'medium', 'low', 'skip')),
            apply_status TEXT NOT NULL DEFAULT 'new'
                CHECK(apply_status IN (
                    'new', 'interested', 'applied', 'written_test',
                    'interview_1', 'interview_2', 'hr_interview',
                    'offer', 'rejected'
                )),
            status_updated_at TEXT,
            apply_date TEXT,
            reject_stage TEXT,
            reject_reason TEXT,
            notes TEXT,

            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now')),

            UNIQUE(company, title, city)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS crawl_logs (
            id TEXT PRIMARY KEY,
            platform TEXT NOT NULL,
            keyword TEXT NOT NULL,
            pages_crawled INTEGER DEFAULT 0,
            jobs_found INTEGER DEFAULT 0,
            jobs_new INTEGER DEFAULT 0,
            errors TEXT DEFAULT '[]',
            crawl_time TEXT NOT NULL,
            duration_seconds INTEGER DEFAULT 0
        )
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_jobs_company ON jobs(company)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_jobs_direction ON jobs(job_direction)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(apply_status)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_jobs_crawl_time ON jobs(crawl_time)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_jobs_platform ON jobs(platform)
    """)

    for col, col_type in [
        ("company_size", "TEXT"),
        ("industry", "TEXT"),
        ("education_req", "TEXT"),
    ]:
        try:
            cursor.execute(f"ALTER TABLE jobs ADD COLUMN {col} {col_type}")
        except sqlite3.OperationalError:
            pass

    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print(f"Database initialized at {DB_PATH}")
