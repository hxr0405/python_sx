# JobCopilot

面向 AI 产品方向求职者的个人智能工作台。

## 核心功能

- **多平台岗位采集**：Boss直聘（Playwright）、实习僧（Requests）、企业官网（per-site 适配器）
- **AI 结构化抽取**：分层处理 — 爬虫直提基础字段 + LLM 增强抽取技能标签/方向/经验
- **岗位表格**：多维筛选、排序、详情抽屉、批量操作
- **投递看板**：Kanban 拖拽状态管理、超期提醒、转化漏斗
- **市场洞察**：技能词频、方向分布、薪资分布、AI 文字洞察
- **AI 助手**：岗位对比、面试题生成、市场趋势总结

## 技术栈

| 层级 | 技术 |
|------|------|
| 爬虫 | Playwright + Requests + BeautifulSoup |
| 后端 | Python FastAPI |
| 前端 | Next.js + TailwindCSS + Framer Motion |
| LLM | DeepSeek API（Instructor 结构化输出） |
| 数据库 | SQLite |
| 图表 | 原生 SVG + CSS（可扩展 ECharts） |

## 项目结构

```
jobcopilot/
├── crawlers/          # 爬虫模块
│   ├── base.py        # 爬虫基类（频控、日志、异常处理）
│   ├── boss.py        # Boss直聘爬虫
│   ├── shixiseng.py   # 实习僧爬虫
│   ├── career_sites.py # 企业官网爬虫（per-site 适配器）
│   └── config.py      # 采集配置 + 技能标签池
├── ai/                # AI 结构化模块
│   ├── extractor.py   # LLM 结构化抽取
│   └── prompts/       # Prompt 模板
├── api/               # FastAPI 后端
│   ├── main.py        # 入口
│   ├── database.py    # SQLite 数据库
│   ├── models/        # Pydantic 数据模型
│   └── routes/        # API 路由
├── frontend/          # Next.js 前端
│   └── src/
│       ├── app/       # 页面
│       ├── components/ # 组件
│       └── lib/       # 工具函数
├── scripts/           # 运行脚本
│   └── crawl.py       # 一键采集
└── data/              # 数据目录
    └── jobs.db        # SQLite 数据库
```

## 快速开始

### 1. 安装依赖

```bash
# Python 依赖
pip install -r requirements.txt
playwright install chromium

# 前端依赖
cd frontend && npm install
```

### 2. 配置环境变量

在项目根目录创建 `.env` 文件：

```
LLM_API_KEY=your_deepseek_api_key
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_MODEL=deepseek-chat
```

### 3. 启动服务

**方式一：一键启动（Windows）**

```bash
start.bat
```

**方式二：手动启动**

```bash
# 终端 1：启动后端
python -m uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload

# 终端 2：启动前端
cd frontend && npm run dev
```

访问 http://localhost:3000 使用前端界面，http://localhost:8000/docs 查看 API 文档。

### 4. 采集岗位

```bash
# 命令行一键采集
python -m scripts.crawl

# 或通过前端「一键采集」按钮触发
```

## 采集策略

| 平台 | 方式 | 反爬应对 |
|------|------|----------|
| Boss直聘 | Playwright 模拟浏览 | 随机延时 3-8s、Cookie 复用、验证码暂停 |
| 实习僧 | Requests + BS4 | 随机延时 2-5s、UA 轮换、429 重试 |
| 企业官网 | per-site 适配器 | API 优先、Playwright 渲染兜底 |

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/jobs` | 岗位列表（支持筛选/排序） |
| GET | `/api/jobs/{id}` | 岗位详情 |
| PATCH | `/api/jobs/{id}` | 更新意向/状态/备注 |
| DELETE | `/api/jobs/{id}` | 删除岗位 |
| GET | `/api/jobs/stats/overview` | 概览统计 |
| GET | `/api/jobs/stats/skills` | 技能统计 |
| POST | `/api/crawl/start` | 启动采集 |
| GET | `/api/crawl/status` | 采集进度 |
| POST | `/api/ai/chat` | AI 助手对话 |
