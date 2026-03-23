"""通用规则模块。

提供基础的质控规则实现：
- TimeInconsistencyRule: 时间不一致规则
- MissingFieldRule: 必填字段缺失规则
- LogicConflictRule: 逻辑冲突规则
- ReferentialIntegrityRule: 前后文一致规则
"""

import re
from typing import List, Optional, Tuple
from src.core.rule_engine import Rule, RulePriority, RuleResult
from src.models.schemas import (
    MedicalRecord,
    QualityIssue,
    IssueType,
    IssueSeverity,
    IssueCategory,
)


class TimeInconsistencyRule(Rule):
    """时间不一致规则。

    检测病历中不同部分的时间描述是否存在矛盾。
    例如：主诉提及症状持续3天，但现病史描述为1周前。
    """

    def __init__(self):
        super().__init__(
            name="time_inconsistency",
            description="检测病历中时间描述的不一致",
            priority=RulePriority.HIGH,
            enabled=True,
        )

    def check(self, record: MedicalRecord) -> List[QualityIssue]:
        """检查时间不一致问题。

        Args:
            record: 病历对象

        Returns:
            问题列表
        """
        issues = []
        text = record.text

        # 时间表达式模式
        time_patterns = [
            # 持续时间：X天、X周、X月、X年
            (r"持续[了]?(\d+)[天周月年]", "持续时间"),
            (r"(\d+)[天周月年][了]?前", "前"),
            # 具体日期：YYYY年MM月DD日
            (r"(\d{4})年(\d{1,2})月(\d{1,2})日", "日期"),
            # 约定时间：约X天前、大约X天前
            (r"约[莫]?(\d+)[天周月年]", "约数"),
        ]

        # 提取各部分时间描述
        sections = self._split_sections(text)

        for section_name, section_text in sections.items():
            for pattern, pattern_type in time_patterns:
                matches = re.finditer(pattern, section_text, re.IGNORECASE)
                for match in matches:
                    time_value = match.group(1)
                    position = match.start()

                    # 简化检测：标记可能存在时间描述
                    issue = QualityIssue(
                        issue_id=self._generate_issue_id(record.record_id, section_name, position),
                        type=IssueType.TIME_INCONSISTENCY,
                        severity=IssueSeverity.MINOR,
                        category=IssueCategory.DOCUMENTATION,
                        description=f"{section_name}中发现时间描述：'{match.group()}' ({pattern_type})",
                        suggestion="请确认时间描述是否准确，与其他部分保持一致",
                        confidence=0.7,
                        affected_text=match.group(),
                        start_position=position,
                        end_position=position + len(match.group()),
                        rule_name=self.name,
                    )
                    issues.append(issue)

        return issues

    def _split_sections(self, text: str) -> dict:
        """分割病历文本为常见.section。

        Args:
            text: 病历文本

        Returns:
            section 字典
        """
        sections = {}
        section_patterns = [
            ("主诉", r"(主诉[：:]).*?(?=(现病史|既往史|体格检查|辅助检查|诊断|治疗计[划划]))"),
            ("现病史", r"(现病史[：:]).*?(?=(既往史|体格检查|辅助检查|诊断|治疗计[划划]))"),
            ("既往史", r"(既往史[：:]).*?(?=(体格检查|辅助检查|诊断|治疗计[划划]))"),
            ("体格检查", r"(体格检查[：:]).*?(?=(辅助检查|诊断|治疗计[划划]))"),
            ("辅助检查", r"(辅助检查[：:]).*?(?=(诊断|治疗计[划划]))"),
            ("诊断", r"(诊断[：:]).*?(?=(治疗计[划划]))"),
        ]

        for section_name, pattern in section_patterns:
            match = re.search(pattern, text, re.DOTALL)
            if match:
                sections[section_name] = match.group()

        # 如果没匹配到，按常见分隔符分割
        if not sections:
            section_markers = ["主诉：", "主诉:", "现病史：", "现病史:", "既往史：", "既往史:"]
            last_end = 0
            for marker in section_markers:
                idx = text.find(marker)
                if idx >= 0:
                    if last_end < idx:
                        sections["其他"] = text[last_end:idx]
                    last_end = idx

        return sections

    def _generate_issue_id(self, record_id: str, section: str, position: int) -> str:
        """生成问题ID。

        Args:
            record_id: 病历ID
            section: section 名称
            position: 位置

        Returns:
            问题ID
        """
        content = f"{record_id}:{section}:{position}"
        hash_val = hash(content) % 10000
        return f"issue-{hash_val:04d}"


