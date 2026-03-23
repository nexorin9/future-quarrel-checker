"""API 依赖注入模块。

提供认证、验证等依赖项，用于 FastAPI 端点的依赖注入。
"""

import logging
import time
from collections import defaultdict
from typing import Optional

from fastapi import Depends, Header, HTTPException, Security
from fastapi.security import APIKeyHeader

from src.api.config import api_config, auth_config
from src.config.settings import settings

# 配置日志
logger = logging.getLogger(__name__)

# API Key 认证方案
api_key_header = APIKeyHeader(name=api_config.api_key_header, auto_error=False)


# =============================================================================
# 认证依赖
# =============================================================================


async def verify_api_key(
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
) -> Optional[str]:
    """验证 API 密钥。

    优先级：
    1. 请求头 X-API-Key
    2. 环境变量 QC_API_KEY

    Args:
        x_api_key: 请求头中的 API 密钥

    Returns:
        验证通过的 API 密钥

    Raises:
        HTTPException: 当认证失败时
    """
    if not auth_config.enabled:
        # 认证未启用，允许访问
        return None

    # 检查请求头中的密钥
    if x_api_key:
        if x_api_key in auth_config.api_keys:
            logger.debug(f"API key verified from header: {x_api_key[:8]}...")
            return x_api_key
        logger.warning(f"Invalid API key attempted: {x_api_key[:8]}...")
        raise HTTPException(
            status_code=401,
            detail="Invalid API key",
            headers={"WWW-Authenticate": f"ApiKey realm='{api_config.api_key_header}'"},
        )

    # 检查环境变量
    env_key = None
    if settings.openai_api_key:
        # 复用 OpenAI API key 作为默认密钥
        env_key = settings.openai_api_key
    elif settings.dashscope_api_key:
        env_key = settings.dashscope_api_key

    if env_key and auth_config.api_keys and env_key in auth_config.api_keys:
        logger.debug("API key verified from environment")
        return env_key

    if auth_config.enabled:
        logger.warning("API key authentication failed")
        raise HTTPException(
            status_code=401,
            detail="API key required",
            headers={"WWW-Authenticate": f"ApiKey realm='{api_config.api_key_header}'"},
        )

    return None


async def get_api_key(x_api_key: Optional[str] = Header(None, alias="X-API-Key")) -> Optional[str]:
    """获取 API 密钥（不验证）。

    用于需要获取密钥但不强制验证的场景。

    Args:
        x_api_key: 请求头中的 API 密钥

    Returns:
        API 密钥或 None
    """
    return x_api_key


# =============================================================================
# 验证依赖
# =============================================================================


def validate_min_confidence(min_confidence: Optional[float] = None) -> float:
    """验证置信度阈值。

    Args:
        min_confidence: 最小置信度

    Returns:
        验证后的置信度
    """
    if min_confidence is None:
        return settings.min_confidence

    if not (0.0 <= min_confidence <= 1.0):
        raise ValueError(f"min_confidence must be between 0.0 and 1.0, got {min_confidence}")

    return min_confidence


def validate_model_name(model: Optional[str] = None) -> str:
    """验证模型名称。

    Args:
        model: 模型名称

    Returns:
        验证后的模型名称
    """
    if not model:
        return settings.openai_model

    # 简单验证：不允许包含危险字符
    forbidden_chars = [";", "|", "`", "$", ">", "<"]
    for char in forbidden_chars:
        if char in model:
            raise ValueError(f"Invalid character in model name: {char}")

    return model


# =============================================================================
# 速率限制依赖（简单实现）
# =============================================================================

# 简单的 rate 限制存储（生产环境应使用 Redis 等）
_rate_limit_store: defaultdict = defaultdict(list)


async def rate_limit_check(api_key: Optional[str] = None) -> bool:
    """检查速率限制。

    简单实现：基于内存的滑动窗口算法。

    Args:
        api_key: API 密钥（用于识别客户端）

    Returns:
        是否通过速率限制检查
    """
    if not api_config.rate_limit:
        # 速率限制未启用
        return True

    # 使用 API key 或默认值作为标识
    client_id = api_key or "default"

    now = time.time()
    window_start = now - 60  # 1 分钟窗口

    # 清理过期记录
    _rate_limit_store[client_id] = [t for t in _rate_limit_store[client_id] if t > window_start]

    # 检查是否超过限制
    if len(_rate_limit_store[client_id]) >= api_config.rate_limit:
        logger.warning(f"Rate limit exceeded for client: {client_id}")
        return False

    # 记录请求
    _rate_limit_store[client_id].append(now)
    return True


async def check_rate_limit(api_key: Optional[str] = Depends(get_api_key)) -> bool:
    """检查速率限制（FastAPI 依赖）。

    Args:
        api_key: API 密钥

    Returns:
        通过的 API 密钥

    Raises:
        HTTPException: 当速率限制 exceeded 时
    """
    if not await rate_limit_check(api_key):
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded. Please try again later.",
            headers={"Retry-After": "60"},
        )
    return api_key


# =============================================================================
# 依赖注入组合
# =============================================================================

# 完整认证 + 授权 + 速率限制
authenticated = Security(verify_api_key)

# 认证 + 速率限制
authenticated_with_rate_limit = Security(verify_api_key)

# 仅速率限制
rate_limited = Security(check_rate_limit)

# 公开端点（无需认证）
public = None
