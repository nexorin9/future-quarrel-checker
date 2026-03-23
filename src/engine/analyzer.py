"""质控分析引擎核心模块。

提供病历质控分析的主要功能：
- QualityAnalyzer: 质控分析器（整合规则引擎和 LLM）
- AnalysisConfig: 分析配置

使用示例：
    ```python
    from src.engine.analyzer import QualityAnalyzer
    from src.loaders import load_file

    # 创建分析器
    analyzer = QualityAnalyzer()

    # 加载病历
    records = load_file("data/examples/sample.json")

    # 分析病历
    for record in records:
        result = analyzer.analyze(record)
        print(f"发现 {len(result.issues)} 个问题")
    ```
"""

import hashlib
import logging
import time
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

from src.config.settings import settings
from src.core.rule_engine import RuleEngine
from src.engine.merger import IssueMerger
from src.engine.scorer import IssueScorer
from src.llm.base import LLMClient, LLMError, RateLimitError
from src.models.schemas import (
    IssueSeverity,
    IssueType,
    MedicalRecord,
    PredictionResult,
    QualityIssue,
)

logger = logging.getLogger(__name__)


class AnalysisConfig:
    """质控分析配置。

    Attributes:
        use_llm: 是否启用 LLM 增强分析
        llm_model: LLM 模型名称
        min_confidence: 最小置信度阈值
        max_issues_per_record: 单个病历最大返回问题数
        enable_rule_analysis: 是否启用规则引擎分析
        enable_llm_analysis: 是否启用 LLM 分析
        llm_temperature: LLM 温度参数
        llm_max_tokens: LLM 最大输出 token 数
        rules_priority: 规则优先级过滤
    """

    def __init__(
        self,
        use_llm: bool = False,
        llm_model: str = "gpt-4o-mini",
        min_confidence: float = 0.6,
        max_issues_per_record: int = 50,
        enable_rule_analysis: bool = True,
        enable_llm_analysis: bool = True,
        llm_temperature: float = 0.3,
        llm_max_tokens: int = 2000,
        rules_priority: Optional[List[int]] = None,
    ):
        """
        Args:
            use_llm: 是否启用 LLM 增强分析
            llm_model: LLM 模型名称
            min_confidence: 最小置信度阈值
            max_issues_per_record: 单个病历最大返回问题数
            enable_rule_analysis: 是否启用规则引擎分析
            enable_llm_analysis: 是否启用 LLM 分析
            llm_temperature: LLM 温度参数
            llm_max_tokens: LLM 最大输出 token 数
            rules_priority: 规则优先级过滤（None 表示不过滤）
        """
        self.use_llm = use_llm
        self.llm_model = llm_model
        self.min_confidence = min_confidence
        self.max_issues_per_record = max_issues_per_record
        self.enable_rule_analysis = enable_rule_analysis
        self.enable_llm_analysis = enable_llm_analysis
        self.llm_temperature = llm_temperature
        self.llm_max_tokens = llm_max_tokens
        self.rules_priority = rules_priority