class MissingFieldRule(Rule):
    """必填字段缺失规则。

    检测病历中常见的必填项是否缺失。
    例如：主诉、现病史、体格检查、诊断等核心部分。
    """

    def __init__(self):
        super().__init__(
            name="missing_field",
            description="检测病历必填字段是否缺失",
            priority=RulePriority.CRITICAL,
            enabled=True,
        )

    def check(self, record: MedicalRecord) -> List[QualityIssue]:
        """检查必填字段缺失问题。

        Args:
            record: 病历对象

        Returns:
            问题列表
        """
        issues = []
        text = record.text

        # 必填字段检查列表
        required_fields = [
            ("主诉", r"主诉[:：]"),
            ("现病史", r"现病史[:：]"),
            ("体格检查", r"体格检查[:：]|T[:：]\s*\d+\.\d+\s*P[:：]"),
            ("诊断", r"诊断[:：]"),
        ]

        for field_name, pattern in required_fields:
            if not re.search(pattern, text, re.IGNORECASE):
                issue = QualityIssue(
                    issue_id=self._generate_issue_id(record.record_id, field_name),
                    type=IssueType.MISSING_FIELD,
                    severity=IssueSeverity.MAJOR,
                    category=IssueCategory.DOCUMENTATION,
                    description=f"病历缺少必填字段：{field_name}",
                    suggestion=f"请补充完整的{field_name}内容",
                    confidence=0.95,
                    rule_name=self.name,
                )
                issues.append(issue)

        # 检查诊断是否为空诊断（仅有"诊断："但无具体内容）
        diag_match = re.search(r"诊断[:：]\s*$", text, re.MULTILINE)
        if diag_match:
            issue = QualityIssue(
                issue_id=self._generate_issue_id(record.record_id, "诊断_empty"),
                type=IssueType.MISSING_FIELD,
                severity=IssueSeverity.MAJOR,
                category=IssueCategory.DOCUMENTATION,
                description="诊断字段为空或仅包含标题",
                suggestion="请填写明确的诊断结论",
                confidence=0.9,
                rule_name=self.name,
            )
            issues.append(issue)

        return issues

    def _generate_issue_id(self, record_id: str, field: str) -> str:
        """生成问题ID。

        Args:
            record_id: 病历ID
            field: 字段名称

        Returns:
            问题ID
        """
        content = f"{record_id}:{field}"
        hash_val = hash(content) % 10000
        return f"issue-{hash_val:04d}"


class LogicConflictRule(Rule):
    """逻辑冲突规则。

    检测病历中内容是否存在逻辑矛盾。
    例如：诊断为高血压，但治疗计划中未提及降压药物。
    """

    def __init__(self):
        super().__init__(
            name="logic_conflict",
            description="检测病历内容的逻辑冲突",
            priority=RulePriority.HIGH,
            enabled=True,
        )

    def check(self, record: MedicalRecord) -> List[QualityIssue]:
        """检查逻辑冲突问题。

        Args:
            record: 病历对象

        Returns:
            问题列表
        """
        issues = []
        text = record.text.lower()

        # 常见逻辑冲突模式
        conflict_patterns = [
            # 主诉与现病史时间冲突提示
            (r"主诉.*?持续(\d+)天.*?现病史.*?(\d+)天?前",
             "主诉与现病史时间描述可能存在冲突"),
            # 过敏史冲突
            (r"无过敏史.*?青霉素",
             "提及无青霉素过敏，但未明确说明或其他药物过敏史"),
            # 既往史与当前病情冲突
            (r"既往体健.*?高血压|糖尿病",
             "既往史描述为'体健'，但当前病情涉及慢性疾病"),
        ]

        for pattern, description in conflict_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                issue = QualityIssue(
                    issue_id=self._generate_issue_id(record.record_id, "logic_1"),
                    type=IssueType.LOGIC_CONFLICT,
                    severity=IssueSeverity.MINOR,
                    category=IssueCategory.CLINICAL,
                    description=description,
                    suggestion="请确认病历内容逻辑是否正确",
                    confidence=0.65,
                    rule_name=self.name,
                )
                issues.append(issue)

        # 检查年纪与病情的合理性
        age_match = re.search(r"年龄[:：]?\s*(\d+)", text)
        if age_match:
            age = int(age_match.group(1))
            # 老年患者提示
            if age >= 60:
                common_old_patterns = [
                    (r"高血压", "高血压"),
                    (r"糖尿病", "糖尿病"),
                    (r"冠心病", "冠心病"),
                    (r"脑卒中", "脑卒中"),
                ]
                found_conditions = []
                for pattern, condition in common_old_patterns:
                    if re.search(pattern, text):
                        found_conditions.append(condition)

                if found_conditions:
                    # 老年患者有常见慢性病是合理的，不告警
                    pass

        return issues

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


