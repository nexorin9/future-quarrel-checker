#!/usr/bin/env python3
"""
批量分析演示脚本

演示如何使用质控预演器批量分析多个病历文件。
支持目录遍历和 JSON Lines 格式输出。
"""

import argparse
import json
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.loaders import load_directory
from src.engine.analyzer import create_analyzer
from src.exporters import JSONExporter


def demo_batch_analysis(input_dir: str, output_path: str, use_llm: bool = False):
    """
    批量分析目录中的所有病历文件

    Args:
        input_dir: 输入目录路径
        output_path: 输出文件路径（JSON Lines 格式）
        use_llm: 是否使用 LLM 增强分析
    """
    print(f"\n{'='*60}")
    print("质控预演器 - 批量分析演示")
    print(f"{'='*60}\n")

    # 加载目录中的病历
    print(f"📁 扫描目录: {input_dir}")
    try:
        records = load_directory(input_dir)
        if not records:
            print("❌ 错误: 未找到任何病历文件")
            return
        print(f"✅ 找到 {len(records)} 个病历文件")
    except Exception as e:
        print(f"❌ 错误: 加载目录失败 - {e}")
        return

    # 创建分析器
    print("\n⚙️  创建分析器...")
    try:
        analyzer = create_analyzer()
        print("✅ 分析器创建成功")
    except Exception as e:
        print(f"❌ 错误: 创建分析器失败 - {e}")
        return

    # 批量分析
    print(f"\n🔍 开始批量分析...")
    results = []
    errors = []

    for i, record in enumerate(records, 1):
        print(f"  [{i}/{len(records)}] 分析 {record.record_id}...", end=" ")

        try:
            result = analyzer.analyze(record)
            results.append(result)
            issues_count = len(result.issues)
            status = f"⚠️ {issues_count} 个问题" if issues_count > 0 else "✅ 无问题"
            print(status)
        except Exception as e:
            errors.append((record.record_id, str(e)))
            print(f"❌ 失败: {e}")

    # 输出结果
    print(f"\n💾 保存结果到: {output_path}")
    try:
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        # 使用 JSON Lines 格式输出
        with open(output_file, 'w', encoding='utf-8') as f:
            for result in results:
                f.write(json.dumps(result.model_dump(), ensure_ascii=False) + '\n')

        print(f"✅ 成功保存 {len(results)} 个分析结果")

    except Exception as e:
        print(f"❌ 错误: 保存文件失败 - {e}")
        return

    # 显示摘要
    print(f"\n{'='*60}")
    print("批量分析完成!")
    print(f"{'='*60}")

    total_issues = sum(len(r.issues) for r in results)
    critical = sum(r.summary.get("critical", 0) for r in results)
    major = sum(r.summary.get("major", 0) for r in results)
    minor = sum(r.summary.get("minor", 0) for r in results)

    print(f"处理文件数: {len(records)}")
    print(f"成功分析: {len(results)}")
    print(f"失败: {len(errors)}")
    print(f"总问题数: {total_issues}")
    print(f"  - 严重: {critical}")
    print(f"  - 较重: {major}")
    print(f"  - 轻微: {minor}")

    if errors:
        print(f"\n失败清单:")
        for record_id, error in errors:
            print(f"  - {record_id}: {error}")
    print()


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="质控预演器 - 批量分析演示")
    parser.add_argument("input", help="输入目录路径（包含病历文件）")
    parser.add_argument("-o", "--output", default="output/batch_results.jsonl",
                        help="输出文件路径（JSON Lines 格式，默认: output/batch_results.jsonl）")
    parser.add_argument("--llm", action="store_true", help="启用 LLM 增强分析（需要 API Key）")

    args = parser.parse_args()

    # 检查输入目录
    input_dir = Path(args.input)
    if not input_dir.exists():
        print(f"❌ 错误: 输入目录不存在 - {args.input}")
        sys.exit(1)

    if not input_dir.is_dir():
        print(f"❌ 错误: 输入路径不是目录 - {args.input}")
        sys.exit(1)

    # 运行演示
    demo_batch_analysis(args.input, args.output, args.llm)


if __name__ == "__main__":
    main()
