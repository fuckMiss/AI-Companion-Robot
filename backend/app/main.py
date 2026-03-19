from fastapi import FastAPI, HTTPException, Header, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import logging
from sqlalchemy import text

from app.core.config import settings
from app.core.database import engine, Base
from app.models.models import User, Character, Conversation, Message
from app.api import auth, characters, conversations, chat, ws_chat, users, media

# 创建数据库表
Base.metadata.create_all(bind=engine)

# 轻量自迁移：为既有数据库补齐新增列（可回退、无破坏）
try:
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS avatar_url VARCHAR(255);"))
except Exception:
    # 不阻塞启动：若数据库不支持 IF NOT EXISTS 或权限不足，仍允许服务启动
    pass

# 日志配置 - 仅显示应用对话日志，隐藏所有第三方库日志
import sys

# 获取根 logger 并禁用所有默认处理器
root_logger = logging.getLogger()
# 清除所有已有的处理器
for handler in root_logger.handlers[:]:
    root_logger.removeHandler(handler)

# 创建仅输出应用日志的处理器
handler = logging.StreamHandler(sys.stdout)
handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))

# 应用自己的 logger - 保留 INFO 级别
app_logger = logging.getLogger('app')
app_logger.setLevel(logging.INFO)
app_logger.addHandler(handler)
app_logger.propagate = False

# 禁用所有第三方库日志
logging.getLogger('sqlalchemy').setLevel(logging.CRITICAL)
logging.getLogger('sqlalchemy.engine').setLevel(logging.CRITICAL)
logging.getLogger('sqlalchemy.pool').setLevel(logging.CRITICAL)
logging.getLogger('redis').setLevel(logging.CRITICAL)
logging.getLogger('urllib3').setLevel(logging.CRITICAL)
logging.getLogger('asyncio').setLevel(logging.CRITICAL)
logging.getLogger('httpx').setLevel(logging.CRITICAL)
logging.getLogger('anyio').setLevel(logging.CRITICAL)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动事件
    logger.info("应用程序启动")
    yield
    # 关闭事件
    logger.info("应用程序关闭")


app = FastAPI(
    title=settings.APP_NAME,
    description="AI 陪伴机器人 API",
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

# CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =====================
# 全局异常处理
# =====================

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """
    全局 RequestValidationError 异常处理器
    打印详细的验证错误信息用于调试
    """
    logger.error(f"请求验证错误 - 路径: {request.url.path}")
    logger.error(f"请求方法: {request.method}")
    logger.error(f"错误详情: {exc.errors()}")
    
    # 格式化错误信息以便前端理解
    errors = []
    for error in exc.errors():
        error_detail = {
            "location": error.get("loc", []),
            "message": error.get("msg", ""),
            "type": error.get("type", "")
        }
        errors.append(error_detail)
        logger.error(f"  - 位置: {error_detail['location']}, 消息: {error_detail['message']}")
    
    return JSONResponse(
        status_code=422,
        content={
            "detail": "请求验证失败",
            "errors": errors,
        }
    )


# 自定义 JWT 依赖
async def verify_token(authorization: str = Header(...)) -> str:
    """
    验证 JWT 令牌
    """
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="无效的授权头")
    return authorization[7:]


# 路由
app.include_router(auth.router)
app.include_router(characters.router)
app.include_router(conversations.router)
app.include_router(chat.router)
app.include_router(ws_chat.router)
app.include_router(users.router)
app.include_router(media.router)

# 静态文件（头像/图片等上传）
app.mount("/static", StaticFiles(directory="app/static"), name="static")


# 健康检查
@app.get("/health")
async def health_check():
    """
    健康检查端点
    """
    return {"status": "healthy", "message": "服务运行正常"}


@app.get("/")
async def root():
    """
    根路由
    """
    return {
        "message": f"欢迎使用 {settings.APP_NAME}",
        "version": settings.APP_VERSION,
        "docs": "/docs",
    }


# 自定义 OpenAPI 文档
def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    openapi_schema = get_openapi(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="AI 陪伴机器人 - 完整 API 文档",
        routes=app.routes,
    )
    openapi_schema["info"]["x-logo"] = {
        "url": "https://fastapi.tiangolo.com/img/logo-margin/logo-teal.png"
    }
    app.openapi_schema = openapi_schema
    return app.openapi_schema


app.openapi = custom_openapi


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
