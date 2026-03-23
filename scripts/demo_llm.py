#!/usr/bin/env python3
"""
LLM 增强演示脚本

演示如何使用质控预演器的 LLM 增强分析功能。
需要配置 API Key（OpenAI 或阿里云 DashScope）。
"""

import argparse
import json
import os
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.loaders import load_file
from src.engine.analyzer import create_analyzer
from src.config.settings import settings
from src.llm.openai import OpenAILLM
from src.llm.dashscope import DashScopeLLM


def demo_llm_analysis(input_path: str, output_path: str = None, provider: str = "openai"):
    """
    使用 LLM 增强分析单个病历文件

    Args:
        input_path: 输入文件路径
        output_path: 输出文件路径（可选）
        provider: LLM 提供商（'openai' 或 'dashscope'）
    """
    print(f"\n{'='*60}")
    print("质控预演器 - LLM 增强分析演示")
    print(f"{'='*60}\n")

    # 检查 API Key
    print("🔐 检查 API Key...")
    api_key = None
    if provider == "openai":
        api_key = settings.openai_api_key
        model = settings.openai_model
    else:
        api_key = settings.dashscope_api_key
        model = settings.dashscope_model

    if not api_key:
        print(f"❌ 错误: 未配置 {provider} API Key")
        print(f"\n请设置环境变量:")
        if provider == "openai":
            print(f"  export QC_OPENAI_API_KEY=your-api-key")
        else:
            print(f"  export QC_DASHSCOPE_API_KEY=your-api-key")
        print()
        return

    print(f"✅ API Key 已配置")
    print(f"_provider: {provider}")
    print(f"Model: {model}")

    # 加载病历
    print(f"\n📝 加载病历文件: {input_path}")
    try:
        records = load_file(input_path)
        if not records:
            print("❌ 错误: 未加载到任何病历数据")
            return
        print(f"✅ 成功加载 {len(records)} 个病历")
    except Exception as e:
        print(f"❌ 错误: 加载文件失败 - {e}")
        return

    # 创建 LLM 客户端
    print(f"\n🚀 创建 LLM 客户端...")
    try:
        if provider == "openai":
            llm_client = OpenAILLM(
                api_key=api_key,
                model=model,
                timeout=settings.llm_timeout,
                max_retries=settings.llm_max_retries,
                temperature=settings.llm_temperature,
                max_tokens=settings.llm_max_tokens,
                enable_cache=settings.enable_llm_cache,
            )
        else:
            llm_client = DashScopeLLM(
                api_key=api_key,
                model=model,
                timeout=settings.llm_timeout,
                max_retries=settings.llm_max_retries,
                temperature=settings.llm_temperature,
                max_tokens=settings.llm_max_tokens,
                enable_cache=settings.enable_llm_cache,
            )
        print("✅ LLM 客户端创建成功")
    except Exception as e:
        print(f"❌ 错误: 创建 LLM 客户端失败 - {e}")
        return

    # 创建分析器
    print("\n⚙️  创建分析器（启用 LLM）...")
    try:
        analyzer = create_analyzer(llm_client=llm_client)
        print("✅ 分析器创建成功")
    except Exception as e:
        print(f"❌ 错误: 创建分析器失败 - {e}")
        return

    # 分析每个病历
    print(f"\n🔍 开始 LLM 增强分析...")
    results = []
    llm_stats = {
        "calls": 0,
        "cached": 0,
        "tokens": 0,
        "failed": 0,
    }

    for i, record in enumerate(records, 1):
        print(f"\n  分析病历 {i}/{len(records)}: {record.record_id}")

        try:
            result = analyzer.analyze(record, use_llm=True)
            results.append(result)

            # 收集 LLM 统计信息
            if hasattr(llm_client, 'stats'):
                stats = llm_client.stats
                llm_stats["calls"] += stats.get("total_calls", 0)
                llm_stats["cached"] += stats.get("cached_calls", 0)
                llm_stats["tokens"] += stats.get("total_tokens", 0)

            # 显示分析结果
            if result.issues:
                print(f"    ⚠️  发现 {len(result.issues)} 个质控问题:")
                for j, issue in enumerate(result.issues[:5], 1):
                    severity = issue.severity.upper()
                    desc = issue.description[:80] + "..." if len(issue.description) > 80 else issue.description
                    print(f"      {j}. [{severity}] {desc}")
                if len(result.issues) > 5:
                    print(f"      ... 还有 {len(result.issues) - 5} 个问题未显示")
            else:
                print("    ✅ 未发现质控问题")

        except Exception as e:
            llm_stats["failed"] += 1
            print(f"    ❌ 分析失败: {e}")

    # 输出结果
    if output_path:
        print(f"\n💾 保存结果到: {output_path}")
        try:
            output_file = Path(output_path)
            output_file.parent.mkdir(parents=True, exist_ok=True)
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump({
                    "total_records": len(records),
                    "total_issues": sum(len(r.issues) for r in results),
                    "results": [r.model_dump() for r in results],
                }, f, ensure_ascii=False, indent=2)
            print("✅ 结果保存成功")
        except Exception as e:
            print(f"❌ 错误: 保存文件失败 - {e}")

    # 显示摘要
    print(f"\n{'='*60}")
    print("LLM 增强分析完成!")
    print(f"{'='*60}")

    total_issues = sum(len(r.issues) for r in results)
    critical = sum(r.summary.get("critical", 0) for r in results)
    major = sum(r.summary.get("major", 0) for r in results)
    minor = sum(r.summary.get("minor", 0) for r in results)

    print(f"总病历数: {len(records)}")
    print(f"总问题数: {total_issues}")
    print(f"  - 严重: {critical}")
    print(f"  - 较重: {major}")
    print(f"  - 轻微: {minor}")

    # 显示 LLM 统计
    print(f"\n📊 LLM 使用统计:")
    print(f"  API 调用次数: {llm_stats['calls']}")
    print(f"  缓存命中: {llm_stats['cached']}")
    print(f"  总 token 数: {llm_stats['tokens']}")
    print(f"  失败次数: {llm_stats['failed']}")

    # 成本估算
    cost_estimate = llm_stats['tokens'] * 0.000001  # 假设 $1/1M tokens
    print(f"  估算成本: ${cost_estimate:.4f}")
    print()


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="质控预演器 - LLM 增强分析演示")
    parser.add_argument("input", help="输入文件路径（JSON 或文本格式）")
    parser.add_argument("-o", "--output", help="输出文件路径（可选）")
    parser.add_argument("--provider", choices=["openai", "dashscope"], default="openai",
                        help="LLM 提供商（openai 或 dashscope，默认: openai）")

    args = parser.parse_args()

    # 检查输入文件
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"❌ 错误: 输入文件不存在 - {args.input}")
        sys.exit(1)

    # 运行演示
    demo_llm_analysis(args.input, args.output, args.provider)


if __name__ == "__main__":
    main()
