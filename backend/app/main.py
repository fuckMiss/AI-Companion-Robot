from fastapi import FastAPI, HTTPException, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from contextlib import asynccontextmanager
import logging

from app.core.config import settings
from app.core.database import engine, Base
from app.models.models import User, Character, Conversation, Message
from app.api import auth, characters, conversations, chat, ws_chat

# 创建数据库表
Base.metadata.create_all(bind=engine)

# 日志配置
logging.basicConfig(level=logging.INFO)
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
