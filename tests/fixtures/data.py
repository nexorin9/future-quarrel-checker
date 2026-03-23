"""
测试固件模块 - 提供常用的测试数据和模拟对象
"""

from datetime import datetime
from typing import Any

# 导入模型
import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.models.schemas import (
    IssueSeverity,
    IssueType,
    IssueCategory,
    MedicalRecord,
    QualityIssue,
    PredictionResult,
)


def create_sample_medical_record(**overrides: Any) -> MedicalRecord:
    """
    创建一个示例病历记录

    Args:
        **overrides: 要覆盖的默认字段值

    Returns:
        MedicalRecord 实例
    """
    default_data = {
        "patient_id": "PT-001",
        "record_id": "RC-001",
        "record_type": "inpatient",
        "text": "患者男性，65岁，因'胸痛3天'入院。主诉：胸痛3天，呈压榨性，向左肩放射。既往有高血压病史5年。/"
        "体格检查：BP 160/100mmHg。心电图显示ST段压低。诊断：冠心病，心绞痛。治疗：硝酸甘油舌下含服，/"
        "阿司匹林100mg qd。",
        "patient_name": "张三",
        "patient_age": 65,
        "patient_sex": "男",
        "admission_date": datetime(2024, 1, 15, 10, 0, 0),
        "metadata": {"source": "test", "version": "1.0"},
    }
    default_data.update(overrides)
    return MedicalRecord(**default_data)


def create_sample_quality_issue(**overrides: Any) -> QualityIssue:
    """
    创建一个示例质控问题

    Args:
        **overrides: 要覆盖的默认字段值

    Returns:
        QualityIssue 实例
    """
    default_data = {
        "issue_id": "issue-001",
        "type": IssueType.TIME_INCONSISTENCY,
        "severity": IssueSeverity.MAJOR,
        "category": IssueCategory.CLINICAL,
        "description": "主诉提及症状持续3天，但现病史描述为5天",
        "suggestion": "请核对并统一症状持续时间描述",
        "confidence": 0.85,
        "affected_text": "主诉：胸痛3天",
        "start_position": 0,
        "end_position": 10,
        "rule_name": "time_inconsistency",
    }
    default_data.update(overrides)
    return QualityIssue(**default_data)


def create_sample_prediction_result(**overrides: Any) -> PredictionResult:
    """
    创建一个示例预测结果

    Args:
        **overrides: 要覆盖的默认字段值

    Returns:
        PredictionResult 实例
    """
    issues = [
        create_sample_quality_issue(),
        create_sample_quality_issue(
            issue_id="issue-002",
            type=IssueType.MISSING_FIELD,
            severity=IssueSeverity.MINOR,
            category=IssueCategory.DOCUMENTATION,
            description="缺少签名",
            suggestion="请补充电子签名",
            confidence=0.95,
            rule_name="signature_check",
        ),
    ]

    default_data = {
        "result_id": "res-001",
        "record_id": "RC-001",
        "issues": issues,
        "summary": {
            "total_issues": 2,
            "critical": 0,
            "major": 1,
            "minor": 1,
            "suggestion": 0,
        },
        "analysis_duration_ms": 150.5,
        "llm_calls": 1,
        "total_tokens": 1200,
    }
    default_data.update(overrides)
    return PredictionResult(**default_data)


# 示例数据集合
SAMPLE_DATA = {
    "normal_record": {
        "patient_id": "PAT-2024010001",
        "record_id": "REC-20240115-001",
        "record_type": "入院记录",
        "text": "主诉：咳嗽、咳痰3天，加重1天。\n现病史：3天前受凉后出现咳嗽、咳痰，呈白色泡沫样，无发热。2天前症状加重，夜间影响睡眠。既往体健。/"
        "体格检查：T 36.8℃，双肺呼吸音清。辅助检查：血常规正常。诊断：急性支气管炎。治疗：阿奇霉素500mg qd po 5天。",
    },
    "abnormal_record": {
        "patient_id": "PAT-2024010002",
        "record_id": "REC-20240115-002",
        "record_type": "入院记录",
        "text": "主诉：胸痛3天。\n现病史：患者5天前开始胸痛（时间不一致）。既往有高血压病史。/"
        "体格检查：BP 180/110mmHg。诊断：高血压危象。治疗：硝苯地平10mg舌下含服。",
    },
    "minimal_record": {
        "patient_id": "PAT-MIN-001",
        "record_id": "REC-MIN-001",
        "record_type": "门诊记录",
        "text": "患者主诉头痛。",
    },
    "empty_text_record": {
        "patient_id": "PAT-EMPTY-001",
        "record_id": "REC-EMPTY-001",
        "record_type": "急诊记录",
        "text": "",
    },
}

# 质控问题示例集合
SAMPLE_ISSUES = {
    "time_inconsistency": {
        "issue_id": "issue-time-001",
        "type": IssueType.TIME_INCONSISTENCY,
        "severity": IssueSeverity.MAJOR,
        "category": IssueCategory.CLINICAL,
        "description": "主诉提及症状持续3天，但现病史描述为5天",
        "suggestion": "统一症状持续时间描述",
        "confidence": 0.9,
        "affected_text": "主诉：咳嗽3天...现病史：5天前",
        "start_position": 0,
        "end_position": 50,
        "rule_name": "time_inconsistency",
    },
    "missing_field": {
        "issue_id": "issue-missing-001",
        "type": IssueType.MISSING_FIELD,
        "severity": IssueSeverity.CRITICAL,
        "category": IssueCategory.DOCUMENTATION,
        "description": "病历缺少必填字段：既往史",
        "suggestion": "请补充完整的既往史内容",
        "confidence": 0.95,
        "rule_name": "missing_field",
    },
    "logic_conflict": {
        "issue_id": "issue-logic-001",
        "type": IssueType.LOGIC_CONFLICT,
        "severity": IssueSeverity.MINOR,
        "category": IssueCategory.CLINICAL,
        "description": "既往史描述为'体健'，但当前病情涉及慢性疾病",
        "suggestion": "请确认病历内容逻辑是否正确",
        "confidence": 0.65,
        "affected_text": "既往史：既往体健",
        "rule_name": "logic_conflict",
    },
    "signature_issue": {
        "issue_id": "issue-sig-001",
        "type": IssueType.SIGNATURE_ISSUE,
        "severity": IssueSeverity.MAJOR,
        "category": IssueCategory.DOCUMENTATION,
        "description": "电子病历缺少电子签名",
        "suggestion": "请确保电子病历有合法的电子签名",
        "confidence": 0.9,
        "rule_name": "signature_check",
    },
}
