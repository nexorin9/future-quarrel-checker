"""Markdown 格式导出器。

将质控分析结果导出为 Markdown 格式，支持：
- 标准 Markdown 输出
- 可读性强的表格格式
- 问题分类汇总
"""

from pathlib import Path
from typing import List, Union

from src.models.schemas import PredictionResult, QualityIssue


class MarkdownExporter:
    """Markdown 格式导出器。

    示例:
        >>> exporter = MarkdownExporter()
        >>> exporter.export(result, "output.md")
        >>> exporter.export([result1, result2], "output.md")
    """

    def __init__(self, template_path: str = None):
        """初始化导出器。

        Args:
            template_path: 模板文件路径（可选）
        """
        self.template_path = template_path
        self._default_template = """
# 病历质控预演报告

**报告生成时间**: {timestamp}

## 患者信息

| 项目 | 内容 |
|------|------|
| 患者ID | {patient_id} |
| 病历ID | {record_id} |
| 病历类型 | {record_type} |
| 患者姓名 | {patient_name} |
| 患者年龄 | {patient_age} |
| 患者性别 | {patient_sex} |
| 入院日期 | {admission_date} |
| 出院日期 | {discharge_date} |

## 质控问题概览

**总问题数**: {total_issues}

### 严重程度分布

| 严重程度 | 数量 |
|----------|------|
| 严重 (Critical) | {critical_count} |
| 主要 (Major) | {major_count} |
| 次要 (Minor) | {minor_count} |
| 建议 (Suggestion) | {suggestion_count} |

## 详细问题列表

{issues_list}

## 分析统计

| 项目 | 值 |
|------|------|
| 分析耗时 | {analysis_duration_ms} ms |
| LLM 调用次数 | {llm_calls} |
| 总 Token 消耗 | {total_tokens} |

---

*此报告由 Future Quarrel Checker 生成*
"""

    def export(
        self,
        data: Union[PredictionResult, List[PredictionResult]],
        output_path: Union[str, Path],
    ) -> str:
        """导出数据为 Markdown 文件。

        Args:
            data: 要导出的数据，可以是单个或多个 PredictionResult
            output_path: 输出文件路径

        Returns:
            Markdown 字符串
        """
        md_str = self.dumps(data)
        Path(output_path).write_text(md_str, encoding="utf-8")
        return md_str

    def dumps(
        self,
        data: Union[PredictionResult, List[PredictionResult]],
    ) -> str:
        """将数据转换为 Markdown 字符串。

        Args:
            data: 要转换的数据

        Returns:
            Markdown 格式字符串
        """
        if isinstance(data, PredictionResult):
            results = [data]
        else:
            results = data

        if len(results) == 1:
            return self._render_single(results[0])
        else:
            return self._render_multiple(results)

    def _render_single(self, result: PredictionResult) -> str:
        """渲染单个结果为 Markdown。

        Args:
            result: PredictionResult 对象

        Returns:
            Markdown 字符串
        """
        # 详细问题列表
        issues_list = self._render_issues(result.issues)

        # 合并模板
        return self._default_template.format(
            timestamp=result.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            **self._get_patient_fields(result),
            total_issues=len(result.issues),
            **self._get_severity_counts(result.issues),
            issues_list=issues_list,
            analysis_duration_ms=f"{result.analysis_duration_ms:.2f}"
            if result.analysis_duration_ms
            else "N/A",
            llm_calls=result.llm_calls or 0,
            total_tokens=result.total_tokens or 0,
        )

    def _render_multiple(self, results: List[PredictionResult]) -> str:
        """渲染多个结果为 Markdown。

        Args:
            results: PredictionResult 列表

        Returns:
            Markdown 字符串
        """
        sections = []
        for i, result in enumerate(results, 1):
            section = f"""## report {i}

{self._render_single(result)}

---
"""
            sections.append(section)

        return "\n".join(sections)

    def _render_patient_info(self, result: PredictionResult) -> str:
        """渲染患者信息表格。

        Args:
            result: PredictionResult 对象

        Returns:
            Markdown 表格字符串
        """
        return f"""
## 患者信息

| 项目 | 内容 |
|------|------|
| 患者ID | {result.record_id} |
| 病历ID | {result.record_id} |
| 病历类型 | {self._safe_str(result.metadata.get("record_type", "N/A")) if result.metadata else "N/A"} |
| 患者姓名 | {self._safe_str(result.metadata.get("patient_name", "-")) if result.metadata else "-"} |
"""

    def _render_summary(self, result: PredictionResult) -> str:
        """渲染问题概览。

        Args:
            result: PredictionResult 对象

        Returns:
            Markdown 字符串
        """
        counts = self._get_severity_counts(result.issues)
        return f"""
## 质控问题概览

**总问题数**: {len(result.issues)}

### 严重程度分布

| 严重程度 | 数量 |
|----------|------|
| 严重 (Critical) | {counts["critical_count"]} |
| 主要 (Major) | {counts["major_count"]} |
| 次要 (Minor) | {counts["minor_count"]} |
| 建议 (Suggestion) | {counts["suggestion_count"]} |
"""

    def _render_issues(self, issues: List[QualityIssue]) -> str:
        """渲染问题列表。

        Args:
            issues: QualityIssue 列表

        Returns:
            Markdown 字符串
        """
        if not issues:
            return "*无质控问题*"

        items = []
        for issue in issues:
            severity_emoji = {
                "critical": "🔴",
                "major": "🟡",
                "minor": "🟢",
                "suggestion": "💡",
            }.get(issue.severity.value, "⚪")

            item = f"""
### {severity_emoji} {issue.issue_id} - {issue.severity.value.upper()} [{issue.type.value}]

**问题分类**: {issue.category.value}

**描述**:
{issue.description}

**修改建议**:
> {issue.suggestion}

**置信度**: {issue.confidence:.2%}

**受影响文本**:
```text
{issue.affected_text or "无"}
```
"""
            items.append(item)

        return "\n".join(items)

    def _render_stats(self, result: PredictionResult) -> str:
        """渲染分析统计。

        Args:
            result: PredictionResult 对象

        Returns:
            Markdown 表格字符串
        """
        return f"""
## 分析统计

| 项目 | 值 |
|------|------|
| 分析耗时 | {f"{result.analysis_duration_ms:.2f} ms" if result.analysis_duration_ms else "N/A"} |
| LLM 调用次数 | {result.llm_calls or 0} |
| 总 Token 消耗 | {result.total_tokens or 0} |
"""

    def _get_patient_fields(self, result: PredictionResult) -> dict:
        """获取患者信息字段。

        Args:
            result: PredictionResult 对象

        Returns:
            字典
        """
        metadata = result.metadata or {}
        return {
            "patient_id": result.record_id,
            "record_id": result.record_id,
            "record_type": metadata.get("record_type", "N/A"),
            "patient_name": metadata.get("patient_name", "-"),
            "patient_age": metadata.get("patient_age", "-"),
            "patient_sex": metadata.get("patient_sex", "-"),
            "admission_date": metadata.get("admission_date", "-"),
            "discharge_date": metadata.get("discharge_date", "-"),
        }

    def _get_severity_counts(self, issues: List[QualityIssue]) -> dict:
        """获取严重程度计数。

        Args:
            issues: QualityIssue 列表

        Returns:
            字典
        """
        counts = {"critical": 0, "major": 0, "minor": 0, "suggestion": 0}
        for issue in issues:
            counts[issue.severity.value] += 1
        return {
            "critical_count": counts["critical"],
            "major_count": counts["major"],
            "minor_count": counts["minor"],
            "suggestion_count": counts["suggestion"],
        }

    def _safe_str(self, value) -> str:
        """安全转换为字符串。

        Args:
            value: 任意值

        Returns:
            字符串
        """
        return str(value) if value is not None else "N/A"


def export_to_markdown(
    data: Union[PredictionResult, List[PredictionResult]],
    output_path: Union[str, Path],
) -> str:
    """快捷函数：导出数据为 Markdown 文件。

    Args:
        data: 要导出的数据
        output_path: 输出文件路径

    Returns:
        Markdown 字符串
    """
    exporter = MarkdownExporter()
    return exporter.export(data, output_path)
