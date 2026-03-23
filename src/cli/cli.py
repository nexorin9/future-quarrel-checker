"""规则引擎 CLI 工具主入口。

命令行接口用于病历质控预测分析，支持：
- analyze: 分析单个病历
- batch: 批量分析多个病历
- list-rules: 列出所有可用规则

使用示例：
    # 分析单个病历
    python -m src.cli analyze --input data/examples/sample_abnormal.json

    # 批量分析
    python -m src.cli batch --input data/examples/ --output output/

    # 列出所有规则
    python -m src.cli list-rules
"""

import argparse
import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

# 配置日志
logger = logging.getLogger(__name__)

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from rules import register_all_rules
from src.config.settings import settings
from src.core.rule_engine import RuleEngine
from src.loaders import load_records
from src.models.schemas import PredictionResult

# LLM 导入
try:
    from src.llm.dashscope import DashScopeLLM
    from src.llm.openai import OpenAILLM

    LLM_AVAILABLE = True
except ImportError:
    LLM_AVAILABLE = False


# =============================================================================
# JSON 序列化辅助函数
# =============================================================================


def json_serialize(obj: Any) -> str:
    """序列化对象为 JSON 字符串（处理 datetime 等类型）。

    Args:
        obj: 对象（通常是 Pydantic 模型）

    Returns:
        JSON 字符串
    """

    class DateTimeEncoder(json.JSONEncoder):
        """自定义 JSON encoder，处理 datetime 类型。"""

        def default(self, o: Any) -> Any:
            if isinstance(o, datetime):
                return o.isoformat()
            return super().default(o)

    if isinstance(obj, dict):
        data = obj
    else:
        # 尝试 Pydantic v2 的 model_dump()
        if hasattr(obj, "model_dump"):
            data = obj.model_dump(exclude_none=True)
        # Pydantic v1 的 dict() 方法
        elif hasattr(obj, "dict"):
            data = obj.dict(exclude_none=True)
        else:
            data = obj

    return json.dumps(data, ensure_ascii=False, cls=DateTimeEncoder)


# =============================================================================
# CLI 命令实现
# =============================================================================


def create_analyzer_for_args(args: argparse.Namespace):
    """根据命令行参数创建质控分析器。

    Args:
        args: 命令行参数

    Returns:
        QualityAnalyzer 实例和是否使用 LLM 的标志
    """
    from src.engine.analyzer import AnalysisConfig, QualityAnalyzer

    use_llm = getattr(args, "use_llm", False) or getattr(args, "llm", False)
    model_name = getattr(args, "model", None) or getattr(args, "llm_model", None)

    llm_client = None
    if use_llm:
        if not LLM_AVAILABLE:
            logger.error("LLM 支持不可用，请安装所需依赖")
            return None, False

        # 选择 LLM 提供商
        llm_provider = getattr(args, "llm_provider", "openai")

        # 获取 API key
        api_key = None
        if llm_provider == "openai":
            api_key = args.openai_api_key or settings.openai_api_key
            if not api_key:
                logger.error(
                    "OpenAI API key 未提供，请使用 --openai-api-key 参数或设置 QC_OPENAI_API_KEY 环境变量"
                )
                return None, False
            llm_client = OpenAILLM(
                api_key=api_key,
                model=model_name or settings.openai_model,
                timeout=settings.llm_timeout,
                max_retries=settings.llm_max_retries,
                temperature=settings.llm_temperature,
                max_tokens=settings.llm_max_tokens,
                enable_cache=settings.enable_llm_cache,
            )
        elif llm_provider == "dashscope":
            api_key = args.dashscope_api_key or settings.dashscope_api_key
            if not api_key:
                logger.error(
                    "DashScope API key 未提供，请使用 --dashscope-api-key 参数或设置 QC_DASHSCOPE_API_KEY 环境变量"
                )
                return None, False
            llm_client = DashScopeLLM(
                api_key=api_key,
                model=model_name or settings.dashscope_model,
                timeout=settings.llm_timeout,
                max_retries=settings.llm_max_retries,
                temperature=settings.llm_temperature,
                max_tokens=settings.llm_max_tokens,
                enable_cache=settings.enable_llm_cache,
            )
        else:
            logger.error(f"不支持的 LLM 提供商: {llm_provider}")
            return None, False

        logger.info(f"启用 LLM 增强分析 (提供商: {llm_provider}, 模型: {llm_client.model})")

    # 创建分析配置
    config = AnalysisConfig(
        use_llm=use_llm,
        llm_model=model_name or "gpt-4o-mini",
        min_confidence=settings.min_confidence,
        max_issues_per_record=settings.max_issues_per_record,
        enable_rule_analysis=True,
        enable_llm_analysis=use_llm,
        llm_temperature=settings.llm_temperature,
        llm_max_tokens=settings.llm_max_tokens,
    )

    # 创建分析器
    analyzer = QualityAnalyzer(
        llm_client=llm_client,
        config=config,
    )

    return analyzer, use_llm


