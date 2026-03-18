"""
成本控制模块
用于限制和追踪 Claude API 的使用成本
"""

import re
from typing import Dict, List, Tuple


class CostConfig:
    """
    成本控制配置
    """

    # Claude API 参数限制
    MAX_TOKENS_OUTPUT = 1024  # 最多生成 1024 tokens
    MAX_CONTEXT_TOKENS = 3000  # 最多提供 3000 tokens 的上下文
    DEFAULT_TEMPERATURE = 0.7  # 默认温度
    MIN_TEMPERATURE = 0.0  # 最低温度
    MAX_TEMPERATURE = 2.0  # 最高温度

    # 消息裁剪策略
    MAX_SHORT_TERM_MESSAGES = 10  # 短期记忆最多 10 条消息
    MAX_CONTEXT_MESSAGES_AFTER_SUMMARY = 5  # 摘要后最多保留 5 条消息
    MESSAGE_TRIM_THRESHOLD = 0.8  # 当消息数达到最大值的 80% 时开始裁剪

    # Token 估算参数
    CHINESE_CHARS_PER_TOKEN = 3  # 1 token ≈ 3 个中文字符
    ENGLISH_WORDS_PER_TOKEN = 4  # 1 token ≈ 4 个英文单词

    # 日志和追踪
    ENABLE_COST_LOGGING = True  # 是否记录成本日志
    COST_LOG_THRESHOLD_TOKENS = 100  # 只记录超过 100 tokens 的请求


class CostController:
    """
    成本控制器
    负责限制和验证 API 调用的成本
    """

    def __init__(self, config: CostConfig = None):
        self.config = config or CostConfig()
        self.session_total_tokens = 0
        self.session_total_calls = 0

    # ========================
    # Token 估算
    # ========================

    @staticmethod
    def estimate_tokens(text: str) -> int:
        """
        估算文本的 token 数量

        Args:
            text: 待估算的文本

        Returns:
            估算的 token 数
        """
        if not text:
            return 0

        # 统计中文字符
        chinese_count = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
        chinese_tokens = (chinese_count + CostConfig.CHINESE_CHARS_PER_TOKEN - 1) // CostConfig.CHINESE_CHARS_PER_TOKEN

        # 统计英文单词
        english_words = re.findall(r'\b\w+\b', text)
        english_tokens = (len(english_words) + CostConfig.ENGLISH_WORDS_PER_TOKEN - 1) // CostConfig.ENGLISH_WORDS_PER_TOKEN

        # 统计其他字符（标点、数字、空格等）
        other_chars = len(text) - chinese_count - sum(len(w) for w in english_words)
        other_tokens = (other_chars + 10) // 10  # 粗略估算

        return chinese_tokens + english_tokens + other_tokens

    @staticmethod
    def estimate_messages_tokens(messages: List[dict]) -> int:
        """
        估算消息列表的总 token 数

        Args:
            messages: 消息列表

        Returns:
            总 token 数
        """
        total = 0
        for msg in messages:
            # 每条消息约额外 4 tokens（格式开销）
            total += CostController.estimate_tokens(msg.get("content", "")) + 4

        return total

    # ========================
    # 成本验证和限制
    # ========================

    def validate_temperature(self, temperature: float = None) -> float:
        """
        验证和限制温度参数

        Args:
            temperature: 要验证的温度值

        Returns:
            合法的温度值
        """
        if temperature is None:
            return self.config.DEFAULT_TEMPERATURE

        temperature = float(temperature)
        temp = max(self.config.MIN_TEMPERATURE, min(temperature, self.config.MAX_TEMPERATURE))

        if temp != temperature:
            print(f"⚠️ 温度值 {temperature} 超出范围，已调整为 {temp}")

        return temp

    def truncate_context(
        self,
        messages: List[dict],
        system_prompt: str = "",
        max_tokens: int = None,
    ) -> Tuple[List[dict], Dict]:
        """
        根据 token 预算裁剪上下文消息

        Args:
            messages: 原始消息列表
            system_prompt: 系统提示词
            max_tokens: 最大 token 数

        Returns:
            (裁剪后的消息列表, 成本统计信息)
        """
        if max_tokens is None:
            max_tokens = self.config.MAX_CONTEXT_TOKENS

        # 计算系统提示词的 token 数
        system_tokens = self.estimate_tokens(system_prompt)

        # 剩余预算
        remaining_tokens = max_tokens - system_tokens

        if remaining_tokens <= 0:
            print(f"⚠️ 系统提示词过长 ({system_tokens} tokens > {max_tokens} tokens)")
            return [], {
                "original_count": len(messages),
                "truncated_count": 0,
                "system_tokens": system_tokens,
                "message_tokens": 0,
                "total_tokens": system_tokens,
                "truncated": True,
            }

        # 从最后一条消息开始往前加，直到超过预算
        result_messages = []
        used_tokens = 0

        for msg in reversed(messages):
            msg_tokens = self.estimate_tokens(msg.get("content", "")) + 4  # 4 是格式开销
            if used_tokens + msg_tokens <= remaining_tokens:
                result_messages.insert(0, msg)
                used_tokens += msg_tokens
            else:
                break

        # 统计信息
        stats = {
            "original_count": len(messages),
            "truncated_count": len(result_messages),
            "system_tokens": system_tokens,
            "message_tokens": used_tokens,
            "total_tokens": system_tokens + used_tokens,
            "truncated": len(result_messages) < len(messages),
            "messages_removed": len(messages) - len(result_messages),
        }

        if stats["truncated"]:
            print(
                f"📊 上下文已裁剪: {stats['messages_removed']} 条消息被移除 "
                f"(总 tokens: {stats['total_tokens']} / {max_tokens})"
            )

        return result_messages, stats

    def build_payload(
        self,
        messages: List[dict],
        system_prompt: str = "",
        temperature: float = None,
        max_output_tokens: int = None,
        max_context_tokens: int = None,
    ) -> Tuple[Dict, Dict]:
        """
        构建成本优化后的 Claude API 请求 payload

        Args:
            messages: 消息列表
            system_prompt: 系统提示词
            temperature: 温度参数
            max_output_tokens: 最大输出 token 数
            max_context_tokens: 最大上下文 token 数

        Returns:
            (payload, 成本统计)
        """
        # 设置默认值
        if max_output_tokens is None:
            max_output_tokens = self.config.MAX_TOKENS_OUTPUT
        if max_context_tokens is None:
            max_context_tokens = self.config.MAX_CONTEXT_TOKENS

        # 验证温度
        temperature = self.validate_temperature(temperature)

        # 裁剪上下文
        truncated_messages, truncate_stats = self.truncate_context(
            messages,
            system_prompt,
            max_context_tokens,
        )

        # 构建 payload
        payload = {
            "model": "claude-3-sonnet-20240229",
            "max_tokens": max_output_tokens,
            "messages": truncated_messages,
            "temperature": temperature,
        }

        if system_prompt:
            payload["system"] = system_prompt

        # 成本统计
        cost_stats = {
            "payload": payload,
            "max_output_tokens": max_output_tokens,
            "context_truncation": truncate_stats,
            "final_message_count": len(truncated_messages),
            "estimated_input_tokens": truncate_stats["total_tokens"],
            "estimated_total_tokens": truncate_stats["total_tokens"] + max_output_tokens,
        }

        return payload, cost_stats

    # ========================
    # 消息裁剪
    # ========================

    def trim_messages_by_count(
        self,
        messages: List[dict],
        max_count: int = None,
    ) -> Tuple[List[dict], int]:
        """
        按数量裁剪消息列表（FIFO 方式移除最旧的消息）

        Args:
            messages: 消息列表
            max_count: 最大消息数

        Returns:
            (裁剪后的消息, 移除的消息数)
        """
        if max_count is None:
            max_count = self.config.MAX_SHORT_TERM_MESSAGES

        if len(messages) <= max_count:
            return messages, 0

        removed_count = len(messages) - max_count
        result = messages[-max_count:]

        if removed_count > 0:
            print(
                f"✂️ 消息已裁剪: 移除了 {removed_count} 条最旧的消息 "
                f"(保留: {len(result)} 条)"
            )

        return result, removed_count

    def trim_messages_by_tokens(
        self,
        messages: List[dict],
        max_tokens: int = None,
    ) -> Tuple[List[dict], Dict]:
        """
        按 token 数量裁剪消息列表

        Args:
            messages: 消息列表
            max_tokens: 最大 token 数

        Returns:
            (裁剪后的消息, 统计信息)
        """
        if max_tokens is None:
            max_tokens = self.config.MAX_CONTEXT_TOKENS

        result = []
        total_tokens = 0

        # 从最后一条消息开始往前加
        for msg in reversed(messages):
            msg_tokens = self.estimate_tokens(msg.get("content", "")) + 4
            if total_tokens + msg_tokens <= max_tokens:
                result.insert(0, msg)
                total_tokens += msg_tokens
            else:
                break

        stats = {
            "original_count": len(messages),
            "trimmed_count": len(result),
            "total_tokens": total_tokens,
            "max_tokens": max_tokens,
            "messages_removed": len(messages) - len(result),
            "trimmed": len(result) < len(messages),
        }

        if stats["trimmed"]:
            print(
                f"✂️ 消息已裁剪: 移除了 {stats['messages_removed']} 条消息 "
                f"(Token: {stats['total_tokens']} / {max_tokens})"
            )

        return result, stats

    # ========================
    # 成本追踪
    # ========================

    def record_api_call(
        self,
        input_tokens: int,
        output_tokens: int,
        model: str = "claude-3-sonnet-20240229",
    ) -> Dict:
        """
        记录 API 调用成本

        Args:
            input_tokens: 输入 token 数
            output_tokens: 输出 token 数
            model: 模型名称

        Returns:
            成本信息
        """
        total_tokens = input_tokens + output_tokens
        self.session_total_tokens += total_tokens
        self.session_total_calls += 1

        # 计算成本（Claude 3 Sonnet 定价：约 $3/MTok input, $15/MTok output）
        input_cost = (input_tokens / 1_000_000) * 3
        output_cost = (output_tokens / 1_000_000) * 15
        total_cost = input_cost + output_cost

        cost_info = {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": total_tokens,
            "input_cost_usd": round(input_cost, 6),
            "output_cost_usd": round(output_cost, 6),
            "total_cost_usd": round(total_cost, 6),
            "model": model,
        }

        if self.config.ENABLE_COST_LOGGING and total_tokens >= self.config.COST_LOG_THRESHOLD_TOKENS:
            print(
                f"💰 API 调用成本 - "
                f"Tokens: {input_tokens}+{output_tokens}={total_tokens} | "
                f"成本: ${cost_info['total_cost_usd']} | "
                f"总计: {self.session_total_tokens} tokens, "
                f"${self.get_session_total_cost():.4f}"
            )

        return cost_info

    def get_session_total_cost(self) -> float:
        """
        获取本会话的总成本估算

        Returns:
            总成本（USD）
        """
        # 粗略估算：平均每 1000 tokens 成本 $0.003
        return (self.session_total_tokens / 1_000_000) * 8  # 平均 cost

    def get_session_stats(self) -> Dict:
        """
        获取本会话的统计信息

        Returns:
            统计信息
        """
        return {
            "total_calls": self.session_total_calls,
            "total_tokens": self.session_total_tokens,
            "estimated_total_cost_usd": round(self.get_session_total_cost(), 4),
            "average_tokens_per_call": (
                self.session_total_tokens // self.session_total_calls
                if self.session_total_calls > 0
                else 0
            ),
        }

    # ========================
    # 诊断和日志
    # ========================

    def get_cost_summary(self, payload: Dict, cost_stats: Dict) -> str:
        """
        生成成本摘要信息

        Args:
            payload: API payload
            cost_stats: 成本统计

        Returns:
            摘要字符串
        """
        summary = (
            f"🎯 成本摘要:\n"
            f"  ├─ 输出限制: {cost_stats['max_output_tokens']} tokens\n"
            f"  ├─ 消息数: {cost_stats['final_message_count']}\n"
            f"  ├─ 预估输入 tokens: {cost_stats['context_truncation']['total_tokens']}\n"
            f"  ├─ 预估输出 tokens: {cost_stats['max_output_tokens']}\n"
            f"  ├─ 预估总计: {cost_stats['estimated_total_tokens']} tokens\n"
            f"  └─ 上下文裁剪: {'是' if cost_stats['context_truncation']['truncated'] else '否'}"
        )
        return summary


# 全局成本控制实例
_default_cost_controller = None


def get_cost_controller() -> CostController:
    """
    获取全局成本控制实例
    """
    global _default_cost_controller
    if _default_cost_controller is None:
        _default_cost_controller = CostController()
    return _default_cost_controller
