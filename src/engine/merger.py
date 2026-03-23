"""质控问题合并模块。

提供质控问题的合并、去重、冲突解决功能：
- IssueMerger: 问题合并器

使用示例：
    ```python
    from src.engine.merger import IssueMerger
    from src.models.schemas import QualityIssue, IssueType, IssueSeverity

    merger = IssueMerger()

    # 合并多个问题列表
    all_issues = list1 + list2 + list3
    merged = merger.merge(all_issues)

    # 或者逐个添加
    for issue in issues:
        merger.add(issue)
    merged = merger.merge()
    ```
"""

import hashlib
import re
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from src.models.schemas import (
    IssueSeverity,
    IssueType,
    QualityIssue,
)


@dataclass
class IssueGroup:
    """问题组，用于分组合并类似问题。

    Attributes:
        key: 组键
        issues: 问题列表
        primary_issue: 主要问题（最高严重程度）
        type: 问题类型
    """

    key: str
    issues: List[QualityIssue] = field(default_factory=list)
    primary_issue: Optional[QualityIssue] = None
    type: IssueType = IssueType.LOGIC_CONFLICT

    def add(self, issue: QualityIssue) -> None:
        """添加问题到组。

        Args:
            issue: 质控问题
        """
        self.issues.append(issue)

        # 更新主要问题（选择最高严重程度）
        if self.primary_issue is None:
            self.primary_issue = issue
            self.type = issue.type
        else:
            if self._is_higher_severity(issue.severity, self.primary_issue.severity):
                self.primary_issue = issue
                self.type = issue.type

    def _is_higher_severity(self, sev1: IssueSeverity, sev2: IssueSeverity) -> bool:
        """判断严重程度是否更高。

        Args:
            sev1: 第一个严重程度
            sev2: 第二个严重程度

        Returns:
            True 如果 sev1 比 sev2 更严重
        """
        severity_order = {
            IssueSeverity.CRITICAL: 0,
            IssueSeverity.MAJOR: 1,
            IssueSeverity.MINOR: 2,
            IssueSeverity.SUGGESTION: 3,
        }
        return severity_order.get(sev1, 99) < severity_order.get(sev2, 99)

    def get_merged_issue(self) -> Optional[QualityIssue]:
        """获取合并后的问题。

        Returns:
            合并后的问题，如果没有问题则返回 None
        """
        if not self.issues:
            return None

        # 使用主要问题的属性
        base = self.primary_issue

        # 收集所有相关文本
        affected_texts = [i.affected_text for i in self.issues if i.affected_text]
        affected_text = (
            "; ".join(dict.fromkeys(affected_texts)) if affected_texts else base.affected_text
        )

        # 收集所有描述（去重）
        descriptions = [i.description for i in self.issues if i.description]
        unique_descriptions = list(dict.fromkeys(descriptions))
        description = (
            "; ".join(unique_descriptions[:3]) if unique_descriptions else base.description
        )

        # 收集所有建议
        suggestions = [i.suggestion for i in self.issues if i.suggestion]
        unique_suggestions = list(dict.fromkeys(suggestions))
        suggestion = "; ".join(unique_suggestions[:2]) if unique_suggestions else base.suggestion

        # 计算平均置信度
        confidences = [i.confidence for i in self.issues]
        confidence = sum(confidences) / len(confidences) if confidences else base.confidence

        return QualityIssue(
            issue_id=self._generate_merged_id(self.key, self.issues),
            type=self.type,
            severity=base.severity,
            category=base.category,
            description=description[:500],
            suggestion=suggestion[:500],
            confidence=min(1.0, confidence + 0.1),  # 稍微提升合并后置信度
            affected_text=affected_text,
            start_position=self._get_common_position(),
            end_position=self._get_common_position() + 50 if self._get_common_position() else None,
            rule_name="merged",
            llm_explanation=f"合并了 {len(self.issues)} 个类似问题",
            metadata={
                "merged_from": [i.issue_id for i in self.issues],
                "original_confidence": sum(confidences) / len(confidences) if confidences else 0,
            },
        )

    def _generate_merged_id(self, key: str, issues: List[QualityIssue]) -> str:
        """生成合并后的问题 ID。

        Args:
            key: 组键
            issues: 问题列表

        Returns:
            问题ID
        """
        content = f"merged:{key}:{len(issues)}"
        hash_val = hashlib.md5(content.encode()).hexdigest()[:8]
        return f"merged-{hash_val}"

    def _get_common_position(self) -> Optional[int]:
        """获取共同位置。

        Returns:
            最常见位置，如果没有则返回 None
        """
        if not self.issues:
            return None

        positions = [i.start_position for i in self.issues if i.start_position is not None]
        if not positions:
            return None

        # 返回第一个位置
        return positions[0]


