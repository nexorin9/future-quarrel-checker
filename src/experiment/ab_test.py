"""A/B 测试支持模块。

提供病历质控分析的 A/B 测试功能：
- ABTestManager: A/B 测试管理器
- ExperimentConfig: 实验配置
- ExperimentResult: 实验结果

使用示例：
    ```python
    from src.experiment.ab_test import ABTestManager, ExperimentConfig
    from src.engine.analyzer import QualityAnalyzer
    from src.loaders import load_file

    # 创建分析器（A/B 版本）
    analyzer_v1 = QualityAnalyzer()
    analyzer_v2 = QualityAnalyzer()

    # 配置实验
    config = ExperimentConfig(
        experiment_id="qc-rule-vs-llm",
        variant_a="rule_only",
        variant_b="rule_plus_llm",
        traffic_ratio=0.5,
        enable_logging=True
    )

    # 创建实验管理器
    manager = ABTestManager(config)

    # 加载测试数据
    records = load_file("data/examples/sample.json")

    # 运行实验
    for record in records:
        result = manager.run_experiment(record, analyzer_v1, analyzer_v2)
        print(f"记录 {result.record_id}: 选择 {result.variant}")

    # 查看实验结果
    summary = manager.get_results()
    print(f"变体 A: {summary['variant_a']['count']} 次, 平均问题数: {summary['variant_a']['avg_issues']:.1f}")
    print(f"变体 B: {summary['variant_b']['count']} 次, 平均问题数: {summary['variant_b']['avg_issues']:.1f}")
    ```
"""

import hashlib
import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from src.engine.analyzer import QualityAnalyzer, PredictionResult
from src.models.schemas import MedicalRecord

logger = logging.getLogger(__name__)


@dataclass
class ExperimentConfig:
    """A/B 实验配置。

    Attributes:
        experiment_id: 实验唯一标识
        variant_a: 变体 A 名称（如 "control" 或 "rule_only"）
        variant_b: 变体 B 名称（如 "treatment" 或 "llm_enhanced"）
        traffic_ratio: 流量分配比例（0-1，表示分配给变体 B 的比例）
        enable_logging: 是否记录实验日志
        result_dir: 结果存储目录
        metadata: 其他元数据
    """

    experiment_id: str = field(default_factory=lambda: f"exp-{uuid.uuid4().hex[:8]}")
    variant_a: str = "control"
    variant_b: str = "treatment"
    traffic_ratio: float = 0.5
    enable_logging: bool = True
    result_dir: str = "data/experiments"
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """验证配置。"""
        if not 0 <= self.traffic_ratio <= 1:
            raise ValueError(f"traffic_ratio 必须在 0-1 之间，当前值: {self.traffic_ratio}")
        if self.variant_a == self.variant_b:
            raise ValueError(f"变体名称不能相同: {self.variant_a}")

    @property
    def variant_names(self) -> Tuple[str, str]:
        """获取变体名称元组。"""
        return (self.variant_a, self.variant_b)


