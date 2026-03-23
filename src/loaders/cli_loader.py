"""命令行输入加载器。

从命令行参数或标准输入读取病历数据。
"""

import json
import sys
from typing import Generator, List

from ..models.schemas import MedicalRecord
from ..utils.helper import validate_and_create_record
from .exceptions import UnsupportedFormatError, ValidationError


def load_from_stdin() -> MedicalRecord:
    """从标准输入读取病历数据。

    期望输入为 JSON 格式。

    Returns:
        MedicalRecord 对象

    Raises:
        ValidationError: 输入不是有效的 JSON 或缺少必要字段
    """
    try:
        input_data = sys.stdin.read()
        data = json.loads(input_data)
    except json.JSONDecodeError as e:
        raise ValidationError(f"标准输入不是有效的 JSON: {e}") from None

    return validate_and_create_record(data, "stdin")


def load_from_arg(arg: str) -> MedicalRecord:
    """从命令行参数读取病历数据。

    支持两种格式：
    1. JSON 字符串：直接解析
    2. 文件路径：读取文件内容

    Args:
        arg: 命令行参数

    Returns:
        MedicalRecord 对象
    """
    # 尝试直接解析为 JSON
    try:
        data = json.loads(arg)
        return validate_and_create_record(data, "cli_arg")
    except json.JSONDecodeError:
        pass

    # 尝试作为文件路径
    from .file_loader import load_file

    records = load_file(arg)
    if records:
        return records[0]
    raise ValidationError(f"无法从参数解析病历数据: {arg}")


def load_from_args(args: List[str]) -> List[MedicalRecord]:
    """从多个命令行参数加载病历。

    Args:
        args: 命令行参数列表

    Returns:
        MedicalRecord 列表
    """
    records = []
    for arg in args:
        try:
            record = load_from_arg(arg)
            records.append(record)
        except (ValidationError, UnsupportedFormatError):
            # 跳过无法加载的参数
            continue
    return records


def iter_from_stdin_batch() -> Generator[MedicalRecord, None, None]:
    """从标准输入迭代读取多条病历（JSON Lines 格式）。

    每行一个 JSON 对象。

    Yields:
        MedicalRecord 对象
    """
    for line_num, line in enumerate(sys.stdin, 1):
        line = line.strip()
        if not line:
            continue
        try:
            data = json.loads(line)
            yield validate_and_create_record(data, f"stdin_line_{line_num}")
        except json.JSONDecodeError:
            # 跳过无效行
            continue
        except ValidationError:
            # 跳过验证失败的行
            continue


def iter_from_args_batch(args: List[str]) -> Generator[MedicalRecord, None, None]:
    """从多个参数迭代读取病历（JSON Lines 格式）。

    Args:
        args: 命令行参数列表（每个参数可以是 JSON 字符串或文件路径）

    Yields:
        MedicalRecord 对象
    """
    for arg in args:
        # 尝试作为 JSON 字符串解析
        try:
            data = json.loads(arg)
            if isinstance(data, list):
                for item in data:
                    yield validate_and_create_record(item, "cli_arg_list")
            else:
                yield validate_and_create_record(data, "cli_arg")
        except json.JSONDecodeError:
            # 尝试作为文件路径
            from .file_loader import load_file

            try:
                records = load_file(arg)
                for record in records:
                    yield record
            except Exception:
                continue
