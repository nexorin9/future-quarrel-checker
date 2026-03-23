"""LLM 集成模块。

提供与大语言模型的集成支持：
- LLMClient: LLM 客户端基类
- OpenAILLM: OpenAI LLM 集成
- DashScopeLLM: 阿里云通义千问 LLM 集成
"""

from .base import LLMClient, LLMError, LLMTimeoutError, RateLimitError
from .dashscope import DashScopeLLM
from .openai import OpenAILLM

__all__ = [
    "LLMClient",
    "LLMError",
    "LLMTimeoutError",
    "RateLimitError",
    "OpenAILLM",
    "DashScopeLLM",
]
