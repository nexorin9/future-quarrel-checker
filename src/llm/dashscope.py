"""阿里云通义千问 LLM 集成。

提供与阿里云 DashScope API 的集成支持：
- DashScopeLLM: 通义千问 LLM 客户端
"""

import asyncio
import json
import logging
import os
from typing import Any, Dict, Optional

import aiohttp

from .base import LLMClient, LLMError, RateLimitError

logger = logging.getLogger(__name__)


class DashScopeLLM(LLMClient):
    """阿里云通义千问 LLM 客户端。

    支持功能：
    - qwen 系列模型调用
    - 自定义 API 端点
    - 请求重试和超时处理
    - 缓存支持

    使用示例：
        ```python
        from src.llm.dashscope import DashScopeLLM

        llm = DashScopeLLM(
            api_key="sk-...",
            model="qwen-plus",
            enable_cache=True
        )

        result = await llm.call("分析病历...")
        print(result["output"]["text"])
        ```
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "qwen-plus",
        api_base: Optional[str] = None,
        timeout: int = 30,
        max_retries: int = 3,
        temperature: float = 0.3,
        max_tokens: int = 2000,
        enable_cache: bool = True,
    ):
        """初始化通义千问 LLM 客户端。

        Args:
            api_key: 阿里云 API 密钥
            model: 模型名称（如 qwen-plus, qwen-turbo, qwen-max）
            api_base: API 基础 URL（可选）
            timeout: 请求超时（秒）
            max_retries: 最大重试次数
            temperature: 温度参数（0-2）
            max_tokens: 最大输出 token 数
            enable_cache: 是否启用缓存
        """
        # 从环境变量获取默认值
        api_key = api_key or os.getenv("DASHSCOPE_API_KEY")
        if not api_key:
            raise ValueError("阿里云 API 密钥未提供，请设置 api_key 或 DASHSCOPE_API_KEY 环境变量")

        api_base = api_base or os.getenv(
            "DASHSCOPE_API_BASE",
            "https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation",
        )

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

        self.provider = "dashscope"

    async def _call_api(self, prompt: str, **kwargs) -> Dict[str, Any]:
        """调用 DashScope API。

        Args:
            prompt: 提示词
            **kwargs: 其他参数（覆盖初始化参数）

        Returns:
            API 响应数据

        Raises:
            RateLimitError: 速率限制
            LLMError: 其他 LLM 错误
        """
        url = self.api_base
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": kwargs.get("model", self.model),
            "input": {
                "prompt": prompt,
            },
            "parameters": {
                "temperature": kwargs.get("temperature", self.temperature),
                "max_tokens": kwargs.get("max_tokens", self.max_tokens),
            },
        }

        try:
            async with aiohttp.ClientTimeout(total=self.timeout) as timeout:
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    async with session.post(url, json=payload, headers=headers) as response:
                        response_data = await response.json()

                        if response.status == 200:
                            # 记录 token 使用
                            output = response_data.get("output", {})
                            if "usage" in output:
                                response_data["total_tokens"] = output["usage"].get(
                                    "total_tokens", 0
                                )
                            return response_data

                        elif response.status == 429:
                            # 速率限制
                            error_data = response_data.get("output", {}).get("error", {})
                            raise RateLimitError(
                                f"速率限制: {error_data.get('message', '超过请求速率限制')}"
                            )

                        else:
                            # 其他错误
                            error_data = response_data.get("output", {}).get("error", {})
                            error_msg = error_data.get("message", f"API 错误: {response.status}")
                            raise LLMError(error_msg)

        except asyncio.TimeoutError:
            raise TimeoutError(f"请求超时: 超过 {self.timeout} 秒") from None

        except aiohttp.ClientError as e:
            raise LLMError(f"请求失败: {e}") from None


async def analyze_with_dashscope(
    text: str,
    api_key: Optional[str] = None,
    model: str = "qwen-plus",
    prompt_template: Optional[str] = None,
) -> Dict[str, Any]:
    """便捷函数：使用通义千问分析病历。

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

    llm = DashScopeLLM(api_key=api_key, model=model)
    result = await llm.call(prompt)
    return result


if __name__ == "__main__":
    import asyncio

    async def main():
        # 示例用法
        llm = DashScopeLLM()

        test_text = """患者姓名：张三
性别：男
年龄：65岁
主诉：咳嗽、咳痰3天。
现病史：1周前受凉后出现咳嗽、咳痰，呈白色泡沫样痰..."""

        result = await llm.call(f"分析病历：\n{test_text}")
        print(json.dumps(result, ensure_ascii=False, indent=2))

    asyncio.run(main())
