"""
统一的 LLM 服务 - 使用提供商工厂模式

这个服务提供了一个统一的接口来调用任何支持的 LLM 提供商。
通过配置文件可以轻松切换不同的模型提供商。
"""

from typing import List, Dict, Optional, AsyncIterator
import logging
from app.services.llm_provider import LLMProviderFactory
from app.services.cost_controller import CostController, CostConfig

logger = logging.getLogger(__name__)


class UnifiedLLMService:
    """
    统一的 LLM 服务
    
    特点：
    - 支持多个 LLM 提供商
    - 通过配置动态切换
    - 统一的 API 接口
    - 成本控制集成
    - 支持 context 字典格式（向后兼容）
    """
    
    def __init__(self, provider_name: str = None):
        """
        初始化 LLM 服务
        
        Args:
            provider_name: 提供商名称 (如果为 None，使用配置中的 LLM_PROVIDER)
        """
        self.provider = LLMProviderFactory.get_provider(provider_name)
        self.cost_controller = CostController()
        logger.info(f"已初始化 LLM 服务，使用提供商: {self.provider.__class__.__name__}")
    
    async def get_response(
        self,
        messages: List[dict],
        system_prompt: str = None,
        temperature: float = 0.7,
        max_output_tokens: int = None,
    ) -> str:
        """
        获取 LLM 回复
        
        Args:
            messages: 消息列表 [{"role": "user", "content": "..."}, ...]
            system_prompt: 系统提示词
            temperature: 温度参数 (0-2)
            max_output_tokens: 最大输出 token 数
        
        Returns:
            完整的 LLM 回复
        """
        return await self.provider.get_response(
            messages=messages,
            system_prompt=system_prompt,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )
    
    async def get_response_stream(
        self,
        messages: List[dict],
        system_prompt: str = None,
        temperature: float = 0.7,
        max_output_tokens: int = None,
    ) -> AsyncIterator[str]:
        """
        获取流式 LLM 回复
        
        Args:
            messages: 消息列表
            system_prompt: 系统提示词
            temperature: 温度参数
            max_output_tokens: 最大输出 token 数
        
        Yields:
            流式文本块
        """
        async for chunk in self.provider.get_response_stream(
            messages=messages,
            system_prompt=system_prompt,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        ):
            yield chunk
    
    # =====================
    # 向后兼容方法
    # =====================
    
    async def get_response_with_context(
        self,
        user_message: str,
        context: Dict,
        temperature: float = 0.7,
        max_output_tokens: int = None,
    ) -> str:
        """
        使用 context 字典获取 LLM 回复（向后兼容）
        
        Args:
            user_message: 用户消息
            context: 上下文字典，包含：
                - system_prompt: 系统提示词
                - long_term_summary: 长期摘要
                - context_messages: 上下文消息列表
            temperature: 温度参数
            max_output_tokens: 最大输出 token 数
        
        Returns:
            完整的 LLM 回复
        """
        system_prompt = context.get("system_prompt", "")
        long_term_summary = context.get("long_term_summary", "")
        context_messages = context.get("context_messages", [])

        # 合并系统提示和摘要
        full_system_prompt = system_prompt
        if long_term_summary:
            full_system_prompt += f"\n\n{long_term_summary}"

        # 构建完整消息列表
        messages_to_send = context_messages + [
            {"role": "user", "content": user_message}
        ]

        return await self.get_response(
            messages=messages_to_send,
            system_prompt=full_system_prompt,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )
    
    async def stream_response_with_context(
        self,
        user_message: str,
        context: Dict,
        temperature: float = 0.7,
        max_output_tokens: int = None,
    ) -> AsyncIterator[str]:
        """
        使用 context 字典获取流式 LLM 回复（向后兼容）
        
        Args:
            user_message: 用户消息
            context: 上下文字典
            temperature: 温度参数
            max_output_tokens: 最大输出 token 数
        
        Yields:
            流式文本块
        """
        system_prompt = context.get("system_prompt", "")
        long_term_summary = context.get("long_term_summary", "")
        context_messages = context.get("context_messages", [])

        # 合并系统提示和摘要
        full_system_prompt = system_prompt
        if long_term_summary:
            full_system_prompt += f"\n\n{long_term_summary}"

        # 构建完整消息列表
        messages_to_send = context_messages + [
            {"role": "user", "content": user_message}
        ]

        async for chunk in self.get_response_stream(
            messages=messages_to_send,
            system_prompt=full_system_prompt,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        ):
            yield chunk


# 为了向后兼容，创建 ClaudeService 别名
class ClaudeService(UnifiedLLMService):
    """向后兼容的 Claude 服务别名"""
    def __init__(self):
        super().__init__()


def get_llm_service(provider_name: str = None) -> UnifiedLLMService:
    """获取 LLM 服务实例"""
    return UnifiedLLMService(provider_name)

