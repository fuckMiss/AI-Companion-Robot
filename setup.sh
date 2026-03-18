#!/bin/bash
# AI 陪伴机器人快速启动脚本

echo "======================================"
echo "AI 陪伴机器人 - 快速启动"
echo "======================================"
echo ""

# 检查 Python
if ! command -v python3 &> /dev/null; then
    echo "❌ 未找到 Python3，请先安装 Python 3.11 或更高版本"
    exit 1
fi

# 检查 Node
if ! command -v node &> /dev/null; then
    echo "❌ 未找到 Node.js，请先安装 Node.js 18 或更高版本"
    exit 1
fi

# 检查 PostgreSQL
if ! command -v psql &> /dev/null; then
    echo "⚠️  未检测到 psql，请确保 PostgreSQL 已安装并在 PATH 中"
fi

# 检查 Redis
if ! command -v redis-cli &> /dev/null; then
    echo "⚠️  未检测到 redis-cli，请确保 Redis 已安装并在 PATH 中"
fi

echo ""
echo "📦 正在设置后端..."
cd backend

# 创建虚拟环境
if [ ! -d "venv" ]; then
    echo "创建虚拟环境..."
    python3 -m venv venv
fi

# 激活虚拟环境
if [[ "$OSTYPE" == "msys" || "$OSTYPE" == "win32" ]]; then
    source venv/Scripts/activate
else
    source venv/bin/activate
fi

# 安装依赖
echo "安装 Python 依赖..."
pip install -q -r requirements.txt

cd ..

echo ""
echo "📦 正在设置前端..."
cd frontend

# 安装依赖
echo "安装 npm 依赖..."
npm install -q

cd ..

echo ""
echo "✅ 设置完成！"
echo ""
echo "======================================"
echo "启动服务"
echo "======================================"
echo ""
echo "在新的终端窗口中运行以下命令启动后端:"
echo ""
echo "  cd backend"

if [[ "$OSTYPE" == "msys" || "$OSTYPE" == "win32" ]]; then
    echo "  venv\\Scripts\\activate"
else
    echo "  source venv/bin/activate"
fi

echo "  uvicorn app.main:app --reload"
echo ""
echo "在另一个终端窗口中运行以下命令启动前端:"
echo ""
echo "  cd frontend"
echo "  npm run dev"
echo ""
echo "然后在浏览器中访问: http://localhost:3000"
echo ""
echo "======================================"
echo "或使用 Docker Compose:"
echo "======================================"
echo ""
echo "  export CLAUDE_API_KEY=your_key_here"
echo "  docker-compose up"
echo ""
