"""
统一的 LLM Provider 架构 - 支持多家模型接口

这个模块提供了一个可插拔的 LLM 提供商架构，允许轻松地
在不同的 AI 模型提供商之间切换，同时保持统一的接口。

支持的提供商：
- Claude (Anthropic)
- DeepSeek
- OpenAI (以及兼容 OpenAI API 的模型)
- 豆包 (Doubao - 字节跳动)
- 自定义提供商 (任何兼容 OpenAI API 的服务)
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Optional, AsyncIterator, Tuple
import logging
import json
import httpx
from app.core.config import settings
from app.services.cost_controller import CostController, CostConfig

logger = logging.getLogger(__name__)


# =====================
# 基础提供商接口
# =====================

class LLMProvider(ABC):
    """LLM 提供商的抽象基类"""
    
    def __init__(self):
        self.cost_controller = CostController()
        self.api_key = ""
        self.model = ""
        self.base_url = ""
    
    @abstractmethod
    async def get_response(
        self,
        messages: List[dict],
        system_prompt: str = None,
        temperature: float = 0.7,
        max_output_tokens: int = None,
    ) -> str:
        """获取 LLM 回复"""
        pass
    
    @abstractmethod
    async def get_response_stream(
        self,
        messages: List[dict],
        system_prompt: str = None,
        temperature: float = 0.7,
        max_output_tokens: int = None,
    ) -> AsyncIterator[str]:
        """获取流式 LLM 回复"""
        pass
    
    def _prepare_request(
        self,
        messages: List[dict],
        system_prompt: str = None,
        temperature: float = None,
        max_output_tokens: int = None,
        max_context_tokens: int = None,
    ) -> Tuple[Dict, Dict]:
        """准备请求：应用成本控制"""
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


# =====================
# Claude 提供商
# =====================

class ClaudeProvider(LLMProvider):
    """Anthropic Claude 提供商"""
    
    def __init__(self):
        super().__init__()
        self.api_key = settings.CLAUDE_API_KEY
        self.model = settings.CLAUDE_MODEL
        self.base_url = "https://api.anthropic.com/v1"
    
    async def get_response(
        self,
        messages: List[dict],
        system_prompt: str = None,
        temperature: float = 0.7,
        max_output_tokens: int = None,
    ) -> str:
        """调用 Claude API 获取完整回复"""
        if not self.api_key:
            return "Claude API 密钥未配置。请在 .env 文件中设置 CLAUDE_API_KEY。"

        try:
            payload, cost_stats = self._prepare_request(
                messages=messages,
                system_prompt=system_prompt,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
            )

            logger.info(self.cost_controller.get_cost_summary(payload, cost_stats))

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
                    return data["content"][0]["text"]
                else:
                    error_msg = f"Claude API 错误: {response.status_code} - {response.text}"
                    logger.error(error_msg)
                    return f"获取回复失败: {response.status_code}"

        except Exception as e:
            logger.error(f"Claude 调用出错: {e}")
            return f"出错: {str(e)}"
    
    async def get_response_stream(
        self,
        messages: List[dict],
        system_prompt: str = None,
        temperature: float = 0.7,
        max_output_tokens: int = None,
    ) -> AsyncIterator[str]:
        """Claude 流式 API（真实流式，不再缓冲到结束）"""
        if not self.api_key:
            yield "Claude API 密钥未配置。请在 .env 文件中设置 CLAUDE_API_KEY。"
            return

        payload, cost_stats = self._prepare_request(
            messages=messages,
            system_prompt=system_prompt,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )
        # 允许通过配置覆盖模型（CostController 默认会填 Claude 模型）
        payload["model"] = self.model or payload.get("model")
        payload["stream"] = True

        logger.info(self.cost_controller.get_cost_summary(payload, cost_stats))

        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/messages",
                json=payload,
                headers=headers,
            ) as response:
                if response.status_code != 200:
                    yield f"Claude API 错误: {response.status_code}"
                    return

                async for line in response.aiter_lines():
                    if not line:
                        continue
                    if not line.startswith("data: "):
                        continue
                    data_str = line[6:]
                    # Anthropic 也可能发送 ping / 其他事件；解析失败则跳过
                    try:
                        data = json.loads(data_str)
                    except Exception:
                        continue

                    if data.get("type") == "content_block_delta":
                        delta = data.get("delta", {})
                        if delta.get("type") == "text_delta":
                            text = delta.get("text")
                            if text:
                                yield text
                    elif data.get("type") == "message_stop":
                        # 流结束，记录 token 使用（若有）
                        message_data = data.get("message", {})
                        usage = message_data.get("usage", {})
                        if usage:
                            input_tokens = usage.get("input_tokens", 0)
                            output_tokens = usage.get("output_tokens", 0)
                            self.cost_controller.record_api_call(
                                input_tokens, output_tokens, model=payload.get("model", "")
                            )
                        return


# =====================
# DeepSeek 提供商
# =====================

class DeepSeekProvider(LLMProvider):
    """DeepSeek 提供商（兼容 OpenAI API）"""
    
    def __init__(self):
        super().__init__()
        self.api_key = settings.DEEPSEEK_API_KEY
        self.model = settings.DEEPSEEK_MODEL
        self.base_url = "https://api.deepseek.com"
    
    def _prepare_deepseek_payload(
        self,
        messages: List[dict],
        system_prompt: str = None,
        temperature: float = None,
        max_output_tokens: int = None,
        max_context_tokens: int = None,
    ) -> Tuple[Dict, Dict]:
        """准备 DeepSeek / OpenAI 兼容的 payload"""
        payload, cost_stats = self._prepare_request(
            messages=messages,
            system_prompt=system_prompt,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            max_context_tokens=max_context_tokens,
        )

        # DeepSeek 要求 system prompt 在 messages 数组中
        if system_prompt:
            has_system = any(msg.get("role") == "system" for msg in payload.get("messages", []))
            if not has_system:
                payload["messages"] = [{"role": "system", "content": system_prompt}] + payload["messages"]

        payload["model"] = self.model
        # OpenAI/DeepSeek 兼容接口不接受 Claude 的 system 字段
        payload.pop("system", None)
        return payload, cost_stats
    
    async def get_response(
        self,
        messages: List[dict],
        system_prompt: str = None,
        temperature: float = 0.7,
        max_output_tokens: int = None,
    ) -> str:
        """调用 DeepSeek API 获取完整回复"""
        if not self.api_key:
            return "DeepSeek API 密钥未配置。请在 .env 文件中设置 DEEPSEEK_API_KEY。"

        try:
            payload, cost_stats = self._prepare_deepseek_payload(
                messages=messages,
                system_prompt=system_prompt,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
            )

            logger.info(self.cost_controller.get_cost_summary(payload, cost_stats))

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
                    return data["choices"][0]["message"]["content"]
                else:
                    error_msg = f"DeepSeek API 错误: {response.status_code} - {response.text}"
                    logger.error(error_msg)
                    return f"获取回复失败: {response.status_code}"

        except Exception as e:
            logger.error(f"DeepSeek 调用出错: {e}")
            return f"出错: {str(e)}"
    
    async def get_response_stream(
        self,
        messages: List[dict],
        system_prompt: str = None,
        temperature: float = 0.7,
        max_output_tokens: int = None,
    ) -> AsyncIterator[str]:
        """DeepSeek 流式 API（OpenAI 兼容 SSE）"""
        if not self.api_key:
            yield "DeepSeek API 密钥未配置。请在 .env 文件中设置 DEEPSEEK_API_KEY。"
            return

        payload, cost_stats = self._prepare_deepseek_payload(
            messages=messages,
            system_prompt=system_prompt,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )
        payload["stream"] = True

        logger.info(self.cost_controller.get_cost_summary(payload, cost_stats))

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                json=payload,
                headers=headers,
            ) as response:
                if response.status_code != 200:
                    yield f"DeepSeek API 错误: {response.status_code}"
                    return

                async for line in response.aiter_lines():
                    if not line:
                        continue
                    line = line.strip()
                    if not line.startswith("data: "):
                        continue
                    data_str = line[6:]
                    if data_str == "[DONE]":
                        return
                    try:
                        data = json.loads(data_str)
                    except Exception:
                        continue

                    delta = (data.get("choices") or [{}])[0].get("delta") or {}
                    content = delta.get("content")
                    if content:
                        yield content


# =====================
# OpenAI 提供商
# =====================

class OpenAIProvider(LLMProvider):
    """OpenAI 提供商"""
    
    def __init__(self):
        super().__init__()
        self.api_key = settings.OPENAI_API_KEY
        self.model = settings.OPENAI_MODEL
        self.base_url = settings.OPENAI_BASE_URL
    
    def _prepare_openai_payload(
        self,
        messages: List[dict],
        system_prompt: str = None,
        temperature: float = None,
        max_output_tokens: int = None,
        max_context_tokens: int = None,
    ) -> Tuple[Dict, Dict]:
        """准备 OpenAI 格式的 payload"""
        payload, cost_stats = self._prepare_request(
            messages=messages,
            system_prompt=system_prompt,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            max_context_tokens=max_context_tokens,
        )

        # OpenAI 要求 system prompt 在 messages 数组中
        if system_prompt:
            has_system = any(msg.get("role") == "system" for msg in payload.get("messages", []))
            if not has_system:
                payload["messages"] = [{"role": "system", "content": system_prompt}] + payload["messages"]

        payload["model"] = self.model
        # OpenAI ChatCompletions 不接受 Claude 的 system 字段
        payload.pop("system", None)
        return payload, cost_stats
    
    async def get_response(
        self,
        messages: List[dict],
        system_prompt: str = None,
        temperature: float = 0.7,
        max_output_tokens: int = None,
    ) -> str:
        """调用 OpenAI API 获取完整回复"""
        if not self.api_key:
            return "OpenAI API 密钥未配置。请在 .env 文件中设置 OPENAI_API_KEY。"

        try:
            payload, cost_stats = self._prepare_openai_payload(
                messages=messages,
                system_prompt=system_prompt,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
            )

            logger.info(self.cost_controller.get_cost_summary(payload, cost_stats))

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
                    return data["choices"][0]["message"]["content"]
                else:
                    error_msg = f"OpenAI API 错误: {response.status_code} - {response.text}"
                    logger.error(error_msg)
                    return f"获取回复失败: {response.status_code}"

        except Exception as e:
            logger.error(f"OpenAI 调用出错: {e}")
            return f"出错: {str(e)}"
    
    async def get_response_stream(
        self,
        messages: List[dict],
        system_prompt: str = None,
        temperature: float = 0.7,
        max_output_tokens: int = None,
    ) -> AsyncIterator[str]:
        """OpenAI 流式 API（Chat Completions SSE）"""
        if not self.api_key:
            yield "OpenAI API 密钥未配置。请在 .env 文件中设置 OPENAI_API_KEY。"
            return

        payload, cost_stats = self._prepare_openai_payload(
            messages=messages,
            system_prompt=system_prompt,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )
        payload["stream"] = True

        logger.info(self.cost_controller.get_cost_summary(payload, cost_stats))

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                json=payload,
                headers=headers,
            ) as response:
                if response.status_code != 200:
                    yield f"OpenAI API 错误: {response.status_code}"
                    return

                async for line in response.aiter_lines():
                    if not line:
                        continue
                    line = line.strip()
                    if not line.startswith("data: "):
                        continue
                    data_str = line[6:]
                    if data_str == "[DONE]":
                        return
                    try:
                        data = json.loads(data_str)
                    except Exception:
                        continue

                    delta = (data.get("choices") or [{}])[0].get("delta") or {}
                    content = delta.get("content")
                    if content:
                        yield content


# =====================
# 豆包（Doubao）提供商
# =====================

class DoubaoProvider(LLMProvider):
    """豆包（字节跳动）提供商（兼容 OpenAI API）"""
    
    def __init__(self):
        super().__init__()
        self.api_key = settings.DOUBAO_API_KEY
        self.model = settings.DOUBAO_MODEL
        self.base_url = "https://ark.cn-beijing.volces.com/api/v3"
    
    def _prepare_doubao_payload(
        self,
        messages: List[dict],
        system_prompt: str = None,
        temperature: float = None,
        max_output_tokens: int = None,
        max_context_tokens: int = None,
    ) -> Tuple[Dict, Dict]:
        """准备豆包格式的 payload"""
        payload, cost_stats = self._prepare_request(
            messages=messages,
            system_prompt=system_prompt,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            max_context_tokens=max_context_tokens,
        )

        # 豆包要求 system prompt 在 messages 数组中
        if system_prompt:
            has_system = any(msg.get("role") == "system" for msg in payload.get("messages", []))
            if not has_system:
                payload["messages"] = [{"role": "system", "content": system_prompt}] + payload["messages"]

        payload["model"] = self.model
        # OpenAI 兼容接口不接受 Claude 的 system 字段
        payload.pop("system", None)
        return payload, cost_stats
    
    async def get_response(
        self,
        messages: List[dict],
        system_prompt: str = None,
        temperature: float = 0.7,
        max_output_tokens: int = None,
    ) -> str:
        """调用豆包 API 获取完整回复"""
        if not self.api_key:
            return "豆包 API 密钥未配置。请在 .env 文件中设置 DOUBAO_API_KEY。"

        try:
            payload, cost_stats = self._prepare_doubao_payload(
                messages=messages,
                system_prompt=system_prompt,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
            )

            logger.info(self.cost_controller.get_cost_summary(payload, cost_stats))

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
                    return data["choices"][0]["message"]["content"]
                else:
                    error_msg = f"豆包 API 错误: {response.status_code} - {response.text}"
                    logger.error(error_msg)
                    return f"获取回复失败: {response.status_code}"

        except Exception as e:
            logger.error(f"豆包调用出错: {e}")
            return f"出错: {str(e)}"
    
    async def get_response_stream(
        self,
        messages: List[dict],
        system_prompt: str = None,
        temperature: float = 0.7,
        max_output_tokens: int = None,
    ) -> AsyncIterator[str]:
        """豆包流式 API（OpenAI 兼容 SSE）"""
        if not self.api_key:
            yield "豆包 API 密钥未配置。请在 .env 文件中设置 DOUBAO_API_KEY。"
            return

        payload, cost_stats = self._prepare_doubao_payload(
            messages=messages,
            system_prompt=system_prompt,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )
        payload["stream"] = True

        logger.info(self.cost_controller.get_cost_summary(payload, cost_stats))

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                json=payload,
                headers=headers,
            ) as response:
                if response.status_code != 200:
                    yield f"豆包 API 错误: {response.status_code}"
                    return

                async for line in response.aiter_lines():
                    if not line:
                        continue
                    line = line.strip()
                    if not line.startswith("data: "):
                        continue
                    data_str = line[6:]
                    if data_str == "[DONE]":
                        return
                    try:
                        data = json.loads(data_str)
                    except Exception:
                        continue

                    delta = (data.get("choices") or [{}])[0].get("delta") or {}
                    content = delta.get("content")
                    if content:
                        yield content


# =====================
# LLM 工厂
# =====================

class LLMProviderFactory:
    """LLM 提供商工厂 - 根据配置创建相应的提供商"""
    
    _providers = {
        "claude": ClaudeProvider,
        "deepseek": DeepSeekProvider,
        "openai": OpenAIProvider,
        "doubao": DoubaoProvider,
    }
    
    @classmethod
    def get_provider(cls, provider_name: str = None) -> LLMProvider:
        """获取 LLM 提供商实例
        
        Args:
            provider_name: 提供商名称 (如果为 None，使用配置中的 LLM_PROVIDER)
        
        Returns:
            LLMProvider 实例
        """
        if provider_name is None:
            provider_name = settings.LLM_PROVIDER
        
        provider_name = provider_name.lower()
        
        if provider_name not in cls._providers:
            logger.warning(f"未知的 LLM 提供商: {provider_name}，使用默认 DeepSeek")
            provider_name = "deepseek"
        
        logger.info(f"使用 LLM 提供商: {provider_name}")
        return cls._providers[provider_name]()
    
    @classmethod
    def register_provider(cls, name: str, provider_class: type):
        """注册自定义 LLM 提供商"""
        cls._providers[name] = provider_class
        logger.info(f"已注册自定义 LLM 提供商: {name}")


# =====================
# 全局 LLM 实例
# =====================

def get_llm_provider() -> LLMProvider:
    """获取 LLM 提供商实例"""
    return LLMProviderFactory.get_provider()
