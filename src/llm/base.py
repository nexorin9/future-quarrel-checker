"""LLM 客户端基类。

提供 LLM 客户端的抽象基类和通用功能：
- LLMClient: LLM 客户端基类
- LLMError: LLM 相关异常
- LLMTimeoutError: LLM 请求超时异常
- RateLimitError: LLM 速率限制异常
"""

import asyncio
import hashlib
import json
import logging
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import aiofiles

logger = logging.getLogger(__name__)


class LLMError(Exception):
    """LLM 相关异常基类。"""

    pass


class LLMTimeoutError(LLMError):
    """LLM 请求超时异常。"""

    pass


class RateLimitError(LLMError):
    """LLM 速率限制异常。"""

    pass


class LLMCache:
    """LLM 调用结果缓存。

    用于避免重复调用 LLM，节省成本和时间。
    使用病历文本的哈希值作为缓存键。
    """

    def __init__(self, cache_dir: Optional[Union[str, Path]] = None):
        """初始化缓存。

        Args:
            cache_dir: 缓存目录路径，None 表示使用默认 위치
        """
        if cache_dir is None:
            base_dir = Path(__file__).parent.parent.parent
            cache_dir = base_dir / "data" / ".llm_cache"

        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._cache: Dict[str, Dict[str, Any]] = {}

    def _generate_key(self, prompt: str, model: str, temperature: float) -> str:
        """生成缓存键。

        Args:
            prompt: 提示词
            model: 模型名称
            temperature: 温度参数

        Returns:
            缓存键（MD5 哈希）
        """
        content = f"{prompt}|{model}|{temperature}"
        return hashlib.md5(content.encode()).hexdigest()

    def get(self, prompt: str, model: str, temperature: float = 0.3) -> Optional[Dict[str, Any]]:
        """从缓存获取结果。

        Args:
            prompt: 提示词
            model: 模型名称
            temperature: 温度参数

        Returns:
            缓存的结果，未命中返回 None
        """
        key = self._generate_key(prompt, model, temperature)
        cache_file = self.cache_dir / f"{key}.json"

        if cache_file.exists():
            try:
                with open(cache_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    logger.debug(f"LLM 缓存命中: {key}")
                    return data
            except Exception as e:
                logger.warning(f"读取缓存失败: {e}")

        return None

    def set(
        self, prompt: str, model: str, result: Dict[str, Any], temperature: float = 0.3
    ) -> None:
        """保存结果到缓存。

        Args:
            prompt: 提示词
            model: 模型名称
            result: 结果数据
            temperature: 温度参数
        """
        key = self._generate_key(prompt, model, temperature)
        cache_file = self.cache_dir / f"{key}.json"

        try:
            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            logger.debug(f"LLM 缓存保存: {key}")
        except Exception as e:
            logger.warning(f"保存缓存失败: {e}")

    async def get_async(
        self, prompt: str, model: str, temperature: float = 0.3
    ) -> Optional[Dict[str, Any]]:
        """异步从缓存获取结果。

        Args:
            prompt: 提示词
            model: 模型名称
            temperature: 温度参数

        Returns:
            缓存的结果，未命中返回 None
        """
        key = self._generate_key(prompt, model, temperature)
        cache_file = self.cache_dir / f"{key}.json"

        if cache_file.exists():
            try:
                async with aiofiles.open(cache_file, "r", encoding="utf-8") as f:
                    content = await f.read()
                    data = json.loads(content)
                    logger.debug(f"LLM 缓存命中: {key}")
                    return data
            except Exception as e:
                logger.warning(f"读取缓存失败: {e}")

        return None

    async def set_async(
        self, prompt: str, model: str, result: Dict[str, Any], temperature: float = 0.3
    ) -> None:
        """异步保存结果到缓存。

        Args:
            prompt: 提示词
            model: 模型名称
            result: 结果数据
            temperature: 温度参数
        """
        key = self._generate_key(prompt, model, temperature)
        cache_file = self.cache_dir / f"{key}.json"

        try:
            async with aiofiles.open(cache_file, "w", encoding="utf-8") as f:
                await f.write(json.dumps(result, ensure_ascii=False, indent=2))
            logger.debug(f"LLM 缓存保存: {key}")
        except Exception as e:
            logger.warning(f"保存缓存失败: {e}")

    def clear(self) -> None:
        """清除所有缓存。"""
        import shutil

        if self.cache_dir.exists():
            shutil.rmtree(self.cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        logger.info("LLM 缓存已清除")


class LLMClient(ABC):
    """LLM 客户端抽象基类。

    提供 LLM 调用的通用功能：
    - 请求重试机制
    - 超时处理
    - 速率限制处理
    - 缓存支持
    - 统一的调用接口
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
        """初始化 LLM 客户端。

        Args:
            api_key: API 密钥
            model: 模型名称
            api_base: API 基础 URL（可选）
            timeout: 请求超时（秒）
            max_retries: 最大重试次数
            temperature: 温度参数
            max_tokens: 最大输出 token 数
            enable_cache: 是否启用缓存
        """
        self.api_key = api_key
        self.model = model
        self.api_base = api_base
        self.timeout = timeout
        self.max_retries = max_retries
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.enable_cache = enable_cache

        self._cache: Optional[LLMCache] = None
        if enable_cache:
            self._cache = LLMCache()

        # 统计信息
        self._stats = {
            "total_calls": 0,
            "successful_calls": 0,
            "failed_calls": 0,
            "cached_calls": 0,
            "total_tokens": 0,
            "total_time_ms": 0,
        }

    @property
    def stats(self) -> Dict[str, int]:
        """获取调用统计信息。"""
        return self._stats.copy()

    @abstractmethod
    async def _call_api(self, prompt: str, **kwargs) -> Dict[str, Any]:
        """调用 LLM API（子类实现）。

        Args:
            prompt: 提示词
            **kwargs: 其他参数

        Returns:
            API 响应数据
        """
        pass

    async def call(self, prompt: str, **kwargs) -> Dict[str, Any]:
        """调用 LLM（带重试和缓存）。

        Args:
            prompt: 提示词
            **kwargs: 其他参数（如 temperature, max_tokens）

        Returns:
            API 响应数据

        Raises:
            LLMTimeoutError: 请求超时
            RateLimitError: 速率限制
            LLMError: 其他 LLM 错误
        """
        # 检查缓存
        if self._cache:
            cached = self._cache.get(
                prompt, self.model, kwargs.get("temperature", self.temperature)
            )
            if cached:
                self._stats["cached_calls"] += 1
                logger.debug(f"缓存命中: {prompt[:50]}...")
                return cached

        self._stats["total_calls"] += 1
        start_time = time.time()

        last_error = None
        for attempt in range(self.max_retries):
            try:
                response = await self._call_api(prompt, **kwargs)
                elapsed = (time.time() - start_time) * 1000
                self._stats["successful_calls"] += 1
                self._stats["total_time_ms"] += elapsed

                # 更新统计信息
                if "total_tokens" in response:
                    self._stats["total_tokens"] += response["total_tokens"]

                # 保存到缓存
                if self._cache:
                    self._cache.set(
                        prompt, self.model, response, kwargs.get("temperature", self.temperature)
                    )

                return response

            except asyncio.TimeoutError as e:
                last_error = LLMTimeoutError(f"请求超时: {e}")
                logger.warning(f"请求超时 (尝试 {attempt + 1}/{self.max_retries})")

            except RateLimitError as e:
                last_error = e
                logger.warning(f"速率限制 (尝试 {attempt + 1}/{self.max_retries})")
                if attempt < self.max_retries - 1:
                    # 指数退避
                    wait_time = 2**attempt * 1
                    logger.info(f"等待 {wait_time} 秒后重试...")
                    await asyncio.sleep(wait_time)

            except LLMError as e:
                last_error = e
                logger.error(f"LLM 错误: {e}")

            except Exception as e:
                last_error = LLMError(f"未知错误: {e}")
                logger.error(f"未知错误: {e}")

            if attempt < self.max_retries - 1:
                await asyncio.sleep(0.5)

        self._stats["failed_calls"] += 1
        if last_error:
            raise last_error
        raise LLMError("调用失败")

    async def batch_call(self, prompts: List[str], **kwargs) -> List[Dict[str, Any]]:
        """批量调用 LLM。

        Args:
            prompts: 提示词列表
            **kwargs: 其他参数

        Returns:
            响应数据列表
        """
        tasks = [self.call(prompt, **kwargs) for prompt in prompts]
        return await asyncio.gather(*tasks)

    def clear_cache(self) -> None:
        """清除缓存。"""
        if self._cache:
            self._cache.clear()

    def reset_stats(self) -> None:
        """重置统计信息。"""
        self._stats = {
            "total_calls": 0,
            "successful_calls": 0,
            "failed_calls": 0,
            "cached_calls": 0,
            "total_tokens": 0,
            "total_time_ms": 0,
        }


def extract_text_from_response(response: Dict[str, Any], provider: str = "openai") -> str:
    """从 API 响应中提取文本内容。

    Args:
        response: API 响应数据
        provider: 服务商名称（openai, dashscope）

    Returns:
        提取的文本内容
    """
    if provider == "openai":
        if "choices" in response and len(response["choices"]) > 0:
            return response["choices"][0]["message"]["content"]
    elif provider == "dashscope":
        if "output" in response and "text" in response["output"]:
            return response["output"]["text"]
        if "output" in response and "choices" in response["output"]:
            if isinstance(response["output"]["choices"], list):
                return response["output"]["choices"][0]["content"]

    return ""
