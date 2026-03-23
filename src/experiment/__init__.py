"""实验模块（A/B 测试支持）。

导出类：
- ABTestManager: A/B 测试管理器
- ExperimentConfig: 实验配置
- ExperimentResult: 实验结果
- ABTestSummary: 实验汇总结果
- run_ab_test: 便捷的 A/B 测试函数
"""

from src.experiment.ab_test import (
    ABTestManager,
    ABTestSummary,
    ExperimentConfig,
    ExperimentResult,
    run_ab_test,
)

__all__ = [
    "ABTestManager",
    "ABTestSummary",
    "ExperimentConfig",
    "ExperimentResult",
    "run_ab_test",
]