def cmd_analyze(args: argparse.Namespace) -> int:
    """分析命令：分析单个病历并输出质控问题预测。

    Args:
        args: 命令行参数

    Returns:
        退出码：0 表示成功，1 表示失败
    """
    try:
        # 创建分析器（支持 LLM）
        analyzer, use_llm = create_analyzer_for_args(args)
        if analyzer is None:
            return 1

        # 加载病历
        records = load_records("file", filepath=args.input)

        if not records:
            logger.error(f"未加载到任何病历数据: {args.input}")
            return 1

        record = records[0]
        logger.info(f"加载病历: {record.record_id} (患者: {record.patient_id})")

        # 执行分析
        if use_llm:
            logger.info("开始 LLM 增强分析...")
        else:
            logger.info("开始规则引擎分析...")

        result = analyzer.analyze(record)

        # 输出结果
        output_result(result, args)

        # 输出 LLM 统计信息
        if use_llm and analyzer.llm_client:
            stats = analyzer.llm_client.stats
            logger.info(
                f"LLM 统计: 调用 {stats.get('successful_calls', 0)} 次, "
                f"缓存命中 {stats.get('cached_calls', 0)} 次, "
                f"失败 {stats.get('failed_calls', 0)} 次, "
                f"总 token: {stats.get('total_tokens', 0)}"
            )

        return 0

    except FileNotFoundError:
        logger.error(f"文件不存在: {args.input}")
        return 1
    except json.JSONDecodeError as e:
        logger.error(f"JSON 格式错误: {e}")
        return 1
    except Exception as e:
        logger.error(f"分析失败: {e}", exc_info=args.verbose)
        return 1


def cmd_batch(args: argparse.Namespace) -> int:
    """批量分析命令：分析多个病历。

    Args:
        args: 命令行参数

    Returns:
        退出码：0 表示成功，1 表示失败
    """
    try:
        # 创建分析器（支持 LLM）
        analyzer, use_llm = create_analyzer_for_args(args)
        if analyzer is None:
            return 1

        # 获取输入路径
        input_path = Path(args.input)

        if input_path.is_dir():
            # 目录模式：加载目录下所有文件
            pattern = "*.json"
            records = load_records("directory", path=str(input_path), pattern=pattern)
        else:
            # 文件模式：加载单个文件（支持 JSON Lines）
            records = load_records("file", filepath=str(input_path))

        if not records:
            logger.error(f"未加载到任何病历数据: {args.input}")
            return 1

        logger.info(f"共加载 {len(records)} 个病历")

        # 批量分析
        results: List[PredictionResult] = []
        success_count = 0
        error_count = 0

        for i, record in enumerate(records):
            try:
                logger.info(f"[{i + 1}/{len(records)}] 分析病历: {record.record_id}")
                result = analyzer.analyze(record)
                results.append(result)
                success_count += 1
            except Exception as e:
                logger.error(f"分析病历 {record.record_id} 失败: {e}")
                error_count += 1

        # 输出汇总结果
        output_batch_results(results, args)

        # 输出 LLM 统计信息
        if use_llm and analyzer.llm_client:
            stats = analyzer.llm_client.stats
            logger.info(
                f"LLM 统计: 调用 {stats.get('successful_calls', 0)} 次, "
                f"缓存命中 {stats.get('cached_calls', 0)} 次, "
                f"失败 {stats.get('failed_calls', 0)} 次, "
                f"总 token: {stats.get('total_tokens', 0)}"
            )

        # 输出统计信息
        logger.info(f"分析完成: 成功 {success_count} 个, 失败 {error_count} 个")

        return 0 if error_count == 0 else 1

    except FileNotFoundError:
        logger.error(f"路径不存在: {args.input}")
        return 1
    except Exception as e:
        logger.error(f"批量分析失败: {e}", exc_info=args.verbose)
        return 1


