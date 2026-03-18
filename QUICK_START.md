# 快速参考指南

## 🚀 快速启动 (5分钟)

### 方式 1: 使用 Docker Compose (推荐)

```bash
# 进入项目目录
cd AI_peiban

# 设置 Claude API 密钥
export CLAUDE_API_KEY=sk-ant-xxxxx  # 替换为你的密钥

# 启动所有服务
docker-compose up

# 访问应用
- 前端: http://localhost:3000
- API文档: http://localhost:8000/docs
```

### 方式 2: 本地开发

#### 终端 1 - 后端
```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 编辑 .env 文件，设置 CLAUDE_API_KEY
uvicorn app.main:app --reload
```

#### 终端 2 - 前端
```bash
cd frontend
npm install
npm run dev
```

#### 终端 3 - 检查服务
```bash
# 检查后端
curl http://localhost:8000/health

# 检查前端
# 访问 http://localhost:3000
```

## 📝 首次使用

1. **注册账户**
   - 访问 http://localhost:3000/register
   - 填写用户名、邮箱、密码

2. **创建角色**
   - 登录后点击 "+" 创建新角色
   - 填写角色信息和系统提示词

3. **开始聊天**
   - 创建新对话
   - 选择角色
   - 输入消息开始聊天

## 🔧 环境配置

### 后端 .env
```
CLAUDE_API_KEY=你的密钥
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/ai_companion
REDIS_URL=redis://localhost:6379/0
SECRET_KEY=你的密钥
```

### 前端 .env
```
VITE_API_URL=http://localhost:8000
VITE_WS_URL=ws://localhost:8000
```

## 📚 关键 API

| 方法 | 端点 | 说明 |
|------|------|------|
| POST | /api/auth/register | 用户注册 |
| POST | /api/auth/login | 用户登录 |
| GET | /api/characters/ | 获取角色列表 |
| POST | /api/characters/ | 创建角色 |
| GET | /api/conversations/ | 获取对话列表 |
| POST | /api/conversations/ | 创建对话 |
| POST | /api/chat/{id}/message | 发送消息 |
| WS | /ws/chat/{id} | WebSocket 聊天 |

## 🐛 常见问题

| 问题 | 解决方案 |
|------|---------|
| 数据库连接失败 | 检查 PostgreSQL 是否运行: `psql -U postgres` |
| Redis 连接失败 | 检查 Redis: `redis-cli ping` |
| Claude API 错误 | 验证 CLAUDE_API_KEY 是否正确设置 |
| WebSocket 连接失败 | 检查防火墙和代理设置 |
| 前端无法连接后端 | 验证 VITE_API_URL 和后端是否运行 |

## 📁 文件结构速查

```
backend/
├── app/main.py            # 主应用
├── app/models/            # 数据库模型
├── app/api/               # API 路由
├── app/services/          # 业务逻辑
└── requirements.txt       # 依赖

frontend/
├── src/main.jsx           # 入口
├── src/pages/             # 页面
├── src/store/             # 状态管理
├── src/api/               # API 客户端
└── package.json           # 依赖
```

## 🔐 安全设置

1. **更改 SECRET_KEY**
   - 后端 .env 中的 SECRET_KEY 必须修改

2. **设置强密码**
   - 在注册时使用强密码

3. **配置 CORS**
   - 编辑 backend/app/core/config.py

4. **启用 HTTPS**
   - 部署到生产环境时启用

## 📦 安装依赖

### 后端
```bash
cd backend
source venv/bin/activate
pip install -r requirements.txt
```

### 前端
```bash
cd frontend
npm install
```

## 🚢 部署

### Docker 部署
```bash
docker-compose up -d --build
docker-compose logs -f
```

### 生产环境
详见 `DEPLOYMENT.md`

## 📖 完整文档

- `README.md` - 项目完整说明
- `DEPLOYMENT.md` - 部署指南
- `CONTRIBUTING.md` - 贡献指南
- `docs/` - 详细文档（如果存在）

## 💡 开发提示

### 调试后端
```bash
# 查看详细日志
export PYTHONUNBUFFERED=1
uvicorn app.main:app --reload --log-level debug

# 进入 Python 交互式 Shell
python
```

### 调试前端
```bash
# 使用 React DevTools 浏览器插件
# 开启浏览器开发者工具 (F12)
# 查看 Networks 选项卡监控 API 调用
```

### 数据库操作
```bash
# 连接到数据库
psql -h localhost -U postgres -d ai_companion

# 查看表
\dt

# 查询
SELECT * FROM users;
```

## 📞 获取帮助

1. 查看日志输出
2. 检查 GitHub Issues
3. 查看文档和代码注释
4. 联系开发者

## 📋 检查清单

在提交代码前:

- [ ] 代码通过 linting
- [ ] 添加了相关测试
- [ ] 更新了文档
- [ ] 验证了功能
- [ ] 清理了调试代码

## 🎉 下一步

1. 创建第一个角色
2. 开始聊天
3. 探索 API 文档
4. 自定义系统提示词
5. 部署到云

---

需要帮助？查看 `README.md` 或 `DEPLOYMENT.md` 获取更详细的信息。
