from fastapi import APIRouter, WebSocket, Depends, Query, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import User
from app.api.auth import decode_token
from app.api.handlers import ChatEngine
from app.ws.connection_manager import ConnectionManager
import json
import logging

logger = logging.getLogger(__name__)
router = APIRouter(tags=["websocket"])
manager = ConnectionManager()


def get_user_from_token(token: str, db: Session) -> User:
    """
    从令牌获取用户
    """
    payload = decode_token(token)
    if not payload:
        return None

    user_id = int(payload.get("sub"))
    user = db.query(User).filter(User.id == user_id).first()
    return user


@router.websocket("/ws/chat/{conversation_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    conversation_id: int,
    token: str = Query(...),
    db: Session = Depends(get_db),
):
    """
    WebSocket 聊天端点 - 使用 ChatEngine 处理完整流程
    
    使用三层记忆系统：
    1. 短期记忆（Redis）: 最近 N 条消息
    2. 长期记忆（PostgreSQL）: 定期摘要
    3. 上下文构建: 动态拼接 prompt
    
    工作流：
    1. 认证和验证对话
    2. 在消息接收循环中：
       - 接收用户消息
       - 使用 ChatEngine 处理流程（包含成本控制）
       - 通过 WebSocket 实时发送流式响应
       - 处理摘要生成（如果需要）
    """
    # 认证
    user = get_user_from_token(token, db)
    if not user:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    # 验证对话权限
    if not ChatEngine().validate_conversation(db, conversation_id, user.id):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    # 连接
    await manager.connect(user.id, websocket)

    chat_engine = ChatEngine()

    try:
        while True:
            # 接收消息
            data = await websocket.receive_text()
            message_data = json.loads(data)
            content = message_data.get("content", "").strip()

            if not content:
                continue

            logger.debug(f"收到 WebSocket 消息: 对话={conversation_id}, 用户={user.id}, 长度={len(content)}")

            # 发送用户消息确认
            await manager.send_json(
                user.id,
                {
                    "type": "user_message",
                    "content": content,
                    "role": "user",
                },
            )

            # 使用 ChatEngine 流式处理消息
            try:
                async for chunk, metadata in chat_engine.process_message_stream(
                    db=db,
                    conversation_id=conversation_id,
                    user_id=user.id,
                    message_content=content,
                ):
                    # 如果有文本块，发送它
                    if chunk:
                        await manager.send_json(
                            user.id,
                            {
                                "type": "assistant_message_chunk",
                                "content": chunk,
                                "role": "assistant",
                            },
                        )

                    # 如果有元数据，处理它
                    if metadata:
                        event_type = metadata.get("type", "unknown")

                        if event_type == "context_info":
                            # 发送上下文信息
                            context_data = metadata.get("data", {})
                            logger.debug(f"上下文信息: {context_data}")

                        elif event_type == "message_complete":
                            # 消息处理完成
                            context_info = metadata.get("context_info", {})

                            # 检查是否有摘要信息
                            summary_info = metadata.get("summary_info")
                            if summary_info:
                                await manager.send_json(
                                    user.id,
                                    {
                                        "type": "memory_summarized",
                                        "message_count": summary_info.get("message_count", 0),
                                        "tokens_used": summary_info.get("tokens_used", 0),
                                        "summary": summary_info.get("summary", ""),
                                    },
                                )
                                logger.info(
                                    f"✅ 为对话 {conversation_id} 生成了摘要 "
                                    f"({summary_info.get('message_count', 0)} 条消息)"
                                )

                            # 发送完成标记
                            await manager.send_json(
                                user.id,
                                {
                                    "type": "assistant_message_complete",
                                    "role": "assistant",
                                    "context_info": context_info,
                                },
                            )

                        elif event_type == "error":
                            # 错误信息
                            error_msg = metadata.get("content", "未知错误")
                            logger.error(f"处理消息时出错: {error_msg}")
                            await manager.send_json(
                                user.id,
                                {
                                    "type": "error",
                                    "content": error_msg,
                                },
                            )

            except Exception as process_error:
                logger.error(f"ChatEngine 处理错误: {process_error}", exc_info=True)
                await manager.send_json(
                    user.id,
                    {
                        "type": "error",
                        "content": f"处理消息失败: {str(process_error)}",
                    },
                )

    except Exception as e:
        logger.error(f"WebSocket 错误: {e}", exc_info=True)
    finally:
        manager.disconnect(user.id, websocket)
