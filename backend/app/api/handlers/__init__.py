"""
聊天处理器模块
导出核心类供 API 路由使用

架构优化：已将 MessageHandler 和 ContextBuilder 合并到 ChatEngine
"""

from app.api.handlers.chat_engine import ChatEngine
from app.api.handlers.summary_service import SummaryManager

__all__ = [
    "ChatEngine",
    "SummaryManager",
]
