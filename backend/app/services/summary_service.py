"""
摘要服务：使用 Claude API 为对话历史生成摘要
"""
import httpx
import json
from typing import List, Dict, Optional
from app.core.config import settings
from datetime import datetime


class SummaryService:
    """
    生成对话摘要的服务
    """

    def __init__(self):
        self.api_key = settings.CLAUDE_API_KEY
        self.base_url = "https://api.anthropic.com/v1"
        self.model = "claude-3-sonnet-20240229"

    async def generate_summary(
        self,
        messages: List[dict],
        max_tokens: int = 500,
    ) -> Dict[str, any]:
        """
        为一组消息生成摘要

        Args:
            messages: 消息列表，格式为 [{"role": "user/assistant", "content": "..."}]
            max_tokens: 摘要的最大 token 数

        Returns:
            {
                "summary": "摘要文本",
                "key_points": ["关键点1", "关键点2"],
                "topics": ["主题1", "主题2"],
                "tokens_used": 估计token数
            }
        """
        if not self.api_key:
            return {
                "summary": "无法生成摘要（Claude API 未配置）",
                "key_points": [],
                "topics": [],
                "tokens_used": 0,
            }

        try:
            # 构建摘要提示词
            messages_text = "\n".join(
                [f"{msg['role'].upper()}: {msg['content']}" for msg in messages]
            )

            prompt = f"""请对以下对话进行摘要。返回一个 JSON 对象，包含以下字段：
- summary: 对话的简洁摘要（最多 2-3 句话）
- key_points: 关键点列表（数组，最多 5 个）
- topics: 讨论的主题列表（数组，最多 5 个）

对话内容：
{messages_text}

请直接返回 JSON 对象，不要包含任何其他文本。"""

            headers = {
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            }

            payload = {
                "model": self.model,
                "max_tokens": max_tokens,
                "messages": [{"role": "user", "content": prompt}],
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
                        response_text = data["content"][0]["text"]
                        try:
                            # 尝试解析 JSON
                            result = json.loads(response_text)
                            result["tokens_used"] = self._estimate_tokens(response_text)
                            return result
                        except json.JSONDecodeError:
                            # 如果解析失败，返回文本作为摘要
                            return {
                                "summary": response_text,
                                "key_points": [],
                                "topics": [],
                                "tokens_used": self._estimate_tokens(response_text),
                            }
                    else:
                        return {
                            "summary": "无法获得有效的摘要",
                            "key_points": [],
                            "topics": [],
                            "tokens_used": 0,
                        }
                else:
                    print(f"API 错误: {response.status_code} - {response.text}")
                    return {
                        "summary": f"摘要生成失败（错误: {response.status_code}）",
                        "key_points": [],
                        "topics": [],
                        "tokens_used": 0,
                    }

        except Exception as e:
            print(f"摘要生成异常: {e}")
            return {
                "summary": f"摘要生成异常: {str(e)}",
                "key_points": [],
                "topics": [],
                "tokens_used": 0,
            }

    @staticmethod
    def _estimate_tokens(text: str) -> int:
        """
        粗略估计文本的 token 数
        规则: 平均每 4 个字符为 1 个 token
        """
        return max(1, len(text) // 4)

    @staticmethod
    def _count_tokens(text: str) -> int:
        """
        计算文本 token 数（简化版本）
        """
        # 实际应用中应该使用 tiktoken 库
        # 这里使用简单的估算：中文 3 个字符 1 token，英文 4 个字符 1 token
        chinese_chars = len([c for c in text if ord(c) > 127])
        english_chars = len(text) - chinese_chars
        return (chinese_chars // 3) + (english_chars // 4) + 1
