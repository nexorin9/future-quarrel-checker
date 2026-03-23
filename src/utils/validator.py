"""数据验证工具模块。

提供常用的数据验证功能。
"""

import re
from typing import Any, Dict, List, Optional


class ValidationError(Exception):
    """验证错误异常。"""

    def __init__(self, message: str, field: Optional[str] = None):
        self.message = message
        self.field = field
        super().__init__(self.message)


def validate_required(value: Any, field_name: str) -> bool:
    """验证必填字段。

    Args:
        value: 字段值
        field_name: 字段名称

    Returns:
        True 如果值有效

    Raises:
        ValidationError: 如果值为空
    """
    if value is None or (isinstance(value, str) and not value.strip()):
        raise ValidationError(f"{field_name} 不能为空", field_name)
    return True


def validate_string_length(
    value: str,
    field_name: str,
    min_length: int = 1,
    max_length: Optional[int] = None,
) -> bool:
    """验证字符串长度。

    Args:
        value: 字符串值
        field_name: 字段名称
        min_length: 最小长度
        max_length: 最大长度（可选）

    Returns:
        True 如果长度有效

    Raises:
        ValidationError: 如果长度不符合要求
    """
    if not isinstance(value, str):
        raise ValidationError(f"{field_name} 必须是字符串", field_name)

    if len(value) < min_length:
        raise ValidationError(f"{field_name} 长度不能小于 {min_length}", field_name)

    if max_length and len(value) > max_length:
        raise ValidationError(f"{field_name} 长度不能大于 {max_length}", field_name)

    return True


def validate_id_format(value: str, field_name: str) -> bool:
    """验证 ID 格式（字母数字下划线，以字母开头）。

    Args:
        value: ID 值
        field_name: 字段名称

    Returns:
        True 如果格式有效

    Raises:
        ValidationError: 如果格式无效
    """
    pattern = r"^[a-zA-Z][a-zA-Z0-9_\-]*$"
    if not re.match(pattern, value):
        raise ValidationError(
            f"{field_name} 格式无效（必须以字母开头，包含字母、数字、下划线或横杠）",
            field_name,
        )
    return True


def validate_patient_id(value: str, field_name: str = "patient_id") -> bool:
    """验证患者 ID 格式。

    Args:
        value: 患者 ID
        field_name: 字段名称

    Returns:
        True 如果格式有效

    Raises:
        ValidationError: 如果格式无效
    """
    if not value:
        raise ValidationError(f"{field_name} 不能为空", field_name)

    # 患者 ID 通常由字母开头，后面跟数字
    pattern = r"^[a-zA-Z]\w{5,31}$"
    if not re.match(pattern, value):
        # 也允许纯数字 ID
        pattern2 = r"^\d{6,32}$"
        if not re.match(pattern2, value):
            raise ValidationError(
                f"{field_name} 格式无效（必须是 6-32 位数字或字母开头的字母数字组合）",
                field_name,
            )

    return True


def validate_record_id(value: str, field_name: str = "record_id") -> bool:
    """验证病历 ID 格式。

    Args:
        value: 病历 ID
        field_name: 字段名称

    Returns:
        True 如果格式有效

    Raises:
        ValidationError: 如果格式无效
    """
    if not value:
        raise ValidationError(f"{field_name} 不能为空", field_name)

    # 病历 ID 格式：记录类型-日期-序号 或类似格式
    patterns = [
        r"^rec[-_][a-z0-9]{6,}$",  # rec-xxxxxx
        r"^[a-zA-Z]{2,4}\d{6,10}$",  # 入院记录123456
        r"^[a-f0-9]{8,}$",  # UUID 或哈希
    ]

    if not any(re.match(p, value) for p in patterns):
        raise ValidationError(
            f"{field_name} 格式无效（不满足常见病历 ID 格式）",
            field_name,
        )

    return True


def validate_confidence(value: float, field_name: str = "confidence") -> bool:
    """验证置信度（0-1）。

    Args:
        value: 置信度值
        field_name: 字段名称

    Returns:
        True 如果值在 0-1 范围内

    Raises:
        ValidationError: 如果值超出范围
    """
    if not isinstance(value, (int, float)):
        raise ValidationError(f"{field_name} 必须是数字", field_name)

    if value < 0 or value > 1:
        raise ValidationError(f"{field_name} 必须在 0-1 范围内（当前值: {value}）", field_name)

    return True


