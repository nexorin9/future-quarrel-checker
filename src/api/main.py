"""FastAPI Web API 主模块。

提供 RESTful API 服务，用于病历质控预测分析。

安装依赖:
    pip install fastapi uvicorn python-multipart

启动服务:
    uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000

API 端点:
    - GET /health - 健康检查
    - POST /analyze - 分析单个病历
    - POST /analyze/batch - 批量分析病历（计划中）
"""

import logging
import time
from typing import Any, Dict, List, Optional

from fastapi import BackgroundTasks, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from src.config.settings import settings
from src.engine.analyzer import AnalysisConfig, QualityAnalyzer
from src.models.schemas import (
    MedicalRecord,
    PredictionResult,
)

# 导入 LLM 客户端
try:
    from src.llm.dashscope import DashScopeLLM
    from src.llm.openai import OpenAILLM

    LLM_AVAILABLE = True
except ImportError:
    LLM_AVAILABLE = False
    OpenAILLM = None
    DashScopeLLM = None

# 配置日志
logger = logging.getLogger(__name__)

# =============================================================================
# FastAPI 应用初始化
# =============================================================================

app = FastAPI(
    title="Future Quarrel Checker API",
    version=settings.app_version,
    description="病历质控预测 API 服务 - 在医生书写病历时预测未来会被质控科挑出的问题并实时提示",
    redoc_url="/docs",  # ReDoc 文档
    openapi_url="/openapi.json",
)

# =============================================================================
# CORS 中间件配置
# =============================================================================

# CORS 选项：允许所有来源（开发环境）
# 生产环境应限制为特定域名
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 开发环境允许所有来源
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =============================================================================
# 请求/响应模型定义
# =============================================================================


class AnalyzeRequest(BaseModel):
    """分析请求体。

    Attributes:
        record: 病历对象
        use_llm: 是否启用 LLM 增强分析
        model: LLM 模型名称（可选）
        min_confidence: 最小置信度阈值（可选，覆盖默认）
    """

    record: MedicalRecord = Field(..., description="病历对象")
    use_llm: bool = Field(default=False, description="是否启用 LLM 增强分析")
    model: Optional[str] = Field(default=None, description="LLM 模型名称")
    min_confidence: Optional[float] = Field(
        default=None, ge=0.0, le=1.0, description="最小置信度阈值（可选）"
    )


class AnalyzeResponse(BaseModel):
    """分析响应体。

    Attributes:
        success: 是否成功
        result: 分析结果
        message: 消息（失败时）
    """

    success: bool = Field(..., description="是否成功")
    result: Optional[PredictionResult] = Field(None, description="分析结果")
    message: Optional[str] = Field(None, description="消息（失败时）")


class HealthResponse(BaseModel):
    """健康检查响应体。"""

    status: str = Field(..., description="状态")
    version: str = Field(..., description="应用版本")
    timestamp: str = Field(..., description="当前时间")


class BatchAnalyzeRequest(BaseModel):
    """批量分析请求体。"""

    records: List[MedicalRecord] = Field(..., min_items=1, description="病历列表")
    use_llm: bool = Field(default=False, description="是否启用 LLM 增强分析")
    model: Optional[str] = Field(default=None, description="LLM 模型名称")


class BatchAnalyzeResponse(BaseModel):
    """批量分析响应体。"""

    success: bool = Field(..., description="是否成功")
    results: List[PredictionResult] = Field(..., description="分析结果列表")
    summary: Dict[str, Any] = Field(..., description="汇总统计")


# =============================================================================
# 全局分析器实例
# =============================================================================

# 懒加载分析器，避免启动时初始化
_analyzer_instance: Optional[QualityAnalyzer] = None
_analyzer_lock = False


def get_analyzer() -> QualityAnalyzer:
    """获取全局分析器实例（单例模式）。

    Returns:
        QualityAnalyzer 实例
    """
    global _analyzer_instance, _analyzer_lock

    if _analyzer_instance is not None:
        return _analyzer_instance

    if _analyzer_lock:
        # 正在初始化，等待
        import time as t

        t.sleep(0.1)
        return get_analyzer()

    _analyzer_lock = True
    try:
        from rules import register_all_rules
        from src.core.rule_engine import RuleEngine

        # 创建规则引擎并注册规则
        rule_engine = RuleEngine()
        register_all_rules(rule_engine)

        # 不默认启用 LLM（需要 API key）
        llm_client = None

        config = AnalysisConfig(
            use_llm=False,
            llm_model="gpt-4o-mini",
            min_confidence=settings.min_confidence,
            max_issues_per_record=settings.max_issues_per_record,
            enable_rule_analysis=True,
            enable_llm_analysis=False,
            llm_temperature=settings.llm_temperature,
            llm_max_tokens=settings.llm_max_tokens,
        )

        _analyzer_instance = QualityAnalyzer(
            rule_engine=rule_engine,
            llm_client=llm_client,
            config=config,
        )

        logger.info("Analysis engine initialized successfully")
        return _analyzer_instance

    finally:
        _analyzer_lock = False


# =============================================================================
# API 端点实现
# =============================================================================


@app.get("/health", response_model=HealthResponse, tags=["system"])
async def health_check():
    """健康检查端点。

    用于验证服务是否正常运行。
    """
    return HealthResponse(
        status="ok",
        version=settings.app_version,
        timestamp=time.strftime("%Y-%m-%d %H:%M:%S"),
    )