@dataclass
class ExperimentResult:
    """实验结果数据。

    Attributes:
        experiment_id: 实验ID
        record_id: 病历ID
        variant: 分配的变体
        result: 质控分析结果
        timestamp: 实验时间
        metadata: 元数据
    """

    experiment_id: str
    record_id: str
    variant: str
    result: PredictionResult
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ABTestSummary:
    """A/B 测试汇总结果。

    Attributes:
        experiment_id: 实验ID
        variant_a: 变体 A 统计
        variant_b: 变体 B 统计
        total: 总计
        winner: 胜出方（基于问题数量或置信度）
        started_at: 实验开始时间
        ended_at: 实验结束时间
    """

    experiment_id: str
    variant_a: Dict[str, Any]
    variant_b: Dict[str, Any]
    total: Dict[str, Any]
    winner: Optional[str]
    started_at: Optional[datetime]
    ended_at: Optional[datetime]

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典。"""
        return {
            "experiment_id": self.experiment_id,
            "variant_a": self.variant_a,
            "variant_b": self.variant_b,
            "total": self.total,
            "winner": self.winner,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
        }


class ABTestManager:
    """A/B 测试管理器。

    功能：
    - 自动分配流量到不同变体
    - 记录实验数据
    - 实时统计分析
    - 结果持久化

    使用示例：
        ```python
        config = ExperimentConfig(
            experiment_id="qc-test-v1",
            variant_a="rule_only",
            variant_b="llm_enhanced",
            traffic_ratio=0.5
        )
        manager = ABTestManager(config)

        for record in records:
            result = manager.run_experiment(record, analyzer_a, analyzer_b)
            if result.variant == "llm_enhanced":
                print(f"LLM 增强发现 {len(result.result.issues)} 个问题")
        ```

    Raises:
        ValueError: 配置无效时
        FileNotFoundError: 结果目录不存在时
    """

    def __init__(self, config: ExperimentConfig):
        """初始化 A/B 测试管理器。

        Args:
            config: 实验配置
        """
        self.config = config
        self.results: List[ExperimentResult] = []
        self._variant_counts: Dict[str, int] = {config.variant_a: 0, config.variant_b: 0}
        self._started_at: Optional[datetime] = None
        self._ended_at: Optional[datetime] = None

        # 确保结果目录存在
        self._result_dir = Path(config.result_dir) / config.experiment_id
        self._result_dir.mkdir(parents=True, exist_ok=True)

        # 结果文件
        self._raw_results_file = self._result_dir / "raw_results.jsonl"
        self._summary_file = self._result_dir / "summary.json"

    def _determine_variant(self, record: MedicalRecord) -> str:
        """确定记录应分配的变体。

        使用记录 ID 的哈希值进行确定性分配，确保同一记录始终分配到相同变体。

        Args:
            record: 病历记录

        Returns:
            变体名称
        """
        # 使用 record_id 生成哈希
        hash_input = f"{record.record_id}:{self.config.experiment_id}"
        hash_value = int(hashlib.md5(hash_input.encode()).hexdigest(), 16)

        # 将哈希值映射到 0-1 范围
        ratio = (hash_value % 1000) / 1000.0

        return self.config.variant_b if ratio < self.config.traffic_ratio else self.config.variant_a

    def run_experiment(
        self,
        record: MedicalRecord,
        analyzer_a: QualityAnalyzer,
        analyzer_b: QualityAnalyzer,
        variant: Optional[str] = None,
    ) -> ExperimentResult:
        """运行单次实验。

        Args:
            record: 病历记录
            analyzer_a: 变体 A 的分析器
            analyzer_b: 变体 B 的分析器
            variant: 指定变体（None 则自动分配）

        Returns:
            实验结果
        """
        # 记录开始时间
        if self._started_at is None:
            self._started_at = datetime.utcnow()

        # 确定变体
        selected_variant = variant or self._determine_variant(record)

        # 选择分析器
        analyzer = analyzer_b if selected_variant == self.config.variant_b else analyzer_a

        # 运行分析
        start_time = time.time()
        result = analyzer.analyze(record)
        duration_ms = (time.time() - start_time) * 1000

        # 构建实验结果
        experiment_result = ExperimentResult(
            experiment_id=self.config.experiment_id,
            record_id=record.record_id,
            variant=selected_variant,
            result=result,
            metadata={
                "duration_ms": round(duration_ms, 2),
                "analyzer": selected_variant,
                "metadata": record.metadata or {},
            },
        )

        # 记录结果
        self.results.append(experiment_result)
        self._variant_counts[selected_variant] = self._variant_counts.get(selected_variant, 0) + 1

        # 保存原始结果（追加模式）
        self._save_raw_result(experiment_result)

        # 记录日志
        if self.config.enable_logging:
            logger.info(
                f"实验 {self.config.experiment_id}: "
                f"记录 {record.record_id} -> {selected_variant} "
                f"(发现 {len(result.issues)} 个问题)"
            )

        return experiment_result

    def _save_raw_result(self, result: ExperimentResult) -> None:
        """保存原始实验结果到文件。

        Args:
            result: 实验结果
        """
        try:
            # 序列化结果
            data = {
                "experiment_id": result.experiment_id,
                "record_id": result.record_id,
                "variant": result.variant,
                "timestamp": result.timestamp.isoformat(),
                "issue_count": len(result.result.issues),
                "summary": result.result.summary,
                "metadata": result.metadata,
            }

            # 追加写入 JSONL 文件
            with open(self._raw_results_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(data, ensure_ascii=False) + "\n")

        except Exception as e:
            logger.warning(f"保存实验结果失败: {e}")

    def get_results(self) -> ABTestSummary:
        """获取实验汇总结果。

        Returns:
            汇总结果
        """
        if not self.results:
            return ABTestSummary(
                experiment_id=self.config.experiment_id,
                variant_a={
                    "count": 0,
                    "total_issues": 0,
                    "avg_issues": 0.0,
                    "total_duration_ms": 0.0,
                    "avg_duration_ms": 0.0,
                },
                variant_b={
                    "count": 0,
                    "total_issues": 0,
                    "avg_issues": 0.0,
                    "total_duration_ms": 0.0,
                    "avg_duration_ms": 0.0,
                },
                total={
                    "count": 0,
                    "total_issues": 0,
                    "avg_issues": 0.0,
                },
                winner=None,
                started_at=self._started_at,
                ended_at=datetime.utcnow(),
            )

        # 计算变体 A 的统计
        variant_a_results = [r for r in self.results if r.variant == self.config.variant_a]
        variant_a_issues = [len(r.result.issues) for r in variant_a_results]
        variant_a_durations = [r.metadata.get("duration_ms", 0) for r in variant_a_results]

        variant_a_stats = {
            "count": len(variant_a_results),
            "total_issues": sum(variant_a_issues),
            "avg_issues": sum(variant_a_issues) / len(variant_a_issues) if variant_a_issues else 0,
            "total_duration_ms": sum(variant_a_durations),
            "avg_duration_ms": sum(variant_a_durations) / len(variant_a_durations) if variant_a_durations else 0,
            "min_issues": min(variant_a_issues) if variant_a_issues else 0,
            "max_issues": max(variant_a_issues) if variant_a_issues else 0,
        }

        # 计算变体 B 的统计
        variant_b_results = [r for r in self.results if r.variant == self.config.variant_b]
        variant_b_issues = [len(r.result.issues) for r in variant_b_results]
        variant_b_durations = [r.metadata.get("duration_ms", 0) for r in variant_b_results]

        variant_b_stats = {
            "count": len(variant_b_results),
            "total_issues": sum(variant_b_issues),
            "avg_issues": sum(variant_b_issues) / len(variant_b_issues) if variant_b_issues else 0,
            "total_duration_ms": sum(variant_b_durations),
            "avg_duration_ms": sum(variant_b_durations) / len(variant_b_durations) if variant_b_durations else 0,
            "min_issues": min(variant_b_issues) if variant_b_issues else 0,
            "max_issues": max(variant_b_issues) if variant_b_issues else 0,
        }

        # 计算总体统计
        all_issues = [len(r.result.issues) for r in self.results]
        total_stats = {
            "count": len(self.results),
            "total_issues": sum(all_issues),
            "avg_issues": sum(all_issues) / len(all_issues) if all_issues else 0,
        }

        # 确定胜出方（基于平均问题数量）
        winner = None
        if variant_a_stats["count"] > 0 and variant_b_stats["count"] > 0:
            if variant_a_stats["avg_issues"] > variant_b_stats["avg_issues"] + 0.1:
                winner = self.config.variant_a
            elif variant_b_stats["avg_issues"] > variant_a_stats["avg_issues"] + 0.1:
                winner = self.config.variant_b
            else:
                # 差异不显著，视为平局
                winner = "draw"

        # 记录结束时间
        self._ended_at = datetime.utcnow()

        # 保存汇总结果
        self._save_summary(
            variant_a_stats,
            variant_b_stats,
            total_stats,
            winner,
        )

        return ABTestSummary(
            experiment_id=self.config.experiment_id,
            variant_a=variant_a_stats,
            variant_b=variant_b_stats,
            total=total_stats,
            winner=winner,
            started_at=self._started_at,
            ended_at=self._ended_at,
        )

    def _save_summary(
        self,
        variant_a: Dict[str, Any],
        variant_b: Dict[str, Any],
        total: Dict[str, Any],
        winner: Optional[str],
    ) -> None:
        """保存汇总结果到文件。

        Args:
            variant_a: 变体 A 统计
            variant_b: 变体 B 统计
            total: 总体统计
            winner: 胜出方
        """
        summary = ABTestSummary(
            experiment_id=self.config.experiment_id,
            variant_a=variant_a,
            variant_b=variant_b,
            total=total,
            winner=winner,
            started_at=self._started_at,
            ended_at=self._ended_at,
        )

        try:
            with open(self._summary_file, "w", encoding="utf-8") as f:
                json.dump(summary.to_dict(), f, ensure_ascii=False, indent=2)
            logger.info(f"实验汇总已保存: {self._summary_file}")
        except Exception as e:
            logger.warning(f"保存实验汇总失败: {e}")

    def export_results(self, output_path: Optional[str] = None) -> Dict[str, Any]:
        """导出实验结果。

        Args:
            output_path: 输出文件路径（None 使用默认路径）

        Returns:
            导出的数据字典
        """
        summary = self.get_results()

        output_file = Path(output_path) if output_path else self._result_dir / "export.json"

        export_data = {
            "experiment_id": self.config.experiment_id,
            "config": {
                "variant_a": self.config.variant_a,
                "variant_b": self.config.variant_b,
                "traffic_ratio": self.config.traffic_ratio,
            },
            "summary": summary.to_dict(),
            "results": [
                {
                    "record_id": r.record_id,
                    "variant": r.variant,
                    "issue_count": len(r.result.issues),
                    "summary": r.result.summary,
                }
                for r in self.results
            ],
        }

        try:
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(export_data, f, ensure_ascii=False, indent=2)
            logger.info(f"实验结果已导出: {output_file}")
        except Exception as e:
            logger.warning(f"导出实验结果失败: {e}")

        return export_data

    def reset(self) -> None:
        """重置实验。"""
        self.results.clear()
        self._variant_counts = {self.config.variant_a: 0, self.config.variant_b: 0}
        self._started_at = None
        self._ended_at = None

        # 清除结果文件
        if self._raw_results_file.exists():
            self._raw_results_file.unlink()
        if self._summary_file.exists():
            self._summary_file.unlink()

        logger.info(f"实验 {self.config.experiment_id} 已重置")

    def get_variant_stats(self, variant: Optional[str] = None) -> Dict[str, Any]:
        """获取指定变体的统计信息。

        Args:
            variant: 变体名称（None 返回所有变体）

        Returns:
            统计信息字典
        """
        if variant:
            count = self._variant_counts.get(variant, 0)
            variant_results = [r for r in self.results if r.variant == variant]
            issues = [len(r.result.issues) for r in variant_results]

            return {
                "variant": variant,
                "count": count,
                "issues": {
                    "total": sum(issues),
                    "avg": sum(issues) / len(issues) if issues else 0,
                    "min": min(issues) if issues else 0,
                    "max": max(issues) if issues else 0,
                },
            }

        return {
            self.config.variant_a: self.get_variant_stats(self.config.variant_a),
            self.config.variant_b: self.get_variant_stats(self.config.variant_b),
        }


def run_ab_test(
    experiment_id: str,
    records: List[MedicalRecord],
    analyzer_a: QualityAnalyzer,
    analyzer_b: QualityAnalyzer,
    traffic_ratio: float = 0.5,
    output_dir: Optional[str] = None,
) -> ABTestSummary:
    """便捷函数：运行 A/B 测试。

    Args:
        experiment_id: 实验ID
        records: 病历记录列表
        analyzer_a: 变体 A 的分析器
        analyzer_b: 变体 B 的分析器
        traffic_ratio: 流量分配比例
        output_dir: 输出目录

    Returns:
        实验汇总结果
    """
    config = ExperimentConfig(
        experiment_id=experiment_id,
        traffic_ratio=traffic_ratio,
    )
    if output_dir:
        config.result_dir = output_dir

    manager = ABTestManager(config)

    for record in records:
        manager.run_experiment(record, analyzer_a, analyzer_b)

    return manager.get_results()
