from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import User
from app.schemas.schemas import ChatMessage
from app.api.auth import get_current_user
from app.api.handlers import ChatEngine
import json
import logging

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chat", tags=["chat"])


async def sse_message_generator(
    conversation_id: int,
    message_content: str,
    current_user: User,
    db: Session,
):
    """
    SSE 流式生成器 - 通过 ChatEngine 处理完整的消息流程
    
    这个生成器负责将 ChatEngine 的异步结果转换为 SSE 格式
    
    事件类型:
    - context_info: 上下文信息
    - content_chunk: 流式文本块
    - summary_generated: 摘要已生成
    - message_complete: 消息处理完成
    - error: 错误信息
    """
    chat_engine = ChatEngine()
    
    async for chunk, metadata in chat_engine.process_message_stream(
        db=db,
        conversation_id=conversation_id,
        user_id=current_user.id,
        message_content=message_content,
    ):
        try:
            # 如果有文本块，发送它
            if chunk:
                yield f"data: {json.dumps({'type': 'content_chunk', 'content': chunk})}\n\n"
            
            # 如果有元数据，处理它
            if metadata:
                event_type = metadata.get("type", "unknown")
                
                if event_type == "context_info":
                    # 发送上下文信息
                    yield f"data: {json.dumps({'type': 'context_info', 'data': metadata.get('data', {})})}\n\n"
                
                elif event_type == "message_complete":
                    # 消息处理完成
                    # 检查是否有摘要信息
                    summary_info = metadata.get("summary_info")
                    if summary_info:
                        yield f"data: {json.dumps({'type': 'summary_generated', 'message_count': summary_info.get('message_count', 0), 'tokens_used': summary_info.get('tokens_used', 0)})}\n\n"
                    
                    # 发送完成标记
                    yield f"data: {json.dumps({'type': 'message_complete', 'role': 'assistant'})}\n\n"
                
                elif event_type == "error":
                    # 错误信息
                    yield f"data: {json.dumps({'type': 'error', 'content': metadata.get('content', '未知错误')})}\n\n"
                    return
            
        except Exception as e:
            logger.error(f"SSE 生成过程中出错: {e}")
            yield f"data: {json.dumps({'type': 'error', 'content': f'流式传输错误: {str(e)}'})}\n\n"
            return


@router.post("/{conversation_id}/message")
async def send_message(
    conversation_id: int,
    message: ChatMessage,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    发送消息到对话 - 流式 SSE 响应
    
    使用 ChatEngine 处理完整的聊天流程，然后通过 SSE 流式返回结果
    
    特点:
    - 三层记忆系统（短期、长期、上下文构建）
    - Token 长度控制（自动截断超出预算的消息）
    - 自动摘要生成（可配置间隔）
    - 成本控制集成
    
    客户端接收事件类型:
    - context_info: 上下文元数据
    - content_chunk: 流式文本块
    - summary_generated: 已生成长期摘要
    - message_complete: 消息完成
    - error: 错误消息
    """
    return StreamingResponse(
        sse_message_generator(
            conversation_id,
            message.content,
            current_user,
            db,
        ),
        media_type="text/event-stream",
        headers={
            "X-Accel-Buffering": "no",
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )

