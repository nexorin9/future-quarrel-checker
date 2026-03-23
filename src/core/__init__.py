"""核心模块 - 规则引擎。

提供病历质控的核心规则引擎功能，包括：
- 规则定义和匹配
- 规则优先级排序
- 问题检测和报告
"""

from src.core.rule_engine import Rule, RuleEngine, RulePriority, RuleResult

__all__ = ["Rule", "RuleEngine", "RuleResult", "RulePriority"]
