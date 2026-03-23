"""辅助函数模块。

提供时间处理、文件操作等常用辅助功能。
"""

import csv
import hashlib
import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union


def timestamp() -> str:
    """获取当前时间戳（字符串格式）。

    Returns:
        格式化的时间字符串（YYYY-MM-DD HH:MM:SS）
    """
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def timestamp_num() -> int:
    """获取当前时间戳（数字格式）。

    Returns:
        Unix 时间戳（秒）
    """
    return int(datetime.now().timestamp())


def format_datetime(dt: datetime, fmt: str = "%Y-%m-%d %H:%M:%S") -> str:
    """格式化 datetime 对象。

    Args:
        dt: datetime 对象
        fmt: 格式字符串

    Returns:
        格式化后的时间字符串
    """
    return dt.strftime(fmt)


def parse_datetime(date_str: str, fmt: str = "%Y-%m-%d %H:%M:%S") -> datetime:
    """解析时间字符串。

    Args:
        date_str: 时间字符串
        fmt: 格式字符串

    Returns:
        datetime 对象
    """
    return datetime.strptime(date_str, fmt)


def today() -> date:
    """获取今天日期。

    Returns:
        今天日期
    """
    return date.today()


def days_between(start: datetime, end: datetime) -> int:
    """计算两个日期之间的天数。

    Args:
        start: 开始时间
        end: 结束时间

    Returns:
        相差的天数
    """
    return (end - start).days


def file_exists(path: Union[str, Path]) -> bool:
    """检查文件是否存在。

    Args:
        path: 文件路径

    Returns:
        True 如果文件存在
    """
    return Path(path).exists()


def file_size(path: Union[str, Path]) -> int:
    """获取文件大小（字节）。

    Args:
        path: 文件路径

    Returns:
        文件大小（字节）
    """
    return Path(path).stat().st_size


def ensure_dir(path: Union[str, Path]) -> Path:
    """确保目录存在，不存在则创建。

    Args:
        path: 目录路径

    Returns:
        Path 对象
    """
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def delete_file(path: Union[str, Path]) -> bool:
    """删除文件。

    Args:
        path: 文件路径

    Returns:
        True 如果删除成功
    """
    try:
        Path(path).unlink()
        return True
    except (FileNotFoundError, OSError):
        return False


def read_json(path: Union[str, Path]) -> Dict[str, Any]:
    """读取 JSON 文件。

    Args:
        path: 文件路径

    Returns:
        JSON 数据（字典）
    """
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def write_json(
    path: Union[str, Path],
    data: Dict[str, Any],
    indent: int = 2,
    ensure_ascii: bool = False,
) -> None:
    """写入 JSON 文件。

    Args:
        path: 文件路径
        data: 数据
        indent: 缩进空格数
        ensure_ascii: 是否转义非 ASCII 字符
    """
    ensure_dir(Path(path).parent)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=indent, ensure_ascii=ensure_ascii)


def read_text(path: Union[str, Path]) -> str:
    """读取文本文件。

    Args:
        path: 文件路径

    Returns:
        文件内容
    """
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def write_text(path: Union[str, Path], content: str) -> None:
    """写入文本文件。

    Args:
        path: 文件路径
        content: 内容
    """
    ensure_dir(Path(path).parent)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def append_text(path: Union[str, Path], content: str) -> None:
    """追加文本到文件。

    Args:
        path: 文件路径
        content: 内容
    """
    ensure_dir(Path(path).parent)
    with open(path, "a", encoding="utf-8") as f:
        f.write(content)


