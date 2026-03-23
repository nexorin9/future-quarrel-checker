"""API 配置模块。

提供 Web API 服务的专项配置管理。
"""

from typing import List

from pydantic import BaseModel, Field


class APIConfig(BaseModel):
    """API 服务配置。

    Attributes:
        host: 服务监听主机
        port: 服务监听端口
        timeout: 请求超时时间（秒）
        rate_limit: 速率限制（每分钟请求数）
        max_request_size: 最大请求大小（字节）
        cors_origins: CORS 允许的源
        api_key_header: API 密钥请求头名称
    """

    host: str = Field(default="0.0.0.0", description="服务监听主机")
    port: int = Field(default=8000, ge=1, le=65535, description="服务监听端口")
    timeout: int = Field(default=30, ge=5, le=300, description="请求超时时间（秒）")
    rate_limit: int = Field(default=100, ge=1, le=10000, description="速率限制（每分钟请求数）")
    max_request_size: int = Field(default=10 * 1024 * 1024, description="最大请求大小（字节）")
    cors_origins: List[str] = Field(default=["*"], description="CORS 允许的源")
    api_key_header: str = Field(default="X-API-Key", description="API 密钥请求头名称")


# 全局配置实例
api_config = APIConfig()


class AuthConfig(BaseModel):
    """认证配置。

    Attributes:
        enabled: 是否启用认证
        api_keys: 允许的 API 密钥列表
        api_key_env: API 密钥环境变量名
    """

    enabled: bool = Field(default=False, description="是否启用认证")
    api_keys: List[str] = Field(default=[], description="允许的 API 密钥列表")
    api_key_env: str = Field(default="QC_API_KEY", description="API 密钥环境变量名")


auth_config = AuthConfig()
