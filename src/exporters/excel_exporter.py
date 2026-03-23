"""Excel 格式导出器。

将质控分析结果导出为 Excel 格式（.xlsx），支持：
- 单个工作表：问题列表
- 多个工作表：报告总览 + 问题详情 + 患者信息

需要依赖: openpyxl
"""

from pathlib import Path
from typing import List, Union

try:
    from openpyxl import Workbook
    from openpyxl.styles import (
        Font,
        PatternFill,
        Side,
    )
    from openpyxl.utils import get_column_letter

    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False

from src.models.schemas import PredictionResult


class ExcelExporter:
    """Excel 格式导出器。

    示例:
        >>> exporter = ExcelExporter()
        >>> exporter.export(result, "output.xlsx")
        >>> exporter.export([result1, result2], "output.xlsx")
    """

    def __init__(
        self,
        include_charts: bool = True,
        auto_filter: bool = True,
    ):
        """初始化导出器。

        Args:
            include_charts: 是否包含图表（严重程度分布）
            auto_filter: 是否启用自动筛选
        """
        if not OPENPYXL_AVAILABLE:
            raise ImportError(
                "openpyxl is required for Excel export. Install with: pip install openpyxl"
            )

        self.include_charts = include_charts
        self.auto_filter = auto_filter

    def export(
        self,
        data: Union[PredictionResult, List[PredictionResult]],
        output_path: Union[str, Path],
    ) -> Workbook:
        """导出数据为 Excel 文件。

        Args:
            data: 要导出的数据
            output_path: 输出文件路径

        Returns:
            Workbook 对象
        """
        wb = self.dumps(data)
        wb.save(output_path)
        return wb

    def dumps(
        self,
        data: Union[PredictionResult, List[PredictionResult]],
    ) -> Workbook:
        """将数据转换为 Excel Workbook。

        Args:
            data: 要转换的数据

        Returns:
            openpyxl Workbook 对象
        """
        if isinstance(data, PredictionResult):
            results = [data]
        else:
            results = data

        wb = Workbook()

        # 删除默认工作表
        if wb.active:
            wb.remove(wb.active)

        # 创建患者信息工作表
        ws_patient = wb.create_sheet("患者信息", 0)
        self._fill_patient_sheet(ws_patient, results)

        # 创建报告汇总工作表
        ws_summary = wb.create_sheet("质控概览", 1)
        self._fill_summary_sheet(ws_summary, results)

        # 创建问题详情工作表
        ws_issues = wb.create_sheet("问题详情", 2)
        self._fill_issues_sheet(ws_issues, results)

        # 如果只有一个结果且包含图表，添加图表工作表
        if len(results) == 1 and self.include_charts:
            ws_charts = wb.create_sheet("统计图表", 3)
            self._fill_charts_sheet(ws_charts, results[0])

        return wb

    def _fill_patient_sheet(self, ws, results: List[PredictionResult]):
        """填充患者信息工作表。

        Args:
            ws: 工作表对象
            results: PredictionResult 列表
        """
        headers = [
            "病历ID",
            "病历类型",
            "患者姓名",
            "患者年龄",
            "患者性别",
            "入院日期",
            "出院日期",
            "分析时间",
        ]

        # 样式
        header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF")

        # 设置表头
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.fill = header_fill
            cell.font = header_font

        # 填充数据
        for row, result in enumerate(results, 2):
            metadata = result.metadata or {}
            ws.cell(row=row, column=1, value=result.record_id)
            ws.cell(row=row, column=2, value=metadata.get("record_type", "N/A"))
            ws.cell(row=row, column=3, value=metadata.get("patient_name", "N/A"))
            ws.cell(row=row, column=4, value=metadata.get("patient_age", "N/A"))
            ws.cell(row=row, column=5, value=metadata.get("patient_sex", "N/A"))
            ws.cell(row=row, column=6, value=result.analysis_duration_ms or "N/A")
            ws.cell(row=row, column=7, value=result.timestamp.strftime("%Y-%m-%d %H:%M:%S"))

        # 自动调整列宽
        self._auto_resize_columns(ws, headers)

    def _fill_summary_sheet(self, ws, results: List[PredictionResult]):
        """填充质控概览工作表。

        Args:
            ws: 工作表对象
            results: PredictionResult 列表
        """
        headers = [
            "病历ID",
            "总问题数",
            "严重(Critical)",
            "主要(Major)",
            "次要(Minor)",
            "建议(Suggestion)",
            "分析耗时(ms)",
            "LLM调用次数",
            "Token消耗",
        ]

        # 样式
        header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF")

        # 设置表头
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.fill = header_fill
            cell.font = header_font

        # 填充数据
        for row, result in enumerate(results, 2):
            critical = sum(1 for issue in result.issues if issue.severity.value == "critical")
            major = sum(1 for issue in result.issues if issue.severity.value == "major")
            minor = sum(1 for issue in result.issues if issue.severity.value == "minor")
            suggestion = sum(1 for issue in result.issues if issue.severity.value == "suggestion")

            ws.cell(row=row, column=1, value=result.record_id)
            ws.cell(row=row, column=2, value=len(result.issues))
            ws.cell(row=row, column=3, value=critical)
            ws.cell(row=row, column=4, value=major)
            ws.cell(row=row, column=5, value=minor)
            ws.cell(row=row, column=6, value=suggestion)
            ws.cell(row=row, column=7, value=float(result.analysis_duration_ms or 0))
            ws.cell(row=row, column=8, value=result.llm_calls or 0)
            ws.cell(row=row, column=9, value=result.total_tokens or 0)

        # 自动调整列宽
        self._auto_resize_columns(ws, headers)

        # 启用自动筛选
        if self.auto_filter and len(results) > 1:
            ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}1"

    def _fill_issues_sheet(self, ws, results: List[PredictionResult]):
        """填充问题详情工作表。

        Args:
            ws: 工作表对象
            results: PredictionResult 列表
        """
        headers = [
            "病历ID",
            "问题ID",
            "问题类型",
            "严重程度",
            "问题分类",
            "置信度",
            "问题描述",
            "修改建议",
            "受影响文本",
            "触发规则",
            "LLM解释",
        ]

        # 样式
        header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF")

        # 设置表头
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.fill = header_fill
            cell.font = header_font

        # 填充数据
        row = 2
        for result in results:
            for issue in result.issues:
                ws.cell(row=row, column=1, value=result.record_id)
                ws.cell(row=row, column=2, value=issue.issue_id)
                ws.cell(row=row, column=3, value=issue.type.value)
                ws.cell(row=row, column=4, value=issue.severity.value)
                ws.cell(row=row, column=5, value=issue.category.value)
                ws.cell(row=row, column=6, value=issue.confidence)
                ws.cell(row=row, column=7, value=issue.description)
                ws.cell(row=row, column=8, value=issue.suggestion)
                ws.cell(row=row, column=9, value=issue.affected_text or "")
                ws.cell(row=row, column=10, value=issue.rule_name or "")
                ws.cell(row=row, column=11, value=issue.llm_explanation or "")
                row += 1

        # 自动调整列宽
        self._auto_resize_columns(ws, headers)

        # 启用自动筛选
        if self.auto_filter and row > 2:
            ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}1"

    def _fill_charts_sheet(self, ws, result: PredictionResult):
        """填充统计图表工作表（仅单个结果）。

        Args:
            ws: 工作表对象
            result: PredictionResult 对象
        """
        # 创建数据表
        headers = ["严重程度", "数量"]
        data = [
            ["Critical", sum(1 for i in result.issues if i.severity.value == "critical")],
            ["Major", sum(1 for i in result.issues if i.severity.value == "major")],
            ["Minor", sum(1 for i in result.issues if i.severity.value == "minor")],
            ["Suggestion", sum(1 for i in result.issues if i.severity.value == "suggestion")],
        ]

        # 写入数据
        for col, header in enumerate(headers, 1):
            ws.cell(row=1, column=col, value=header)

        for row, (severity, count) in enumerate(data, 2):
            ws.cell(row=row, column=1, value=severity)
            ws.cell(row=row, column=2, value=count)

        # 添加总表
        ws.cell(row=len(data) + 3, column=1, value="总计")
        ws.cell(row=len(data) + 3, column=2, value=len(result.issues))

    def _auto_resize_columns(self, ws, headers: List[str]):
        """自动调整列宽。

        Args:
            ws: 工作表对象
            headers: 表头列表
        """
        for col, header in enumerate(headers, 1):
            max_length = len(header)
            for cell in ws[get_column_letter(col)]:
                try:
                    if cell.value:
                        max_length = max(max_length, len(str(cell.value)))
                except Exception:
                    pass
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[get_column_letter(col)].width = adjusted_width


