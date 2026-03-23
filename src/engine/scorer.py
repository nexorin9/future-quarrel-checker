"""质控问题置信度评分模块。

提供质控问题的置信度计算和评分功能：
- IssueScorer: 问题评分器

使用示例：
    ```python
    from src.engine.scorer import IssueScorer

    scorer = IssueScorer()

    # 重新计算问题置信度
    scored_issues = [scorer.score(issue) for issue in issues]

    # 批量评分
    scorer.score_batch(issues)

    # 计算问题组评分
    group_score = scorer.calculate_group_score(issues)
    ```
"""

import re
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List

from src.models.schemas import (
    IssueSeverity,
    QualityIssue,
)


class ConfidenceSource(Enum):
    """置信度来源枚举。

    - RULE_BASED: 基于规则
    - LLM_BASED: 基于 LLM
    - LLM_FORCE: LLM 强制建议
    - MIXED: 混合来源
    """

    RULE_BASED = "rule_based"
    LLM_BASED = "llm_based"
    LLM_FORCE = "llm_force"
    MIXED = "mixed"


@dataclass
class ScoreResult:
    """问题评分结果。

    Attributes:
        issue: 原始问题
        original_confidence: 原始置信度
        adjusted_confidence: 调整后置信度
        confidence_source: 置信度来源
        factors: 评分因素
    """

    issue: QualityIssue
    original_confidence: float
    adjusted_confidence: float
    confidence_source: ConfidenceSource
    factors: Dict[str, Any]


