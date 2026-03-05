@echo off
chcp 65001 >nul
echo ====================================
echo   JobCopilot - 启动服务
echo ====================================
echo.

echo [1/2] 启动后端 API 服务 (端口 8000)...
start "JobCopilot API" cmd /c "cd /d %~dp0 && python -m uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload --reload-dir api --reload-dir crawlers"

timeout /t 3 >nul

echo [2/2] 启动前端开发服务 (端口 3000)...
start "JobCopilot Frontend" cmd /c "cd /d %~dp0\frontend && npm run dev"

echo.
echo ====================================
echo   服务已启动！
echo   后端 API:  http://localhost:8000
echo   前端页面:  http://localhost:3000
echo   API 文档:  http://localhost:8000/docs
echo ====================================
echo.
pause
