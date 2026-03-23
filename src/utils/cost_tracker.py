"""LLM 成本跟踪模块。

提供 LLM 调用的成本估算和跟踪功能：
- TokenCounter: token 计数器
- CostTracker: 成本跟踪器
- CostEstimator: 成本估算器

使用示例：
    ```python
    from src.utils.cost_tracker import CostTracker, CostEstimator

    # 创建成本跟踪器
    tracker = CostTracker()

    # 记录调用
    tracker.add_call(
        prompt_tokens=100,
        completion_tokens=50,
        model="gpt-4o-mini"
    )

    # 查看统计
    print(f"总成本: ${tracker.total_cost:.4f}")
    print(f"总 token: {tracker.total_tokens}")

    # 成本估算
    estimator = CostEstimator()
    estimated_cost = estimator.estimate_cost(prompt_text="分析病历...", model="gpt-4o-mini")
    print(f"预计成本: ${estimated_cost:.4f}")
    ```
"""

import hashlib
import logging
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# 常见模型的价格（每百万 token）
# 使用 OpenAI 官方价格作为基准
 MODEL_PRICES = {
    # OpenAI GPT 系列（输入/输出，单位：美元/百万token）
    "gpt-4o": {"input": 5.00, "output": 15.00},
    "gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "gpt-4-turbo": {"input": 10.00, "output": 30.00},
    "gpt-4": {"input": 30.00, "output": 60.00},
    "gpt-3.5-turbo": {"input": 0.50, "output": 1.50},
    # 阿里云通义千问（单位：元/百万token）
    "qwen-plus": {"input": 0.02, "output": 0.06},  # 约人民币
    "qwen-max": {"input": 0.20, "output": 0.60},
    "qwen-turbo": {"input": 0.002, "output": 0.006},
    # 其他兼容模型
    "claude-3-5-sonnet": {"input": 3.00, "output": 15.00},
    "claude-3-opus": {"input": 15.00, "output": 75.00},
}


@dataclass
class CallRecord:
    """LLM 调用记录。

    Attributes:
        prompt_tokens: 输入 token 数
        completion_tokens: 输出 token 数
        total_tokens: 总 token 数
        model: 使用的模型
        cost: 成本（美元）
        timestamp: 调用时间
        hash: 内容哈希（用于缓存识别）
    """

    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    model: str
    cost: float
    timestamp: str = ""
    hash: str = ""


@dataclass
class CostStats:
    """成本统计结果。

    Attributes:
        total_calls: 总调用次数
        total_prompt_tokens: 输入 token 总数
        total_completion_tokens: 输出 token 总数
        total_tokens: 总 token 数
        total_cost: 总成本（美元）
        average_cost_per_call: 平均每次调用成本
        average_tokens_per_call: 平均每次调用 token 数
        cost_by_model: 按模型的成本分布
        calls: 所有调用记录
    """

    total_calls: int = 0
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_tokens: int = 0
    total_cost: float = 0.0
    average_cost_per_call: float = 0.0
    average_tokens_per_call: float = 0.0
    cost_by_model: Dict[str, float] = field(default_factory=dict)
    calls: List[CallRecord] = field(default_factory=list)


