#!/usr/bin/env python3
"""
架构重构快速开始指南
快速了解新的 ChatEngine 架构
"""

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 1️⃣ 导入 ChatEngine
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

from app.api.handlers import ChatEngine
from sqlalchemy.orm import Session

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 2️⃣ 用法 A: 同步处理（返回完整回复）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

async def example_sync_processing(
    db: Session,
    conversation_id: int,
    user_id: int,
    message_content: str,
):
    """
    同步处理模式 - 等待完整回复才返回
    适用于: 标准问答、批量处理
    """
    chat_engine = ChatEngine()
    
    full_response, metadata = await chat_engine.process_message(
        db=db,
        conversation_id=conversation_id,
        user_id=user_id,
        message_content=message_content,
        # 可选参数:
        temperature=0.7,            # 温度 (0.0-2.0)
        max_output_tokens=1024,     # 最大输出 token
        max_context_tokens=3000,    # 最大上下文 token
    )
    
    # 检查成功与否
    if metadata["success"]:
        print(f"✅ 成功!")
        print(f"回复: {full_response}")
        print(f"上下文: {metadata['context_info']}")
        if metadata.get("memory_summary_info"):
            print(f"摘要已生成: {metadata['memory_summary_info']}")
    else:
        print(f"❌ 失败: {metadata['errors']}")
    
    return full_response

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 3️⃣ 用法 B: 异步流式处理（边收边返回）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

async def example_streaming_processing(
    db: Session,
    conversation_id: int,
    user_id: int,
    message_content: str,
):
    """
    流式处理模式 - 逐个返回文本块和元数据
    适用于: SSE、WebSocket、实时显示
    """
    chat_engine = ChatEngine()
    
    async for chunk, metadata in chat_engine.process_message_stream(
        db=db,
        conversation_id=conversation_id,
        user_id=user_id,
        message_content=message_content,
    ):
        # chunk: 文本块 (可能为 None)
        # metadata: 元数据字典 (可能为 None)
        
        if chunk:
            # 收到文本块
            print(f"📝 块: {chunk}", end="", flush=True)
        
        if metadata:
            event_type = metadata.get("type", "unknown")
            
            if event_type == "context_info":
                # 上下文信息事件
                context_data = metadata.get("data", {})
                print(f"\n📊 上下文: {context_data}")
            
            elif event_type == "message_complete":
                # 消息处理完成事件
                context_info = metadata.get("context_info", {})
                summary_info = metadata.get("summary_info")
                
                print(f"\n✅ 消息完成!")
                print(f"📊 上下文: {context_info}")
                
                if summary_info:
                    print(f"📝 摘要已生成: {summary_info['message_count']} 条消息")
            
            elif event_type == "error":
                # 错误事件
                error_msg = metadata.get("content", "未知错误")
                print(f"\n❌ 错误: {error_msg}")

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 4️⃣ 用法 C: HTTP SSE 端点示例
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

"""
现在 chat.py 的一个 SSE 生成器非常简洁：

async def sse_message_generator(conversation_id, message_content, current_user, db):
    # 创建引擎
    chat_engine = ChatEngine()
    
    # 流式处理
    async for chunk, metadata in chat_engine.process_message_stream(
        db=db,
        conversation_id=conversation_id,
        user_id=current_user.id,
        message_content=message_content,
    ):
        # 发送文本块
        if chunk:
            yield f"data: {json.dumps({'type': 'content_chunk', 'content': chunk})}\\n\\n"
        
        # 处理元数据
        if metadata:
            if metadata.get("type") == "message_complete":
                yield f"data: {json.dumps({'type': 'message_complete'})}\\n\\n"
            elif metadata.get("type") == "error":
                yield f"data: {json.dumps({'type': 'error', 'content': metadata.get('content')})}\\n\\n"

@router.post("/{conversation_id}/message")
async def send_message(conversation_id, message, db, current_user):
    return StreamingResponse(
        sse_message_generator(conversation_id, message.content, current_user, db),
        media_type="text/event-stream",
    )
"""

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 5️⃣ 用法 D: WebSocket 端点示例
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

"""
现在 ws_chat.py 的 WebSocket 处理也很清晰：

@router.websocket("/ws/chat/{conversation_id}")
async def websocket_endpoint(websocket, conversation_id, token, db):
    # 认证
    user = get_user_from_token(token, db)
    if not user:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    
    # 连接
    await manager.connect(user.id, websocket)
    chat_engine = ChatEngine()
    
    try:
        while True:
            # 接收消息
            data = await websocket.receive_text()
            content = json.loads(data).get("content", "").strip()
            
            # 流式处理
            async for chunk, metadata in chat_engine.process_message_stream(
                db=db,
                conversation_id=conversation_id,
                user_id=user.id,
                message_content=content,
            ):
                if chunk:
                    await manager.send_json(user.id, {
                        "type": "assistant_message_chunk",
                        "content": chunk,
                    })
                
                if metadata:
                    if metadata.get("type") == "message_complete":
                        await manager.send_json(user.id, {
                            "type": "assistant_message_complete",
                            "context_info": metadata.get("context_info"),
                        })
                    elif metadata.get("type") == "error":
                        await manager.send_json(user.id, {
                            "type": "error",
                            "content": metadata.get("content"),
                        })
    finally:
        manager.disconnect(user.id, websocket)
"""

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 6️⃣ 使用 ChatEngine 的类和方法
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

