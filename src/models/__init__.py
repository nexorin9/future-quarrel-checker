"""数据模型模块。

提供病历质控预演器的核心数据模型：
- MedicalRecord: 病历对象
- QualityIssue: 质控问题
- PredictionResult: 预测结果
"""

from src.models.schemas import (
    IssueCategory,
    IssueSeverity,
    IssueType,
    MedicalRecord,
    PredictionResult,
    QualityIssue,
)

__all__ = [
    "MedicalRecord",
    "QualityIssue",
    "PredictionResult",
    "IssueSeverity",
    "IssueType",
    "IssueCategory",
]