def export_to_excel(
    data: Union[PredictionResult, List[PredictionResult]],
    output_path: Union[str, Path],
    include_charts: bool = True,
    auto_filter: bool = True,
) -> Workbook:
    """快捷函数：导出数据为 Excel 文件。

    Args:
        data: 要导出的数据
        output_path: 输出文件路径
        include_charts: 是否包含图表
        auto_filter: 是否启用自动筛选

    Returns:
        Workbook 对象
    """
    exporter = ExcelExporter(include_charts=include_charts, auto_filter=auto_filter)
    return exporter.export(data, output_path)


# Excel 相关常量
class ExcelStyles:
    """Excel 样式常量。"""

    # 颜色 (Hex values)
    HEADER_BG = "4472C4"
    HEADER_FG = "FFFFFF"
    CRITICAL_BG = "FFC7CE"
    MAJOR_BG = "FCE4B5"
    MINOR_BG = "C6EFCE"
    SUGGESTION_BG = "DDEBF7"

    # 边框
    THIN = Side(border_style="thin", color="000000")
    MEDIUM = Side(border_style="medium", color="000000")

    # 字体
    HEADER_FONT = Font(bold=True, color=HEADER_FG)
    NORMAL_FONT = Font(size=10)
    LARGE_FONT = Font(size=12, bold=True)
