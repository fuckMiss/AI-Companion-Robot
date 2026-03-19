# 🤖 AI 陪伴机器人

完整的 AI 陪伴机器人项目，集成了先进的三层记忆系统、智能成本控制、实时流式处理能力和**多模型 LLM 支持**。

**技术栈**: FastAPI + React + PostgreSQL + Redis + 多家 LLM 提供商 (Claude/DeepSeek/OpenAI/豆包) + WebSocket

---

## ✨ 核心特性

### 🧠 三层记忆系统
- **短期记忆** (Redis) - 最近 10 条消息，快速访问
- **长期记忆** (PostgreSQL) - 定期摘要，永久保存  
- **动态上下文** - 智能组合系统提示 + 历史摘要 + 最近消息

### 💰 智能成本控制
- 自动 Token 预算管理
- 动态上下文截断
- 支持自定义最大 tokens 限制
- 成本预算自动分配

### ⚡ 高效流式处理
- Server-Sent Events (SSE) 流式 HTTP
- WebSocket 实时双向通信
- 单次调用和流式调用完全支持
- 实时消息监听

### 🎭 灵活的角色系统  
- 创建自定义 AI 角色
- 可配置的系统提示词
- 角色性格和背景自定义
- 多角色对话管理

### 🔐 完整的认证系统
- JWT 令牌认证
- 用户注册/登录
- 令牌刷新机制
- 权限管理

### 🤖 多模型 LLM 支持
- **支持多家 LLM 提供商**: Claude、DeepSeek、OpenAI、豆包（字节跳动）
- **可插拔架构**: 轻松添加新的 LLM 提供商
- **配置驱动**: 通过环境变量切换模型，无需修改代码
- **统一 API**: 所有模型使用相同的调用接口

### 📊 架构优化
- 5 层逻辑分区设计 (校验 → 数据 → 上下文 → 模型 → 后处理)
- 单一职责原则
- 所有方法 < 50 行
- 生产级代码质量

---

## 🚀 快速开始

### 前置要求

- Python 3.9+
- Node.js 16+
- PostgreSQL 12+
- Redis 6+
- 至少一个 LLM API Key (Claude/DeepSeek/OpenAI/豆包之一)

### 1️⃣ 后端启动

#### 步骤 1: 配置数据库（重要！）