class IssueScorer:
    """问题评分器。

    对质控问题进行多维度评分，计算置信度调整因子。

    评分维度：
    - 规则类型：_critical 规则更可信
    - 严重程度：critical 问题更可信
    - 描述质量：描述完整的问题更可信
    - 匹配位置：有明确位置的问题更可信
    - LLM 置信度：LLM 输出的原始置信度
    """

    def __init__(
        self,
        base_rule_weight: float = 0.3,
        severity_weight: float = 0.2,
        text_quality_weight: float = 0.2,
        position_weight: float = 0.15,
        llm_confidence_weight: float = 0.15,
    ):
        """
        Args:
            base_rule_weight: 基础规则权重
            severity_weight: 严重程度权重
            text_quality_weight: 文本质量权重
            position_weight: 位置权重
            llm_confidence_weight: LLM 置信度权重
        """
        self.base_rule_weight = base_rule_weight
        self.severity_weight = severity_weight
        self.text_quality_weight = text_quality_weight
        self.position_weight = position_weight
        self.llm_confidence_weight = llm_confidence_weight

        # 规则优先级对应的置信度因子
        self.rule_confidence_factors = {
            "time_inconsistency": 0.9,
            "missing_field": 0.95,
            "logic_conflict": 0.75,
            "referential_integrity": 0.7,
            "format_issue": 0.65,
            "signature_issue": 0.8,
            "diagnosis_issue": 0.75,
            "examination_issue": 0.7,
            "treatment_issue": 0.7,
        }

        # 严重程度对应的置信度因子
        self.severity_confidence_factors = {
            IssueSeverity.CRITICAL: 1.0,
            IssueSeverity.MAJOR: 0.95,
            IssueSeverity.MINOR: 0.85,
            IssueSeverity.SUGGESTION: 0.7,
        }

        # 元数据中的置信度来源标记
        self.confidence_source_mapping = {
            "rule": ConfidenceSource.RULE_BASED,
            "llm": ConfidenceSource.LLM_BASED,
            "llm-force": ConfidenceSource.LLM_FORCE,
            "merged": ConfidenceSource.MIXED,
        }

    def score(self, issue: QualityIssue) -> ScoreResult:
        """评分单个问题。

        Args:
            issue: 质控问题

        Returns:
            评分结果
        """
        # 获取基础置信度
        original_confidence = issue.confidence

        # 计算各维度得分
        rule_score = self._score_rule(issue)
        severity_score = self._score_severity(issue)
        text_score = self._score_text_quality(issue)
        position_score = self._score_position(issue)
        llm_score = self._score_llm_confidence(issue)

        # 加权组合
        adjusted_confidence = (
            rule_score * self.base_rule_weight
            + severity_score * self.severity_weight
            + text_score * self.text_quality_weight
            + position_score * self.position_weight
            + llm_score * self.llm_confidence_weight
        )

        # 计算置信度来源
        confidence_source = self._determine_confidence_source(issue)

        # 计算评分因素
        factors = {
            "rule_score": rule_score,
            "severity_score": severity_score,
            "text_score": text_score,
            "position_score": position_score,
            "llm_score": llm_score,
            "original_confidence": original_confidence,
        }

        return ScoreResult(
            issue=issue,
            original_confidence=original_confidence,
            adjusted_confidence=min(1.0, max(0.0, adjusted_confidence)),
            confidence_source=confidence_source,
            factors=factors,
        )

    def score_batch(self, issues: List[QualityIssue]) -> List[ScoreResult]:
        """批量评分。

        Args:
            issues: 质控问题列表

        Returns:
            评分结果列表
        """
        return [self.score(issue) for issue in issues]

    def calculate_group_score(self, issues: List[QualityIssue]) -> float:
        """计算问题组评分。

        Args:
            issues: 问题列表

        Returns:
            组评分（0-1）
        """
        if not issues:
            return 0.0

        scores = [self.score(issue).adjusted_confidence for issue in issues]
        return sum(scores) / len(scores)

    def get_high_confidence_issues(
        self, issues: List[QualityIssue], threshold: float = 0.8
    ) -> List[QualityIssue]:
        """获取高置信度问题。

        Args:
            issues: 问题列表
            threshold: 置信度阈值

        Returns:
            高置信度问题列表
        """
        return [issue for issue in issues if self.score(issue).adjusted_confidence >= threshold]

    def _score_rule(self, issue: QualityIssue) -> float:
        """评分规则类型。

        Args:
            issue: 质控问题

        Returns:
            规则得分（0-1）
        """
        rule_name = issue.rule_name or ""
        return self.rule_confidence_factors.get(rule_name, 0.6)

    def _score_severity(self, issue: QualityIssue) -> float:
        """评分严重程度。

        Args:
            issue: 质控问题

        Returns:
            严重程度得分（0-1）
        """
        return self.severity_confidence_factors.get(issue.severity, 0.6)

    def _score_text_quality(self, issue: QualityIssue) -> float:
        """评分文本质量。

        Args:
            issue: 质控问题

        Returns:
            文本质量得分（0-1）
        """
        description = issue.description or ""
        suggestion = issue.suggestion or ""

        score = 0.5  # 基础分

        # 描述长度加分
        if len(description) >= 20:
            score += 0.1
        if len(description) >= 50:
            score += 0.1
        if len(description) >= 100:
            score += 0.05

        # 包含关键词加分
        important_keywords = ["必须", "应该", "建议", "危险", "错误", "缺失"]
        if any(kw in description for kw in important_keywords):
            score += 0.1

        # 包含具体信息加分
        if self._has_specific_info(description):
            score += 0.1

        # 建议质量加分
        if len(suggestion) >= 10 and "请" in suggestion:
            score += 0.05

        return min(1.0, score)

    def _has_specific_info(self, text: str) -> bool:
        """检查是否包含具体信息。

        Args:
            text: 文本

        Returns:
            True 如果包含具体信息
        """
        # 检查是否包含具体的时间、数字、位置等
        patterns = [
            r"\d+天",  # 时间
            r"\d+周",  # 时间
            r"\d+月",  # 时间
            r"第\d+段",  # 位置
            r"[\u4e00-\u9fa5]{2,}与[\u4e00-\u9fa5]{2,}",  # 对比
        ]

        return any(re.search(p, text) for p in patterns)

    def _score_position(self, issue: QualityIssue) -> float:
        """评分位置信息。

        Args:
            issue: 质控问题

        Returns:
            位置得分（0-1）
        """
        if issue.start_position is not None and issue.affected_text:
            return 1.0  # 有明确位置信息
        elif issue.start_position is not None:
            return 0.7  # 有位置但无文本
        elif issue.affected_text:
            return 0.5  # 有文本但无位置
        else:
            return 0.3  # 无位置信息

    def _score_llm_confidence(self, issue: QualityIssue) -> float:
        """评分 LLM 置信度。

        Args:
            issue: 质控问题

        Returns:
            LLM 置信度得分（0-1）
        """
        # 从 metadata 获取 LLM 置信度
        if issue.metadata:
            llm_conf = issue.metadata.get("llm_original_confidence")
            if llm_conf is not None:
                return float(llm_conf)

        # 从 llm_explanation 获取信任度标记
        explanation = issue.llm_explanation or ""
        if "高置信度" in explanation:
            return 0.9
        if "中等置信度" in explanation:
            return 0.7
        if "低置信度" in explanation:
            return 0.5

        # 默认使用问题原始置信度
        return issue.confidence

    def _determine_confidence_source(self, issue: QualityIssue) -> ConfidenceSource:
        """确定置信度来源。

        Args:
            issue: 质控问题

        Returns:
            置信度来源
        """
        # 从 rule_name 推断
        if issue.rule_name is None or issue.rule_name == "merged":
            return ConfidenceSource.MIXED

        if issue.rule_name == "llm":
            return ConfidenceSource.LLM_BASED

        if "llm" in (issue.rule_name or ""):
            return ConfidenceSource.LLM_FORCE

        return ConfidenceSource.RULE_BASED

    def adjust_confidence(
        self,
        issue: QualityIssue,
        adjustment: float,
        max_adjustment: float = 0.2,
    ) -> QualityIssue:
        """调整问题置信度。

        Args:
            issue: 质控问题
            adjustment: 调整值（正数增加，负数减少）
            max_adjustment: 最大调整幅度

        Returns:
            调整后的问题（新对象）
        """
        new_confidence = min(1.0, max(0.0, issue.confidence + adjustment))
        new_confidence = min(1.0, max(0.0, issue.confidence + max_adjustment * adjustment))

        return QualityIssue(
            issue_id=issue.issue_id,
            type=issue.type,
            severity=issue.severity,
            category=issue.category,
            description=issue.description,
            suggestion=issue.suggestion,
            confidence=new_confidence,
            affected_text=issue.affected_text,
            start_position=issue.start_position,
            end_position=issue.end_position,
            rule_name=issue.rule_name,
            llm_explanation=issue.llm_explanation,
            metadata={
                **(issue.metadata or {}),
                "confidence_adjusted": True,
                "original_confidence": issue.confidence,
                "adjustment": adjustment,
            },
        )

    def calculate_agreement_score(self, issues: List[QualityIssue]) -> float:
        """计算问题agreeement分数。

        Args:
            issues: 问题列表

        Returns:
            Agreement 分数（0-1）
        """
        if len(issues) < 2:
            return 1.0

        # 按类型分组
        by_type: Dict[str, int] = {}
        for issue in issues:
            type_key = issue.type.value
            by_type[type_key] = by_type.get(type_key, 0) + 1

        # 计算 Agreement
        total = len(issues)
        max_same_type = max(by_type.values())

        # Agreement = 最大类型数量 / 总数量
        return max_same_type / total

    def filter_by_confidence(
        self,
        issues: List[QualityIssue],
        min_confidence: float,
        include_scores: bool = False,
    ) -> List[QualityIssue]:
        """按置信度过滤问题。

        Args:
            issues: 问题列表
            min_confidence: 最小置信度
            include_scores: 是否包含完整评分信息

        Returns:
            过滤后的问题列表
        """
        filtered = []
        for issue in issues:
            result = self.score(issue)
            if result.adjusted_confidence >= min_confidence:
                if include_scores:
                    filtered.append(result)
                else:
                    filtered.append(issue)

        return filtered
