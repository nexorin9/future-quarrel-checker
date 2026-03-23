"""质控分析引擎模块。

提供病历质控分析的核心功能：
- QualityAnalyzer: 质控分析器（整合规则引擎和 LLM）
- IssueMerger: 问题合并器
- IssueScorer: 问题评分器
- AnalysisConfig: 分析配置

使用示例：
    ```python
    from src.engine import QualityAnalyzer, create_analyzer

    # 创建分析器
    analyzer = create_analyzer(use_llm=False)

    # 分析病历
    result = analyzer.analyze(record)
    print(f"发现 {len(result.issues)} 个问题")
    ```
"""

from src.engine.analyzer import (
    AnalysisConfig,
    QualityAnalyzer,
    create_analyzer,
)
from src.engine.merger import (
    IssueGroup,
    IssueMerger,
)
from src.engine.scorer import (
    ConfidenceSource,
    IssueScorer,
    ScoreResult,
)

__all__ = [
    # 主要类
    "QualityAnalyzer",
    "AnalysisConfig",
    "create_analyzer",
    # 合并器
    "IssueMerger",
    "IssueGroup",
    # 评分器
    "IssueScorer",
    "ScoreResult",
    "ConfidenceSource",
]
