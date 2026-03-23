"""文书规则模块。

提供文书书写相关的质控规则：
- 签名规则
- 时间格式规则
- 格式规范规则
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


class SignatureRule(Rule):
    """签名规则。

    检测病历中必要的签名是否齐全。
    """

    def __init__(self):
        super().__init__(
            name="signature_check",
            description="检查病历签名是否齐全",
            priority=RulePriority.CRITICAL,
            enabled=True,
        )

    def check(self, record: MedicalRecord) -> List[QualityIssue]:
        """检查签名问题。

        Args:
            record: 病历对象

        Returns:
            问题列表
        """
        issues = []
        text = record.text

        # 常见签名标识
        signature_indicators = [
            (r"医师签名[:：]", "医师签名"),
            (r"主治医师[:：]", "主治医师"),
            (r"主任医师[:：]", "主任医师"),
            (r"记录日期[:：]", "记录日期"),
            (r"修改时间[:：]", "修改时间"),
        ]

        for pattern, signature_type in signature_indicators:
            if not re.search(pattern, text, re.IGNORECASE):
                # 不是所有病历都需要所有签名，仅作为提示
                pass

        # 检查是否有电子签名标记（如果是电子病历）
        if re.search(r"电子病历", text, re.IGNORECASE):
            if not re.search(r"电子签名", text):
                issue = QualityIssue(
                    issue_id=self._generate_issue_id(record.record_id, "sig_electronic"),
                    type=IssueType.SIGNATURE_ISSUE,
                    severity=IssueSeverity.MAJOR,
                    category=IssueCategory.DOCUMENTATION,
                    description="电子病历缺少电子签名",
                    suggestion="请确保电子病历有合法的电子签名",
                    confidence=0.9,
                    rule_name=self.name,
                )
                issues.append(issue)

        # 检查最后修改时间
        if not re.search(r"(最后)?修改[时间期][:：]", text):
            issue = QualityIssue(
                issue_id=self._generate_issue_id(record.record_id, "sig_modified"),
                type=IssueType.SIGNATURE_ISSUE,
                severity=IssueSeverity.MINOR,
                category=IssueCategory.DOCUMENTATION,
                description="病历缺少修改时间记录",
                suggestion="建议记录最后修改时间",
                confidence=0.8,
                rule_name=self.name,
            )
            issues.append(issue)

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


class TimeFormatRule(Rule):
    """时间格式规则。

    检测病历中时间的书写格式是否规范。
    """

    def __init__(self):
        super().__init__(
            name="time_format_check",
            description="检查病历时间格式的规范性",
            priority=RulePriority.LOW,
            enabled=True,
        )

    def check(self, record: MedicalRecord) -> List[QualityIssue]:
        """检查时间格式问题。

        Args:
            record: 病历对象

        Returns:
            问题列表
        """
        issues = []
        text = record.text

        # 常见时间格式
        valid_patterns = [
            r"\d{4}年\d{1,2}月\d{1,2}日",  # 2024年1月1日
            r"\d{4}-\d{1,2}-\d{1,2}",       # 2024-01-01
            r"\d{4}/\d{1,2}/\d{1,2}",       # 2024/01/01
            r"\d{1,2}:\d{1,2}",             # 12:30
        ]

        # 检查不规范的时间格式
        invalid_patterns = [
            (r"\d{2}年\d{1,2}月\d{1,2}日", "两位年份"),
            (r"\d{4}년\d{1,2}월\d{1,2}일", "韩文年月日"),
        ]

        for pattern, desc in invalid_patterns:
            matches = re.finditer(pattern, text)
            for match in matches:
                issue = QualityIssue(
                    issue_id=self._generate_issue_id(record.record_id, "time_format_1"),
                    type=IssueType.FORMAT_ISSUE,
                    severity=IssueSeverity.SUGGESTION,
                    category=IssueCategory.DOCUMENTATION,
                    description=f"发现不规范的时间格式（{desc}）：'{match.group()}'",
                    suggestion="建议使用标准时间格式：YYYY年MM月DD日 或 YYYY-MM-DD",
                    confidence=0.85,
                    affected_text=match.group(),
                    start_position=match.start(),
                    end_position=match.end(),
                    rule_name=self.name,
                )
                issues.append(issue)
                break  # 只报告一个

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


class FormatRule(Rule):
    """格式规范规则。

    检测病历的基本格式是否符合要求。
    """

    def __init__(self):
        super().__init__(
            name="format_check",
            description="检查病历格式的规范性",
            priority=RulePriority.LOW,
            enabled=True,
        )

    def check(self, record: MedicalRecord) -> List[QualityIssue]:
        """检查格式问题。

        Args:
            record: 病历对象

        Returns:
            问题列表
        """
        issues = []
        text = record.text

        # 检查段落空行
        lines = text.split("\n")
        if len(lines) < 5:
            issue = QualityIssue(
                issue_id=self._generate_issue_id(record.record_id, "format_short"),
                type=IssueType.FORMAT_ISSUE,
                severity=IssueSeverity.SUGGESTION,
                category=IssueCategory.DOCUMENTATION,
                description="病历文本过短，可能内容不完整",
                suggestion="请检查病历内容是否完整",
                confidence=0.7,
                rule_name=self.name,
            )
            issues.append(issue)

        # 检查标题格式
        title_patterns = [
            (r"^主诉[:：]", "主诉"),
            (r"^现病史[:：]", "现病史"),
            (r"^既往史[:：]", "既往史"),
            (r"^体格检查[:：]", "体格检查"),
            (r"^辅助检查[:：]", "辅助检查"),
            (r"^诊断[:：]", "诊断"),
        ]

        for pattern, title in title_patterns:
            if not re.match(pattern, text, re.MULTILINE):
                # 仅作为提示
                pass

        # 检查是否有过长的连续行（可能是格式问题）
        max_line_length = 200
        long_lines = [line for line in lines if len(line) > max_line_length]
        if len(long_lines) > 3:
            issue = QualityIssue(
                issue_id=self._generate_issue_id(record.record_id, "format_longline"),
                type=IssueType.FORMAT_ISSUE,
                severity=IssueSeverity.SUGGESTION,
                category=IssueCategory.DOCUMENTATION,
                description=f"发现 {len(long_lines)} 行超过 {max_line_length} 字符，可能导致阅读困难",
                suggestion="建议适当换行，保持每行在合理长度",
                confidence=0.6,
                rule_name=self.name,
            )
            issues.append(issue)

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


# =============================================================================
# 注册函数
# =============================================================================


def register_rules(engine) -> None:
    """注册所有文书规则到引擎。

    Args:
        engine: 规则引擎
    """
    engine.register(SignatureRule())
    engine.register(TimeFormatRule())
    engine.register(FormatRule())
