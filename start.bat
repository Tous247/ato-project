@echo off
chcp 65001 >nul
cd /d %~dp0

if not exist backend\.env (
  copy backend\.env.example backend\.env >nul
  echo [提示] 已根据 .env.example 生成 backend\.env，请填入 DeepSeek API Key（不填也能运行，AI 生成会降级为本地规则）。
)

if not exist frontend\dist (
  where npm >nul 2>nul
  if errorlevel 1 (
    echo [错误] 未找到 npm。请安装 Node.js 并加入 PATH，然后执行：
    echo        cd frontend ^&^& npm install ^&^& npm run build
    pause
    exit /b 1
  )
  echo [提示] 未发现前端构建产物，正在构建...
  pushd frontend
  call npm install --no-audit --no-fund
  call npm run build
  popd
)

echo.
echo 启动学卡 AI：http://127.0.0.1:8000
echo 接口文档：http://127.0.0.1:8000/docs
echo.
cd backend
python run.py
pause
