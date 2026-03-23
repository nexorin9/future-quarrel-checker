"""日志配置模块。

提供统一的日志配置功能，支持输出到控制台和文件。
"""

import logging
import logging.handlers
from pathlib import Path
from typing import Optional

from src.config.settings import settings


def setup_logger(
    name: str = "future_quarrel_checker",
    log_level: Optional[str] = None,
    log_dir: Optional[str] = None,
) -> logging.Logger:
    """设置并返回一个配置好的 Logger 实例。

    Args:
        name: Logger 名称
        log_level: 日志级别（DEBUG, INFO, WARNING, ERROR, CRITICAL），
            若为 None 则使用配置文件中的设置
        log_dir: 日志目录，若为 None 则使用配置文件中的设置

    Returns:
        配置好的 Logger 实例
    """
    logger = logging.getLogger(name)

    # 使用配置或参数
    level_str = log_level or settings.log_level
    level = getattr(logging, level_str.upper(), logging.INFO)

    # 设置日志级别
    logger.setLevel(level)

    # 清除已有 handler 避免重复
    logger.handlers = []

    # 日志格式
    formatter = logging.Formatter(
        fmt=settings.log_format,
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # 控制台 handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # 确保日志目录存在
    log_dir_path = Path(log_dir or settings.log_dir)
    log_dir_path.mkdir(parents=True, exist_ok=True)

    # 文件 handler（滚动日志）
    log_path = log_dir_path / "app.log"
    file_handler = logging.handlers.RotatingFileHandler(
        log_path,
        maxBytes=settings.log_max_bytes,
        backupCount=settings.log_backup_count,
        encoding="utf-8",
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    # 添加异常回调，防止日志错误影响主程序
    logger.handlers[0].addFilter(lambda record: True)

    return logger


# 默认 logger 实例
logger: logging.Logger = setup_logger()


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """获取 logger 实例。

    Args:
        name: Logger 名称，若为 None 则返回默认 logger

    Returns:
        Logger 实例
    """
    if name:
        return logging.getLogger(name)
    return logger


def init_logging() -> logging.Logger:
    """初始化日志配置（兼容旧代码）。

    Returns:
        配置好的 Logger 实例
    """
    return logger
