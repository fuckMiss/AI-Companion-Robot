# AI 陪伴机器人项目指南

## 项目概述

完整的 AI 陪伴机器人项目，包括：
- **后端**: FastAPI + PostgreSQL + Redis
- **前端**: React + Vite
- **部署**: Docker Compose

## 快速开始

### 启动后端

```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

访问: `http://localhost:8000`

### 启动前端

```bash
cd frontend
npm install
npm run dev
```

访问: `http://localhost:3000`

### 使用 Docker Compose

```bash
export CLAUDE_API_KEY=your_key_here
docker-compose up
```

## 项目结构

### 后端 (`backend/`)

- `app/main.py` - 主应用入口
- `app/core/` - 配置、数据库、安全
- `app/models/` - SQLAlchemy 数据模型
- `app/schemas/` - Pydantic 验证模型
- `app/api/` - API 路由
- `app/services/` - 业务逻辑
- `app/ws/` - WebSocket 处理

### 前端 (`frontend/`)

- `src/main.jsx` - 入口
- `src/App.jsx` - 主组件
- `src/pages/` - 页面（登录、聊天、角色）
- `src/store/` - Zustand 状态管理
- `src/api/` - API 客户端
- `src/utils/` - 工具函数

## 关键功能

### 认证系统
- JWT 令牌认证
- 用户注册/登录
- 刷新令牌

### 角色系统
- 创建自定义 AI 角色
- 设置性格和系统提示词
- 管理角色列表

### 聊天系统
- 创建和管理对话
- 通过 Claude API 获取回复
- WebSocket 实时流式响应
- 对话历史保存

### 数据持久化
- PostgreSQL 存储用户和对话
- Redis 缓存对话历史
- 支持长期记忆

## API 文档

访问 `http://localhost:8000/docs` 查看完整 Swagger 文档

主要端点:
- `POST /api/auth/register` - 注册
- `POST /api/auth/login` - 登录
- `GET /api/characters/` - 获取角色列表
- `POST /api/conversations/` - 创建对话
- `POST /api/chat/{id}/message` - 发送消息
- `WebSocket /ws/chat/{id}` - WebSocket 聊天

## 开发提示

### 添加新 API 端点

1. 在 `app/schemas/` 中定义数据模型
2. 在 `app/api/` 中创建路由
3. 在 `app/main.py` 中导入并注册路由

### 修改数据库模型

1. 在 `app/models/models.py` 中修改模型
2. 数据库将自动创建/更新表

### 调试前端

- 使用 React DevTools 浏览器扩展
- 检查浏览器控制台的错误
- 使用 `console.log()` 调试

## 环境变量

### 后端 (.env)

```
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/ai_companion
REDIS_URL=redis://localhost:6379/0
CLAUDE_API_KEY=your_api_key
SECRET_KEY=your_secret_key
DEBUG=True
```

### 前端 (.env)

```
VITE_API_URL=http://localhost:8000
VITE_WS_URL=ws://localhost:8000
```

## 常用命令

```bash
# 后端
cd backend
pip install -r requirements.txt  # 安装依赖
python scripts/init_db.py        # 初始化数据库
uvicorn app.main:app --reload    # 开发服务器

# 前端
cd frontend
npm install                       # 安装依赖
npm run dev                       # 开发服务器
npm run build                     # 构建
npm run preview                   # 预览构建结果

# Docker
docker-compose up                 # 启动
docker-compose logs -f            # 查看日志
docker-compose down               # 停止
```

## 故障排除

### 数据库连接失败
确保 PostgreSQL 运行在 localhost:5432

### Redis 连接失败
确保 Redis 运行在 localhost:6379

### 前端无法连接後端
检查 VITE_API_URL 和 VITE_WS_URL 设置

### Claude API 错误
验证 CLAUDE_API_KEY 是否正确设置

## 更多帮助

- 查看 `README.md` 获取完整文档
- 查看 `DEPLOYMENT.md` 获取部署指南
- 查看 `docs/` 文件夹（如果存在）

## 贡献指南

1. 创建功能分支
2. 提交更改
3. 创建 Pull Request
4. 等待代码审查

---

最后更新: 2024 年 3 月 18 日
