"""
聊天引擎 - 统一的聊天处理逻辑

架构：结构收敛优化版本
- 合并了 MessageHandler 和 ContextBuilder 的功能
- 保留 SummaryService 作为独立外部组件
- 使用统一的 LLM Provider 架构支持多家模型
- 目标：280 行代码，8 个方法，单文件完整逻辑
"""

from sqlalchemy.orm import Session
from app.models.models import User, Character, Conversation, Message
from app.services.unified_llm_service import UnifiedLLMService
from app.services.memory_service import MemoryService
from app.api.handlers.summary_service import SummaryManager
from typing import AsyncIterator, Dict, Optional, Tuple, List
import logging

logger = logging.getLogger(__name__)


class ChatEngine:
    """
    聊天引擎 - 统一的聊天处理逻辑
    
    职责:
    - 验证对话和角色
    - 保存消息到数据库
    - 构建完整的上下文
    - 调用 Claude API
    - 管理短期和长期记忆
    - 决定和生成摘要
    
    设计原则:
    - 独立于协议（HTTP/WebSocket 都可以使用）
    - 完全异步处理核心流程
    - 集成成本控制和三层记忆系统
    - 使用私有方法实现细节，公开方法作为接口
    """

    def __init__(self):
        """初始化聊天引擎 - 注入统一的 LLM 服务和其他核心服务"""
        self.llm_service = UnifiedLLMService()  # 使用统一的 LLM 服务
        self.memory_service = MemoryService()
        self.summary_manager = SummaryManager()
        logger.info(f"聊天引擎已初始化，使用 LLM 服务: {self.llm_service.provider.__class__.__name__}")

    # 公开接口（2 个方法）
    async def process_message(
        self,
        db: Session,
        conversation_id: int,
        user_id: int,
        message_content: str,
        temperature: float = 0.7,
        max_output_tokens: Optional[int] = None,
        max_context_tokens: Optional[int] = None,
    ) -> Tuple[str, Dict]:
        """
        处理单条消息的完整流程（非流式版本）
        
        返回: (完整回复内容, 元数据字典)
        """
        metadata = {"success": False, "errors": []}
        try:
            # 校验层：验证对话
            result = self._validate_conversation(db, conversation_id, user_id)
            if not result:
                metadata["errors"].append("对话或角色不存在")
                return "", metadata
            conversation, character = result

            # 数据层：获取配置
            config = self.memory_service.get_or_create_memory_config(db, conversation_id)
            
            # 数据层：保存用户消息
            await self._save_user_message(db, conversation_id, user_id, message_content)
            self._add_to_short_term_memory(conversation_id, "user", message_content, config)

            # 上下文构建层：准备 LLM 输入
            if max_context_tokens is None:
                max_context_tokens = config.max_context_tokens if config else 3000
            context = await self._build_context(
                db, conversation_id, character, max_context_tokens
            )
            metadata["context_info"] = self._get_context_info(context)

            # 模型调用层：获取 LLM 回复
            full_response = await self._call_llm(
                user_message=message_content,
                context=context,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
            )

            # 后处理层：保存回复
            await self._save_assistant_message(db, conversation_id, user_id, full_response)
            self._add_to_short_term_memory(conversation_id, "assistant", full_response, config)

            # 后处理层：处理摘要
            summary_info = await self._handle_summary(db, conversation_id, config)
            if summary_info:
                metadata["memory_summary_info"] = summary_info

            metadata["success"] = True
            return full_response, metadata

        except Exception as e:
            logger.error(f"处理消息时出错: {e}", exc_info=True)
            metadata["errors"].append(str(e))
            return "", metadata

    async def process_message_stream(
        self,
        db: Session,
        conversation_id: int,
        user_id: int,
        message_content: str,
        temperature: float = 0.7,
        max_output_tokens: Optional[int] = None,
        max_context_tokens: Optional[int] = None,
    ) -> AsyncIterator[Tuple[str, Optional[Dict]]]:
        """
        处理单条消息的流式版本
        
        异步生成器，按顺序返回:
        1. 上下文信息 metadata
        2. 流式文本块
        3. 完成 metadata
        """
        full_response = ""
        try:
            # 校验层：验证对话
            result = self._validate_conversation(db, conversation_id, user_id)
            if not result:
                yield None, {"type": "error", "content": "对话或角色不存在"}
                return
            conversation, character = result

            # 数据层：获取配置和保存用户消息
            config = self.memory_service.get_or_create_memory_config(db, conversation_id)
            await self._save_user_message(db, conversation_id, user_id, message_content)
            self._add_to_short_term_memory(conversation_id, "user", message_content, config)

            # 上下文构建层：准备 LLM 输入
            if max_context_tokens is None:
                max_context_tokens = config.max_context_tokens if config else 3000
            context = await self._build_context(
                db, conversation_id, character, max_context_tokens
            )
            context_info = self._get_context_info(context)
            yield None, {"type": "context_info", "data": context_info}

            # 模型调用层：流式获取 LLM 回复
            try:
                async for chunk in self._stream_llm_response(
                    user_message=message_content,
                    context=context,
                    temperature=temperature,
                    max_output_tokens=max_output_tokens,
                ):
                    full_response += chunk
                    yield chunk, None
            except Exception as stream_error:
                logger.error(f"流式响应错误: {stream_error}")
                yield None, {"type": "error", "content": f"流式响应错误: {str(stream_error)}"}
                return

            # 后处理层：保存回复
            await self._save_assistant_message(db, conversation_id, user_id, full_response)
            self._add_to_short_term_memory(conversation_id, "assistant", full_response, config)

            # 后处理层：处理摘要
            summary_info = await self._handle_summary(db, conversation_id, config)

            # 返回完成消息
            yield None, {
                "success": True,
                "type": "message_complete",
                "summary_info": summary_info,
                "context_info": context_info,
            }

        except Exception as e:
            logger.error(f"处理消息流时出错: {e}", exc_info=True)
            yield None, {"type": "error", "content": f"服务器错误: {str(e)}"}

    def validate_conversation(
        self,
        db: Session,
        conversation_id: int,
        user_id: int,
    ) -> bool:
        """验证对话是否存在且属于用户"""
        return self._validate_conversation(db, conversation_id, user_id) is not None

    # ========== 校验层 ==========
    # 验证对话和角色的存在性与权限
    
    def _validate_conversation(
        self,
        db: Session,
        conversation_id: int,
        user_id: int,
    ) -> Optional[Tuple[Conversation, Character]]:
        """验证对话和相关角色是否存在"""
        conversation = db.query(Conversation).filter(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
        ).first()

        if not conversation:
            logger.warning(f"对话 {conversation_id} 不存在或无权限（用户 {user_id}）")
            return None

        character = db.query(Character).filter(
            Character.id == conversation.character_id
        ).first()

        if not character:
            logger.warning(f"角色 {conversation.character_id} 不存在")
            return None

        return (conversation, character)

    # ========== 数据层 ==========
    # 管理消息的保存和查询

    async def _save_user_message(
        self,
        db: Session,
        conversation_id: int,
        user_id: int,
        content: str,
    ) -> Message:
        """保存用户消息到数据库"""
        message = Message(
            conversation_id=conversation_id,
            user_id=user_id,
            role="user",
            content=content,
        )
        db.add(message)
        db.commit()
        db.refresh(message)
        logger.debug(f"✅ 用户消息已保存 ID={message.id}")
        return message

    async def _save_assistant_message(
        self,
        db: Session,
        conversation_id: int,
        user_id: int,
        content: str,
    ) -> Message:
        """保存助手消息到数据库"""
        message = Message(
            conversation_id=conversation_id,
            user_id=user_id,
            role="assistant",
            content=content,
        )
        db.add(message)
        db.commit()
        db.refresh(message)
        logger.debug(f"✅ 助手消息已保存 ID={message.id}")
        return message

    def _get_total_message_count(
        self,
        db: Session,
        conversation_id: int,
    ) -> int:
        """获取对话的总消息数"""
        count = db.query(Message).filter(
            Message.conversation_id == conversation_id
        ).count()
        return count

    # ========== 上下文构建层 ==========
    # 为 Claude API 准备完整的上下文信息

    async def _build_context(
        self,
        db: Session,
        conversation_id: int,
        character: Character,
        max_tokens: int = 3000,
    ) -> Dict:
        """构建完整的 Claude API 上下文"""
        try:
            context = self.memory_service.build_context(
                db=db,
                conversation_id=conversation_id,
                system_prompt=character.system_prompt,
                max_tokens=max_tokens,
            )
            logger.info(
                f"✅ 上下文已构建 对话={conversation_id} "
                f"系统提示={bool(context.get('system_prompt'))} "
                f"摘要={bool(context.get('long_term_summary'))} "
                f"消息数={len(context.get('short_term_messages', []))} "
                f"tokens={context.get('total_tokens', 0)}"
            )
            return context
        except Exception as e:
            logger.error(f"构建上下文失败: {e}")
            raise

    def _get_context_info(self, context: Dict) -> Dict:
        """从上下文中提取元数据信息"""
        return {
            "system_prompt_set": bool(context.get("system_prompt")),
            "long_term_summary_used": bool(context.get("long_term_summary")),
            "short_term_messages_count": len(context.get("short_term_messages", [])),
            "total_tokens_estimate": context.get("total_tokens", 0),
            "truncation_info": context.get("truncation_stats", {}),
        }

    # ========== 模型调用层 ==========
    # 与 Claude API 交互

    async def _call_llm(
        self,
        user_message: str,
        context: Dict,
        temperature: float = 0.7,
        max_output_tokens: Optional[int] = None,
    ) -> str:
        """调用 LLM 获取单次完整回复"""
        response = await self.llm_service.get_response_with_context(
            user_message=user_message,
            context=context,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )
        logger.debug(f"✅ LLM 回复已获取 长度={len(response)}")
        return response

    async def _stream_llm_response(
        self,
        user_message: str,
        context: Dict,
        temperature: float = 0.7,
        max_output_tokens: Optional[int] = None,
    ) -> AsyncIterator[str]:
        """流式调用 LLM 获取回复"""
        try:
            async for chunk in self.llm_service.stream_response_with_context(
                user_message=user_message,
                context=context,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
            ):
                yield chunk
            logger.debug("✅ LLM 流式回复已完成")
        except Exception as e:
            logger.error(f"LLM 流式调用失败: {e}")
            raise

    # ========== 后处理层 ==========
    # 消息保存、记忆管理和摘要生成

    def _add_to_short_term_memory(
        self,
        conversation_id: int,
        role: str,
        content: str,
        config: Optional[object] = None,
    ) -> None:
        """将消息添加到短期记忆"""
        message = {"role": role, "content": content}
        max_size = config.short_term_size if config else 10
        self.memory_service.add_message_to_short_term(
            conversation_id,
            message,
            max_size=max_size,
        )

    async def _handle_summary(
        self,
        db: Session,
        conversation_id: int,
        config: Optional[object] = None,
    ) -> Optional[Dict]:
        """处理摘要生成逻辑"""
        total_msg_count = self._get_total_message_count(db, conversation_id)
        summarize_interval = config.summarize_interval if config else 20

        if not self._should_summarize(total_msg_count, summarize_interval):
            return None

        try:
            summary_data = await self.summary_manager.generate_and_save_summary(
                db, conversation_id, summarize_interval
            )
            if summary_data:
                event_data = self.summary_manager.get_summary_event_data(summary_data)
                logger.info(
                    f"✅ 摘要已生成 对话={conversation_id} "
                    f"消息数={summary_data.get('message_count')} "
                    f"tokens={summary_data.get('tokens_used')}"
                )
                return event_data
        except Exception as e:
            logger.error(f"摘要生成失败: {e}")
        return None

    def _should_summarize(
        self,
        total_message_count: int,
        summarize_interval: int,
    ) -> bool:
        """判断是否需要生成摘要"""
        return total_message_count > 0 and total_message_count % summarize_interval == 0
