import redis
import json
import logging
from app.core.config import settings
from typing import Optional, List, Dict
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from app.models.models import MemorySummary, MemoryConfig, Message
from app.services.cost_controller import CostController, CostConfig

logger = logging.getLogger(__name__)

class MemoryService:
    """
    三层记忆系统：
    1. 短期记忆（Redis）：最近 N 条消息
    2. 长期记忆（PostgreSQL）：定期摘要
    3. 上下文构建：动态拼接 prompt
    
    特点：
    - 使用 CostController 进行激进的消息裁剪
    - Token-based 而不仅仅是 count-based 裁剪
    - 自动应用成本优化策略
    """

    def __init__(self):
        self.redis_url = settings.REDIS_URL
        self.cost_controller = CostController()
        try:
            self.redis_client = redis.from_url(self.redis_url, decode_responses=True)
            # 使用 connection_pool 的 ping 而不是 client 的 ping，防止递归
            self.redis_client.connection_pool.connection_kwargs.get('host')
            try:
                # 尝试 PING，但设置短超时
                self.redis_client.ping()
                logger.info("✅ Redis 连接成功")
            except redis.ConnectionError as conn_err:
                logger.warning(f"⚠️ Redis 连接失败（但继续运行）: {conn_err}")
                self.redis_client = None
        except Exception as e:
            logger.warning(f"⚠️ Redis 初始化失败（但继续运行）: {e}")
            self.redis_client = None

    # ========================
    # 短期记忆操作（Redis）
    # ========================

    def get_short_term_memory(self, conversation_id: int, limit: int = 10) -> List[dict]:
        """
        获取短期记忆（最近 N 条消息）

        Args:
            conversation_id: 对话 ID
            limit: 返回的最大消息数

        Returns:
            消息列表
        """
        if not self.redis_client:
            return []

        try:
            key = f"conversation:{conversation_id}"
            data = self.redis_client.get(key)
            messages = json.loads(data) if data else []
            
            # 返回最后 N 条消息
            return messages[-limit:] if messages else []
        except Exception as e:
            print(f"获取短期记忆错误: {e}")
            return []

    def save_short_term_memory(
        self,
        conversation_id: int,
        messages: List[dict],
        expire_days: int = 7,
    ) -> bool:
        """
        保存短期记忆到 Redis

        Args:
            conversation_id: 对话 ID
            messages: 消息列表
            expire_days: 过期时间（天）
        """
        if not self.redis_client:
            return False

        try:
            key = f"conversation:{conversation_id}"
            self.redis_client.setex(
                key,
                86400 * expire_days,
                json.dumps(messages, ensure_ascii=False),
            )
            return True
        except Exception as e:
            print(f"保存短期记忆错误: {e}")
            return False

    def add_message_to_short_term(
        self,
        conversation_id: int,
        message: dict,
        max_size: int = None,
        max_tokens: int = None,
    ) -> bool:
        """
        添加消息到短期记忆
        
        特点：
        - 支持基于消息数的裁剪
        - 支持基于 tokens 的裁剪（更精细）
        - 自动应用成本优化

        Args:
            conversation_id: 对话 ID
            message: 新消息
            max_size: 最大保留消息数（默认配置中的值）
            max_tokens: 最大保留 token 数（优先级高于 max_size）
        """
        if not self.redis_client:
            return False

        if max_size is None:
            max_size = CostConfig.MAX_SHORT_TERM_MESSAGES

        try:
            # 获取现有消息
            messages = self.get_short_term_memory(conversation_id, limit=max_size * 2)
            messages.append(message)

            # 选择合适的裁剪策略
            if max_tokens is not None:
                # 使用 token-based 裁剪（更激进，优先级更高）
                messages, trim_stats = self.cost_controller.trim_messages_by_tokens(
                    messages,
                    max_tokens=max_tokens,
                )
            else:
                # 使用 count-based 裁剪
                messages, removed = self.cost_controller.trim_messages_by_count(
                    messages,
                    max_count=max_size,
                )

            return self.save_short_term_memory(conversation_id, messages)

        except Exception as e:
            print(f"添加消息到短期记忆错误: {e}")
            return False

    # ========================
    # 长期记忆操作（PostgreSQL）
    # ========================

    def save_long_term_memory(
        self,
        db: Session,
        conversation_id: int,
        summary_data: Dict,
        start_msg_id: Optional[int] = None,
        end_msg_id: Optional[int] = None,
        message_count: int = 0,
    ) -> Optional[MemorySummary]:
        """
        保存长期记忆摘要到数据库

        Args:
            db: 数据库会话
            conversation_id: 对话 ID
            summary_data: 摘要数据 {"summary": "...", "key_points": [...], "topics": [...]}
            start_msg_id: 摘要范围开始消息 ID
            end_msg_id: 摘要范围结束消息 ID
            message_count: 包含的消息数
        """
        try:
            memory = MemorySummary(
                conversation_id=conversation_id,
                start_message_id=start_msg_id,
                end_message_id=end_msg_id,
                message_count=message_count,
                summary=summary_data.get("summary", ""),
                key_points=summary_data.get("key_points", []),
                topics=summary_data.get("topics", []),
                tokens_used=summary_data.get("tokens_used", 0),
            )
            db.add(memory)
            db.commit()
            db.refresh(memory)
            return memory
        except Exception as e:
            print(f"保存长期记忆错误: {e}")
            db.rollback()
            return None

    def get_long_term_memory(
        self,
        db: Session,
        conversation_id: int,
        limit: int = 5,
    ) -> List[MemorySummary]:
        """
        获取长期记忆摘要

        Args:
            db: 数据库会话
            conversation_id: 对话 ID
            limit: 返回的最大摘要数
        """
        try:
            return (
                db.query(MemorySummary)
                .filter(MemorySummary.conversation_id == conversation_id)
                .order_by(MemorySummary.created_at.desc())
                .limit(limit)
                .all()
            )
        except Exception as e:
            print(f"获取长期记忆错误: {e}")
            return []

    # ========================
    # 上下文构建（关键！）
    # ========================

    def build_context(
        self,
        db: Session,
        conversation_id: int,
        system_prompt: str,
        max_tokens: int = None,
    ) -> Dict:
        """
        构建发送给 Claude 的完整上下文
        
        特点：
        - 使用 CostController 进行精细的 token 预算分配
        - Token 预算优先级：系统提示 > 长期摘要 > 短期消息
        - 自动裁剪超出预算的消息
        - 返回经过验证的精简上下文

        Args:
            db: 数据库会话
            conversation_id: 对话 ID
            system_prompt: 角色系统提示词
            max_tokens: 最大 token 数（默认 3000）

        Returns:
            {
                "system_prompt": "角色设定",
                "long_term_summary": "历史摘要",
                "short_term_messages": [消息列表],
                "total_tokens": 估计 token 数,
                "context_messages": [用于 Claude 的消息列表],
                "truncation_stats": 裁剪统计信息
            }
        """
        if max_tokens is None:
            max_tokens = CostConfig.MAX_CONTEXT_TOKENS

        try:
            # 初始化
            context = {
                "system_prompt": system_prompt,
                "long_term_summary": "",
                "short_term_messages": [],
                "total_tokens": 0,
                "context_messages": [],
                "truncation_stats": {},
            }

            # 1. 计算系统提示词的 token
            system_tokens = self.cost_controller.estimate_tokens(system_prompt)
            available_tokens = max_tokens - system_tokens

            if available_tokens <= 0:
                print(
                    f"⚠️ 警告: 系统提示词过长 "
                    f"({system_tokens} tokens > {max_tokens} tokens)"
                )
                context["truncation_stats"]["system_prompt_truncated"] = True
                return context

            # 2. 获取长期记忆摘要
            long_term_memories = self.get_long_term_memory(db, conversation_id, limit=3)
            long_term_text = ""
            if long_term_memories:
                long_term_text = "---历史回顾---\n"
                for memory in reversed(long_term_memories):
                    long_term_text += f"\n{memory.summary}\n"
                    if memory.key_points:
                        long_term_text += f"关键点: {', '.join(memory.key_points)}\n"
                long_term_text += "---历史回顾结束---\n"

            long_term_tokens = self.cost_controller.estimate_tokens(long_term_text)
            
            # 3. 如果长期摘要超过剩余预算，进行裁剪
            if long_term_tokens > available_tokens:
                # 长期摘要太长，则使用更保守的限制
                available_tokens = max(available_tokens // 2, 100)
                long_term_text = long_term_text[:available_tokens * 4]  # 粗略裁剪
                long_term_tokens = self.cost_controller.estimate_tokens(long_term_text)
                print(f"📊 长期摘要已裁剪: {long_term_tokens} tokens")

            context["long_term_summary"] = long_term_text
            available_tokens -= long_term_tokens

            # 4. 获取短期记忆（最近 N 条消息）
            config = self.get_memory_config(db, conversation_id)
            short_term_size = config.short_term_size if config else CostConfig.MAX_SHORT_TERM_MESSAGES
            
            short_term_messages = self.get_short_term_memory(
                conversation_id,
                limit=short_term_size,
            )
            context["short_term_messages"] = short_term_messages

            # 5. 使用 CostController 精细裁剪短期消息
            context_messages, trim_stats = self.cost_controller.trim_messages_by_tokens(
                short_term_messages,
                max_tokens=available_tokens,
            )

            context["context_messages"] = context_messages
            context["total_tokens"] = system_tokens + long_term_tokens + trim_stats["total_tokens"]
            context["truncation_stats"] = {
                **trim_stats,
                "system_tokens": system_tokens,
                "long_term_tokens": long_term_tokens,
            }

            # 日志
            if context["truncation_stats"].get("trimmed"):
                print(
                    f"🎯 上下文构建完成: "
                    f"{trim_stats['original_count']} → {trim_stats['trimmed_count']} 条消息 | "
                    f"总 tokens: {context['total_tokens']} / {max_tokens}"
                )

            return context

        except Exception as e:
            print(f"构建上下文错误: {e}")
            return {
                "system_prompt": system_prompt,
                "long_term_summary": "",
                "short_term_messages": [],
                "total_tokens": 0,
                "context_messages": [],
                "truncation_stats": {"error": str(e)},
            }

    # ========================
    # 内存配置管理
    # ========================

    def get_or_create_memory_config(
        self,
        db: Session,
        conversation_id: int,
    ) -> MemoryConfig:
        """
        获取或创建对话的内存配置
        """
        try:
            config = (
                db.query(MemoryConfig)
                .filter(MemoryConfig.conversation_id == conversation_id)
                .first()
            )

            if not config:
                config = MemoryConfig(
                    conversation_id=conversation_id,
                    short_term_size=10,
                    summarize_interval=20,
                    max_context_tokens=2000,
                )
                db.add(config)
                db.commit()
                db.refresh(config)

            return config
        except Exception as e:
            print(f"获取/创建内存配置错误: {e}")
            db.rollback()
            return None

    def get_memory_config(
        self,
        db: Session,
        conversation_id: int,
    ) -> Optional[MemoryConfig]:
        """
        获取对话的内存配置
        """
        try:
            return (
                db.query(MemoryConfig)
                .filter(MemoryConfig.conversation_id == conversation_id)
                .first()
            )
        except Exception as e:
            print(f"获取内存配置错误: {e}")
            return None

    # ========================
    # 清理和维护
    # ========================

    def clear_short_term_memory(self, conversation_id: int) -> bool:
        """
        清除短期记忆
        """
        if not self.redis_client:
            return False

        try:
            key = f"conversation:{conversation_id}"
            self.redis_client.delete(key)
            return True
        except Exception as e:
            print(f"清除短期记忆错误: {e}")
            return False

    def cleanup_old_summaries(
        self,
        db: Session,
        conversation_id: int,
        keep_days: int = 30,
    ) -> int:
        """
        清除超过指定天数的摘要

        Args:
            db: 数据库会话
            conversation_id: 对话 ID
            keep_days: 保留的天数

        Returns:
            删除的摘要数
        """
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=keep_days)
            deleted = (
                db.query(MemorySummary)
                .filter(
                    MemorySummary.conversation_id == conversation_id,
                    MemorySummary.created_at < cutoff_date,
                )
                .delete()
            )
            db.commit()
            return deleted
        except Exception as e:
            print(f"清除旧摘要错误: {e}")
            db.rollback()
            return 0

    # ========================
    # 工具方法
    # ========================

    def get_memory_stats(
        self,
        db: Session,
        conversation_id: int,
    ) -> Dict:
        """
        获取内存统计信息
        
        使用 CostController 进行精确的 token 计算
        """
        try:
            # 短期记忆大小
            short_term = self.get_short_term_memory(conversation_id)
            short_term_tokens = self.cost_controller.estimate_messages_tokens(short_term)

            # 长期记忆大小
            long_term_memories = self.get_long_term_memory(db, conversation_id, limit=10)
            long_term_tokens = sum(m.tokens_used for m in long_term_memories)

            # 消息总数
            total_messages = db.query(Message).filter(
                Message.conversation_id == conversation_id
            ).count()

            # 成本统计
            cost_stats = self.cost_controller.get_session_stats()

            return {
                "short_term_size": len(short_term),
                "short_term_tokens": short_term_tokens,
                "long_term_summaries": len(long_term_memories),
                "long_term_tokens": long_term_tokens,
                "total_messages": total_messages,
                "total_tokens": short_term_tokens + long_term_tokens,
                "session_stats": cost_stats,
            }
        except Exception as e:
            print(f"获取内存统计错误: {e}")
            return {}
