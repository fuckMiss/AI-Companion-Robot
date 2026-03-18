import httpx
from app.core.config import settings
from app.services.cost_controller import CostController, CostConfig, get_cost_controller
from typing import Optional, List, Dict
import json


class ClaudeService:
    def __init__(self):
        self.api_key = settings.CLAUDE_API_KEY
        self.base_url = "https://api.anthropic.com/v1"
        self.model = "claude-3-sonnet-20240229"
        self.cost_controller = get_cost_controller()

    # ========================
    # 基础方法（内部使用）
    # ========================

    def _prepare_request(
        self,
        messages: List[dict],
        system_prompt: str = None,
        temperature: float = None,
        max_output_tokens: int = None,
        max_context_tokens: int = None,
    ) -> Dict:
        """
        准备请求：应用成本控制

        Args:
            messages: 消息列表
            system_prompt: 系统提示词
            temperature: 温度参数
            max_output_tokens: 最大输出 token 数
            max_context_tokens: 最大上下文 token 数

        Returns:
            成本优化后的 payload 和成本统计
        """
        if max_output_tokens is None:
            max_output_tokens = CostConfig.MAX_TOKENS_OUTPUT
        if max_context_tokens is None:
            max_context_tokens = CostConfig.MAX_CONTEXT_TOKENS

        payload, cost_stats = self.cost_controller.build_payload(
            messages=messages,
            system_prompt=system_prompt or "",
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            max_context_tokens=max_context_tokens,
        )

        return payload, cost_stats

    async def get_response(
        self,
        messages: List[dict],
        system_prompt: str = None,
        temperature: float = None,
        max_output_tokens: int = None,
    ) -> str:
        """
        调用 Claude API 获取回复
        
        特点：
        - 自动应用成本控制
        - 限制 max_tokens（默认 1024）
        - 限制上下文长度（默认 3000）
        - 验证温度参数
        - 记录成本开销
        """
        if not self.api_key:
            return "Claude API 密钥未配置。请在 .env 文件中设置 CLAUDE_API_KEY。"

        try:
            # 准备请求（应用成本控制）
            payload, cost_stats = self._prepare_request(
                messages=messages,
                system_prompt=system_prompt,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
            )

            # 日志
            print(self.cost_controller.get_cost_summary(payload, cost_stats))

            headers = {
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            }

            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{self.base_url}/messages",
                    json=payload,
                    headers=headers,
                )

                if response.status_code == 200:
                    data = response.json()
                    if data.get("content"):
                        text = data["content"][0]["text"]
                        
                        # 记录成本
                        input_tokens = data.get("usage", {}).get("input_tokens", 0)
                        output_tokens = data.get("usage", {}).get("output_tokens", 0)
                        self.cost_controller.record_api_call(input_tokens, output_tokens)
                        
                        return text
                    return "无法获得有效的响应"
                else:
                    return f"API 错误: {response.status_code} - {response.text}"

        except Exception as e:
            return f"错误: {str(e)}"

    async def stream_response(
        self,
        messages: List[dict],
        system_prompt: str = None,
        temperature: float = None,
        max_output_tokens: int = None,
    ):
        """
        流式获取 Claude 回复
        
        特点：
        - 自动应用成本控制
        - 限制 max_tokens（默认 1024）
        - 限制上下文长度（默认 3000）
        - 验证温度参数
        - 流式逐块返回
        """
        if not self.api_key:
            yield "Claude API 密钥未配置。请在 .env 文件中设置 CLAUDE_API_KEY。"
            return

        try:
            # 准备请求（应用成本控制）
            payload, cost_stats = self._prepare_request(
                messages=messages,
                system_prompt=system_prompt,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
            )

            # 启用流式
            payload["stream"] = True

            # 日志
            print(self.cost_controller.get_cost_summary(payload, cost_stats))

            headers = {
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            }

            async with httpx.AsyncClient(timeout=30.0) as client:
                async with client.stream(
                    "POST",
                    f"{self.base_url}/messages",
                    json=payload,
                    headers=headers,
                ) as response:
                    if response.status_code == 200:
                        async for line in response.aiter_lines():
                            if line.startswith("data: "):
                                data = json.loads(line[6:])
                                if data.get("type") == "content_block_delta":
                                    if data.get("delta", {}).get("type") == "text_delta":
                                        yield data["delta"]["text"]
                                # 记录最终的 token 使用
                                elif data.get("type") == "message_stop":
                                    message_data = data.get("message", {})
                                    usage = message_data.get("usage", {})
                                    if usage:
                                        input_tokens = usage.get("input_tokens", 0)
                                        output_tokens = usage.get("output_tokens", 0)
                                        self.cost_controller.record_api_call(input_tokens, output_tokens)
                    else:
                        yield f"API 错误: {response.status_code}"

        except Exception as e:
            yield f"错误: {str(e)}"

    async def get_response_with_context(
        self,
        user_message: str,
        context: Dict,
        temperature: float = None,
        max_output_tokens: int = None,
    ) -> str:
        """
        使用三层记忆系统构建的上下文获取 Claude 回复
        
        特点：
        - 使用 MemoryService 已构建的上下文
        - 应用成本控制（max_tokens, max_context）
        - 记录成本开销

        Args:
            user_message: 用户消息
            context: 由 MemoryService.build_context() 返回的上下文信息
            temperature: 温度参数
            max_output_tokens: 最大输出 token 数

        Returns:
            Claude 的回复
        """
        if not self.api_key:
            return "Claude API 密钥未配置。请在 .env 文件中设置 CLAUDE_API_KEY。"

        try:
            # 提取上下文信息
            system_prompt = context.get("system_prompt", "")
            long_term_summary = context.get("long_term_summary", "")
            context_messages = context.get("context_messages", [])

            # 构建完整的系统提示词
            full_system_prompt = system_prompt
            if long_term_summary:
                full_system_prompt += f"\n\n{long_term_summary}"

            # 添加新的用户消息
            messages_to_send = context_messages + [
                {"role": "user", "content": user_message}
            ]

            # 准备请求（应用成本控制）
            payload, cost_stats = self._prepare_request(
                messages=messages_to_send,
                system_prompt=full_system_prompt,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
            )

            # 日志
            print(self.cost_controller.get_cost_summary(payload, cost_stats))

            headers = {
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            }

            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{self.base_url}/messages",
                    json=payload,
                    headers=headers,
                )

                if response.status_code == 200:
                    data = response.json()
                    if data.get("content"):
                        text = data["content"][0]["text"]
                        
                        # 记录成本
                        input_tokens = data.get("usage", {}).get("input_tokens", 0)
                        output_tokens = data.get("usage", {}).get("output_tokens", 0)
                        self.cost_controller.record_api_call(input_tokens, output_tokens)
                        
                        return text
                    return "无法获得有效的响应"
                else:
                    return f"API 错误: {response.status_code} - {response.text}"

        except Exception as e:
            return f"错误: {str(e)}"

    async def stream_response_with_context(
        self,
        user_message: str,
        context: Dict,
        temperature: float = None,
        max_output_tokens: int = None,
    ):
        """
        使用三层记忆系统构建的上下文进行流式请求
        
        特点：
        - 使用 MemoryService 已构建的上下文
        - 应用成本控制（max_tokens, max_context）
        - 记录成本开销
        - 流式逐块返回

        Args:
            user_message: 用户消息
            context: 由 MemoryService.build_context() 返回的上下文信息
            temperature: 温度参数
            max_output_tokens: 最大输出 token 数

        Yields:
            Claude 的流式响应内容
        """
        if not self.api_key:
            yield "Claude API 密钥未配置。请在 .env 文件中设置 CLAUDE_API_KEY。"
            return

        try:
            # 提取上下文信息
            system_prompt = context.get("system_prompt", "")
            long_term_summary = context.get("long_term_summary", "")
            context_messages = context.get("context_messages", [])

            # 构建完整的系统提示词
            full_system_prompt = system_prompt
            if long_term_summary:
                full_system_prompt += f"\n\n{long_term_summary}"

            # 添加新的用户消息
            messages_to_send = context_messages + [
                {"role": "user", "content": user_message}
            ]

            # 准备请求（应用成本控制）
            payload, cost_stats = self._prepare_request(
                messages=messages_to_send,
                system_prompt=full_system_prompt,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
            )

            # 启用流式
            payload["stream"] = True

            # 日志
            print(self.cost_controller.get_cost_summary(payload, cost_stats))

            headers = {
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            }

            async with httpx.AsyncClient(timeout=30.0) as client:
                async with client.stream(
                    "POST",
                    f"{self.base_url}/messages",
                    json=payload,
                    headers=headers,
                ) as response:
                    if response.status_code == 200:
                        async for line in response.aiter_lines():
                            if line.startswith("data: "):
                                data = json.loads(line[6:])
                                if data.get("type") == "content_block_delta":
                                    if data.get("delta", {}).get("type") == "text_delta":
                                        yield data["delta"]["text"]
                                # 记录最终的 token 使用
                                elif data.get("type") == "message_stop":
                                    message_data = data.get("message", {})
                                    usage = message_data.get("usage", {})
                                    if usage:
                                        input_tokens = usage.get("input_tokens", 0)
                                        output_tokens = usage.get("output_tokens", 0)
                                        self.cost_controller.record_api_call(input_tokens, output_tokens)
                    else:
                        yield f"API 错误: {response.status_code}"

        except Exception as e:
            yield f"错误: {str(e)}"