class IssueMerger:
    """质控问题合并器。

    提供问题的合并、去重、冲突解决功能。

    使用示例：
        ```python
        merger = IssueMerger()

        # 添加多个问题
        merger.add(issue1)
        merger.add(issue2)

        # 合并
        merged = merger.merge()
        ```
    """

    def __init__(self):
        """初始化合并器。"""
        self._groups: Dict[str, IssueGroup] = {}
        self._all_issues: List[QualityIssue] = []

    def add(self, issue: QualityIssue) -> "IssueMerger":
        """添加问题。

        Args:
            issue: 质控问题

        Returns:
            self 用于链式调用
        """
        self._all_issues.append(issue)
        return self

    def add_batch(self, issues: List[QualityIssue]) -> "IssueMerger":
        """批量添加问题。

        Args:
            issues: 质控问题列表

        Returns:
            self 用于链式调用
        """
        self._all_issues.extend(issues)
        return self

    def merge(self, issues: Optional[List[QualityIssue]] = None) -> List[QualityIssue]:
        """合并问题。

        Args:
            issues: 问题列表，None 则使用已添加的问题

        Returns:
            合并后的问题列表
        """
        if issues is None:
            issues = self._all_issues

        if not issues:
            return []

        # 1. 按位置分组
        position_groups = self._group_by_position(issues)

        # 2. 按内容分组
        content_groups = self._group_by_content(issues)

        # 3. 按规则分组
        rule_groups = self._group_by_rule(issues)

        # 4. 合并所有组
        all_groups = {}

        # 添加位置组
        for key, group in position_groups.items():
            if key not in all_groups:
                all_groups[key] = group
            else:
                all_groups[key].issues.extend(group.issues)

        # 添加内容组
        for key, group in content_groups.items():
            if key not in all_groups:
                all_groups[key] = group
            else:
                all_groups[key].issues.extend(group.issues)

        # 添加规则组
        for key, group in rule_groups.items():
            if key not in all_groups:
                all_groups[key] = group
            else:
                all_groups[key].issues.extend(group.issues)

        # 5. 生成合并后的问题
        merged_issues = []
        for _, group in all_groups.items():
            merged = group.get_merged_issue()
            if merged:
                merged_issues.append(merged)

        return merged_issues

    def _group_by_position(self, issues: List[QualityIssue]) -> Dict[str, IssueGroup]:
        """按文本位置分组。

        Args:
            issues: 问题列表

        Returns:
            问题组字典
        """
        groups: Dict[str, IssueGroup] = {}

        for issue in issues:
            # 生成组键
            key = self._generate_position_key(issue)

            if key not in groups:
                groups[key] = IssueGroup(
                    key=key,
                    primary_issue=None,
                    type=issue.type,
                )

            groups[key].add(issue)

        return groups

    def _generate_position_key(self, issue: QualityIssue) -> str:
        """生成位置组键。

        Args:
            issue: 质控问题

        Returns:
            组键
        """
        if issue.start_position is not None:
            # 使用位置近似值（四舍五入到 10 个字符）
            pos = (issue.start_position // 10) * 10
            return f"pos:{pos}"

        # 没有位置信息，使用首字母
        text = issue.description[:10].lower() if issue.description else ""
        return f"desc:{hash(text) % 10000}"

    def _group_by_content(self, issues: List[QualityIssue]) -> Dict[str, IssueGroup]:
        """按内容分组。

        Args:
            issues: 问题列表

        Returns:
            问题组字典
        """
        groups: Dict[str, IssueGroup] = {}

        for issue in issues:
            # 生成组键
            key = self._generate_content_key(issue)

            if key not in groups:
                groups[key] = IssueGroup(
                    key=key,
                    primary_issue=None,
                    type=issue.type,
                )

            groups[key].add(issue)

        return groups

    def _generate_content_key(self, issue: QualityIssue) -> str:
        """生成内容组键。

        Args:
            issue: 质控问题

        Returns:
            组键
        """
        # 提取问题类型关键词
        type_keywords = {
            IssueType.TIME_INCONSISTENCY: "time",
            IssueType.MISSING_FIELD: "missing",
            IssueType.LOGIC_CONFLICT: "logic",
            IssueType.REFERENTIAL_INTEGRITY: "consistent",
            IssueType.FORMAT_ISSUE: "format",
        }

        keyword = type_keywords.get(issue.type, "unknown")

        # 简化：按类型分组
        return f"type:{issue.type.value}:{keyword}"

    def _group_by_rule(self, issues: List[QualityIssue]) -> Dict[str, IssueGroup]:
        """按触发规则分组。

        Args:
            issues: 问题列表

        Returns:
            问题组字典
        """
        groups: Dict[str, IssueGroup] = {}

        for issue in issues:
            # 使用规则名称作为组键
            rule_name = issue.rule_name or "unknown"

            key = f"rule:{rule_name}"

            if key not in groups:
                groups[key] = IssueGroup(
                    key=key,
                    primary_issue=None,
                    type=issue.type,
                )

            groups[key].add(issue)

        return groups

    def find_conflicts(self, issues: List[QualityIssue]) -> List[Tuple[QualityIssue, QualityIssue]]:
        """查找冲突的问题。

        Args:
            issues: 问题列表

        Returns:
            冲突问题对列表
        """
        conflicts = []

        # 按类型分组
        by_type: Dict[str, List[QualityIssue]] = defaultdict(list)
        for issue in issues:
            by_type[issue.type.value].append(issue)

        # 检查同一类型内的冲突
        for type_issues in by_type.values():
            for i, issue1 in enumerate(type_issues):
                for issue2 in type_issues[i + 1 :]:
                    if self._are_conflicting(issue1, issue2):
                        conflicts.append((issue1, issue2))

        return conflicts

    def _are_conflicting(self, issue1: QualityIssue, issue2: QualityIssue) -> bool:
        """判断两个问题是否冲突。

        Args:
            issue1: 第一个问题
            issue2: 第二个问题

        Returns:
            True 如果两个问题冲突
        """
        # 同一位置的不同严重程度问题视为冲突
        if issue1.start_position and issue2.start_position:
            if abs(issue1.start_position - issue2.start_position) < 10:
                # 相同类型的不同问题
                return issue1.issue_id != issue2.issue_id

        # 相似描述的不同建议
        if issue1.description and issue2.description:
            if self._similarity(issue1.description, issue2.description) > 0.8:
                return issue1.issue_id != issue2.issue_id

        return False

    def _similarity(self, text1: str, text2: str) -> float:
        """计算文本相似度。

        Args:
            text1: 第一个文本
            text2: 第二个文本

        Returns:
            相似度（0-1）
        """
        # 简化：基于共享词的比例
        words1 = set(self._normalize_text(text1).split())
        words2 = set(self._normalize_text(text2).split())

        if not words1 or not words2:
            return 0.0

        intersection = words1 & words2
        union = words1 | words2

        return len(intersection) / len(union) if union else 0.0

    def _normalize_text(self, text: str) -> str:
        """标准化文本。

        Args:
            text: 原始文本

        Returns:
            标准化后的文本
        """
        # 转小写、移除标点、合并空格
        text = text.lower()
        text = re.sub(r"[^\w\s]", " ", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    def clear(self) -> None:
        """清空所有问题。"""
        self._groups.clear()
        self._all_issues.clear()

    @property
    def issue_count(self) -> int:
        """当前问题数量。"""
        return len(self._all_issues)

    @property
    def group_count(self) -> int:
        """当前组数量。"""
        return len(self._groups)
