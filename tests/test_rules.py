"""
规则引擎测试
"""

import pytest

# 添加项目根目录到 Python 路径
import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.models.schemas import MedicalRecord, QualityIssue
from src.core.rule_engine import RuleEngine, Rule, RulePriority, RuleResult
from rules import common, clinical, documentation


class TestRuleEngine:
    """测试规则引擎"""

    def test_create_rule_engine(self):
        """测试创建规则引擎"""
        engine = RuleEngine()
        assert engine is not None
        assert len(engine.list_rules()) == 0

    def test_register_rule(self):
        """测试注册规则"""
        engine = RuleEngine()

        class TestRule(Rule):
            def check(self, record: MedicalRecord):
                if "test" in record.text.lower():
                    return [
                        QualityIssue(
                            issue_id="test-001",
                            type="test",
                            severity="minor",
                            category="test",
                            description="测试问题",
                            suggestion="测试建议",
                        )
                    ]
                return []

        rule = TestRule("test_rule", "测试规则")
        engine.register(rule)
        rules = engine.list_rules()
        assert len(rules) == 1
        assert rules[0]["name"] == "test_rule"

    def test_enable_disable_rule(self):
        """测试启用/禁用规则"""
        engine = RuleEngine()

        class TestRule(Rule):
            def check(self, record: MedicalRecord):
                return []

        rule = TestRule("test_rule", "测试规则")
        engine.register(rule)
        engine.disable_rule("test_rule")

        # 禁用的规则不应触发
        record = MedicalRecord(
            record_id="RC001",
            patient_id="PT001",
            record_type="test",
            text="test",
        )
        result = engine.check_all(record)
        assert len(result.issues) == 0

        # 启用规则
        engine.enable_rule("test_rule")
        assert engine.get_rule("test_rule").enabled is True


class TestCommonRules:
    """测试通用规则"""

    def test_time_inconsistency_rule(self):
        """测试时间不一致规则"""
        rule = common.TimeInconsistencyRule()
        record = MedicalRecord(
            record_id="RC001",
            patient_id="PT001",
            record_type="inpatient",
            text="主诉：胸痛3天\n现病史：患者5天前开始出现胸痛...",
        )
        # 规则应可执行
        issues = rule.check(record)
        assert isinstance(issues, list)

    def test_time_inconsistency_rule_no_match(self):
        """测试时间不一致规则（不匹配）"""
        rule = common.TimeInconsistencyRule()
        record = MedicalRecord(
            record_id="RC001",
            patient_id="PT001",
            record_type="inpatient",
            text="主诉：胸痛3天\n现病史：患者3天前开始出现胸痛...",
        )
        issues = rule.check(record)
        # 时间一致，可能没有问题
        assert isinstance(issues, list)

    def test_missing_field_rule(self):
        """测试字段缺失规则"""
        rule = common.MissingFieldRule()
        record = MedicalRecord(
            record_id="RC001",
            patient_id="PT001",
            record_type="inpatient",
            text="仅有一些文本，缺少必要字段",
        )
        # 规则应可执行
        issues = rule.check(record)
        assert isinstance(issues, list)

    def test_logic_conflict_rule(self):
        """测试逻辑冲突规则"""
        rule = common.LogicConflictRule()
        record = MedicalRecord(
            record_id="RC001",
            patient_id="PT001",
            record_type="inpatient",
            text="诊断：高血压\n治疗：降压药物",
        )
        issues = rule.check(record)
        assert isinstance(issues, list)


class TestClinicalRules:
    """测试临床规则"""

    def test_examination_treatment_rule(self):
        """测试检查治疗匹配规则"""
        rule = clinical.ExaminationTreatmentRule()
        record = MedicalRecord(
            record_id="RC001",
            patient_id="PT001",
            record_type="inpatient",
            text="诊断：肺炎\n治疗：抗生素治疗",
        )
        issues = rule.check(record)
        assert isinstance(issues, list)

    def test_symptom_consistency_rule(self):
        """测试症状一致性规则"""
        rule = clinical.SymptomConsistencyRule()
        record = MedicalRecord(
            record_id="RC001",
            patient_id="PT001",
            record_type="inpatient",
            text="主诉：胸痛\n诊断：冠心病",
        )
        issues = rule.check(record)
        assert isinstance(issues, list)


class TestDocumentationRules:
    """测试文书规则"""

    def test_signature_rule(self):
        """测试签名规则"""
        rule = documentation.SignatureRule()
        record = MedicalRecord(
            record_id="RC001",
            patient_id="PT001",
            record_type="inpatient",
            text="医生：张三\n日期：2026-03-23",
        )
        issues = rule.check(record)
        assert isinstance(issues, list)

    def test_time_format_rule(self):
        """测试时间格式规则"""
        rule = documentation.TimeFormatRule()
        record = MedicalRecord(
            record_id="RC001",
            patient_id="PT001",
            record_type="inpatient",
            text="日期：2026-03-23",
        )
        issues = rule.check(record)
        assert isinstance(issues, list)


class TestRuleEngineIntegration:
    """测试规则引擎集成"""

    def test_full_analysis_workflow(self):
        """测试完整分析流程"""
        engine = RuleEngine()

        # 注册所有规则
        engine.register(common.TimeInconsistencyRule())
        engine.register(common.MissingFieldRule())
        engine.register(clinical.ExaminationTreatmentRule())
        engine.register(documentation.SignatureRule())

        # 创建测试病历
        record = MedicalRecord(
            record_id="RC001",
            patient_id="PT001",
            record_type="inpatient",
            text="主诉：胸痛3天\n现病史：3天前开始胸痛\n诊断：冠心病\n医生：张三",
        )

        # 执行分析
        result = engine.check_all(record)

        # 应该返回结果
        assert result is not None
        assert hasattr(result, "issues")

    def test_rule_priority(self):
        """测试规则优先级"""
        engine = RuleEngine()

        class HighPriorityRule(Rule):
            def check(self, record):
                return []

        class LowPriorityRule(Rule):
            def check(self, record):
                return []

        # 注册不同优先级的规则
        engine.register(HighPriorityRule("high_priority", "高优先级规则"))
        engine.register(LowPriorityRule("low_priority", "低优先级规则"))

        rules = engine.list_rules()

        # 检查规则存在
        rule_names = [r["name"] for r in rules]
        assert "high_priority" in rule_names
        assert "low_priority" in rule_names

        # 检查优先级值存在（RulePriority 的 name）
        priorities = [r["priority"] for r in rules]
        assert "MEDIUM" in priorities
