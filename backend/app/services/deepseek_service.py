import httpx
from app.core.config import settings
from app.services.cost_controller import CostController, CostConfig, get_cost_controller
from typing import Optional, List, Dict
import json


class ClaudeService:
    def __init__(self):
        # 修改为 DeepSeek 配置
        self.api_key = settings.DEEPSEEK_API_KEY
        self.base_url = "https://api.deepseek.com"
        self.model = settings.DEEPSEEK_MODEL or "deepseek-chat"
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
        准备 DeepSeek / OpenAI 兼容的 payload
        （成本控制部分保持不变）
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

        # DeepSeek / OpenAI 风格：system prompt 需要放在 messages 数组开头
        if system_prompt:
            # 如果已有 system 消息，就替换；否则插入开头
            has_system = any(msg.get("role") == "system" for msg in payload.get("messages", []))
            if not has_system:
                payload["messages"] = [{"role": "system", "content": system_prompt}] + payload["messages"]
            else:
                # 如果已有，合并内容（可选，根据需求）
                for msg in payload["messages"]:
                    if msg.get("role") == "system":
                        msg["content"] = system_prompt + "\n\n" + msg["content"]
                        break

        # 强制指定模型
        payload["model"] = self.model

        return payload, cost_stats

    async def get_response(
        self,
        messages: List[dict],
        system_prompt: str = None,
        temperature: float = None,
        max_output_tokens: int = None,
    ) -> str:
        """
        调用 DeepSeek API 获取完整回复（非流式）
        """
        if not self.api_key:
            return "DeepSeek API 密钥未配置。请在 .env 文件中设置 DEEPSEEK_API_KEY。"

        try:
            payload, cost_stats = self._prepare_request(
                messages=messages,
                system_prompt=system_prompt,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
            )

            # 日志
            print(self.cost_controller.get_cost_summary(payload, cost_stats))

            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }

            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    json=payload,
                    headers=headers,
                )

                if response.status_code == 200:
                    data = response.json()
                    if data.get("choices") and data["choices"][0].get("message", {}).get("content"):
                        text = data["choices"][0]["message"]["content"]
                        
                        # 记录成本
                        usage = data.get("usage", {})
                        input_tokens = usage.get("prompt_tokens", 0)
                        output_tokens = usage.get("completion_tokens", 0)
                        self.cost_controller.record_api_call(input_tokens, output_tokens)
                        
                        return text
                    return "无法获得有效的响应内容"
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
        流式获取 DeepSeek 回复
        """
        if not self.api_key:
            yield "DeepSeek API 密钥未配置。请在 .env 文件中设置 DEEPSEEK_API_KEY。"
            return

        try:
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
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }

            async with httpx.AsyncClient(timeout=60.0) as client:
                async with client.stream(
                    "POST",
                    f"{self.base_url}/chat/completions",
                    json=payload,
                    headers=headers,
                ) as response:
                    if response.status_code == 200:
                        accumulated_content = ""
                        async for line in response.aiter_lines():
                            line = line.strip()
                            if not line:
                                continue
                            if line.startswith("data: "):
                                data_str = line[6:]
                                if data_str == "[DONE]":
                                    break
                                try:
                                    data = json.loads(data_str)
                                    delta = data.get("choices", [{}])[0].get("delta", {})
                                    if "content" in delta and delta["content"] is not None:
                                        content = delta["content"]
                                        accumulated_content += content
                                        yield content
                                except json.JSONDecodeError:
                                    continue
                            elif line == "data: [DONE]":
                                break

                        # 流结束，尝试记录成本（流式不一定有完整 usage，可选近似）
                        # 如果 cost_controller 要求精确，可改用非流式或忽略此步
                        if accumulated_content:
                            approx_output_tokens = len(accumulated_content) // 3  # 粗估中文 token
                            self.cost_controller.record_api_call(0, approx_output_tokens)  # input 暂无法精确获取

                    else:
                        yield f"API 错误: {response.status_code} - {await response.aread()}"

        except Exception as e:
            yield f"错误: {str(e)}"

    async def get_response_with_context(
        self,
        user_message: str,
        context: Dict,
        temperature: float = None,
        max_output_tokens: int = None,
    ) -> str:
        if not self.api_key:
            return "DeepSeek API 密钥未配置。请在 .env 文件中设置 DEEPSEEK_API_KEY。"

        try:
            system_prompt = context.get("system_prompt", "")
            long_term_summary = context.get("long_term_summary", "")
            context_messages = context.get("context_messages", [])

            full_system_prompt = system_prompt
            if long_term_summary:
                full_system_prompt += f"\n\n{long_term_summary}"

            messages_to_send = context_messages + [
                {"role": "user", "content": user_message}
            ]

            return await self.get_response(
                messages=messages_to_send,
                system_prompt=full_system_prompt,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
            )

        except Exception as e:
            return f"错误: {str(e)}"

    async def stream_response_with_context(
        self,
        user_message: str,
        context: Dict,
        temperature: float = None,
        max_output_tokens: int = None,
    ):
        if not self.api_key:
            yield "DeepSeek API 密钥未配置。请在 .env 文件中设置 DEEPSEEK_API_KEY。"
            return

        try:
            system_prompt = context.get("system_prompt", "")
            long_term_summary = context.get("long_term_summary", "")
            context_messages = context.get("context_messages", [])

            full_system_prompt = system_prompt
            if long_term_summary:
                full_system_prompt += f"\n\n{long_term_summary}"

            messages_to_send = context_messages + [
                {"role": "user", "content": user_message}
            ]

            async for chunk in self.stream_response(
                messages=messages_to_send,
                system_prompt=full_system_prompt,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
            ):
                yield chunk

        except Exception as e:
            yield f"错误: {str(e)}"