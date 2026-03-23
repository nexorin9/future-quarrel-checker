"""OpenAI LLM 集成。

提供与 OpenAI API 的集成支持：
- OpenAILLM: OpenAI LLM 客户端
"""

import asyncio
import json
import logging
import os
from typing import Any, Dict, Optional

import aiohttp

from .base import LLMClient, LLMError, RateLimitError

logger = logging.getLogger(__name__)


class OpenAILLM(LLMClient):
    """OpenAI LLM 客户端。

    支持功能：
    - GPT 系列模型调用
    - 自定义 API 端点（兼容 OpenAI 格式的 API）
    - 请求重试和超时处理
    - 缓存支持

    使用示例：
        ```python
        from src.llm.openai import OpenAILLM

        llm = OpenAILLM(
            api_key="sk-...",
            model="gpt-4o-mini",
            enable_cache=True
        )

        result = await llm.call("分析病历...")
        print(result["choices"][0]["message"]["content"])
        ```
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "gpt-4o-mini",
        api_base: Optional[str] = None,
        timeout: int = 30,
        max_retries: int = 3,
        temperature: float = 0.3,
        max_tokens: int = 2000,
        enable_cache: bool = True,
    ):
        """初始化 OpenAI LLM 客户端。

        Args:
            api_key: OpenAI API 密钥
            model: 模型名称（如 gpt-4o-mini, gpt-4, gpt-3.5-turbo）
            api_base: API 基础 URL（可选，用于代理或兼容 API）
            timeout: 请求超时（秒）
            max_retries: 最大重试次数
            temperature: 温度参数（0-2）
            max_tokens: 最大输出 token 数
            enable_cache: 是否启用缓存
        """
        # 从环境变量获取默认值
        api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OpenAI API 密钥未提供，请设置 api_key 或 OPENAI_API_KEY 环境变量")

        api_base = api_base or os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1")

        super().__init__(
            api_key=api_key,
            model=model,
            api_base=api_base,
            timeout=timeout,
            max_retries=max_retries,
            temperature=temperature,
            max_tokens=max_tokens,
            enable_cache=enable_cache,
        )

        self.provider = "openai"
        self._session: Optional[aiohttp.ClientSession] = None

    async def __aenter__(self):
        """上下文管理器进入。"""
        self._session = aiohttp.ClientSession()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器退出。"""
        if self._session:
            await self._session.close()

    async def _call_api(self, prompt: str, **kwargs) -> Dict[str, Any]:
        """调用 OpenAI API。

        Args:
            prompt: 提示词
            **kwargs: 其他参数（覆盖初始化参数）

        Returns:
            API 响应数据

        Raises:
            RateLimitError: 速率限制
            LLMError: 其他 LLM 错误
        """
        if not self._session:
            self._session = aiohttp.ClientSession()

        url = f"{self.api_base}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": kwargs.get("model", self.model),
            "messages": [
                {
                    "role": "system",
                    "content": "你是一个专业的医疗质控专家。请仔细分析病历文本，找出可能被质控科挑出的问题。",
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": kwargs.get("temperature", self.temperature),
            "max_tokens": kwargs.get("max_tokens", self.max_tokens),
            "response_format": {"type": "json_object"},
        }

        try:
            async with aiohttp.ClientTimeout(total=self.timeout):
                async with self._session.post(url, json=payload, headers=headers) as response:
                    response_data = await response.json()

                    if response.status == 200:
                        # 记录 token 使用
                        usage = response_data.get("usage", {})
                        response_data["total_tokens"] = usage.get("total_tokens", 0)
                        return response_data

                    elif response.status == 429:
                        # 速率限制
                        error_data = response_data.get("error", {})
                        raise RateLimitError(
                            f"速率限制: {error_data.get('message', '超过请求速率限制')}"
                        )

                    else:
                        # 其他错误
                        error_data = response_data.get("error", {})
                        error_msg = error_data.get("message", f"API 错误: {response.status}")
                        raise LLMError(error_msg)

        except aiohttp.ClientTimeout:
            raise TimeoutError(f"请求超时: 超过 {self.timeout} 秒") from None

        except aiohttp.ClientError as e:
            raise LLMError(f"请求失败: {e}") from None


async def analyze_with_openai(
    text: str,
    api_key: Optional[str] = None,
    model: str = "gpt-4o-mini",
    prompt_template: Optional[str] = None,
) -> Dict[str, Any]:
    """便捷函数：使用 OpenAI 分析病历。

    Args:
        text: 病历文本
        api_key: API 密钥
        model: 模型名称
        prompt_template: 提示词模板（可选）

    Returns:
        分析结果
    """
    if prompt_template is None:
        prompt_template = """请分析以下病历文本，找出可能被质控科挑出的问题。

要求：
1. 输出 JSON 格式
2. 问题类型包括：time_inconsistency, missing_field, logic_conflict, referential_integrity
3. 每个问题包含：type, severity, description, suggestion, confidence

病历文本：
{text}

输出（JSON 格式）："""

    prompt = prompt_template.format(text=text[:4000])  # 限制长度

    async with OpenAILLM(api_key=api_key, model=model) as llm:
        result = await llm.call(prompt)
        return result


if __name__ == "__main__":
    import asyncio

    async def main():
        # 示例用法
        llm = OpenAILLM()

        test_text = """患者姓名：张三
性别：男
年龄：65岁
主诉：咳嗽、咳痰3天。
现病史：1周前受凉后出现咳嗽、咳痰，呈白色泡沫样痰..."""

        result = await llm.call(f"分析病历：\n{test_text}")
        print(json.dumps(result, ensure_ascii=False, indent=2))

    asyncio.run(main())