def validate_severity(value: str, field_name: str = "severity") -> bool:
    """验证严重程度。

    Args:
        value: 严重程度值
        field_name: 字段名称

    Returns:
        True 如果值有效

    Raises:
        ValidationError: 如果值无效
    """
    valid_severities = ["critical", "major", "minor", "suggestion"]

    if value not in valid_severities:
        raise ValidationError(
            f"{field_name} 无效（必须是 {', '.join(valid_severities)} 之一）",
            field_name,
        )

    return True


def validate_issue_type(value: str, field_name: str = "type") -> bool:
    """验证质控问题类型。

    Args:
        value: 问题类型值
        field_name: 字段名称

    Returns:
        True 如果值有效

    Raises:
        ValidationError: 如果值无效
    """
    valid_types = [
        "time_inconsistency",
        "missing_field",
        "logic_conflict",
        "referential_integrity",
        "format_issue",
        "signature_issue",
        "diagnosis_issue",
        "examination_issue",
        "treatment_issue",
    ]

    if value not in valid_types:
        raise ValidationError(
            f"{field_name} 无效（必须是有效的质控问题类型）",
            field_name,
        )

    return True


def validate_email(value: str, field_name: str = "email") -> bool:
    """验证邮箱格式。

    Args:
        value: 邮箱地址
        field_name: 字段名称

    Returns:
        True 如果格式有效

    Raises:
        ValidationError: 如果格式无效
    """
    pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    if not re.match(pattern, value):
        raise ValidationError(f"{field_name} 格式无效", field_name)

    return True


def validate_mobile(value: str, field_name: str = "mobile") -> bool:
    """验证手机号格式。

    Args:
        value: 手机号
        field_name: 字段名称

    Returns:
        True 如果格式有效

    Raises:
        ValidationError: 如果格式无效
    """
    pattern = r"^1[3-9]\d{9}$"
    if not re.match(pattern, value):
        raise ValidationError(f"{field_name} 格式无效（必须是 11 位手机号）", field_name)

    return True


def validate_chinese_name(value: str, field_name: str = "name") -> bool:
    """验证中文姓名格式。

    Args:
        value: 姓名
        field_name: 字段名称

    Returns:
        True 如果格式有效

    Raises:
        ValidationError: 如果格式无效
    """
    if not value:
        raise ValidationError(f"{field_name} 不能为空", field_name)

    # 中文姓名：2-4 个中文字符
    pattern = r"^[\u4e00-\u9fa5]{2,4}$"
    if not re.match(pattern, value):
        raise ValidationError(f"{field_name} 格式无效（必须是 2-4 个中文字符）", field_name)

    return True


def validate_dict_keys(
    data: Dict[str, Any], required_keys: List[str], field_name: str = "data"
) -> bool:
    """验证字典是否包含所有必填键。

    Args:
        data: 字典数据
        required_keys: 必填键列表
        field_name: 字段名称

    Returns:
        True 如果所有键都存在

    Raises:
        ValidationError: 如果缺少必填键
    """
    missing_keys = [key for key in required_keys if key not in data]
    if missing_keys:
        raise ValidationError(f"{field_name} 缺少必填字段: {', '.join(missing_keys)}", field_name)
    return True


def validate_age(value: int, field_name: str = "age") -> bool:
    """验证年龄。

    Args:
        value: 年龄
        field_name: 字段名称

    Returns:
        True 如果值有效

    Raises:
        ValidationError: 如果值无效
    """
    if not isinstance(value, (int, float)):
        raise ValidationError(f"{field_name} 必须是数字", field_name)

    age = int(value)
    if age < 0 or age > 150:
        raise ValidationError(f"{field_name} 超出合理范围（0-150）", field_name)

    return True


def validate_sex(value: str, field_name: str = "sex") -> bool:
    """验证性别。

    Args:
        value: 性别
        field_name: 字段名称

    Returns:
        True 如果值有效

    Raises:
        ValidationError: 如果值无效
    """
    valid_sexes = ["男", "女", "未知", "male", "female", "unknown"]
    if value not in valid_sexes:
        raise ValidationError(
            f"{field_name} 无效（必须是男/女/未知或male/female/unknown）",
            field_name,
        )
    return True