def read_csv(path: Union[str, Path]) -> List[Dict[str, Any]]:
    """读取 CSV 文件。

    Args:
        path: 文件路径

    Returns:
        CSV 数据（字典列表）
    """
    with open(path, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        return list(reader)


def write_csv(
    path: Union[str, Path],
    data: List[Dict[str, Any]],
    fieldnames: Optional[List[str]] = None,
) -> None:
    """写入 CSV 文件。

    Args:
        path: 文件路径
        data: 数据
        fieldnames: 字段名列表（若为 None 则从数据中推断）
    """
    if not data:
        return

    ensure_dir(Path(path).parent)

    if fieldnames is None:
        fieldnames = list(data[0].keys())

    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(data)


def hash_string(text: str, algorithm: str = "md5") -> str:
    """计算字符串哈希值。

    Args:
        text: 字符串
        algorithm: 哈希算法（md5, sha1, sha256）

    Returns:
        哈希值（十六进制字符串）
    """
    h = hashlib.new(algorithm)
    h.update(text.encode("utf-8"))
    return h.hexdigest()


def hash_file(path: Union[str, Path], algorithm: str = "md5") -> str:
    """计算文件哈希值。

    Args:
        path: 文件路径
        algorithm: 哈希算法

    Returns:
        哈希值（十六进制字符串）
    """
    h = hashlib.new(algorithm)
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def list_files(
    directory: Union[str, Path],
    pattern: str = "*",
    recursive: bool = False,
) -> List[Path]:
    """列出目录中的文件。

    Args:
        directory: 目录路径
        pattern: 文件名模式（通配符）
        recursive: 是否递归搜索

    Returns:
        文件路径列表
    """
    dir_path = Path(directory)
    if recursive:
        return list(dir_path.rglob(pattern))
    return list(dir_path.glob(pattern))


def get_file_extension(path: Union[str, Path]) -> str:
    """获取文件扩展名。

    Args:
        path: 文件路径

    Returns:
        扩展名（包含点号，如 .txt）
    """
    return Path(path).suffix


def get_filename(path: Union[str, Path]) -> str:
    """获取文件名（不含路径）。

    Args:
        path: 文件路径

    Returns:
        文件名
    """
    return Path(path).name


def get_base_filename(path: Union[str, Path]) -> str:
    """获取文件名（不含扩展名）。

    Args:
        path: 文件路径

    Returns:
        文件名（不含扩展名）
    """
    return Path(path).stem


def ensure_file_extension(path: Union[str, Path], extension: str) -> Path:
    """确保文件路径有正确的扩展名。

    Args:
        path: 文件路径
        extension: 扩展名（如 .txt）

    Returns:
        带有正确扩展名的 Path 对象
    """
    p = Path(path)
    if p.suffix != extension:
        p = p.with_suffix(extension)
    return p


def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """安全除法，避免除零错误。

    Args:
        numerator: 分子
        denominator: 分母
        default: 分母为 0 时的默认值

    Returns:
        结果
    """
    if denominator == 0:
        return default
    return numerator / denominator


def format_percentage(value: float, decimal_places: int = 2) -> str:
    """格式化百分比。

    Args:
        value: 小数值（0-1）
        decimal_places: 小数位数

    Returns:
        格式化后的百分比字符串
    """
    return f"{value * 100:.{decimal_places}f}%"


def merge_dicts(*dicts: Dict[str, Any]) -> Dict[str, Any]:
    """合并多个字典。

    Args:
        *dicts: 要合并的字典

    Returns:
        合并后的字典（后面的字典覆盖前面的）
    """
    result: Dict[str, Any] = {}
    for d in dicts:
        result.update(d)
    return result


def deep_copy_dict(d: Dict[str, Any]) -> Dict[str, Any]:
    """深拷贝字典。

    Args:
        d: 原字典

    Returns:
        新字典
    """
    return json.loads(json.dumps(d))


def is_dict_empty(d: Dict[str, Any]) -> bool:
    """检查字典是否为空。

    Args:
        d: 字典

    Returns:
        True 如果字典为空或为 None
    """
    return not d


def get_dict_value(d: Dict[str, Any], key: str, default: Any = None) -> Any:
    """安全获取字典值。

    Args:
        d: 字典
        key: 键
        default: 默认值

    Returns:
        值或默认值
    """
    return d.get(key, default)


def set_dict_value(
    d: Dict[str, Any], key: str, value: Any, overwrite: bool = True
) -> Dict[str, Any]:
    """安全设置字典值。

    Args:
        d: 字典
        key: 键
        value: 值
        overwrite: 是否覆盖已存在的键

    Returns:
        修改后的字典
    """
    if not overwrite and key in d:
        return d
    d[key] = value
    return d


# =============================================================================
# 病历数据验证和创建
# =============================================================================


def validate_and_create_record(data: dict, source: str = "unknown") -> Any:
    """验证数据并创建 MedicalRecord 对象。

    Args:
        data: 字典数据
        source: 数据来源标识

    Returns:
        MedicalRecord 对象

    Raises:
        ValidationError: 数据验证失败
    """
    from datetime import datetime

    from ..loaders.exceptions import ValidationError
    from ..models.schemas import MedicalRecord

    required_fields = ["patient_id", "record_id", "record_type", "text"]

    # 检查必需字段
    missing_fields = [field for field in required_fields if field not in data or not data[field]]
    if missing_fields:
        raise ValidationError(
            f"缺少必需字段: {', '.join(missing_fields)}", {"missing_fields": missing_fields}
        )

    # 处理可选字段的 None 值
    def safe_datetime(value):
        """安全处理 datetime 字段，None 或无效值返回当前时间。"""
        if value is None:
            return datetime.utcnow()
        if isinstance(value, datetime):
            return value
        # 尝试解析字符串
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00").replace("Z", ""))
        except (ValueError, TypeError):
            return datetime.utcnow()

    # 创建 MedicalRecord 对象
    try:
        return MedicalRecord(
            patient_id=str(data["patient_id"]),
            record_id=str(data["record_id"]),
            record_type=str(data["record_type"]),
            text=str(data["text"]),
            patient_name=data.get("patient_name"),
            patient_age=data.get("patient_age"),
            patient_sex=data.get("patient_sex"),
            admission_date=safe_datetime(data.get("admission_date")),
            discharge_date=safe_datetime(data.get("discharge_date"))
            if data.get("discharge_date")
            else None,
            created_at=safe_datetime(data.get("created_at")),
            updated_at=safe_datetime(data.get("updated_at")) if data.get("updated_at") else None,
            metadata=data.get("metadata"),
        )
    except Exception as e:
        raise ValidationError(f"创建病历对象失败: {e}", {"raw_data": data}) from None
