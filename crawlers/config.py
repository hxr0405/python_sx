"""
采集配置 - 按 PRD 4.1 定义
"""

CRAWL_CONFIG = {
    "boss": {
        "keywords": ["AI产品经理", "AI产品实习", "大模型产品", "数据产品经理", "AIGC产品"],
        "cities": ["北京", "上海", "深圳", "杭州", "广州"],
        "max_pages": 5,
        "delay_range": (3, 8),
        "cookie_path": "./data/cookies/boss.json",
        "fail_fast_captcha": 2,
        "fail_fast_http_error": 5,
    },
    "shixiseng": {
        "keywords": ["AI产品", "大模型产品", "数据产品", "产品经理实习", "AIGC"],
        "cities": ["北京", "上海", "深圳", "杭州", "广州"],
        "max_pages": 5,
        "delay_range": (2, 5),
        "retry_wait": 30,
        "max_retries": 3,
    },
    "career_sites": {
        "sites": [
            {
                "name": "字节跳动",
                "url": "https://jobs.bytedance.com",
                "search_path": "/position?keywords={kw}",
            },
            {
                "name": "阿里巴巴",
                "url": "https://talent.alibaba.com",
                "search_path": "/search?keyword={kw}",
            },
            {
                "name": "百度",
                "url": "https://talent.baidu.com",
                "search_path": "/jobs?keyword={kw}",
            },
            {
                "name": "美团",
                "url": "https://zhaopin.meituan.com",
                "search_path": "/search?keyword={kw}",
            },
            {
                "name": "快手",
                "url": "https://zhaopin.kuaishou.cn",
                "search_path": "/search?keyword={kw}",
            },
        ],
        "keywords": ["AI产品经理", "AI产品实习", "大模型产品"],
        "max_pages": 3,
        "delay_range": (2, 5),
    },
    "global": {
        "max_jobs_per_run": 200,
        "publish_within_days": 7,
        "incremental": False,
        "request_timeout": 30,
    },
}

# 技能标签池（PRD 4.2 定义）
SKILL_TAGS = {
    "产品能力": [
        "需求分析", "用户调研", "竞品分析", "PRD撰写", "数据分析",
        "A/B测试", "埋点设计", "用户增长", "商业化", "项目管理",
    ],
    "AI专项": [
        "Prompt Engineering", "大模型评测", "RAG", "Agent设计",
        "意图识别", "对话设计", "AI安全/对齐", "数据标注",
    ],
    "工具技能": [
        "SQL", "Python", "Axure/Figma", "Excel/表格",
        "JIRA/飞书/Notion", "数据看板(BI)",
    ],
    "软性能力": [
        "跨团队协作", "文档能力", "逻辑表达", "英文读写",
    ],
}

ALL_SKILL_TAGS = []
for category_tags in SKILL_TAGS.values():
    ALL_SKILL_TAGS.extend(category_tags)

JOB_DIRECTIONS = [
    "llm_product",   # 大模型产品
    "ai_app",        # AI应用产品
    "data_product",  # 数据产品
    "ai_strategy",   # AI策略
    "other",         # 其他
]

JOB_DIRECTION_LABELS = {
    "llm_product": "大模型产品",
    "ai_app": "AI应用产品",
    "data_product": "数据产品",
    "ai_strategy": "AI策略",
    "other": "其他",
}

# UA 池
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
]