如果使用 PostgreSQL 本地认证（peer authentication），需要特殊配置。参见 [PostgreSQL 配置说明](#postgresql-配置说明)。

#### 步骤 2: 环境变量配置

```bash
cd backend

# 创建 .env 文件
cat > .env << 'EOF'
# 数据库
DATABASE_URL=postgresql://postgres:password@localhost:5432/ai_companion

# Redis
REDIS_URL=redis://localhost:6379/0

# 应用配置
SECRET_KEY=your-secret-key-change-in-production-very-long-string
DEBUG=True

# LLM 配置 - 选择一个提供商
# 选项: claude | deepseek | openai | doubao
LLM_PROVIDER=deepseek

# Claude (Anthropic) 配置
# 获取 API Key: https://console.anthropic.com/
CLAUDE_API_KEY=sk-ant-...
CLAUDE_MODEL=claude-3-sonnet-20240229

# DeepSeek 配置
# 获取 API Key: https://platform.deepseek.com/
DEEPSEEK_API_KEY=sk-...
DEEPSEEK_MODEL=deepseek-chat

# OpenAI 配置
# 获取 API Key: https://platform.openai.com/
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-3.5-turbo
OPENAI_BASE_URL=https://api.openai.com/v1

# 豆包（字节跳动）配置
# 获取 API Key: https://console.volcengine.com/
DOUBAO_API_KEY=your_key_here
DOUBAO_MODEL=doubao-pro
EOF
```

#### 步骤 3: 创建虚拟环境并安装依赖

```bash
# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt
```

#### 步骤 4: 初始化数据库

```bash
# 使用 Python 模块运行方式（推荐）
python -m scripts.init_db

# 或直接运行脚本
python scripts/init_db.py
```

✅ 这会创建：
- 数据库表结构
- 默认管理员用户：`admin` / `admin123`
- 默认 AI 角色：`智能助手`

#### 步骤 5: 启动后端服务器

```bash
# 开发环境（自动重载）
uvicorn app.main:app --reload

# 生产环境
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

✅ 后端运行在 `http://localhost:8000`

### 2️⃣ 前端启动（新终端）

```bash
# 进入前端目录
cd frontend

# 安装依赖
npm install

# 启动开发服务器
npm run dev
```

✅ 前端运行在 `http://localhost:3000`

### 3️⃣ 体验应用

打开浏览器访问：

- **Web 应用**: `http://localhost:3000`
- **API 文档**: `http://localhost:8000/docs`
- **ReDoc 文档**: `http://localhost:8000/redoc`

**First Login**: 使用默认凭证
- Username: `admin`
- Password: `admin123`

---

## 🔧 PostgreSQL 配置说明

### 问题：peer 认证错误

如果遇到错误：`FATAL: Peer authentication failed for user "postgres"`

这是因为 PostgreSQL 默认使用 peer 认证（对本地连接）。

### 解决方案 1: 使用 Password 认证（推荐用于开发）

编辑 PostgreSQL 配置文件：

```bash
# Linux/macOS
sudo nano /etc/postgresql/*/main/pg_hba.conf

# 找到这一行：
# local   all             all                                     peer

# 改为：
local   all             all                                     password

# 然后重启 PostgreSQL
sudo service postgresql restart  # Linux
brew services restart postgresql  # macOS
```

### 解决方案 2: 使用 PostgreSQL Docker 容器

```bash
docker run --name postgres_ai \
  -e POSTGRES_USER=postgres \
  -e POSTGRES_PASSWORD=postgres \
  -e POSTGRES_DB=ai_companion \
  -p 5432:5432 \
  -d postgres:15

# 然后使用
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/ai_companion
```

### 解决方案 3: 在 .env 中使用完整连接字符串

```env
DATABASE_URL=postgresql://postgres:your_password@localhost:5432/ai_companion
```

---

## 📚 使用指南

### 🔄 切换 LLM 提供商

只需修改 `.env` 文件中的 `LLM_PROVIDER` 变量，无需修改代码：

```bash
# 使用 DeepSeek
LLM_PROVIDER=deepseek

# 使用 OpenAI
LLM_PROVIDER=openai

# 使用 Claude
LLM_PROVIDER=claude

# 使用豆包
LLM_PROVIDER=doubao
```

然后重启服务器即可。

### 🌐 Web 界面

1. **注册账户**
   - 访问 `http://localhost:3000`
   - 点击"注册"创建新账户
   - 或使用默认账户登录

2. **创建角色**
   - 在角色管理页面创建自定义 AI 角色
   - 设置角色名称、描述和系统提示词

3. **开始聊天**
   - 选择一个角色
   - 创建新对话
   - 发送消息即时获得 AI 回复

### 🔌 API 使用

#### 认证

```bash
# 登录（获取 Token）
curl -X POST "http://localhost:8000/api/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}'

# 返回示例
{
  "access_token": "eyJhbGc...",
  "refresh_token": "eyJhbGc...",
  "token_type": "bearer"
}
```

#### 使用 Token 访问受保护端点

```bash
TOKEN="your_access_token_here"

# 获取所有角色
curl -X GET "http://localhost:8000/api/characters/" \
  -H "Authorization: Bearer $TOKEN"

# 创建角色
curl -X POST "http://localhost:8000/api/characters/" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "小助手",
    "description": "友好的 AI 助手",
    "system_prompt": "你是一个友好的 AI 助手..."
  }'
```

#### 对话管理

```bash
# 创建对话
curl -X POST "http://localhost:8000/api/conversations/" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"character_id": 1, "title": "我的第一个对话"}'

# 获取对话列表
curl -X GET "http://localhost:8000/api/conversations/" \
  -H "Authorization: Bearer $TOKEN"
```

#### 发送消息

```bash
# HTTP 流式响应（Server-Sent Events）
curl -X POST "http://localhost:8000/api/chat/1/message" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"content": "你好，请介绍一下自己"}'

# WebSocket 双向通信
# ws://localhost:8000/ws/chat/1?token=YOUR_TOKEN
```

### 📖 Swagger 交互式文档

访问 `http://localhost:8000/docs` 可以直接在 UI 中测试所有 API：

1. 点击任何端点展开
2. 输入参数
3. 点击"Execute"执行
4. 查看返回结果

---

## 🏗️ 项目架构

### 后端结构

```
backend/
├── app/
│   ├── main.py              # FastAPI 应用入口
│   ├── core/                # 核心配置
│   │   ├── config.py        # 应用配置
│   │   ├── database.py      # 数据库连接
│   │   └── security.py      # 安全认证
│   ├── models/              # SQLAlchemy 数据模型
│   │   └── models.py
│   ├── schemas/             # Pydantic 验证模型
│   │   └── schemas.py
│   ├── api/                 # API 路由
│   │   ├── auth.py          # 认证端点
│   │   ├── chat.py          # 聊天端点（HTTP）
│   │   ├── ws_chat.py       # WebSocket 端点
│   │   ├── characters.py    # 角色端点
│   │   ├── conversations.py # 对话端点
│   │   └── handlers/
│   │       ├── chat_engine.py       # 💎 5层分层架构
│   │       └── summary_service.py   # 摘要生成
│   ├── services/            # 业务逻辑服务
│   │   ├── claude_service.py        # Claude API 集成
│   │   └── memory_service.py        # 三层记忆系统
│   └── ws/                  # WebSocket 连接管理
│       └── connection_manager.py
├── scripts/
│   └── init_db.py           # 数据库初始化
├── requirements.txt
└── .env.example
```

### ChatEngine 架构分层（最新优化）

```
公开接口层
    ↓
校验层          → _validate_conversation()
    ↓
数据层          → _save_user/assistant_message(), _get_total_message_count()
    ↓
上下文构建层     → _build_context(), _get_context_info()
    ↓
模型调用层 ✨    → _call_llm(), _stream_llm_response()
    ↓
后处理层 ✨      → _add_to_short_term_memory(), _handle_summary()
```

**特点**：
- ✅ 所有方法 < 50 行
- ✅ 最大嵌套深度 ≤ 3
- ✅ 完全模块化
- ✅ 清晰的职责边界

### 前端结构

```
frontend/
├── src/
│   ├── main.jsx             # 入口点
│   ├── App.jsx              # 主应用组件
│   ├── pages/
│   │   ├── LoginPage.jsx    # 登录页
│   │   ├── ChatPage.jsx     # 聊天页
│   │   └── RolesPage.jsx    # 角色管理
│   ├── store/               # Zustand 状态管理
│   │   └── useAuthStore.js
│   ├── api/                 # API 客户端
│   │   ├── auth.js
│   │   ├── chat.js
│   │   └── characters.js
│   ├── hooks/               # 自定义 Hooks
│   └── utils/               # 工具函数
├── package.json
└── vite.config.js
```

---

## 💰 成本控制机制

### Token 预算管理

```
max_context_tokens = 3000  (默认)
    ↓
系统提示占用  = ~500 tokens
    ↓
长期摘要占用  = 多个 × 200 tokens
    ↓
短期消息占用  = 最近 N 条
    ↓
自动截断到 3000 tokens
```

### 使用示例

```python
# 非流式 - 设置 max_output_tokens
response, metadata = await chat_engine.process_message(
    db=db,
    conversation_id=1,
    user_id=1,
    message_content="你好",
    temperature=0.7,
    max_output_tokens=500,  # 限制回复长度
    max_context_tokens=2000  # 限制上下文
)

# 流式 - 同样支持
async for chunk, metadata in chat_engine.process_message_stream(...):
    print(chunk, end="", flush=True)
```

---

## 🐳 Docker 部署

### 使用 Docker Compose

```bash
# 设置环境变量
export CLAUDE_API_KEY=your_key_here

# 启动所有服务
docker-compose up

# 后台运行
docker-compose up -d

# 查看日志
docker-compose logs -f

# 停止服务
docker-compose down
```

### 访问方式

- Web: `http://localhost:3000`
- API: `http://localhost:8000`
- 数据库: `localhost:5432`
- 缓存: `localhost:6379`

---

## 📈 性能优化

### ChatEngine 优化指标

| 指标 | 原始 | 优化后 | 改进 |
|------|------|--------|------|
| 代码行数 | 875 | 369 | ⬇️ 58% |
| 文件数 | 4 | 2 | ⬇️ 50% |
| 最长方法 | 68 | 62 | ⬇️ 8.8% |
| 可读性 | 中 | 高 | ⬆️ |
| 可维护性 | 中 | 高 | ⬆️ |

---

## 🚨 故障排除

### 数据库连接失败

```
Error: could not connect to server: Connection refused
```

**解决方案**：
```bash
# 检查 PostgreSQL 是否运行
psql -U postgres

# 检查连接字符串
echo $DATABASE_URL
```

### Redis 连接失败

```
Error: Error 111 connecting to localhost:6379
```

**解决方案**：
```bash
# 启动 Redis
redis-server

# 或使用 Docker
docker run -d -p 6379:6379 redis:latest
```

### Claude API 错误

```
Error: Authentication failed
```

**解决方案**：
```bash
# 检查 API Key
echo $CLAUDE_API_KEY

# 验证 API Key 有效性
curl https://api.anthropic.com/v1/models \
  -H "x-api-key: $CLAUDE_API_KEY"
```

### 前端无法连接后端

**编辑 `frontend/.env`**：
```
VITE_API_URL=http://localhost:8000
VITE_WS_URL=ws://localhost:8000
```

---

## 📝 环境变量

### 后端 (`.env`)

```bash
# 数据库配置
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/ai_companion

# Redis 配置
REDIS_URL=redis://localhost:6379/0

# Claude API
CLAUDE_API_KEY=sk-ant-...

# 安全密钥
SECRET_KEY=your-super-secret-key

# JWT 配置
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# 开发环境
DEBUG=True
```

### 前端 (`.env`)

```bash
# API 配置
VITE_API_URL=http://localhost:8000
VITE_WS_URL=ws://localhost:8000

# 应用配置
VITE_APP_TITLE=AI 陪伴机器人
```

---

## 📚 文档

### 架构文档

- [ChatEngine 架构分层图](CHATENGINE_ARCHITECTURE_DIAGRAM.md) - 5 层分层详解
- [结构收敛优化报告](CHATENGINE_CONVERGENCE_REPORT.md) - 从 4 文件到 2 文件的优化过程
- [最终优化报告](CHATENGINE_FINAL_OPTIMIZATION_REPORT.md) - 最终代码质量优化

### API 文档

- Swagger: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

---

## 🧪 测试

### 单元测试

```bash
# 运行所有测试
pytest

# 运行特定测试
pytest tests/api/test_chat.py -v

# 生成覆盖率报告
pytest --cov=app --cov-report=html
```

---

## 🤝 贡献

欢迎提交问题和拉取请求！

### 开发流程

1. Fork 仓库
2. 创建特性分支 (`git checkout -b feature/amazing-feature`)
3. 提交更改 (`git commit -m 'Add amazing feature'`)
4. 推送分支 (`git push origin feature/amazing-feature`)
5. 创建 Pull Request

---

## 📄 许可证

本项目采用 MIT 许可证。详见 [LICENSE](LICENSE) 文件。

---

## 📞 支持

遇到问题？

- 📖 查看文档：查看 `docs/` 目录
- 🐛 报告 BUG：提交 GitHub Issue
- 💬 讨论：在 Discussions 中提问

---

## 🎉 致谢

- **Claude API** - Anthropic 提供的强大 LLM
- **FastAPI** - 现代化的 Python Web 框架
- **React** - 强大的前端框架
- **PostgreSQL** - 可靠的关系数据库
- **Redis** - 高效的内存缓存

---

**祝你使用愉快！🚀**
