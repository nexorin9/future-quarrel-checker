"""规则引擎核心模块。

提供病历质控的规则匹配和管理功能。
"""

import hashlib
import logging
import re
from abc import ABC, abstractmethod
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.models.schemas import (
    MedicalRecord,
    PredictionResult,
    QualityIssue,
)

logger = logging.getLogger(__name__)


class RulePriority(Enum):
    """规则优先级枚举。

    规则按优先级顺序执行，高优先级规则先匹配。
    """

    CRITICAL = 1  # 最高优先级
    HIGH = 2
    MEDIUM = 3
    LOW = 4
    MUST_FIX = 5  # 强制修复类问题


class RuleResult:
    """规则执行结果。

    Attributes:
        rule_name: 规则名称
        matched: 是否匹配
        issues: 检测到的问题列表
        metadata: 额外元数据
    """

    def __init__(
        self,
        rule_name: str,
        matched: bool,
        issues: List[QualityIssue] = None,
        metadata: Dict[str, Any] = None,
    ):
        self.rule_name = rule_name
        self.matched = matched
        self.issues = issues or []
        self.metadata = metadata or {}

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典。"""
        return {
            "rule_name": self.rule_name,
            "matched": self.matched,
            "issue_count": len(self.issues),
            "issues": [issue.dict() for issue in self.issues],
            "metadata": self.metadata,
        }


class Rule(ABC):
    """规则基类。

    所有质控规则继承自该类，实现自定义匹配逻辑。

    Attributes:
        name: 规则名称
        description: 规则描述
        priority: 规则优先级
        enabled: 规则是否启用
    """

    def __init__(
        self,
        name: str,
        description: str,
        priority: RulePriority = RulePriority.MEDIUM,
        enabled: bool = True,
    ):
        self.name = name
        self.description = description
        self.priority = priority
        self.enabled = enabled

    @abstractmethod
    def check(self, record: MedicalRecord) -> List[QualityIssue]:
        """检查病历是否违反规则。

        Args:
            record: 病历对象

        Returns:
            检测到的问题列表，空列表表示无问题
        """
        pass

    def match(self, record: MedicalRecord) -> bool:
        """判断病历是否匹配该规则的检查条件。

        Args:
            record: 病历对象

        Returns:
            是否匹配
        """
        return self.enabled

    def execute(self, record: MedicalRecord) -> RuleResult:
        """执行规则检查。

        Args:
            record: 病历对象

        Returns:
            规则执行结果
        """
        if not self.match(record):
            return RuleResult(self.name, False)

        issues = self.check(record)
        return RuleResult(self.name, True, issues, {"rule_priority": self.priority.name})

    def __str__(self) -> str:
        return f"{self.__class__.__name__}({self.name})"


# =============================================================================
# 常用辅助函数
# =============================================================================


def extract_textSpan(text: str, start: int, end: int, context: int = 20) -> str:
    """提取文本片段，包含上下文。

    Args:
        text: 原始文本
        start: 起始位置
        end: 结束位置
        context: 上下文长度

    Returns:
        提取的文本片段
    """
    start_ctx = max(0, start - context)
    end_ctx = min(len(text), end + context)
    return text[start_ctx:end_ctx]


def find_pattern(text: str, pattern: str, flags: int = re.MULTILINE) -> List[Dict[str, Any]]:
    """查找文本中的模式匹配。

    Args:
        text: 待查找文本
        pattern: 正则表达式
        flags: 正则标志

    Returns:
        匹配结果列表，每个元素包含 match, start, end
    """
    results = []
    for match in re.finditer(pattern, text, flags):
        results.append(
            {
                "match": match.group(),
                "start": match.start(),
                "end": match.end(),
                "groups": match.groups(),
            }
        )
    return results


def calculate_confidence(base_confidence: float, rule_priority: RulePriority) -> float:
    """根据规则优先级计算置信度。

    Args:
        base_confidence: 基础置信度
        rule_priority: 规则优先级

    Returns:
        调整后的置信度
    """
    priority_factors = {
        RulePriority.CRITICAL: 1.0,
        RulePriority.HIGH: 0.95,
        RulePriority.MEDIUM: 0.85,
        RulePriority.LOW: 0.7,
        RulePriority.MUST_FIX: 1.0,
    }
    factor = priority_factors.get(rule_priority, 0.85)
    return min(1.0, base_confidence * factor)


# =============================================================================
# 规则引擎核心
# =============================================================================


class RuleEngine:
    """规则引擎核心。

    管理和执行所有质控规则。

    Attributes:
        rules: 规则列表
        settings: 配置设置
    """

    def __init__(self, settings: Optional[Dict[str, Any]] = None):
        self.rules: List[Rule] = []
        self._rule_registry: Dict[str, Rule] = {}
        self.settings = settings or {}

    def register(self, rule: Rule) -> None:
        """注册规则。

        Args:
            rule: 规则对象
        """
        self.rules.append(rule)
        self._rule_registry[rule.name] = rule
        logger.debug(f"Registered rule: {rule.name}")

    def register_many(self, rules: List[Rule]) -> None:
        """批量注册规则。

        Args:
            rules: 规则列表
        """
        for rule in rules:
            self.register(rule)

    def get_rule(self, name: str) -> Optional[Rule]:
        """获取规则。

        Args:
            name: 规则名称

        Returns:
            规则对象，不存在则返回 None
        """
        return self._rule_registry.get(name)

    def remove_rule(self, name: str) -> bool:
        """移除规则。

        Args:
            name: 规则名称

        Returns:
            是否成功
        """
        if name in self._rule_registry:
            rule = self._rule_registry.pop(name)
            self.rules.remove(rule)
            return True
        return False

    def enable_rule(self, name: str) -> bool:
        """启用规则。

        Args:
            name: 规则名称

        Returns:
            是否成功
        """
        rule = self._rule_registry.get(name)
        if rule:
            rule.enabled = True
            return True
        return False

    def disable_rule(self, name: str) -> bool:
        """禁用规则。

        Args:
            name: 规则名称

        Returns:
            是否成功
        """
        rule = self._rule_registry.get(name)
        if rule:
            rule.enabled = False
            return True
        return False

    def get_enabled_rules(self) -> List[Rule]:
        """获取启用的规则列表。

        Returns:
            启用的规则列表
        """
        return [rule for rule in self.rules if rule.enabled]

    def get_rules_by_priority(self, priority: RulePriority) -> List[Rule]:
        """按优先级获取规则列表。

        Args:
            priority: 优先级

        Returns:
            规则列表
        """
        return [rule for rule in self.rules if rule.priority == priority and rule.enabled]

    def get_rules_by_type(self, rule_type: type) -> List[Rule]:
        """按规则类型获取规则列表。

        Args:
            rule_type: 规则类型

        Returns:
            规则列表
        """
        return [rule for rule in self.rules if isinstance(rule, rule_type) and rule.enabled]

    def sort_rules(self) -> None:
        """按优先级排序规则。"""
        self.rules.sort(key=lambda r: (r.priority.value, r.name))

    def check_all(self, record: MedicalRecord) -> PredictionResult:
        """检查所有规则。

        Args:
            record: 病历对象

        Returns:
            预测结果
        """
        self.sort_rules()

        start_time = datetime.utcnow()
        all_issues: List[QualityIssue] = []
        rule_results: List[RuleResult] = []

        for rule in self.rules:
            if not rule.enabled:
                continue

            result = rule.execute(record)
            rule_results.append(result)

            if result.matched:
                all_issues.extend(result.issues)

        # 计算摘要
        summary = self._calculate_summary(all_issues)

        # 计算耗时
        end_time = datetime.utcnow()
        duration_ms = (end_time - start_time).total_seconds() * 1000

        # 生成结果ID
        result_id = self._generate_result_id(record.record_id, all_issues)

        return PredictionResult(
            result_id=result_id,
            record_id=record.record_id,
            issues=all_issues,
            summary=summary,
            analysis_duration_ms=round(duration_ms, 2),
            llm_calls=0,  # 规则引擎不调用 LLM
            total_tokens=0,
        )

    def check_single(self, record: MedicalRecord, rule_name: str) -> Optional[RuleResult]:
        """检查单个规则。

        Args:
            record: 病历对象
            rule_name: 规则名称

        Returns:
            规则执行结果，不存在则返回 None
        """
        rule = self._rule_registry.get(rule_name)
        if not rule or not rule.enabled:
            return None
        return rule.execute(record)

    def _calculate_summary(self, issues: List[QualityIssue]) -> Dict[str, Any]:
        """计算问题摘要。

        Args:
            issues: 问题列表

        Returns:
            摘要字典
        """
        summary = {
            "total": len(issues),
            "critical": 0,
            "major": 0,
            "minor": 0,
            "suggestion": 0,
            "by_category": {},
            "by_type": {},
        }

        for issue in issues:
            # 按严重程度统计
            severity_key = issue.severity.value
            summary[severity_key] = summary.get(severity_key, 0) + 1

            # 按分类统计
            category = issue.category.value
            summary["by_category"][category] = summary["by_category"].get(category, 0) + 1

            # 按类型统计
            issue_type = issue.type.value
            summary["by_type"][issue_type] = summary["by_type"].get(issue_type, 0) + 1

        return summary

    def _generate_result_id(self, record_id: str, issues: List[QualityIssue]) -> str:
        """生成结果ID。

        Args:
            record_id: 病历ID
            issues: 问题列表

        Returns:
            结果ID
        """
        content = f"{record_id}:{len(issues)}:{datetime.utcnow().isoformat()}"
        hash_val = hashlib.md5(content.encode()).hexdigest()[:8]
        return f"res-{record_id[:8]}-{hash_val}"

    def list_rules(self) -> List[Dict[str, Any]]:
        """列出所有规则。

        Returns:
            规则信息列表
        """
        return [
            {
                "name": rule.name,
                "description": rule.description,
                "priority": rule.priority.name,
                "enabled": rule.enabled,
                "class": rule.__class__.__name__,
            }
            for rule in self.rules
        ]

    def export_rules(self, output_path: str) -> None:
        """导出规则列表到文件。

        Args:
            output_path: 输出文件路径
        """
        rules_info = self.list_rules()
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)

        with open(output, "w", encoding="utf-8") as f:
            f.write("# 质控规则列表\n\n")
            f.write("| 规则名称 | 描述 | 优先级 | 启用状态 | 类别 |\n")
            f.write("|---------|------|--------|---------|------|\n")

            for rule in rules_info:
                f.write(
                    f"| {rule['name']} | {rule['description']} | {rule['priority']} | "
                    f"{'是' if rule['enabled'] else '否'} | {rule['class']} |\n"
                )

        logger.info(f"Exported {len(rules_info)} rules to {output_path}")


# =============================================================================
# 预定义配置
# =============================================================================


def create_default_engine() -> RuleEngine:
    """创建默认规则引擎。

    Returns:
        配置好默认规则的引擎
    """
    engine = RuleEngine()
    # 默认规则在规则库模块中定义并注册
    return engine


def load_rules_from_dir(engine: RuleEngine, rules_dir: str) -> int:
    """从目录加载规则。

    Args:
        engine: 规则引擎
        rules_dir: 规则目录路径

    Returns:
        加载的规则数量
    """
    dir_path = Path(rules_dir)
    if not dir_path.exists():
        logger.warning(f"Rules directory not found: {rules_dir}")
        return 0

    # 默认规则文件名
    default_rules = ["common.py", "clinical.py", "documentation.py"]

    loaded = 0
    for rule_file in default_rules:
        file_path = dir_path / rule_file
        if file_path.exists():
            # 动态导入规则文件
            try:
                import importlib.util

                spec = importlib.util.spec_from_file_location(f"rules.{rule_file[:-3]}", file_path)
                if spec and spec.loader:
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    # 假设模块有 register_rules 函数
                    if hasattr(module, "register_rules"):
                        module.register_rules(engine)
                        loaded += 1
                        logger.info(f"Loaded rules from {rule_file}")
            except Exception as e:
                logger.error(f"Failed to load rules from {rule_file}: {e}")

    return loaded
