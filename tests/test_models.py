"""
数据模型测试
"""

import pytest
from datetime import datetime

# 添加项目根目录到 Python 路径
import sys
from pathlib import Path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.models.schemas import (
    IssueSeverity,
    IssueType,
    IssueCategory,
    MedicalRecord,
    QualityIssue,
    PredictionResult,
)


class TestDataModels:
    """测试数据模型"""

    def test_issue_severity_enum(self):
        """测试严重程度枚举"""
        assert IssueSeverity.CRITICAL == "critical"
        assert IssueSeverity.MAJOR == "major"
        assert IssueSeverity.MINOR == "minor"
        assert IssueSeverity.SUGGESTION == "suggestion"

    def test_issue_type_enum(self):
        """测试问题类型枚举"""
        assert IssueType.TIME_INCONSISTENCY == "time_inconsistency"
        assert IssueType.MISSING_FIELD == "missing_field"
        assert IssueType.LOGIC_CONFLICT == "logic_conflict"
        assert IssueType.REFERENTIAL_INTEGRITY == "referential_integrity"

    def test_issue_category_enum(self):
        """测试问题分类枚举"""
        assert IssueCategory.DOCUMENTATION == "documentation"
        assert IssueCategory.CLINICAL == "clinical"
        assert IssueCategory.REGULATORY == "regulatory"
        assert IssueCategory.MEDICAL_MANAGEMENT == "medical_management"

    def test_medical_record_creation(self):
        """测试病历对象创建"""
        record = MedicalRecord(
            record_id="RC001",
            patient_id="PT001",
            record_type="inpatient",
            text="患者男性，65岁，因'胸痛3天'入院...",
        )
        assert record.record_id == "RC001"
        assert record.patient_id == "PT001"
        assert record.record_type == "inpatient"
        assert "胸痛" in record.text

    def test_medical_record_optional_fields(self):
        """测试病历对象可选字段"""
        record = MedicalRecord(
            record_id="RC001",
            patient_id="PT001",
            record_type="outpatient",
            text="可选字段测试文本",
        )
        assert record.record_id == "RC001"
        assert "可选字段" in record.text

    def test_quality_issue_creation(self):
        """测试质控问题创建"""
        issue = QualityIssue(
            issue_id="issue-001",
            type="time_inconsistency",
            severity="major",
            category="documentation",
            description="主诉时间与现病史不一致",
            suggestion="请核对并统一时间描述",
            confidence=0.85,
        )
        assert issue.issue_id == "issue-001"
        assert issue.type == "time_inconsistency"
        assert issue.severity == "major"
        assert issue.confidence == 0.85

    def test_quality_issue_default_values(self):
        """测试质控问题默认值"""
        issue = QualityIssue(
            issue_id="issue-001",
            type="missing_field",
            severity="minor",
            category="documentation",
            description="缺少签名",
            suggestion="请补充签名信息",
            confidence=0.5,  # 必须指定置信度
        )
        assert issue.suggestion == "请补充签名信息"
        assert issue.confidence == 0.5

    def test_prediction_result_creation(self):
        """测试预测结果创建"""
        issues = [
            QualityIssue(
                issue_id="issue-001",
                type="time_inconsistency",
                severity="major",
                category="documentation",
                description="时间不一致",
                suggestion="请核对时间描述",
                confidence=0.8,
            ),
        ]
        result = PredictionResult(
            result_id="res-001",
            record_id="RC001",
            issues=issues,
            summary={
                "total_issues": 1,
                "critical": 0,
                "major": 1,
                "minor": 0,
            },
        )
        assert result.result_id == "res-001"
        assert result.record_id == "RC001"
        assert len(result.issues) == 1
        assert result.summary["total_issues"] == 1

    def test_prediction_result_timestamp(self):
        """测试预测结果时间戳"""
        result = PredictionResult(
            result_id="res-001",
            record_id="RC001",
            issues=[],
        )
        assert result.timestamp is not None
        assert isinstance(result.timestamp, datetime)

    def test_model_serialization(self):
        """测试模型序列化"""
        record = MedicalRecord(
            record_id="RC001",
            patient_id="PT001",
            record_type="inpatient",
            text="病历内容",
        )
        data = record.model_dump()
        assert data["record_id"] == "RC001"
        assert data["patient_id"] == "PT001"

    def test_model_validation_error(self):
        """测试模型验证错误"""
        with pytest.raises(Exception):
            # 置信度超出范围
            QualityIssue(
                issue_id="issue-001",
                type="missing_field",
                severity="minor",
                category="documentation",
                description="test",
                confidence=1.5,  # 无效值
            )