def cmd_list_rules(args: argparse.Namespace) -> int:
    """列出规则命令：显示所有已注册的质控规则。

    Args:
        args: 命令行参数

    Returns:
        退出码：0 表示成功，1 表示失败
    """
    try:
        # 创建规则引擎并注册规则
        engine = RuleEngine()
        register_all_rules(engine)

        # 获取规则列表
        rules = engine.list_rules()

        # 输出格式
        if args.output_format == "table":
            print_rule_table(rules)
        elif args.output_format == "json":
            print(json.dumps(rules, indent=2, ensure_ascii=False))
        else:
            # 默认格式
            print_rule_list(rules)

        logger.info(f"共列出 {len(rules)} 个规则")

        return 0

    except Exception as e:
        logger.error(f"列出规则失败: {e}", exc_info=args.verbose)
        return 1


# =============================================================================
# 输出函数
# =============================================================================


def output_result(result: PredictionResult, args: argparse.Namespace) -> None:
    """输出单个病历分析结果。

    Args:
        result: 分析结果
        args: 命令行参数
    """
    # 根据格式输出
    if args.output_format == "json":
        output_json(result, args.output)
    elif args.output_format == "summary":
        output_summary(result, args.output)
    else:
        # 默认：详细文本输出
        output_detailed(result, args.output)


def output_batch_results(results: List[PredictionResult], args: argparse.Namespace) -> None:
    """输出批量分析结果。

    Args:
        results: 分析结果列表
        args: 命令行参数
    """
    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # 批量结果以 JSON Lines 格式输出
        with open(output_path, "w", encoding="utf-8") as f:
            for result in results:
                f.write(json_serialize(result) + "\n")

        logger.info(f"结果已保存到: {output_path}")
    else:
        # 控制台输出汇总
        total_issues = sum(len(r.issues) for r in results)
        print("\n批量分析汇总:")
        print(f"  总病历数: {len(results)}")
        print(f"  总问题数: {total_issues}")

        # 按严重程度统计
        critical = sum(r.summary.get("critical", 0) for r in results)
        major = sum(r.summary.get("major", 0) for r in results)
        minor = sum(r.summary.get("minor", 0) for r in results)
        suggestion = sum(r.summary.get("suggestion", 0) for r in results)

        print(f"  严重问题: {critical}")
        print(f"  主要问题: {major}")
        print(f"  次要问题: {minor}")
        print(f"  建议问题: {suggestion}")