class TokenCounter:
    """Token 计数器。

    使用简单启发式方法估算文本的 token 数量：
    - 中文：每个汉字约 1.5-2 个 token
    - 英文：每个单词约 1.3 个 token
    - 标点和特殊字符：每个约 1 个 token
    """

    # 中文字符范围
    Chinese_pattern = re.compile(r"[\u4e00-\u9fa5]")

    # 英文单词模式
    English_pattern = re.compile(r"\b[a-zA-Z]+\b")

    def count(self, text: str) -> int:
        """估算文本的 token 数量。

        Args:
            text: 输入文本

        Returns:
            估算的 token 数量
        """
        if not text:
            return 0

        # 中文字符计数
        chinese_count = len(self.Chinese_pattern.findall(text))

        # 英文单词计数
        english_count = len(self.English_pattern.findall(text))

        # 其他字符（标点、数字、特殊字符）
        other_count = len(text) - chinese_count - english_count

        # 估算 token 数
        # 中文：每个字符约 1.5 个 token
        # 英文：每个单词约 1.3 个 token
        # 其他：每个字符约 1 个 token
        tokens = (
            chinese_count * 1.5
            + english_count * 1.3
            + other_count * 1.0
        )

        return int(tokens)

    def count_batch(self, texts: List[str]) -> List[int]:
        """批量计数。

        Args:
            texts: 文本列表

        Returns:
            token 数量列表
        """
        return [self.count(text) for text in texts]


class CostEstimator:
    """LLM 成本估算器。

    根据 prompt 长度和模型估算调用成本。
    """

    def __init__(self, prices: Optional[Dict[str, Dict[str, float]]] = None):
        """
        Args:
            prices: 模型价格表，None 使用默认价格
        """
        self.prices = prices or MODEL_PRICES.copy()
        self.token_counter = TokenCounter()

    def estimate_tokens(self, text: str, is_input: bool = True) -> int:
        """估算文本的 token 数量。

        Args:
            text: 文本内容
            is_input: 是否为输入文本

        Returns:
            估算的 token 数量
        """
        return self.token_counter.count(text)

    def estimate_cost(
        self,
        prompt_text: str,
        model: str,
        max_completion_tokens: int = 2000,
        temperature: float = 0.3,
    ) -> float:
        """估算单次调用的成本。

        Args:
            prompt_text: prompt 文本
            model: 模型名称
            max_completion_tokens: 最大 completion token 数
            temperature: 温度参数（影响输出长度）

        Returns:
            估算的成本（美元）
        """
        # 输入 token 估算
        prompt_tokens = self.estimate_tokens(prompt_text)

        # 输出 token 估算（基于温度和 max_tokens）
        # 温度越高，输出越长；这里做一个简单估算
        temperature_factor = 1.0 + (temperature / 2.0)  # 0.3 -> 1.15
        completion_tokens = int(max_completion_tokens * temperature_factor * 0.3)

        return self.calculate_cost(prompt_tokens, completion_tokens, model)

    def calculate_cost(
        self,
        prompt_tokens: int,
        completion_tokens: int,
        model: str,
    ) -> float:
        """计算成本。

        Args:
            prompt_tokens: 输入 token 数
            completion_tokens: 输出 token 数
            model: 模型名称

        Returns:
            成本（美元）
        """
        if model not in self.prices:
            logger.warning(f"未知模型 {model}，使用默认价格")
            return 0.0

        prices = self.prices[model]
        input_cost = (prompt_tokens / 1_000_000) * prices["input"]
        output_cost = (completion_tokens / 1_000_000) * prices["output"]

        return input_cost + output_cost


class CostTracker:
    """LLM 成本跟踪器。

    跟踪所有 LLM 调用的成本，提供详细的统计信息。
    """

    def __init__(self, estimator: Optional[CostEstimator] = None):
        """
        Args:
            estimator: 成本估算器，None 则创建默认实例
        """
        self.estimator = estimator or CostEstimator()
        self._calls: List[CallRecord] = []
        self._lock = None  # 可用于多线程同步

    def add_call(
        self,
        prompt_tokens: int,
        completion_tokens: int,
        model: str,
        prompt_hash: str = "",
    ) -> CallRecord:
        """记录一次 LLM 调用。

        Args:
            prompt_tokens: 输入 token 数
            completion_tokens: 输出 token 数
            model: 模型名称
            prompt_hash: prompt 哈希（用于缓存识别）

        Returns:
            记录的 CallRecord 对象
        """
        total_tokens = prompt_tokens + completion_tokens
        cost = self.estimator.calculate_cost(prompt_tokens, completion_tokens, model)

        record = CallRecord(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            model=model,
            cost=cost,
            hash=prompt_hash,
        )

        self._calls.append(record)
        return record

    def add_by_estimate(
        self,
        prompt_text: str,
        model: str,
        max_completion_tokens: int = 2000,
    ) -> CallRecord:
        """通过估算记录调用。

        Args:
            prompt_text: prompt 文本
            model: 模型名称
            max_completion_tokens: 最大 completion token 数

        Returns:
            记录的 CallRecord 对象
        """
        prompt_tokens = self.estimator.estimate_tokens(prompt_text)
        completion_tokens = int(max_completion_tokens * 0.3)  # 约 30% 满载

        # 生成 prompt hash
        prompt_hash = hashlib.md5(prompt_text.encode()).hexdigest()[:16]

        return self.add_call(prompt_tokens, completion_tokens, model, prompt_hash)

    def get_stats(self) -> CostStats:
        """获取成本统计。

        Returns:
            成本统计结果
        """
        if not self._calls:
            return CostStats()

        total_calls = len(self._calls)
        total_prompt = sum(c.prompt_tokens for c in self._calls)
        total_completion = sum(c.completion_tokens for c in self._calls)
        total_tokens = sum(c.total_tokens for c in self._calls)
        total_cost = sum(c.cost for c in self._calls)

        # 按模型统计
        cost_by_model: Dict[str, float] = {}
        for call in self._calls:
            cost_by_model[call.model] = cost_by_model.get(call.model, 0.0) + call.cost

        return CostStats(
            total_calls=total_calls,
            total_prompt_tokens=total_prompt,
            total_completion_tokens=total_completion,
            total_tokens=total_tokens,
            total_cost=round(total_cost, 4),
            average_cost_per_call=round(total_cost / total_calls, 4),
            average_tokens_per_call=round(total_tokens / total_calls, 2),
            cost_by_model=cost_by_model,
            calls=self._calls.copy(),
        )

    def reset(self) -> None:
        """重置跟踪器。"""
        self._calls.clear()

    def save_stats(self, filepath: str) -> None:
        """保存统计到文件。

        Args:
            filepath: 文件路径
        """
        import json
        from datetime import datetime

        stats = self.get_stats()
        data = {
            "timestamp": datetime.utcnow().isoformat(),
            "total_calls": stats.total_calls,
            "total_cost": stats.total_cost,
            "total_tokens": stats.total_tokens,
            "cost_by_model": stats.cost_by_model,
        }

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)


def estimate_prompt_length(text: str, max_length: int = 8000) -> int:
    """快速估算 prompt 长度（token）。

    Args:
        text: 文本内容
        max_length: 最大返回值

    Returns:
        估算的 token 数
    """
    counter = TokenCounter()
    return min(counter.count(text), max_length)


def format_cost(cost: float, currency: str = "USD") -> str:
    """格式化成本显示。

    Args:
        cost: 成本值
        currency: 货币符号

    Returns:
        格式化的字符串
    """
    if currency == "USD":
        return f"${cost:.4f}"
    elif currency == "CNY":
        return f"¥{cost:.2f}"
    return f"{cost:.4f}"


if __name__ == "__main__":
    # 简单测试
    estimator = CostEstimator()
    tracker = CostTracker()

    # 测试估算
    test_prompt = "这是一段测试病历文本。患者张三，男，65岁。主诉：咳嗽咳痰3天。"
    estimated = estimator.estimate_cost(test_prompt, "gpt-4o-mini")
    print(f"估算成本: ${estimated:.6f}")

    # 测试跟踪
    for _ in range(5):
        tracker.add_by_estimate(test_prompt, "gpt-4o-mini")

    stats = tracker.get_stats()
    print(f"总成本: ${stats.total_cost:.4f}")
    print(f"平均成本: ${stats.average_cost_per_call:.4f}")
