"""文件加载器。

从多种文件格式加载病历数据：
- JSON: 单个病历或病历列表
- JSON Lines: 每行一个 JSON 对象
- CSV: CSV 格式病历数据
- TXT: 纯文本病历
"""

import csv
import json
import re
from pathlib import Path
from typing import Generator, List

from ..models.schemas import MedicalRecord
from ..utils.helper import read_json, read_text, validate_and_create_record
from .exceptions import FileNotFoundError, FormatError, UnsupportedFormatError, ValidationError

# 支持的文件扩展名
SUPPORTED_EXTENSIONS = {".json": "json", ".jsonl": "jsonl", ".csv": "csv", ".txt": "txt"}


def load_file(filepath: str) -> List[MedicalRecord]:
    """从文件加载病历数据。

    自动根据文件扩展名选择加载器。

    Args:
        filepath: 文件路径

    Returns:
        MedicalRecord 列表

    Raises:
        FileNotFoundError: 文件不存在
        FormatError: 文件格式错误
        ValidationError: 数据验证失败
    """
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(str(path))

    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFormatError(str(path), list(SUPPORTED_EXTENSIONS.keys()))

    loader_map = {".json": load_json, ".jsonl": load_jsonl, ".csv": load_csv, ".txt": load_txt}

    return loader_map[ext](str(path))


def load_directory(directory: str, pattern: str = "*.json") -> List[MedicalRecord]:
    """从目录加载病历数据。

    Args:
        directory: 目录路径
        pattern: 文件匹配模式

    Returns:
        MedicalRecord 列表
    """
    records = []
    path = Path(directory)

    for file_path in path.glob(pattern):
        try:
            records.extend(load_file(str(file_path)))
        except (FileNotFoundError, FormatError, ValidationError):
            # 跳过无法加载的文件
            continue

    return records


def load_json(filepath: str) -> List[MedicalRecord]:
    """从 JSON 文件加载病历数据。

    支持两种格式：
    1. 单个病历对象：{"patient_id": "...", ...}
    2. 病历数组：[{"patient_id": "...", ...}, ...]

    Args:
        filepath: JSON 文件路径

    Returns:
        MedicalRecord 列表
    """
    try:
        data = read_json(filepath)
    except Exception as e:
        raise FormatError(filepath, "JSON", {"cause": str(e)}) from None

    records = []

    if isinstance(data, dict):
        # 单个病历对象
        records.append(validate_and_create_record(data, filepath))
    elif isinstance(data, list):
        # 病历数组
        for i, item in enumerate(data):
            try:
                records.append(validate_and_create_record(item, f"{filepath}[{i}]"))
            except ValidationError:
                # 跳过验证失败的项
                continue
    else:
        raise FormatError(filepath, "JSON", {"cause": "顶层必须是对象或数组"})

    return records


def load_jsonl(filepath: str) -> List[MedicalRecord]:
    """从 JSON Lines 文件加载病历数据。

    每行一个 JSON 对象。

    Args:
        filepath: JSON Lines 文件路径

    Returns:
        MedicalRecord 列表
    """
    records = []
    text = read_text(filepath)

    for line_num, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue

        try:
            data = json.loads(line)
            records.append(validate_and_create_record(data, f"{filepath}:{line_num}"))
        except json.JSONDecodeError:
            # 跳过无效行
            continue
        except ValidationError:
            # 跳过验证失败的项
            continue

    return records


