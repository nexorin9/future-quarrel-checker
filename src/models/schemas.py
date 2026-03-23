"""Pydantic 数据模型定义。

定义病历质控预演器的核心数据模型和枚举类型。
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class IssueSeverity(str, Enum):
    """质控问题严重程度枚举。

    - critical: 严重问题，必须修改
    - major: 主要问题， strongly recommended 修改
    - minor: 次要问题，可选修改
    - suggestion: 建议性问题
    """

    CRITICAL = "critical"
    MAJOR = "major"
    MINOR = "minor"
    SUGGESTION = "suggestion"


class IssueType(str, Enum):
    """质控问题类型枚举。

    - time_inconsistency: 时间不一致
    - missing_field: 必填字段缺失
    - logic_conflict: 逻辑冲突
    - referential_integrity: 前后文不一致
    - format_issue: 格式问题
    - signature_issue: 签名问题
    - diagnosis_issue: 诊断问题
    - examination_issue: 检查问题
    - treatment_issue: 治疗问题
    """

    TIME_INCONSISTENCY = "time_inconsistency"
    MISSING_FIELD = "missing_field"
    LOGIC_CONFLICT = "logic_conflict"
    REFERENTIAL_INTEGRITY = "referential_integrity"
    FORMAT_ISSUE = "format_issue"
    SIGNATURE_ISSUE = "signature_issue"
    DIAGNOSIS_ISSUE = "diagnosis_issue"
    EXAMINATION_ISSUE = "examination_issue"
    TREATMENT_ISSUE = "treatment_issue"


class IssueCategory(str, Enum):
    """质控问题分类。

    - documentation: 文书书写
    - clinical: 临床内容
    - regulatory: 法规合规
    - medical_management: 医疗管理
    """

    DOCUMENTATION = "documentation"
    CLINICAL = "clinical"
    REGULATORY = "regulatory"
    MEDICAL_MANAGEMENT = "medical_management"


class MedicalRecord(BaseModel):
    """病历对象模型。

    Attributes:
        patient_id: 患者ID
        record_id: 病历ID
        record_type: 病历类型（入院记录、手术记录、出院记录等）
        text: 病历文本内容
        patient_name: 患者姓名（可选，脱敏场景）
        patient_age: 患者年龄（可选）
        patient_sex: 患者性别（可选）
        admission_date: 入院日期（可选）
        discharge_date: 出院日期（可选）
        created_at: 记录创建时间
        updated_at: 记录更新时间
        metadata: 元数据（可选，扩展字段）
    """

    patient_id: str = Field(..., description="患者ID")
    record_id: str = Field(..., description="病历ID")
    record_type: str = Field(..., description="病历类型")
    text: str = Field(..., min_length=1, description="病历文本内容")
    patient_name: Optional[str] = Field(None, description="患者姓名（可选）")
    patient_age: Optional[int] = Field(None, ge=0, le=150, description="患者年龄（可选）")
    patient_sex: Optional[str] = Field(
        None, pattern="^(男|女|未知)$", description="患者性别（可选）"
    )
    admission_date: Optional[datetime] = Field(None, description="入院日期（可选）")
    discharge_date: Optional[datetime] = Field(None, description="出院日期（可选）")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="记录创建时间")
    updated_at: Optional[datetime] = Field(None, description="记录更新时间（可选）")
    metadata: Optional[Dict[str, Any]] = Field(None, description="元数据（可选）")


class QualityIssue(BaseModel):
    """质控问题模型。

    Attributes:
        issue_id: 问题唯一ID
        type: 问题类型
        severity: 严重程度
        category: 问题分类
        description: 问题描述
        suggestion: 修改建议
        confidence: 置信度（0-1）
        affected_text: 受影响的文本片段（可选）
        start_position: 起始位置（可选，文本中的字符位置）
        end_position: 结束位置（可选，文本中的字符位置）
        rule_name: 触发的规则名称（可选）
        llm_explanation: LLM 解释（可选，当通过 LLM 检测时）
        metadata: 元数据（可选）
    """

    issue_id: str = Field(..., description="问题唯一ID")
    type: IssueType = Field(..., description="问题类型")
    severity: IssueSeverity = Field(..., description="严重程度")
    category: IssueCategory = Field(..., description="问题分类")
    description: str = Field(..., min_length=1, description="问题描述")
    suggestion: str = Field(..., min_length=1, description="修改建议")
    confidence: float = Field(..., ge=0.0, le=1.0, description="置信度（0-1）")
    affected_text: Optional[str] = Field(None, description="受影响的文本片段（可选）")
    start_position: Optional[int] = Field(None, ge=0, description="起始位置（可选）")
    end_position: Optional[int] = Field(None, ge=0, description="结束位置（可选）")
    rule_name: Optional[str] = Field(None, description="触发的规则名称（可选）")
    llm_explanation: Optional[str] = Field(None, description="LLM 解释（可选）")
    metadata: Optional[Dict[str, Any]] = Field(None, description="元数据（可选）")


class PredictionResult(BaseModel):
    """预测结果模型。

    Attributes:
        result_id: 结果唯一ID
        record_id: 关联的病历ID
        issues: 检测到的质控问题列表
        summary: 结果摘要（问题统计）
        timestamp: 分析时间
        analysis_duration_ms: 分析耗时（毫秒，可选）
        llm_calls: LLM 调用次数（可选）
        total_tokens: 总 token 消耗（可选）
        metadata: 元数据（可选）
    """

    result_id: str = Field(..., description="结果唯一ID")
    record_id: str = Field(..., description="关联的病历ID")
    issues: List[QualityIssue] = Field(default_factory=list, description="检测到的质控问题列表")
    summary: Dict[str, Any] = Field(default_factory=dict, description="结果摘要（问题统计）")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="分析时间")
    analysis_duration_ms: Optional[float] = Field(None, ge=0, description="分析耗时（毫秒，可选）")
    llm_calls: Optional[int] = Field(None, ge=0, description="LLM 调用次数（可选）")
    total_tokens: Optional[int] = Field(None, ge=0, description="总 token 消耗（可选）")
    metadata: Optional[Dict[str, Any]] = Field(None, description="元数据（可选）")

    class Config:
        """Pydantic 配置。"""

        json_schema_extra = {
            "example": {
                "result_id": "res-001",
                "record_id": "rec-001",
                "issues": [
                    {
                        "issue_id": "issue-001",
                        "type": "time_inconsistency",
                        "severity": "critical",
                        "category": "clinical",
                        "description": "主诉中提及症状持续3天，但现病史描述为1周",
                        "suggestion": "统一症状持续时间描述",
                        "confidence": 0.95,
                        "affected_text": "主诉：咳嗽3天...现病史：1周前...",
                    }
                ],
                "summary": {"total": 1, "critical": 1, "major": 0, "minor": 0},
                "analysis_duration_ms": 152.3,
                "llm_calls": 1,
                "total_tokens": 1250,
            }
        }
