#!/usr/bin/env python3
"""
启动 API + Web 界面服务脚本

启动 FastAPI Web API 服务，并挂载静态文件以提供 Web 界面。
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
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

# 初始化目录
settings.ensure_directories()

# 配置静态文件路径
templates_dir = project_root / "templates"
static_dir = project_root / "static"

if __name__ == "__main__":
    import uvicorn

    print(f"\n{'='*60}")
    print("质控预演器 - API + Web 界面服务启动")
    print(f"{'='*60}\n")

    print(f"🏠 项目根目录: {project_root}")
    print(f"📝 模板界面目录: {templates_dir}")
    print(f"📁 静态资源目录: {static_dir}")
    print(f"🔧 配置:")
    print(f"  - 主机: {settings.web_host}")
    print(f"  - 端口: {settings.web_port}")
    print(f"  - 日志级别: {settings.log_level}")
    print(f"\n🚀 启动服务...")

    # 挂载静态文件
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
        print(f"✅ 静态文件已挂载到 /static")

    # 挂载模板目录（用于直接返回 HTML）
    if templates_dir.exists():

        @app.get("/", response_class=FileResponse)
        async def read_index():
            """返回主页面"""
            return FileResponse(templates_dir / "index.html")

        print(f"✅ Web 界面已挂载到 /")

    print(f"\n🌐 访问地址:")
    print(f"  - Web 界面: http://localhost:{settings.web_port}/")
    print(f"  - API 文档: http://localhost:{settings.web_port}/docs")
    print(f"  - 健康检查: http://localhost:{settings.web_port}/health")
    print()

    uvicorn.run(
        "src.api.main:app",
        host=settings.web_host,
        port=settings.web_port,
        reload=True,
        log_level=settings.log_level.lower(),
    )
