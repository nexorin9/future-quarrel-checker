"""API 模块。

提供 RESTful API 服务，用于病历质控预测分析。

安装依赖:
    pip install fastapi uvicorn python-multipart

启动服务:
    uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000

API 端点:
    - GET /health - 健康检查
    - POST /analyze - 分析单个病历
    - POST /analyze/batch - 批量分析病历

使用示例:
    ```python
    from src.api.main import app, analyze_record
    from src.models.schemas import MedicalRecord

    # 启动服务
    if __name__ == "__main__":
        import uvicorn
        uvicorn.run(app, host="0.0.0.0", port=8000)
    ```
"""

from src.api.config import APIConfig, api_config
from src.api.dependencies import (
    authenticated,
    check_rate_limit,
    get_api_key,
    public,
    rate_limit_check,
    rate_limited,
    verify_api_key,
)
from src.api.main import analyze_batch, analyze_record, app, health_check
from src.api.routers import api_router

__all__ = [
    "app",
    "analyze_record",
    "analyze_batch",
    "health_check",
    "api_router",
    "api_config",
    "APIConfig",
    "verify_api_key",
    "get_api_key",
    "rate_limit_check",
    "check_rate_limit",
    "authenticated",
    "rate_limited",
    "public",
]
