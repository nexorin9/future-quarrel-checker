"""临床规则模块。

提供临床相关的质控规则：
- 检查治疗匹配规则
- 症状体征一致性规则
- 诊断合理性规则
"""

import re
from typing import List
from src.core.rule_engine import Rule, RulePriority
from src.models.schemas import (
    MedicalRecord,
    QualityIssue,
    IssueType,
    IssueSeverity,
    IssueCategory,
)


class ExaminationTreatmentRule(Rule):
    """检查治疗匹配规则。

    检测诊断与检查、治疗计划之间是否匹配。
    """

    def __init__(self):
        super().__init__(
            name="examination_treatment_match",
            description="检测诊断与检查、治疗计划的匹配性",
            priority=RulePriority.HIGH,
            enabled=True,
        )

    def check(self, record: MedicalRecord) -> List[QualityIssue]:
        """检查检查治疗匹配问题。

        Args:
            record: 病历对象

        Returns:
            问题列表
        """
        issues = []
        text = record.text.lower()

        # 常见检查与疾病的关联
        exam_patterns = {
            "心电图": [r"心律失常", r"心肌缺血", r"冠心病", r"心律不齐"],
            "血常规": [r"感染", r"贫血", r"白细胞减少"],
            "胸部.X光": [r"肺炎", r"肺结核", r"肺不张", r"胸腔积液"],
            "CT": [r"肿瘤", r"出血", r"梗死", r"占位"],
        }

        # 检查是否存在诊断但缺乏相应检查
        diagnosis = self._extract_section(text, "诊断")
        if diagnosis:
            for condition in self._extract_conditions(diagnosis):
                for exam, patterns in exam_patterns.items():
                    matched = False
                    for pattern in patterns:
                        if re.search(pattern, diagnosis, re.IGNORECASE):
                            matched = True
                            break
                    if matched and not re.search(exam, text, re.IGNORECASE):
                        # 检查是否有其他相关检查
                        if not self._has_alternative_exam(text, condition):
                            issue = QualityIssue(
                                issue_id=self._generate_issue_id(record.record_id, "exam_1"),
                                type=IssueType.EXAMINATION_ISSUE,
                                severity=IssueSeverity.SUGGESTION,
                                category=IssueCategory.CLINICAL,
                                description=f"诊断'{condition}'通常需要'{exam}'检查，但病历中未见相关记录",
                                suggestion=f"建议完善'{exam}'检查以支持诊断",
                                confidence=0.75,
                                rule_name=self.name,
                            )
                            issues.append(issue)
                            break

        return issues

    def _extract_section(self, text: str, section_name: str) -> str:
        """提取指定 section。

        Args:
            text: 病历文本
            section_name: section 名称

        Returns:
            section 文本
        """
        pattern = rf"{section_name}[:：](.*?)(?=(治疗计[划划]|医嘱|备注|$))"
        match = re.search(pattern, text, re.DOTALL)
        return match.group(1).strip() if match else ""

    def _extract_conditions(self, text: str) -> List[str]:
        """提取诊断条件。

        Args:
            text: 诊断文本

        Returns:
            条件列表
        """
        match = re.search(r"[:：](.+)", text)
        if not match:
            return []

        content = match.group(1)
        # 简化分割
        content = re.sub(r"[，,；;]", "\n", content)
        conditions = [c.strip() for c in content.split("\n") if c.strip() and len(c) > 2]
        return conditions[:10]

    def _has_alternative_exam(self, text: str, condition: str) -> bool:
        """检查是否有替代检查。

        Args:
            text: 全文
            condition: 条件

        Returns:
            是否有替代检查
        """
        # 简化实现：检查是否有"相关检查"等关键词
        patterns = [r"相关检查", r"进一步检查", r"检查"]
        return any(re.search(p, text) for p in patterns)

    def _generate_issue_id(self, record_id: str, suffix: str) -> str:
        """生成问题ID。

        Args:
            record_id: 病历ID
            suffix: 后缀

        Returns:
            问题ID
        """
        content = f"{record_id}:{suffix}"
        hash_val = hash(content) % 10000
        return f"issue-{hash_val:04d}"


class SymptomConsistencyRule(Rule):
    """症状体征一致性规则。

    检测主诉症状与现病史描述是否一致。
    """

    def __init__(self):
        super().__init__(
            name="symptom_consistency",
            description="检测症状体征描述的一致性",
            priority=RulePriority.MEDIUM,
            enabled=True,
        )

    def check(self, record: MedicalRecord) -> List[QualityIssue]:
        """检查症状一致性问题。

        Args:
            record: 病历对象

        Returns:
            问题列表
        """
        issues = []

        # 提取主诉和现病史
        chief_complaint = self._extract_chief_complaint(record.text)
        history = self._extract_history(record.text)

        if not chief_complaint or not history:
            return issues

        # 提取主诉中的主要症状
        cc_symptoms = self._extract_symptoms(chief_complaint)
        hist_symptoms = self._extract_symptoms(history)

        # 检查是否有症状不匹配
        for cc_sym in cc_symptoms:
            if not any(self._similar_symptom(cc_sym, hist_sym) for hist_sym in hist_symptoms):
                issue = QualityIssue(
                    issue_id=self._generate_issue_id(record.record_id, "symptom_1"),
                    type=IssueType.LOGIC_CONFLICT,
                    severity=IssueSeverity.MINOR,
                    category=IssueCategory.CLINICAL,
                    description=f"主诉提及症状'{cc_sym}'，但在现病史中未详细描述",
                    suggestion="请确保主诉症状在现病史中有详细描述",
                    confidence=0.6,
                    rule_name=self.name,
                )
                issues.append(issue)
                break

        return issues

    def _extract_chief_complaint(self, text: str) -> str:
        """提取主诉。

        Args:
            text: 病历文本

        Returns:
            主诉文本
        """
        match = re.search(r"主诉[:：](.*?)(?=(现病史|$))", text, re.DOTALL)
        return match.group(1).strip() if match else ""

    def _extract_history(self, text: str) -> str:
        """提取现病史。

        Args:
            text: 病历文本

        Returns:
            现病史文本
        """
        match = re.search(r"现病史[:：](.*?)(?=(既往史|$))", text, re.DOTALL)
        return match.group(1).strip() if match else ""

    def _extract_symptoms(self, text: str) -> List[str]:
        """提取症状。

        Args:
            text: 文本

        Returns:
            症状列表
        """
        common_symptoms = [
            "疼痛", "发热", "咳嗽", "头痛", "头晕", "恶心", "呕吐",
            "胸闷", "心悸", "气短", "乏力", "食欲减退", "体重下降"
        ]
        found = []
        for sym in common_symptoms:
            if sym in text:
                found.append(sym)
        return found

    def _similar_symptom(self, s1: str, s2: str) -> bool:
        """判断症状是否相似。

        Args:
            s1: 症状1
            s2: 症状2

        Returns:
            是否相似
        """
        return s1 in s2 or s2 in s1

    def _generate_issue_id(self, record_id: str, suffix: str) -> str:
        """生成问题ID。

        Args:
            record_id: 病历ID
            suffix: 后缀

        Returns:
            问题ID
        """
        content = f"{record_id}:{suffix}"
        hash_val = hash(content) % 10000
        return f"issue-{hash_val:04d}"


# =============================================================================
# 注册函数
# =============================================================================


def register_rules(engine) -> None:
    """注册所有临床规则到引擎。

    Args:
        engine: 规则引擎
    """
    engine.register(ExaminationTreatmentRule())
    engine.register(SymptomConsistencyRule())