"""
ChatEngine 的完整 API:

class ChatEngine:
    
    # 方法 1: 验证对话
    def validate_conversation(db, conversation_id, user_id) -> bool
        # 返回: 对话是否有效
    
    # 方法 2: 同步处理（返回完整回复）
    async def process_message(
        db: Session,
        conversation_id: int,
        user_id: int,
        message_content: str,
        temperature: float = 0.7,
        max_output_tokens: Optional[int] = None,
        max_context_tokens: Optional[int] = None,
    ) -> Tuple[str, Dict]:
        # 返回: (完整回复, 元数据)
        # 元数据包含: success, errors, context_info, memory_summary_info
    
    # 方法 3: 流式处理（异步生成器）
    async def process_message_stream(
        db: Session,
        conversation_id: int,
        user_id: int,
        message_content: str,
        temperature: float = 0.7,
        max_output_tokens: Optional[int] = None,
        max_context_tokens: Optional[int] = None,
    ) -> AsyncIterator[Tuple[str, Optional[Dict]]]:
        # 异步生成器
        # 产生: (文本块 or None, 元数据 or None) 对
"""

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 7️⃣ 元数据格式说明
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

"""
process_message_stream 返回的元数据类型:

1️⃣ context_info 事件:
{
    "type": "context_info",
    "data": {
        "system_prompt_set": bool,           # 是否设置了系统提示
        "long_term_summary_used": bool,      # 是否使用了长期摘要
        "short_term_messages_count": int,    # 短期消息数
        "total_tokens_estimate": int,        # 总 token 估算
        "truncation_info": {...},            # 截断信息
    }
}

2️⃣ message_complete 事件:
{
    "type": "message_complete",
    "success": True,
    "context_info": {...},                   # 同上
    "summary_info": {
        "message_count": int,                # 摘要包含的消息数
        "tokens_used": int,                  # 摘要使用的 token
        "summary": str,                      # 摘要内容（如果生成）
    } or None,
}

3️⃣ error 事件:
{
    "type": "error",
    "content": str,  # 错误信息
}
"""

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 8️⃣ 集成的功能说明
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

"""
ChatEngine 自动集成了以下功能:

✅ 消息处理 (MessageHandler)
  - 验证对话和角色
  - 保存用户消息到数据库
  - 保存助手消息到数据库
  - 查询消息历史

✅ 三层记忆系统 (MemoryService)
  - 短期记忆 (Redis): 最近 N 条消息
  - 长期记忆 (PostgreSQL): 历史摘要
  - 上下文构建: 动态组合三层

✅ 成本控制 (CostController)
  - 限制输出 tokens (max_tokens)
  - 限制上下文长度 (max_context_tokens)
  - 验证温度参数 (0.0-2.0)
  - 智能消息裁剪 (Token 基础)
  - 成本追踪 (自动记录)

✅ 摘要管理 (SummaryManager)
  - 检查是否需要生成摘要
  - 生成摘要 (调用 Claude)
  - 保存长期记忆

✅ Claude API 集成 (ClaudeService)
  - 流式调用支持
  - 上下文感知
  - Token 计数

✅ 错误处理
  - 验证错误
  - 数据库错误
  - API 错误
  - 摘要错误
  - 优雅的错误返回
"""

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 9️⃣ 日志输出示例
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

"""
运行 ChatEngine 时的日志输出示例:

[DEBUG] 已保存用户消息 42
[DEBUG] 已保存助手消息 43

[INFO] ✅ 对话 123 的上下文已构建 - 
       系统提示: True, 
       长期摘要: True, 
       短期消息数: 8, 
       总 tokens: 2896

[INFO] 💰 API 调用成本 - Tokens: 2400+512=2912 | 成本: $0.01488 | 总计: 5824 tokens, $0.03

[INFO] ✂️ 消息已裁剪: 移除了 5 条最旧的消息 (保留: 8 条)

[INFO] ✅ 为对话 123 生成了摘要 - 消息 10-29, 共 20 条, 450 tokens
"""

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 🔟 常见问题
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

"""
Q1: 如何选择 process_message 还是 process_message_stream?
A:  - process_message: 需要完整回复后才能返回 (REST API)
    - process_message_stream: 需要实时流式响应 (SSE, WebSocket)

Q2: 成本控制是否自动启用?
A:  是的！ChatEngine 内部使用的 ClaudeService 和 MemoryService 
    都已集成成本控制，自动应用所有限制。无需手动配置。

Q3: 如何自定义 token 限制?
A:  可以修改 CostConfig:
    from app.services.cost_controller import CostConfig
    CostConfig.MAX_TOKENS_OUTPUT = 2048
    CostConfig.MAX_CONTEXT_TOKENS = 5000

Q4: 摘要是何时生成的?
A:  当消息总数是 summarize_interval 的倍数时自动生成。
    默认间隔是 20 条消息。

Q5: 如何处理错误?
A:  检查 metadata['success'] (process_message) 或 
    metadata.get('type') == 'error' (process_message_stream)

Q6: 是否向后兼容?
A:  是的！外部 API 完全不变，所有改进都是内部的。
    现有客户端代码无需修改。
"""

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 总结
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

"""
✅ 重构完成！

新的 ChatEngine 架构提供了:
  ✅ 统一的聊天处理逻辑 (HTTP + WebSocket)
  ✅ 完全消除代码重复
  ✅ 清晰的关注点分离
  ✅ 完整的成本控制集成
  ✅ 完整的三层记忆集成
  ✅ 100% 向后兼容
  ✅ 生产级别的错误处理
  ✅ 详细的日志输出

立即开始使用 ChatEngine!
"""