class ReferentialIntegrityRule(Rule):
    """前后文一致规则。

    检测病历中相同术语或信息前后是否一致。
    """

    def __init__(self):
        super().__init__(
            name="referential_integrity",
            description="检测病历前后文的一致性",
            priority=RulePriority.MEDIUM,
            enabled=True,
        )

    def check(self, record: MedicalRecord) -> List[QualityIssue]:
        """检查前后文一致性问题。

        Args:
            record: 病历对象

        Returns:
            问题列表
        """
        issues = []
        text = record.text

        # 检查性别前后是否一致
        sex_patterns = [
            (r"男", "男"),
            (r"女", "女"),
        ]
        sex_mentions = []
        for pattern, sex in sex_patterns:
            matches = re.finditer(pattern, text)
            for match in matches:
                sex_mentions.append((sex, match.start()))

        if len(sex_mentions) > 1:
            # 检查主要位置（如患者信息部分）是否一致
            first_sex = sex_mentions[0][0] if sex_mentions else None
            if first_sex:
                # 简化：不告警，仅作为参考
                pass

        # 检查症状描述一致性
        symptom_words = ["疼痛", "发热", "咳嗽", "头痛", "头晕", "恶心", "呕吐"]
        symptom_positions = []
        for word in symptom_words:
            matches = re.finditer(re.escape(word), text)
            for match in matches:
                symptom_positions.append((word, match.start()))

        # 检查诊断术语一致性
        diagnosis_section = self._extract_section(text, "诊断")
        if diagnosis_section:
            conditions = self._extract_conditions(diagnosis_section)
            for condition in conditions:
                # 检查条件是否在其他部分有不同表述
                if not self._find_consistent_term(text, condition):
                    issue = QualityIssue(
                        issue_id=self._generate_issue_id(record.record_id, "ref_1"),
                        type=IssueType.REFERENTIAL_INTEGRITY,
                        severity=IssueSeverity.SUGGESTION,
                        category=IssueCategory.CLINICAL,
                        description=f"诊断'{condition}'在病历中可能有不同表述",
                        suggestion="请确认诊断术语在全文中保持一致",
                        confidence=0.7,
                        rule_name=self.name,
                    )
                    issues.append(issue)
                    break  # 只报告一个

        return issues

    def _extract_section(self, text: str, section_name: str) -> str:
        """提取指定 section。

        Args:
            text: 病历文本
            section_name: section 名称

        Returns:
            section 文本
        """
        pattern = rf"{section_name}[:：](.*?)(?={'|'.join(['主诉', '现病史', '既往史', '体格检查', '辅助检查', '治疗计[划划]', '备注'])}|$)"
        match = re.search(pattern, text, re.DOTALL)
        return match.group(1).strip() if match else ""

    def _extract_conditions(self, text: str) -> List[str]:
        """提取诊断条件。

        Args:
            text: 诊断文本

        Returns:
            条件列表
        """
        # 简化：按常见分隔符分割
        patterns = [r"[，,；;；]", r"\s+"]

        # 提取冒号后的内容
        match = re.search(r"[:：](.+)", text)
        if not match:
            return []

        content = match.group(1)
        for pattern in patterns:
            content = re.sub(pattern, "\n", content)

        conditions = [c.strip() for c in content.split("\n") if c.strip() and len(c) > 2]
        return conditions[:10]  # 限制返回数量

    def _find_consistent_term(self, text: str, term: str) -> bool:
        """查找术语的一致性。

        Args:
            text: 全文
            term: 术语

        Returns:
            是否找到一致表述
        """
        # 简化实现
        return term in text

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
    """注册所有通用规则到引擎。

    Args:
        engine: 规则引擎
    """
    engine.register(TimeInconsistencyRule())
    engine.register(MissingFieldRule())
    engine.register(LogicConflictRule())
    engine.register(ReferentialIntegrityRule())