class QualityAnalyzer:
    """质控分析器。

    整合规则引擎和 LLM，实现综合的病历质控分析。

    分析流程：
    1. 先运行规则引擎，收集基础问题
    2. 调用 LLM 生成补充问题（可选）
    3. 合并并去重问题
    4. 按严重程度排序
    5. 返回综合分析结果

    使用示例：
        ```python
        from src.engine.analyzer import QualityAnalyzer
        from src.loaders import load_file

        analyzer = QualityAnalyzer()
        records = load_file("data/examples/sample.json")

        for record in records:
            result = analyzer.analyze(record)
            print(f"记录 {result.record_id}: {len(result.issues)} 个问题")
            print(f"摘要: {result.summary}")
        ```
    """

    def __init__(
        self,
        rule_engine: Optional[RuleEngine] = None,
        llm_client: Optional[LLMClient] = None,
        config: Optional[AnalysisConfig] = None,
    ):
        """
        Args:
            rule_engine: 规则引擎实例，None 则创建默认引擎
            llm_client: LLM 客户端实例，None 则不使用 LLM
            config: 分析配置，None 则使用默认配置
        """
        self.rule_engine = rule_engine or self._create_default_engine()
        self.llm_client = llm_client
        self.config = config or AnalysisConfig()
        self.scorer = IssueScorer()
        self.merger = IssueMerger()

        # 统计信息
        self._stats = {
            "total_analyzed": 0,
            "total_rules_triggered": 0,
            "total_llm_calls": 0,
            "total_issues_found": 0,
            "total_duration_ms": 0,
            "cached_llm_calls": 0,
        }

    def _create_default_engine(self) -> RuleEngine:
        """创建默认规则引擎。

        Returns:
            配置好默认规则的引擎
        """
        from rules import register_all_rules

        engine = RuleEngine()
        register_all_rules(engine)
        return engine

    @property
    def stats(self) -> Dict[str, int]:
        """获取分析统计信息。"""
        return self._stats.copy()

    def reset_stats(self) -> None:
        """重置统计信息。"""
        self._stats = {
            "total_analyzed": 0,
            "total_rules_triggered": 0,
            "total_llm_calls": 0,
            "total_issues_found": 0,
            "total_duration_ms": 0,
            "cached_llm_calls": 0,
        }

    def analyze(
        self, record: MedicalRecord, config: Optional[AnalysisConfig] = None
    ) -> PredictionResult:
        """分析单个病历。

        Args:
            record: 病历对象
            config: 分析配置（可选，覆盖实例配置）

        Returns:
            预测结果
        """
        start_time = time.time()
        merged_config = config or self.config

        all_issues: List[QualityIssue] = []

        # 1. 规则引擎分析
        if merged_config.enable_rule_analysis:
            rule_result = self.rule_engine.check_all(record)
            all_issues.extend(rule_result.issues)
            self._stats["total_rules_triggered"] += len(rule_result.issues)

            logger.debug(f"规则引擎发现 {len(rule_result.issues)} 个问题")

        # 2. LLM 增强分析
        if merged_config.enable_llm_analysis and self.llm_client:
            try:
                llm_issues = self._analyze_with_llm(record, merged_config)
                all_issues.extend(llm_issues)
                self._stats["total_llm_calls"] += 1
                if hasattr(self.llm_client, "_cache") and self.llm_client._cache:
                    self._stats["cached_llm_calls"] += self.llm_client.stats.get(
                        "cached_calls", 0
                    ) - (self._stats.get("_prev_cached", 0))
                    self._stats["_prev_cached"] = self.llm_client.stats.get("cached_calls", 0)
            except (LLMError, RateLimitError) as e:
                logger.warning(f"LLM 分析失败: {e}，使用规则引擎结果")
            except Exception as e:
                logger.error(f"LLM 分析未知错误: {e}，使用规则引擎结果")

        # 3. 合并和去重问题
        merged_issues = self.merger.merge(all_issues)

        # 4. 过滤低置信度问题
        filtered_issues = [
            issue for issue in merged_issues if issue.confidence >= merged_config.min_confidence
        ]

        # 5. 按严重程度排序
        severity_order = {
            IssueSeverity.CRITICAL: 0,
            IssueSeverity.MAJOR: 1,
            IssueSeverity.MINOR: 2,
            IssueSeverity.SUGGESTION: 3,
        }
        filtered_issues.sort(key=lambda x: (severity_order.get(x.severity, 99), -x.confidence))

        # 6. 限制问题数量
        if len(filtered_issues) > merged_config.max_issues_per_record:
            filtered_issues = filtered_issues[: merged_config.max_issues_per_record]
            logger.info(f"问题数量超过限制，裁剪到 {merged_config.max_issues_per_record} 个")

        # 7. 计算摘要
        summary = self._calculate_summary(filtered_issues)

        # 8. 计算耗时
        end_time = time.time()
        duration_ms = (end_time - start_time) * 1000
        self._stats["total_duration_ms"] += duration_ms

        # 更新全局统计
        self._stats["total_analyzed"] += 1
        self._stats["total_issues_found"] += len(filtered_issues)

        # 计算 LLM 相关统计
        llm_stats = self.llm_client.stats if self.llm_client else {}
        total_tokens = llm_stats.get("total_tokens", 0)

        # 生成结果 ID
        result_id = self._generate_result_id(record.record_id, filtered_issues)

        return PredictionResult(
            result_id=result_id,
            record_id=record.record_id,
            issues=filtered_issues,
            summary=summary,
            analysis_duration_ms=round(duration_ms, 2),
            llm_calls=self._stats["total_llm_calls"],
            total_tokens=total_tokens,
            metadata={
                "rules_used": len(self.rule_engine.rules),
                "config": {
                    "use_llm": merged_config.use_llm,
                    "enable_rule_analysis": merged_config.enable_rule_analysis,
                    "enable_llm_analysis": merged_config.enable_llm_analysis,
                    "min_confidence": merged_config.min_confidence,
                },
            },
        )

    def _analyze_with_llm(
        self, record: MedicalRecord, config: AnalysisConfig
    ) -> List[QualityIssue]:
        """使用 LLM 分析病历。

        Args:
            record: 病历对象
            config: 分析配置

        Returns:
            LLM 检测到的问题列表
        """
        # 构建 LLM prompt
        prompt = self._build_llm_prompt(record)

        # 调用 LLM
        response = self.llm_client.call(
            prompt,
            temperature=config.llm_temperature,
            max_tokens=config.llm_max_tokens,
        )

        # 解析响应
        issues = self._parse_llm_response(response, record)

        return issues

    def _build_llm_prompt(self, record: MedicalRecord) -> str:
        """构建 LLM prompt。

        Args:
            record: 病历对象

        Returns:
            Prompt 字符串
        """
        # 读取.prompt 模板
        prompt_path = settings.base_dir / "prompts" / "quality_check.txt"
        if prompt_path.exists():
            prompt_template = prompt_path.read_text(encoding="utf-8")
        else:
            # 默认 prompt
            prompt_template = """你是一个专业的医疗质控专家。请分析以下病历文本，找出可能被质控科挑出的问题。

要求：
1. 输出 JSON 格式，不要包含其他内容
2. 问题类型包括：time_inconsistency, missing_field, logic_conflict, referential_integrity, format_issue
3. 每个问题必须包含：type, severity, category, description, suggestion, confidence
4. severity 取值：critical, major, minor, suggestion
5. category 取值：documentation, clinical, regulatory, medical_management

输出格式示例：
{
    "issues": [
        {
            "type": "time_inconsistency",
            "severity": "critical",
            "category": "clinical",
            "description": "问题描述",
            "suggestion": "修改建议",
            "confidence": 0.95
        }
    ]
}

病历文本（Patient ID: {patient_id}, Record ID: {record_id}）：
---
{text}
---

请分析并输出 JSON 格式的结果："""

        prompt = prompt_template.format(
            patient_id=record.patient_id,
            record_id=record.record_id,
            text=record.text[:8000],  # 限制长度
        )

        return prompt

    def _parse_llm_response(
        self, response: Dict[str, Any], record: MedicalRecord
    ) -> List[QualityIssue]:
        """解析 LLM 响应。

        Args:
            response: LLM 响应数据
            record: 病历对象

        Returns:
            问题列表
        """
        issues = []

        try:
            # 提取文本内容
            content = self._extract_llm_content(response)

            # 解析 JSON
            data = self._parse_json_content(content)

            if not data or "issues" not in data:
                logger.warning("LLM 响应格式错误: 缺少 'issues' 字段")
                return issues

            # 解析问题列表
            for item in data.get("issues", []):
                try:
                    issue = QualityIssue(
                        issue_id=self._generate_llm_issue_id(record.record_id, item),
                        type=self._parse_issue_type(item.get("type", "")),
                        severity=self._parse_issue_severity(item.get("severity", "minor")),
                        category=self._parse_issue_category(item.get("category", "documentation")),
                        description=item.get("description", "")[:500],
                        suggestion=item.get("suggestion", "")[:500],
                        confidence=min(1.0, max(0.0, float(item.get("confidence", 0.5)))),
                        llm_explanation=item.get("explanation", ""),
                    )
                    issues.append(issue)
                except Exception as e:
                    logger.warning(f"解析 LLM 问题失败: {e}, item: {item}")

        except Exception as e:
            logger.error(f"解析 LLM 响应失败: {e}")

        return issues

    def _extract_llm_content(self, response: Dict[str, Any]) -> str:
        """从 LLM 响应中提取内容。

        Args:
            response: LLM 响应数据

        Returns:
            提取的文本内容
        """
        # 从不同格式的响应中提取内容
        if "choices" in response and len(response["choices"]) > 0:
            choice = response["choices"][0]
            if "message" in choice and "content" in choice["message"]:
                return choice["message"]["content"]
            if "text" in choice:
                return choice["text"]

        if "output" in response and "text" in response["output"]:
            return response["output"]["text"]

        if "content" in response:
            return response["content"]

        return str(response)

    def _parse_json_content(self, content: str) -> Dict[str, Any]:
        """解析 JSON 内容（处理可能的 Markdown 包裹）。

        Args:
            content: 文本内容

        Returns:
            解析后的字典
        """
        import json
        import re

        # 移除 Markdown 代码块标记
        content = re.sub(r"^```json\s*", "", content)
        content = re.sub(r"\s*```$", "", content)
        content = re.sub(r"^```\s*", "", content)
        content = re.sub(r"\s*```$", "", content)

        # 尝试解析 JSON
        try:
            return json.loads(content)
        except json.JSONDecodeError as e:
            logger.warning(f"JSON 解析失败: {e}, content: {content[:200]}...")

            # 尝试提取 JSON 对象
            json_match = re.search(r"\{[\s\S]*\}", content)
            if json_match:
                try:
                    return json.loads(json_match.group())
                except json.JSONDecodeError:
                    pass

            return {}

    def _parse_issue_type(self, type_str: str) -> IssueType:
        """解析问题类型字符串。

        Args:
            type_str: 类型字符串

        Returns:
            IssueType 枚举
        """
        type_mapping = {
            "time_inconsistency": IssueType.TIME_INCONSISTENCY,
            "time": IssueType.TIME_INCONSISTENCY,
            "missing_field": IssueType.MISSING_FIELD,
            "missing": IssueType.MISSING_FIELD,
            "field_missing": IssueType.MISSING_FIELD,
            "logic_conflict": IssueType.LOGIC_CONFLICT,
            "logic": IssueType.LOGIC_CONFLICT,
            "conflict": IssueType.LOGIC_CONFLICT,
            "referential_integrity": IssueType.REFERENTIAL_INTEGRITY,
            "referential": IssueType.REFERENTIAL_INTEGRITY,
            "integrity": IssueType.REFERENTIAL_INTEGRITY,
            "consistent": IssueType.REFERENTIAL_INTEGRITY,
            "format_issue": IssueType.FORMAT_ISSUE,
            "format": IssueType.FORMAT_ISSUE,
            "signature_issue": IssueType.SIGNATURE_ISSUE,
            "signature": IssueType.SIGNATURE_ISSUE,
            "diagnosis_issue": IssueType.DIAGNOSIS_ISSUE,
            "diagnosis": IssueType.DIAGNOSIS_ISSUE,
            "examination_issue": IssueType.EXAMINATION_ISSUE,
            "examination": IssueType.EXAMINATION_ISSUE,
            "treatment_issue": IssueType.TREATMENT_ISSUE,
            "treatment": IssueType.TREATMENT_ISSUE,
        }

        return type_mapping.get(type_str.lower().strip(), IssueType.LOGIC_CONFLICT)

    def _parse_issue_severity(self, severity_str: str) -> IssueSeverity:
        """解析问题严重程度字符串。

        Args:
            severity_str: 严重程度字符串

        Returns:
            IssueSeverity 枚举
        """
        severity_mapping = {
            "critical": IssueSeverity.CRITICAL,
            "严重": IssueSeverity.CRITICAL,
            "最重要": IssueSeverity.CRITICAL,
            "major": IssueSeverity.MAJOR,
            "主要": IssueSeverity.MAJOR,
            "minor": IssueSeverity.MINOR,
            "次要": IssueSeverity.MINOR,
            "suggestion": IssueSeverity.SUGGESTION,
            "建议": IssueSeverity.SUGGESTION,
            "reference": IssueSeverity.SUGGESTION,
        }

        return severity_mapping.get(severity_str.lower().strip(), IssueSeverity.MINOR)

    def _parse_issue_category(self, category_str: str) -> IssueType:
        """解析问题分类字符串。

        Args:
            category_str: 分类字符串

        Returns:
            IssueCategory 枚举
        """
        # 注意：这里返回 IssueCategory，不是 IssueType
        from src.models.schemas import IssueCategory

        category_mapping = {
            "documentation": IssueCategory.DOCUMENTATION,
            "document": IssueCategory.DOCUMENTATION,
            "文书": IssueCategory.DOCUMENTATION,
            "临床": IssueCategory.CLINICAL,
            "clinical": IssueCategory.CLINICAL,
            "regulatory": IssueCategory.REGULATORY,
            "监管": IssueCategory.REGULATORY,
            "合规": IssueCategory.REGULATORY,
            "medical_management": IssueCategory.MEDICAL_MANAGEMENT,
            "管理": IssueCategory.MEDICAL_MANAGEMENT,
        }

        return category_mapping.get(category_str.lower().strip(), IssueCategory.DOCUMENTATION)

    def _generate_llm_issue_id(self, record_id: str, issue_data: Dict[str, Any]) -> str:
        """生成 LLM 问题 ID。

        Args:
            record_id: 病历ID
            issue_data: 问题数据

        Returns:
            问题ID
        """
        content = (
            f"{record_id}:{issue_data.get('type', '')}:{issue_data.get('description', '')[:50]}"
        )
        hash_val = hashlib.md5(content.encode()).hexdigest()[:8]
        return f"llm-{hash_val}"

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
        """生成结果 ID。

        Args:
            record_id: 病历ID
            issues: 问题列表

        Returns:
            结果ID
        """
        content = f"{record_id}:{len(issues)}:{datetime.utcnow().isoformat()}"
        hash_val = hashlib.md5(content.encode()).hexdigest()[:8]
        return f"res-{record_id[:8]}-{hash_val}"

    def batch_analyze(
        self,
        records: List[MedicalRecord],
        config: Optional[AnalysisConfig] = None,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> List[PredictionResult]:
        """批量分析病历。

        Args:
            records: 病历列表
            config: 分析配置
            progress_callback: 进度回调函数 (current, total)

        Returns:
            预测结果列表
        """
        results = []

        for i, record in enumerate(records):
            result = self.analyze(record, config)
            results.append(result)

            if progress_callback:
                progress_callback(i + 1, len(records))

        return results


def create_analyzer(
    use_llm: bool = False,
    api_key: Optional[str] = None,
    model: str = "gpt-4o-mini",
) -> QualityAnalyzer:
    """便捷函数：创建质控分析器。

    Args:
        use_llm: 是否启用 LLM
        api_key: API 密钥
        model: 模型名称

    Returns:
        质控分析器
    """
    from src.llm.openai import OpenAILLM

    rule_engine = RuleEngine()
    from rules import register_all_rules

    register_all_rules(rule_engine)

    llm_client = None
    if use_llm:
        llm_client = OpenAILLM(api_key=api_key, model=model)

    config = AnalysisConfig(
        use_llm=use_llm,
        llm_model=model,
    )

    return QualityAnalyzer(
        rule_engine=rule_engine,
        llm_client=llm_client,
        config=config,
    )
