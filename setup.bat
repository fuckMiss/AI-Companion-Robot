@echo off
setlocal enabledelayedexpansion

echo.
echo ======================================
echo AI 陪伴机器人 - 快速启动 (Windows)
echo ======================================
echo.

REM 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo 未找到 Python，请先安装 Python 3.11 或更高版本
    pause
    exit /b 1
)

REM 检查 Node
node --version >nul 2>&1
if errorlevel 1 (
    echo 未找到 Node.js，请先安装 Node.js 18 或更高版本
    pause
    exit /b 1
)

echo.
echo 设置后端...
cd backend

REM 创建虚拟环境
if not exist "venv" (
    echo 创建虚拟环境...
    python -m venv venv
)

REM 激活虚拟环境
call venv\Scripts\activate.bat

REM 安装依赖
echo 安装 Python 依赖...
pip install -q -r requirements.txt

cd ..

echo.
echo 设置前端...
cd frontend

REM 安装依赖
echo 安装 npm 依赖...
call npm install -q

cd ..

echo.
echo 设置完成！
echo.
echo ======================================
echo 启动服务
echo ======================================
echo.
echo 在新的命令提示符窗口中运行以下命令启动后端：
echo.
echo   cd backend
echo   venv\Scripts\activate
echo   uvicorn app.main:app --reload
echo.
echo 在另一个命令提示符窗口中运行以下命令启动前端：
echo.
echo   cd frontend
echo   npm run dev
echo.
echo 然后在浏览器中访问: http://localhost:3000
echo.
echo ======================================
echo 或使用 Docker Compose：
echo ======================================
echo.
echo   set CLAUDE_API_KEY=your_key_here
echo   docker-compose up
echo.

pause
