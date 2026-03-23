"""JSON 格式导出器。

将质控分析结果导出为 JSON 格式，支持：
- 原始 JSON 输出
- 美化输出（indent）
- 压缩输出（no indent）
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Union

from src.models.schemas import PredictionResult, QualityIssue


class JSONExporter:
    """JSON 格式导出器。

    示例:
        >>> exporter = JSONExporter()
        >>> exporter.export(result, "output.json")
        >>> exporter.export([result1, result2], "output.json", indent=2)
    """

    def __init__(self, indent: int = 2, ensure_ascii: bool = False):
        """初始化导出器。

        Args:
            indent: JSON 缩进空格数，None 表示压缩格式
            ensure_ascii: 是否转义非 ASCII 字符
        """
        self.indent = indent
        self.ensure_ascii = ensure_ascii

    def export(
        self,
        data: Union[PredictionResult, List[PredictionResult], Dict[str, Any]],
        output_path: Union[str, Path],
    ) -> str:
        """导出数据为 JSON 文件。

        Args:
            data: 要导出的数据，可以是单个 PredictionResult、
                PredictionResult 列表或字典
            output_path: 输出文件路径

        Returns:
            JSON 字符串
        """
        json_str = self.dumps(data)
        Path(output_path).write_text(json_str, encoding="utf-8")
        return json_str

    def dumps(
        self,
        data: Union[PredictionResult, List[PredictionResult], Dict[str, Any]],
    ) -> str:
        """将数据转换为 JSON 字符串。

        Args:
            data: 要转换的数据

        Returns:
            JSON 格式字符串
        """
        if isinstance(data, PredictionResult):
            content = self._prediction_result_to_dict(data)
        elif isinstance(data, List):
            content = [self._prediction_result_to_dict(item) for item in data]
        else:
            content = data

        return json.dumps(
            content,
            indent=self.indent,
            ensure_ascii=self.ensure_ascii,
            default=str,
        )

    def _prediction_result_to_dict(self, result: PredictionResult) -> Dict[str, Any]:
        """将 PredictionResult 转换为字典。

        Args:
            result: PredictionResult 对象

        Returns:
            字典格式
        """
        return {
            "result_id": result.result_id,
            "record_id": result.record_id,
            "issues": [self._issue_to_dict(issue) for issue in result.issues],
            "summary": result.summary,
            "timestamp": result.timestamp.isoformat(),
            "analysis_duration_ms": result.analysis_duration_ms,
            "llm_calls": result.llm_calls,
            "total_tokens": result.total_tokens,
            "metadata": result.metadata,
        }

    def _issue_to_dict(self, issue: QualityIssue) -> Dict[str, Any]:
        """将 QualityIssue 转换为字典。

        Args:
            issue: QualityIssue 对象

        Returns:
            字典格式
        """
        return {
            "issue_id": issue.issue_id,
            "type": issue.type.value,
            "severity": issue.severity.value,
            "category": issue.category.value,
            "description": issue.description,
            "suggestion": issue.suggestion,
            "confidence": issue.confidence,
            "affected_text": issue.affected_text,
            "start_position": issue.start_position,
            "end_position": issue.end_position,
            "rule_name": issue.rule_name,
            "llm_explanation": issue.llm_explanation,
            "metadata": issue.metadata,
        }


def export_to_json(
    data: Union[PredictionResult, List[PredictionResult], Dict[str, Any]],
    output_path: Union[str, Path],
    indent: int = 2,
) -> str:
    """快捷函数：导出数据为 JSON 文件。

    Args:
        data: 要导出的数据
        output_path: 输出文件路径
        indent: JSON 缩进空格数

    Returns:
        JSON 字符串
    """
    exporter = JSONExporter(indent=indent)
    return exporter.export(data, output_path)
