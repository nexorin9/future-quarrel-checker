"""质控规则库。

提供各种病历质控规则实现：
- common.py: 通用规则（时间、逻辑、字段检查）
- clinical.py: 临床规则（症状体征、检查治疗匹配）
- documentation.py: 文书规则（签名、时间、格式）

使用示例：
    ```python
    from src.core.rule_engine import RuleEngine
    from rules import register_all_rules

    engine = RuleEngine()
    register_all_rules(engine)

    # 或者分别注册
    from rules.common import register_rules as register_common_rules
    register_common_rules(engine)
    ```
"""

from src.core.rule_engine import RuleEngine

from rules.common import register_rules as register_common_rules
from rules.clinical import register_rules as register_clinical_rules
from rules.documentation import register_rules as register_documentation_rules

__all__ = [
    "register_all_rules",
    "register_common_rules",
    "register_clinical_rules",
    "register_documentation_rules",
]


def register_all_rules(engine: RuleEngine) -> None:
    """注册所有规则到引擎。

    Args:
        engine: 规则引擎
    """
    register_common_rules(engine)
    register_clinical_rules(engine)
    register_documentation_rules(engine)