@app.post("/analyze", response_model=AnalyzeResponse, tags=["analysis"])
async def analyze_record(
    request: AnalyzeRequest,
    background_tasks: BackgroundTasks = None,
    x_api_key: Optional[str] = Header(None, description="API 密钥（可选）"),
):
    """分析单个病历端点。

    接收病历数据，返回质控问题预测结果。

    Args:
        request: 分析请求体
        background_tasks: 后台任务（保留）
        x_api_key: API 密钥（可选）

    Returns:
        分析结果

    Raises:
        HTTPException: 当分析失败时
    """
    try:
        logger.info(f"Received analysis request for record: {request.record.record_id}")

        # 创建分析器
        analyzer = get_analyzer()

        # 构建分析配置
        config = AnalysisConfig(
            use_llm=request.use_llm,
            llm_model=request.model or "gpt-4o-mini",
            min_confidence=request.min_confidence or settings.min_confidence,
            max_issues_per_record=settings.max_issues_per_record,
            enable_rule_analysis=True,
            enable_llm_analysis=request.use_llm,
            llm_temperature=settings.llm_temperature,
            llm_max_tokens=settings.llm_max_tokens,
        )

        # 如果启用 LLM，创建 LLM 客户端
        if request.use_llm:
            if not LLM_AVAILABLE:
                logger.error("LLM support not available")
                raise HTTPException(
                    status_code=503,
                    detail="LLM support not available. Please install required dependencies.",
                )

            # 选择 LLM 提供商（优先使用环境变量中的 key）
            api_key = None
            provider = "openai"

            if settings.openai_api_key:
                api_key = settings.openai_api_key
                provider = "openai"
            elif settings.dashscope_api_key:
                api_key = settings.dashscope_api_key
                provider = "dashscope"

            if not api_key:
                logger.error("LLM analysis requested but no API key configured")
                raise HTTPException(
                    status_code=503,
                    detail="LLM service unavailable: API key not configured. Please set openai_api_key or dashscope_api_key in settings.",
                )

            if provider == "openai":
                llm_client = OpenAILLM(
                    api_key=api_key,
                    model=config.llm_model,
                    timeout=settings.llm_timeout,
                    max_retries=settings.llm_max_retries,
                    temperature=settings.llm_temperature,
                    max_tokens=settings.llm_max_tokens,
                    enable_cache=settings.enable_llm_cache,
                )
            else:
                llm_client = DashScopeLLM(
                    api_key=api_key,
                    model=config.llm_model,
                    timeout=settings.llm_timeout,
                    max_retries=settings.llm_max_retries,
                    temperature=settings.llm_temperature,
                    max_tokens=settings.llm_max_tokens,
                    enable_cache=settings.enable_llm_cache,
                )

            analyzer.llm_client = llm_client
            config.enable_llm_analysis = True
            config.use_llm = True

        # 执行分析
        result = analyzer.analyze(request.record, config)

        logger.info(
            f"Analysis completed for {request.record.record_id}: {len(result.issues)} issues found"
        )

        return AnalyzeResponse(
            success=True,
            result=result,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Analysis failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Analysis failed: {str(e)}",
        ) from None


@app.post("/analyze/batch", response_model=BatchAnalyzeResponse, tags=["analysis"])
async def analyze_batch(
    request: BatchAnalyzeRequest,
):
    """批量分析病历端点。

    接收多个病历，返回批量分析结果。

    Args:
        request: 批量分析请求体

    Returns:
        批量分析结果
    """
    try:
        logger.info(f"Received batch analysis request: {len(request.records)} records")

        # 创建分析器
        analyzer = get_analyzer()

        # 配置 LLM（如果启用）
        if request.use_llm:
            if not LLM_AVAILABLE:
                raise HTTPException(
                    status_code=503,
                    detail="LLM support not available",
                )

            # 这里可以实现批量 LLM 分析优化
            # 由于当前实现是逐个分析，批量 LLM 调用需要额外处理
            pass

        # 批量分析
        results: List[PredictionResult] = []
        success_count = 0
        error_count = 0

        for record in request.records:
            try:
                result = analyzer.analyze(record)
                results.append(result)
                success_count += 1
            except Exception as e:
                logger.error(f"Batch analysis failed for record {record.record_id}: {e}")
                error_count += 1

                # 添加错误记录
                results.append(
                    PredictionResult(
                        result_id=f"error-{record.record_id}",
                        record_id=record.record_id,
                        issues=[],
                        summary={"error": str(e)},
                    )
                )

        # 计算汇总统计
        total_issues = sum(len(r.issues) for r in results if not r.summary.get("error"))
        critical = sum(r.summary.get("critical", 0) for r in results if not r.summary.get("error"))
        major = sum(r.summary.get("major", 0) for r in results if not r.summary.get("error"))
        minor = sum(r.summary.get("minor", 0) for r in results if not r.summary.get("error"))

        summary = {
            "total_records": len(request.records),
            "success_count": success_count,
            "error_count": error_count,
            "total_issues": total_issues,
            "critical": critical,
            "major": major,
            "minor": minor,
        }

        logger.info(f"Batch analysis completed: {summary}")

        return BatchAnalyzeResponse(
            success=error_count == 0,
            results=results,
            summary=summary,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Batch analysis failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Batch analysis failed: {str(e)}",
        ) from None


# =============================================================================
# 事件处理
# =============================================================================


@app.on_event("startup")
async def startup_event():
    """应用启动事件。

    初始化日志和必要的资源。
    """
    logger.info("Starting Future Quarrel Checker API")
    logger.info(f"Version: {settings.app_version}")
    logger.info(f"Host: {settings.web_host}:{settings.web_port}")


@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭事件。

    清理资源。
    """
    logger.info("Shutting down Future Quarrel Checker API")


# =============================================================================
# 主函数（用于直接运行）
# =============================================================================

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "src.api.main:app",
        host=settings.web_host,
        port=settings.web_port,
        reload=True,
    )
