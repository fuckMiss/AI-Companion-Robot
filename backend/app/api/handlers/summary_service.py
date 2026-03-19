"""
摘要管理器 - 管理长期记忆摘要的生成和保存
"""

from sqlalchemy.orm import Session
from app.models.models import Message
from app.services.memory_service import MemoryService
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


class SummaryManager:
    """
    摘要管理器 - 管理长期记忆摘要
    
    职责:
    - 决定何时生成摘要（消息数达到阈值）
    - 获取最近的消息用于摘要
    - 调用摘要服务生成摘要
    - 保存摘要到长期记忆
    """

    def __init__(self):
        """初始化摘要管理器"""
        self.memory_service = MemoryService()
        # 延迟初始化 summary_service 以避免循环导入
        self._summary_service = None

    @property
    def summary_service(self):
        """延迟加载 summary_service"""
        if self._summary_service is None:
            # 在需要时导入和创建
            from app.services.summary_service import SummaryService
            self._summary_service = SummaryService()
        return self._summary_service

    def should_summarize(
        self,
        total_message_count: int,
        summarize_interval: int,
    ) -> bool:
        """
        判断是否需要生成摘要
        
        参数:
            total_message_count: 总消息数
            summarize_interval: 摘要间隔
            
        返回:
            True 如果需要生成摘要，False 否则
        """
        return total_message_count > 0 and total_message_count % summarize_interval == 0

    async def generate_and_save_summary(
        self,
        db: Session,
        conversation_id: int,
        summarize_interval: int,
    ) -> Optional[Dict]:
        """
        生成和保存摘要
        
        参数:
            db: 数据库会话
            conversation_id: 对话ID
            summarize_interval: 摘要间隔
            
        返回:
            摘要数据字典，如果失败返回 None
        """
        try:
            # 获取最近的消息
            recent_messages = (
                db.query(Message)
                .filter(Message.conversation_id == conversation_id)
                .order_by(Message.id.desc())
                .limit(summarize_interval)
                .all()
            )

            if not recent_messages:
                logger.warning(f"对话 {conversation_id} 没有最近的消息")
                return None

            # 反向排序，从旧到新
            recent_messages.reverse()

            # 转换为 Claude 格式
            messages_for_summary = [
                {"role": msg.role, "content": msg.content}
                for msg in recent_messages
            ]

            # 调用摘要服务生成摘要
            summary_data = await self.summary_service.generate_summary(
                messages_for_summary,
                max_tokens=500,
            )

            # 保存长期记忆
            start_msg = recent_messages[0]
            end_msg = recent_messages[-1]
            
            self.memory_service.save_long_term_memory(
                db,
                conversation_id,
                summary_data,
                start_msg_id=start_msg.id,
                end_msg_id=end_msg.id,
                message_count=len(recent_messages),
            )

            logger.info(
                f"✅ 为对话 {conversation_id} 生成了摘要 - "
                f"消息范围 {start_msg.id}-{end_msg.id}, "
                f"共 {len(recent_messages)} 条, "
                f"{summary_data.get('tokens_used', 0)} tokens"
            )

            return {
                "summary": summary_data.get("summary", ""),
                "tokens_used": summary_data.get("tokens_used", 0),
                "message_count": len(recent_messages),
                "start_msg_id": start_msg.id,
                "end_msg_id": end_msg.id,
            }

        except Exception as e:
            logger.error(f"生成摘要时出错: {e}")
            return None

    @staticmethod
    def get_summary_event_data(summary_data: Optional[Dict]) -> Optional[Dict]:
        """
        从摘要数据中提取事件数据
        
        参数:
            summary_data: 摘要数据字典
            
        返回:
            格式化的事件数据
        """
        if not summary_data:
            return None

        return {
            "type": "memory_summarized",
            "message_count": summary_data.get("message_count", 0),
            "tokens_used": summary_data.get("tokens_used", 0),
            "summary": summary_data.get("summary", ""),
        }