def output_detailed(result: PredictionResult, output_path: Optional[str]) -> None:
    """详细文本格式输出。

    Args:
        result: 分析结果
        output_path: 输出文件路径（可选）
    """
    lines = []

    # header
    lines.append("=" * 60)
    lines.append("病历质控预测结果")
    lines.append("=" * 60)
    lines.append(f"病历ID: {result.record_id}")
    lines.append(f"结果ID: {result.result_id}")
    lines.append(f"分析时间: {result.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"分析耗时: {result.analysis_duration_ms or 0:.2f} ms")
    lines.append("-" * 60)

    # 摘要
    summary = result.summary
    lines.append("\n摘要:")
    lines.append(f"  总问题数: {summary.get('total', 0)}")
    lines.append(f"  - 严重 (critical): {summary.get('critical', 0)}")
    lines.append(f"  - 主要 (major): {summary.get('major', 0)}")
    lines.append(f"  - 次要 (minor): {summary.get('minor', 0)}")
    lines.append(f"  - 建议 (suggestion): {summary.get('suggestion', 0)}")

    # 问题列表
    lines.append(f"\n问题列表 ({len(result.issues)} 个):")
    lines.append("-" * 60)

    for i, issue in enumerate(result.issues, 1):
        lines.append(f"\n[{i}] {issue.type.value.upper()}")
        lines.append(f"    ID: {issue.issue_id}")
        lines.append(f"    严重程度: {issue.severity.value}")
        lines.append(f"    分类: {issue.category.value}")
        lines.append(f"    置信度: {issue.confidence:.2f}")
        lines.append(f"    规则: {issue.rule_name or 'N/A'}")
        lines.append(f"    描述: {issue.description}")
        lines.append(f"    建议: {issue.suggestion}")

        if issue.affected_text:
            lines.append(
                f"    影响文本: {issue.affected_text[:100]}{'...' if len(issue.affected_text) > 100 else ''}"
            )

        if issue.start_position is not None:
            lines.append(f"    位置: {issue.start_position}-{issue.end_position}")

    lines.append("\n" + "=" * 60)

    output_text = "\n".join(lines)

    if output_path:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(output_text)
        logger.info(f"详细结果已保存到: {output_path}")
    else:
        print(output_text)


def output_summary(result: PredictionResult, output_path: Optional[str]) -> None:
    """简洁摘要格式输出。

    Args:
        result: 分析结果
        output_path: 输出文件路径（可选）
    """
    lines = []

    lines.append(f"病历ID: {result.record_id}")
    lines.append(f"问题总数: {result.summary.get('total', 0)}")
    lines.append(f"严重问题: {result.summary.get('critical', 0)}")
    lines.append(f"主要问题: {result.summary.get('major', 0)}")
    lines.append(f"分析耗时: {result.analysis_duration_ms or 0:.2f} ms")

    if result.issues:
        lines.append("\nTop 5 问题:")
        for i, issue in enumerate(result.issues[:5], 1):
            lines.append(
                f"  {i}. [{issue.severity.value}] {issue.type.value}: {issue.description[:60]}..."
            )

    output_text = "\n".join(lines)

    if output_path:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(output_text)
    else:
        print(output_text)


def output_json(result: PredictionResult, output_path: Optional[str]) -> None:
    """JSON 格式输出。

    Args:
        result: 分析结果
        output_path: 输出文件路径（可选）
    """
    output_data = {
        "result_id": result.result_id,
        "record_id": result.record_id,
        "timestamp": result.timestamp.isoformat(),
        "analysis_duration_ms": result.analysis_duration_ms,
        "issues": [issue.dict() for issue in result.issues],
        "summary": result.summary,
    }

    json_output = json.dumps(output_data, indent=2, ensure_ascii=False)

    if output_path:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(json_output)
        logger.info(f"JSON 结果已保存到: {output_path}")
    else:
        print(json_output)


def print_rule_list(rules: List[Dict[str, Any]]) -> None:
    """列表格式输出规则。

    Args:
        rules: 规则列表
    """
    print(f"\n可用规则 ({len(rules)} 个):")
    print("-" * 80)

    for rule in rules:
        status = "[启用]" if rule["enabled"] else "[禁用]"
        print(f"  {status} {rule['name']:<30} 优先级: {rule['priority']:<10} 类别: {rule['class']}")
        print(f"        描述: {rule['description']}")


def print_rule_table(rules: List[Dict[str, Any]]) -> None:
    """表格格式输出规则。

    Args:
        rules: 规则列表
    """
    print(f"\n可用规则 ({len(rules)} 个):")
    print("-" * 100)
    print(f"{'名称':<25} {'优先级':<10} {'状态':<8} {'类别':<25} {'描述'}")
    print("-" * 100)

    for rule in rules:
        status = "启用" if rule["enabled"] else "禁用"
        desc = (
            rule["description"][:40] + "..."
            if len(rule["description"]) > 43
            else rule["description"]
        )
        print(f"{rule['name']:<25} {rule['priority']:<10} {status:<8} {rule['class']:<25} {desc}")


# =============================================================================
# 命令行参数解析
# =============================================================================


def create_argument_parser() -> argparse.ArgumentParser:
    """创建命令行参数解析器。

    Returns:
        配置好的 ArgumentParser 实例
    """
    parser = argparse.ArgumentParser(
        prog="future-quarrel-checker",
        description="质控预演器 - 病历质控预测工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 分析单个病历（详细输出）
  python -m src.cli analyze --input data/examples/sample_abnormal.json

  # 分析并输出 JSON 格式
  python -m src.cli analyze --input data.json --format json

  # 批量分析目录下所有病历
  python -m src.cli batch --input data/examples/ --output output/results.jsonl

  # 列出所有规则
  python -m src.cli list-rules

  # 使用 LLM 增强分析
  python -m src.cli analyze --input data.json --use-llm --model gpt-4o-mini

  # 详细模式（显示完整堆栈跟踪）
  python -m src.cli analyze --input data.json --verbose
""",
    )

    # 全局 LLM 参数（可选）
    parser.add_argument(
        "--use-llm",
        action="store_true",
        dest="use_llm",
        default=False,
        help="启用 LLM 增强分析",
    )
    parser.add_argument(
        "--model",
        dest="model",
        default=None,
        help="LLM 模型名称（如 gpt-4o-mini, qwen-plus）",
    )
    parser.add_argument(
        "--llm-provider",
        dest="llm_provider",
        choices=["openai", "dashscope"],
        default="openai",
        help="LLM 提供商（默认: openai）",
    )
    parser.add_argument(
        "--openai-api-key",
        dest="openai_api_key",
        default=None,
        help="OpenAI API 密钥",
    )
    parser.add_argument(
        "--dashscope-api-key",
        dest="dashscope_api_key",
        default=None,
        help="阿里云 DashScope API 密钥",
    )

    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    # analyze 命令
    analyze_parser = subparsers.add_parser(
        "analyze",
        help="分析单个病历",
        description="分析单个病历文件并输出质控问题预测",
    )
    analyze_parser.add_argument(
        "-i",
        "--input",
        required=True,
        help="病历输入文件路径（JSON 格式）",
    )
    analyze_parser.add_argument(
        "-o",
        "--output",
        help="输出文件路径（可选，默认输出到控制台）",
    )
    analyze_parser.add_argument(
        "-f",
        "--format",
        dest="output_format",
        choices=["default", "detailed", "summary", "json"],
        default="default",
        help="输出格式（默认: default）",
    )
    analyze_parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="详细模式（显示调试信息）",
    )
    # LLM 参数（仅用于 analyze 命令）
    analyze_parser.add_argument(
        "--use-llm",
        action="store_true",
        dest="use_llm",
        default=False,
        help="启用 LLM 增强分析",
    )
    analyze_parser.add_argument(
        "--model",
        dest="model",
        default=None,
        help="LLM 模型名称（如 gpt-4o-mini, qwen-plus）",
    )
    analyze_parser.add_argument(
        "--llm-provider",
        dest="llm_provider",
        choices=["openai", "dashscope"],
        default="openai",
        help="LLM 提供商（默认: openai）",
    )
    analyze_parser.add_argument(
        "--openai-api-key",
        dest="openai_api_key",
        default=None,
        help="OpenAI API 密钥",
    )
    analyze_parser.add_argument(
        "--dashscope-api-key",
        dest="dashscope_api_key",
        default=None,
        help="阿里云 DashScope API 密钥",
    )

    # batch 命令
    batch_parser = subparsers.add_parser(
        "batch",
        help="批量分析",
        description="批量分析多个病历文件",
    )
    batch_parser.add_argument(
        "-i",
        "--input",
        required=True,
        help="输入文件或目录路径",
    )
    batch_parser.add_argument(
        "-o",
        "--output",
        help="输出文件路径（JSON Lines 格式）",
    )
    batch_parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="详细模式",
    )
    # LLM 参数（仅用于 batch 命令）
    batch_parser.add_argument(
        "--use-llm",
        action="store_true",
        dest="use_llm",
        default=False,
        help="启用 LLM 增强分析",
    )
    batch_parser.add_argument(
        "--model",
        dest="model",
        default=None,
        help="LLM 模型名称（如 gpt-4o-mini, qwen-plus）",
    )
    batch_parser.add_argument(
        "--llm-provider",
        dest="llm_provider",
        choices=["openai", "dashscope"],
        default="openai",
        help="LLM 提供商（默认: openai）",
    )
    batch_parser.add_argument(
        "--openai-api-key",
        dest="openai_api_key",
        default=None,
        help="OpenAI API 密钥",
    )
    batch_parser.add_argument(
        "--dashscope-api-key",
        dest="dashscope_api_key",
        default=None,
        help="阿里云 DashScope API 密钥",
    )

    # list-rules 命令
    rules_parser = subparsers.add_parser(
        "list-rules",
        help="列出规则",
        description="列出所有可用的质控规则",
    )
    rules_parser.add_argument(
        "-f",
        "--format",
        dest="output_format",
        choices=["list", "table", "json"],
        default="list",
        help="输出格式（默认: list）",
    )

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    """CLI 主入口。

    Args:
        argv: 命令行参数列表（可选，默认使用 sys.argv）

    Returns:
        退出码
    """
    parser = create_argument_parser()
    args = parser.parse_args(argv)

    if not args.command:
        parser.print_help()
        return 1

    # 设置日志级别
    log_level = logging.DEBUG if getattr(args, "verbose", False) else logging.INFO
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    # 分发到对应命令
    if args.command == "analyze":
        return cmd_analyze(args)
    elif args.command == "batch":
        return cmd_batch(args)
    elif args.command == "list-rules":
        return cmd_list_rules(args)
    else:
        parser.print_help()
        return 1


if __name__ == "__main__":
    sys.exit(main())
