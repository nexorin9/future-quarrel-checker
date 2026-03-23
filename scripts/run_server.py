#!/usr/bin/env python3
"""
启动 API 服务脚本

启动 FastAPI Web API 服务，用于病历质控预测分析。
"""

import os
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 导入配置和应用
from src.config.settings import settings
from src.api.main import app

# 初始化目录
settings.ensure_directories()

if __name__ == "__main__":
    import uvicorn

    print(f"\n{'='*60}")
    print("质控预演器 - API 服务启动")
    print(f"{'='*60}\n")

    print(f"🏠 项目根目录: {project_root}")
    print(f"🔧 配置:")
    print(f"  - 主机: {settings.web_host}")
    print(f"  - 端口: {settings.web_port}")
    print(f"  - 日志级别: {settings.log_level}")
    print(f"\n🚀 启动服务...")

    uvicorn.run(
        "src.api.main:app",
        host=settings.web_host,
        port=settings.web_port,
        reload=True,
        log_level=settings.log_level.lower(),
    )