def load_csv(filepath: str) -> List[MedicalRecord]:
    """从 CSV 文件加载病历数据。

    CSV 需要包含以下列（至少）：
    - patient_id: 患者ID
    - record_id: 病历ID
    - record_type: 病历类型
    - text: 病历文本

    Args:
        filepath: CSV 文件路径

    Returns:
        MedicalRecord 列表
    """
    records = []

    try:
        with open(filepath, "r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)

            # 检查必需列
            required_columns = {"patient_id", "record_id", "record_type", "text"}
            if reader.fieldnames is None:
                raise FormatError(filepath, "CSV", {"cause": "CSV 文件为空"})

            missing_columns = required_columns - set(reader.fieldnames)
            if missing_columns:
                raise FormatError(
                    filepath, "CSV", {"cause": f"缺少必需列: {', '.join(missing_columns)}"}
                )

            for row_num, row in enumerate(reader, 2):  # 从第2行开始（第1行是表头）
                try:
                    data = {
                        "patient_id": row["patient_id"],
                        "record_id": row["record_id"],
                        "record_type": row["record_type"],
                        "text": row["text"],
                    }

                    # 可选字段
                    optional_fields = [
                        "patient_name",
                        "patient_age",
                        "patient_sex",
                        "admission_date",
                        "discharge_date",
                        "metadata",
                    ]
                    for field in optional_fields:
                        if field in row and row[field]:
                            data[field] = row[field]

                    records.append(validate_and_create_record(data, f"{filepath}:{row_num}"))
                except ValidationError:
                    continue
    except Exception as e:
        raise FormatError(filepath, "CSV", {"cause": str(e)}) from None

    return records


def load_txt(filepath: str) -> List[MedicalRecord]:
    """从纯文本文件加载病历数据。

    期望格式：
    ```
    患者ID: xxx
    病历ID: xxx
    病历类型: xxx
    ---
    [病历文本内容]
    ```

    或者只包含纯文本病历内容，使用默认的 patient_id 和 record_id。

    Args:
        filepath: TXT 文件路径

    Returns:
        MedicalRecord 列表
    """
    text = read_text(filepath)
    records = []

    # 尝试解析结构化格式
    structured_records = parse_structured_txt(text, filepath)
    if structured_records:
        return structured_records

    # 非结构化文本，创建单个病历
    records.append(
        MedicalRecord(
            patient_id="unknown",
            record_id=Path(filepath).stem,
            record_type="text",
            text=text.strip(),
            metadata={"source_file": filepath, "parsed_as": "unstructured"},
        )
    )

    return records


def parse_structured_txt(text: str, source: str = "unknown") -> List[MedicalRecord]:
    """解析结构化的文本病历。

    期望格式：
    ```
    患者ID: xxx
    病历ID: xxx
    病历类型: xxx
    ---
    [病历文本内容]
    ```

    Args:
        text: 文本内容
        source: 来源标识

    Returns:
        MedicalRecord 列表
    """
    records = []
    blocks = re.split(r"\n\s*\n", text.strip())

    for block in blocks:
        block = block.strip()
        if not block:
            continue

        # 尝试解析元数据
        metadata_pattern = r"^(患者ID|病历ID|病历类型|患者姓名|患者年龄|患者性别):(.+)$"
        metadata = {}
        content_lines = []

        for line in block.split("\n"):
            line = line.strip()
            match = re.match(metadata_pattern, line)
            if match:
                key, value = match.groups()
                key_map = {
                    "患者ID": "patient_id",
                    "病历ID": "record_id",
                    "病历类型": "record_type",
                    "患者姓名": "patient_name",
                    "患者年龄": "patient_age",
                    "患者性别": "patient_sex",
                }
                if key_map[key]:
                    metadata[key_map[key]] = value.strip()
            elif line.startswith("---") or line == "---":
                continue
            else:
                content_lines.append(line)

        if "patient_id" in metadata and "record_id" in metadata and "record_type" in metadata:
            metadata["text"] = "\n".join(content_lines).strip()
            try:
                records.append(validate_and_create_record(metadata, source))
            except ValidationError:
                continue

    return records


def iter_load_jsonl(filepath: str) -> Generator[MedicalRecord, None, None]:
    """迭代读取 JSON Lines 文件。

    Args:
        filepath: JSON Lines 文件路径

    Yields:
        MedicalRecord 对象
    """
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    yield validate_and_create_record(data, f"{filepath}:{line_num}")
                except (json.JSONDecodeError, ValidationError):
                    continue
    except FileNotFoundError:
        raise FileNotFoundError(filepath) from None


# 支持的文件扩展名导出
__all__ = ["load_file", "load_directory", "SUPPORTED_EXTENSIONS"]
