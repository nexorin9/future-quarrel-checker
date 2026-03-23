"""API 路由模块。

提供路由拆分功能，便于组织和管理 API 端点。
"""

from fastapi import APIRouter

# 导入子路由（用于 future 拆分）
# from src.api.routers import analysis_router, rules_router, stats_router, health_router

__all__ = ["api_router", "include_routers"]


# ==============================================================================
# API Router
# ==============================================================================

api_router = APIRouter()


# ==============================================================================
# 子路由定义（当前合并到主应用，保留结构便于 future 拆分）
# ==============================================================================

# 分析相关端点路由
analysis_router = APIRouter(prefix="/analysis", tags=["analysis"])

# 规则管理端点路由
rules_router = APIRouter(prefix="/rules", tags=["rules"])

# 统计信息端点路由
stats_router = APIRouter(prefix="/stats", tags=["stats"])

# 健康检查端点路由
health_router = APIRouter(prefix="/health", tags=["health"])


# ==============================================================================
# 路由注册函数
# ==============================================================================


def include_routers():
    """将子路由注册到主 FastAPI 应用。

    当前版本：所有端点已在 main.py 中直接定义
    Future 版本：可通过调用此函数启用路由拆分
    """
    # 当前版本不启用路由拆分，所有端点在 main.py 中定义
    # Future 版本启用方式：
    # app.include_router(analysis_router)
    # app.include_router(rules_router)
    # app.include_router(stats_router)
    # app.include_router(health_router)
    pass


# ==============================================================================
# 路由示例（注释形式提供参考）
# ==============================================================================

# @analysis_router.post("/single", response_model=PredictionResult)
# async def analyze_single():
#     """单个病历分析"""
#     pass
#
# @analysis_router.post("/batch", response_model=List[PredictionResult])
# async def analyze_batch():
#     """批量病历分析"""
#     pass
#
# @analysis_router.get("/issues/{record_id}")
# async def get_issues(record_id: str):
#     """获取病历的问题列表"""
#     pass
#
# @rules_router.get("/")
# async def list_rules():
#     """列出所有可用规则"""
#     pass
#
# @rules_router.get("/{rule_id}")
# async def get_rule(rule_id: str):
#     """获取规则详情"""
#     pass
#
# @stats_router.get("/summary")
# async def get_summary():
#     """获取统计summary"""
#     pass
#
# @health_router.get("/status")
# async def health_status():
#     """健康状态详情"""
#     pass
