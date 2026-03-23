"""
CLI 功能测试
"""

import pytest
import subprocess
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent


class TestCLI:
    """测试 CLI 命令"""

    def test_cli_help(self):
        """测试帮助命令"""
        result = subprocess.run(
            [sys.executable, "-m", "src.cli", "--help"],
            cwd=str(project_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        assert result.returncode == 0, f"Command failed: {result.stderr}"
        assert result.stdout is not None, "No stdout output"
        assert "质控预演器" in result.stdout
        assert "analyze" in result.stdout
        assert "batch" in result.stdout
        assert "list-rules" in result.stdout

    def test_analyze_command_help(self):
        """测试 analyze 子命令帮助"""
        result = subprocess.run(
            [sys.executable, "-m", "src.cli", "analyze", "--help"],
            cwd=str(project_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        assert result.returncode == 0, f"Command failed: {result.stderr}"
        assert result.stdout is not None, "No stdout output"
        assert "--input" in result.stdout
        assert "--output" in result.stdout
        assert "--format" in result.stdout

    def test_batch_command_help(self):
        """测试 batch 子命令帮助"""
        result = subprocess.run(
            [sys.executable, "-m", "src.cli", "batch", "--help"],
            cwd=str(project_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        assert result.returncode == 0, f"Command failed: {result.stderr}"
        assert result.stdout is not None, "No stdout output"
        assert "--input" in result.stdout
        assert "--output" in result.stdout

    def test_list_rules_command(self):
        """测试 list-rules 命令"""
        result = subprocess.run(
            [sys.executable, "-m", "src.cli", "list-rules"],
            cwd=str(project_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        assert result.returncode == 0, f"Command failed: {result.stderr}"
        assert result.stdout is not None, "No stdout output"
        # 应该显示规则列表
        assert "Rule" in result.stdout or "规则" in result.stdout

    def test_analyze_single_file(self):
        """测试单文件分析"""
        input_path = str(project_root / "data" / "examples" / "sample_abnormal.json")

        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "src.cli",
                "analyze",
                "--input",
                input_path,
                "--format",
                "json",
            ],
            cwd=str(project_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

        assert result.returncode == 0, f"Command failed: {result.stderr}"
        assert result.stdout is not None, "No stdout output"
        # 应该包含分析结果
        assert "issues" in result.stdout or "问题" in result.stdout

    def test_invalid_input_file(self):
        """测试无效输入文件"""
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "src.cli",
                "analyze",
                "--input",
                "/nonexistent/path.json",
            ],
            cwd=str(project_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

        # 应该返回错误
        assert result.returncode != 0

    def test_verbose_mode(self):
        """测试详细模式"""
        input_path = str(project_root / "data" / "examples" / "sample_abnormal.json")

        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "src.cli",
                "analyze",
                "--input",
                input_path,
                "--verbose",
            ],
            cwd=str(project_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

        assert result.returncode == 0, f"Command failed: {result.stderr}"
        assert result.stdout is not None, "No stdout output"
        # 详细模式应该有更多信息
        assert "规则引擎" in result.stdout or "规则" in result.stdout
