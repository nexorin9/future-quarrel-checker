"""配置管理模块。

提供应用配置管理功能，支持从环境变量和配置文件加载配置。
"""

import logging
import logging.handlers
from pathlib import Path
from typing import Optional

try:
    # Pydantic v2
    from pydantic import Field, field_validator
    from pydantic_settings import BaseSettings

    PYDANTIC_V2 = True
except ImportError:
    # Pydantic v1
    from pydantic import BaseSettings, Field, validator

    PYDANTIC_V2 = False


class Settings(BaseSettings):
    """应用配置类。

    属性:
        app_name: 应用名称
        app_version: 应用版本
        log_level: 日志级别（DEBUG, INFO, WARNING, ERROR, CRITICAL）
        log_dir: 日志目录
        data_dir: 数据目录
        prompts_dir: prompts 目录
        rules_dir: rules 目录
        output_dir: 输出目录

        # API 配置
        openai_api_key: OpenAI API 密钥
        openai_api_base: OpenAI API 基础 URL（可选，用于代理）
        openai_model: 默认 OpenAI 模型
        dashscope_api_key: 阿里云通义千问 API 密钥
        dashscope_model: 默认通义千问模型

        # 质控配置
        min_confidence: 最小置信度阈值（0-1）
        severity_threshold: 严重程度阈值（minor, major, critical）
        max_issues_per_record: 单个病历最大返回问题数
        enable_llm_cache: 是否启用 LLM 缓存

        # LLM 配置
        llm_timeout: LLM 请求超时（秒）
        llm_max_retries: LLM 最大重试次数
        llm_temperature: LLM 温度参数
        llm_max_tokens: LLM 最大输出 token 数

        # 性能配置
        batch_size: 批量处理大小
        enable_parallel: 是否启用并行处理

    Env var mapping:
        所有配置均可通过环境变量设置，格式：QC_<PROPERTY_NAME>
        例如：QC_OPENAI_API_KEY=my-api-key
    """

    # 应用基础配置
    app_name: str = Field(default="Future Quarrel Checker", description="应用名称")
    app_version: str = Field(default="0.1.0", description="应用版本")

    # 日志配置
    log_level: str = Field(default="INFO", description="日志级别")
    log_dir: str = Field(default="logs", description="日志目录")
    log_format: str = Field(
        default="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        description="日志格式",
    )
    log_max_bytes: int = Field(default=10 * 1024 * 1024, description="日志文件最大大小（字节）")
    log_backup_count: int = Field(default=5, description="保留的日志文件数量")

    # 目录配置
    data_dir: str = Field(default="data", description="数据目录")
    examples_dir: str = Field(default="data/examples", description="示例数据目录")
    validators_dir: str = Field(default="data/validators", description="验证器目录")
    prompts_dir: str = Field(default="prompts", description="prompts 目录")
    rules_dir: str = Field(default="rules", description="rules 目录")
    output_dir: str = Field(default="output", description="输出目录")
    templates_dir: str = Field(default="templates", description="模板目录")
    static_dir: str = Field(default="static", description="静态文件目录")

    # OpenAI API 配置
    openai_api_key: Optional[str] = Field(default=None, description="OpenAI API 密钥")
    openai_api_base: Optional[str] = Field(
        default=None,
        description="OpenAI API 基础 URL（可选，用于代理）",
    )
    openai_model: str = Field(default="gpt-4o-mini", description="默认 OpenAI 模型")

    # 阿里云通义千问 API 配置
    dashscope_api_key: Optional[str] = Field(default=None, description="阿里云通义千问 API 密钥")
    dashscope_model: str = Field(default="qwen-plus", description="默认通义千问模型")

    # 质控配置
    min_confidence: float = Field(default=0.6, ge=0.0, le=1.0, description="最小置信度阈值")
    severity_threshold: str = Field(default="minor", description="严重程度阈值")
    max_issues_per_record: int = Field(
        default=50, ge=1, le=1000, description="单个病历最大返回问题数"
    )
    enable_llm_cache: bool = Field(default=True, description="是否启用 LLM 缓存")

    # LLM 请求配置
    llm_timeout: int = Field(default=30, ge=5, le=300, description="LLM 请求超时（秒）")
    llm_max_retries: int = Field(default=3, ge=1, le=10, description="LLM 最大重试次数")
    llm_temperature: float = Field(default=0.3, ge=0.0, le=2.0, description="LLM 温度参数")
    llm_max_tokens: int = Field(default=2000, ge=100, le=16000, description="LLM 最大输出 token 数")

    # 性能配置
    batch_size: int = Field(default=10, ge=1, le=100, description="批量处理大小")
    enable_parallel: bool = Field(default=False, description="是否启用并行处理")

    # Web 服务配置
    web_host: str = Field(default="0.0.0.0", description="Web 服务主机")
    web_port: int = Field(default=8000, ge=1, le=65535, description="Web 服务端口")
    web_timeout_keep_alive: int = Field(default=120, description="Web 服务超时（秒）")

    class Config:
        """Pydantic BaseSettings 配置。"""

        env_prefix = "QC_"  # 环境变量前缀
        env_file = ".env"
        env_file_encoding = "utf-8"

    if PYDANTIC_V2:

        @field_validator("log_level")
        @classmethod
        def validate_log_level(cls, v: str) -> str:
            """验证日志级别。"""
            valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
            upper_v = v.upper()
            if upper_v not in valid_levels:
                raise ValueError(f"无效的日志级别: {v}，有效值: {valid_levels}")
            return upper_v

        @field_validator("severity_threshold")
        @classmethod
        def validate_severity_threshold(cls, v: str) -> str:
            """验证严重程度阈值。"""
            valid_thresholds = ["minor", "major", "critical"]
            lower_v = v.lower()
            if lower_v not in valid_thresholds:
                raise ValueError(f"无效的严重程度阈值: {v}，有效值: {valid_thresholds}")
            return lower_v
    else:

        @validator("log_level", pre=True)
        def validate_log_level_v1(cls, v: str) -> str:
            """验证日志级别（Pydantic v1）。"""
            valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
            upper_v = v.upper()
            if upper_v not in valid_levels:
                raise ValueError(f"无效的日志级别: {v}，有效值: {valid_levels}")
            return upper_v

        @validator("severity_threshold", pre=True)
        def validate_severity_threshold_v1(cls, v: str) -> str:
            """验证严重程度阈值（Pydantic v1）。"""
            valid_thresholds = ["minor", "major", "critical"]
            lower_v = v.lower()
            if lower_v not in valid_thresholds:
                raise ValueError(f"无效的严重程度阈值: {v}，有效值: {valid_thresholds}")
            return lower_v

    @property
    def base_dir(self) -> Path:
        """获取项目根目录。"""
        return Path(__file__).parent.parent.parent

    @property
    def full_data_dir(self) -> Path:
        """获取完整数据目录路径。"""
        return self.base_dir / self.data_dir

    @property
    def full_examples_dir(self) -> Path:
        """获取完整示例数据目录路径。"""
        return self.base_dir / self.examples_dir

    @property
    def full_prompts_dir(self) -> Path:
        """获取完整 prompts 目录路径。"""
        return self.base_dir / self.prompts_dir

    @property
    def full_rules_dir(self) -> Path:
        """获取完整 rules 目录路径。"""
        return self.base_dir / self.rules_dir

    def get_log_path(self, filename: str = "app.log") -> Path:
        """获取日志文件完整路径。"""
        return self.base_dir / self.log_dir / filename

    def ensure_directories(self) -> None:
        """确保所有必要目录存在。"""
        dirs = [
            self.base_dir / self.log_dir,
            self.full_data_dir,
            self.full_examples_dir,
            self.base_dir / self.validators_dir,
            self.full_prompts_dir,
            self.full_rules_dir,
            self.base_dir / self.output_dir,
            self.base_dir / self.templates_dir,
            self.base_dir / self.static_dir,
        ]
        for d in dirs:
            d.mkdir(parents=True, exist_ok=True)


# 全局 settings 实例
settings = Settings()


def init_logging() -> logging.Logger:
    """初始化日志配置。

    Returns:
        配置好的 Logger 实例
    """
    settings.ensure_directories()

    logger = logging.getLogger("future_quarrel_checker")
    logger.setLevel(getattr(logging, settings.log_level))

    # 清除已有 handler 避免重复
    logger.handlers = []

    # 格式化
    formatter = logging.Formatter(settings.log_format)

    # 控制台 handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(getattr(logging, settings.log_level))
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # 文件 handler
    log_path = settings.get_log_path()
    file_handler = logging.handlers.RotatingFileHandler(
        log_path,
        maxBytes=settings.log_max_bytes,
        backupCount=settings.log_backup_count,
        encoding="utf-8",
    )
    file_handler.setLevel(getattr(logging, settings.log_level))
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger


# 初始化日志
logger = init_logging()
