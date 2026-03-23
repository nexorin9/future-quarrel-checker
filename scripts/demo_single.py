#!/usr/bin/env python3
"""
单文件分析演示脚本

演示如何使用质控预演器分析单个病历文件。
"""

import argparse
import json
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.loaders import load_file
from src.engine.analyzer import create_analyzer
from src.config.settings import settings


def demo_single_file(input_path: str, output_path: str = None, use_llm: bool = False):
    """
    分析单个文件中的病历

    Args:
        input_path: 输入文件路径（JSON 或文本格式）
        output_path: 输出文件路径（可选）
        use_llm: 是否使用 LLM 增强分析
    """
    print(f"\n{'='*60}")
    print("质控预演器 - 单文件分析演示")
    print(f"{'='*60}\n")

    # 加载病历
    print(f"📝 加载病历文件: {input_path}")
    try:
        records = load_file(input_path)
        if not records:
            print("❌ 错误: 未加载到任何病历数据")
            return
        print(f"✅ 成功加载 {len(records)} 个病历")
    except Exception as e:
        print(f"❌ 错误: 加载文件失败 - {e}")
        return

    # 创建分析器
    print("\n⚙️  创建分析器...")
    try:
        analyzer = create_analyzer()
        print("✅ 分析器创建成功")
    except Exception as e:
        print(f"❌ 错误: 创建分析器失败 - {e}")
        return

    # 分析每个病历
    print(f"\n🔍 开始分析...")
    results = []

    for i, record in enumerate(records, 1):
        print(f"\n  分析病历 {i}/{len(records)}: {record.record_id}")

        try:
            result = analyzer.analyze(record)
            results.append(result)

            # 显示分析结果
            if result.issues:
                print(f"    ⚠️  发现 {len(result.issues)} 个质控问题:")
                for j, issue in enumerate(result.issues[:5], 1):  # 只显示前5个
                    severity = issue.severity.upper()
                    desc = issue.description[:80] + "..." if len(issue.description) > 80 else issue.description
                    print(f"      {j}. [{severity}] {desc}")
                if len(result.issues) > 5:
                    print(f"      ... 还有 {len(result.issues) - 5} 个问题未显示")
            else:
                print("    ✅ 未发现质控问题")

        except Exception as e:
            print(f"    ❌ 分析失败: {e}")

    # 输出结果
    output_results = {
        "total_records": len(records),
        "total_issues": sum(len(r.issues) for r in results),
        "results": [r.model_dump() for r in results],
    }

    if output_path:
        print(f"\n💾 保存结果到: {output_path}")
        try:
            output_file = Path(output_path)
            output_file.parent.mkdir(parents=True, exist_ok=True)
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(output_results, f, ensure_ascii=False, indent=2)
            print("✅ 结果保存成功")
        except Exception as e:
            print(f"❌ 错误: 保存文件失败 - {e}")

    # 显示摘要
    print(f"\n{'='*60}")
    print("分析完成!")
    print(f"{'='*60}")
    print(f"总病历数: {len(records)}")
    print(f"总问题数: {output_results['total_issues']}")

    # 统计严重程度
    critical = sum(r.summary.get("critical", 0) for r in results)
    major = sum(r.summary.get("major", 0) for r in results)
    minor = sum(r.summary.get("minor", 0) for r in results)

    print(f"严重: {critical}")
    print(f"较重: {major}")
    print(f"轻微: {minor}")
    print()


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="质控预演器 - 单文件分析演示")
    parser.add_argument("input", help="输入文件路径（JSON 或文本格式）")
    parser.add_argument("-o", "--output", help="输出文件路径（可选）")
    parser.add_argument("--llm", action="store_true", help="启用 LLM 增强分析（需要 API Key）")

    args = parser.parse_args()

    # 检查输入文件
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"❌ 错误: 输入文件不存在 - {args.input}")
        sys.exit(1)

    # 运行演示
    demo_single_file(args.input, args.output, args.llm)


if __name__ == "__main__":
    main()
