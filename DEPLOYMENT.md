# 部署指南

本指南详细说明如何在不同环境中部署 AI 陪伴机器人。

## 目录

1. [本地开发部署](#本地开发部署)
2. [Docker Compose 部署](#docker-compose-部署)
3. [生产环境部署](#生产环境部署)
4. [故障排除](#故障排除)

## 本地开发部署

### 前置条件

- Python 3.11 或更高版本
- Node.js 18.0 或更高版本
- PostgreSQL 15 或更高版本
- Redis 7 或更高版本
- Git

### 步骤 1: 准备环境

#### 安装 PostgreSQL (如果尚未安装)

**Windows:**
```bash
# 使用 Chocolatey
choco install postgresql

# 或从官网下载安装程序
# https://www.postgresql.org/download/windows/
```

**macOS:**
```bash
brew install postgresql
brew services start postgresql
```

**Linux (Ubuntu/Debian):**
```bash
sudo apt-get update
sudo apt-get install postgresql postgresql-contrib
sudo systemctl start postgresql
```

#### 安装 Redis

**Windows:**
```bash
# 使用 Chocolatey
choco install redis

# 或从 WSL 运行 Redis
wsl
sudo apt-get install redis-server
sudo service redis-server start
```

**macOS:**
```bash
brew install redis
brew services start redis
```

**Linux:**
```bash
sudo apt-get install redis-server
sudo systemctl start redis-server
```

### 步骤 2: 创建数据库

```bash
# 使用 psql 连接到 PostgreSQL
psql -U postgres

# 在 PostgreSQL 中执行
CREATE DATABASE ai_companion;
```

### 步骤 3: 后端设置

```bash
cd backend

# 创建虚拟环境
python -m venv venv

# 激活虚拟环境
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
# 编辑 .env 文件
cp .env.example .env  # 如果存在示例文件

# 设置 CLAUDE_API_KEY
# 在 .env 中修改: CLAUDE_API_KEY=your_key_here

# 初始化数据库（可选）
python scripts/init_db.py

# 运行服务器
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 步骤 4: 前端设置

在新终端中:

```bash
cd frontend

# 安装依赖
npm install

# 创建 .env 文件 (如果尚不存在)
cat > .env << EOF
VITE_API_URL=http://localhost:8000
VITE_WS_URL=ws://localhost:8000
EOF

# 运行开发服务器
npm run dev
```

### 步骤 5: 验证安装

- 打开浏览器访问 `http://localhost:3000`
- 创建账户并登录
- 创建聊天角色和对话
- 验证 API 文档 `http://localhost:8000/docs`

## Docker Compose 部署

### 前置条件

- Docker 20.10+
- Docker Compose 2.0+

### 配置

#### 1. 准备环境变量

创建 `.env` 文件在项目根目录:

```bash
cat > .env << EOF
CLAUDE_API_KEY=your_claude_api_key_here
SECRET_KEY=your-super-secret-key-change-this-in-production
DEBUG=False
EOF
```

#### 2. 启动服务

```bash
# 构建并启动所有服务
docker-compose up -d

# 查看日志
docker-compose logs -f

# 查看特定服务日志
docker-compose logs -f backend
docker-compose logs -f frontend
```

#### 3. 验证服务状态

```bash
# 列出运行中的容器
docker-compose ps

# 测试后端健康检查
curl http://localhost:8000/health

# 验证前端
# 访问 http://localhost:3000
```

#### 4. 停止服务

```bash
# 停止所有服务（保留数据）
docker-compose stop

# 停止并移除所有服务（移除数据）
docker-compose down

# 停止并清理所有资源（包括卷）
docker-compose down -v
```

### 常用命令

```bash
# 查看日志
docker-compose logs -f [service_name]

# 重启服务
docker-compose restart [service_name]

# 重新构建镜像
docker-compose up -d --build

# 运行一次性命令
docker-compose exec backend python scripts/init_db.py

# 进入容器
docker-compose exec backend bash
docker-compose exec frontend sh
```

## 生产环境部署

### 使用 Ubuntu 20.04 + Nginx + Gunicorn + Systemd

#### 1. 初始设置

```bash
# 更新系统
sudo apt-get update
sudo apt-get upgrade -y

# 安装必要的包
sudo apt-get install -y python3.11 python3.11-venv nodejs npm \
    postgresql postgresql-contrib redis-server nginx supervisor git

# 创建应用用户
sudo useradd -m -s /bin/bash appuser
sudo su - appuser
```

#### 2. 克隆项目

```bash
cd /home/appuser
git clone <your-repo-url> ai_companion
cd ai_companion
```

#### 3. 后端部署

```bash
# 设置虚拟环境
python3.11 -m venv backend/venv
source backend/venv/bin/activate

# 安装依赖
pip install --upgrade pip
pip install -r backend/requirements.txt
pip install gunicorn

# 配置环境变量
cd backend
cp .env.production .env
# 编辑 .env 设置正确的值

# 测试应用
gunicorn app.main:app --bind 0.0.0.0:8000

# 创建 systemd 服务文件
sudo tee /etc/systemd/system/ai-companion-backend.service > /dev/null << EOF
[Unit]
Description=AI Companion Backend
After=network.target postgresql.service redis-server.service

[Service]
Type=notify
User=appuser
WorkingDirectory=/home/appuser/ai_companion/backend
Environment="PATH=/home/appuser/ai_companion/backend/venv/bin"
ExecStart=/home/appuser/ai_companion/backend/venv/bin/gunicorn \\
          app.main:app \\
          --bind 127.0.0.1:8000 \\
          --workers 4 \\
          --worker-class uvicorn.workers.UvicornWorker \\
          --access-logfile - \\
          --error-logfile -
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

# 启用服务
sudo systemctl daemon-reload
sudo systemctl enable ai-companion-backend
sudo systemctl start ai-companion-backend
```

#### 4. 前端部署

```bash
cd /home/appuser/ai_companion/frontend

# 安装依赖并构建
npm install
npm run build

# 配置环境变量
cat > .env.production << EOF
VITE_API_URL=https://yourdomain.com
VITE_WS_URL=wss://yourdomain.com
EOF

# 重新构建
npm run build

# 前端文件将在 dist/ 目录中
```

#### 5. Nginx 配置

创建 `/etc/nginx/sites-available/ai-companion`:

```nginx
upstream backend {
    server 127.0.0.1:8000;
}

server {
    listen 80;
    server_name yourdomain.com www.yourdomain.com;
    
    # 重定向到 HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name yourdomain.com www.yourdomain.com;
    
    # SSL 证书配置 (使用 Let's Encrypt)
    ssl_certificate /etc/letsencrypt/live/yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/yourdomain.com/privkey.pem;
    
    # 前端静态文件
    location / {
        root /home/appuser/ai_companion/frontend/dist;
        try_files $uri $uri/ /index.html;
        expires 30d;
        add_header Cache-Control "public, immutable";
    }
    
    # API 代理
    location /api/ {
        proxy_pass http://backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
    
    # WebSocket 代理
    location /ws/ {
        proxy_pass http://backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 86400;
    }
}
```

启用站点:

```bash
sudo ln -s /etc/nginx/sites-available/ai-companion /etc/nginx/sites-enabled/
sudo systemctl restart nginx
```

#### 6. SSL 证书 (Let's Encrypt)

```bash
sudo apt-get install certbot python3-certbot-nginx
sudo certbot certonly --nginx -d yourdomain.com -d www.yourdomain.com
```

#### 7. 数据库备份

创建备份脚本 `/home/appuser/backup.sh`:

```bash
#!/bin/bash
BACKUP_DIR="/home/appuser/backups"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
DB_NAME="ai_companion"

mkdir -p $BACKUP_DIR

# PostgreSQL 备份
pg_dump -U postgres $DB_NAME > $BACKUP_DIR/db_$TIMESTAMP.sql

# 压缩备份
gzip $BACKUP_DIR/db_$TIMESTAMP.sql

# 删除 30 天前的备份
find $BACKUP_DIR -name "db_*.sql.gz" -mtime +30 -delete

echo "Backup completed: $BACKUP_DIR/db_$TIMESTAMP.sql.gz"
```

添加 cron 任务:

```bash
# 每天凌晨 2 点运行备份
0 2 * * * /home/appuser/backup.sh
```

### 监控和日志

#### 使用 Supervisor 监控后端

创建 `/etc/supervisor/conf.d/ai-companion.conf`:

```ini
[program:ai-companion-backend]
directory=/home/appuser/ai_companion/backend
command=/home/appuser/ai_companion/backend/venv/bin/gunicorn \
         app.main:app \
         --bind 127.0.0.1:8000 \
         --workers 4 \
         --worker-class uvicorn.workers.UvicornWorker
user=appuser
autostart=true
autorestart=true
stderr_logfile=/var/log/ai-companion/backend.err.log
stdout_logfile=/var/log/ai-companion/backend.out.log
```

启用:

```bash
sudo supervisorctl reread
sudo supervisorctl update
sudo supervisorctl start ai-companion-backend
```

## 故障排除

### 问题 1: 数据库连接失败

```bash
# 检查 PostgreSQL 状态
sudo systemctl status postgresql

# 查看日志
sudo tail -f /var/log/postgresql/postgresql-13-main.log

# 重启服务
sudo systemctl restart postgresql
```

### 问题 2: Redis 连接失败

```bash
# 检查 Redis 状态
sudo systemctl status redis-server

# 测试连接
redis-cli ping

# 重启服务
sudo systemctl restart redis-server
```

### 问题 3: 后端无响应

```bash
# 检查日志
sudo journalctl -u ai-companion-backend -f

# 检查进程
ps aux | grep gunicorn

# 重启服务
sudo systemctl restart ai-companion-backend
```

### 问题 4: WebSocket 连接失败

- 确保 Nginx 配置了 WebSocket 代理
- 检查防火墙允许 WebSocket 端口
- 验证前端的 `VITE_WS_URL` 配置正确

### 问题 5: 内存不足

```bash
# 检查内存使用
free -h

# 检查各进程内存
ps aux | sort -k 3 -rn | head -5
```

## 性能优化

1. **增加 Gunicorn 工作进程**: 根据 CPU 核心数调整
2. **启用 Gzip 压缩**: 在 Nginx 配置中
3. **使用 CDN**: 为静态资源
4. **数据库索引**: 优化查询性能
5. **连接池**: 调整 PostgreSQL 参数

## 监控建议

- 使用 Prometheus + Grafana 监控指标
- 配置告警用于错误和性能问题
- 定期检查日志
- 监控磁盘空间和数据库大小

## 更新和维护

```bash
# 更新依赖
cd /home/appuser/ai_companion

# 后端
cd backend
source venv/bin/activate
pip install --upgrade -r requirements.txt

# 前端
cd ../frontend
npm update
npm run build

# 重启服务
sudo systemctl restart ai-companion-backend
sudo systemctl reload nginx
```
