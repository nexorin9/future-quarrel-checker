"""病历加载器自定义异常。

这个模块定义了病历加载过程中可能遇到的各种异常类型。
"""

from typing import Optional


class LoaderError(Exception):
    """加载器基础异常类。

    所有加载器自定义异常都继承自此类。
    """

    def __init__(self, message: str, details: Optional[dict] = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}


class FileNotFoundError(LoaderError):
    """文件未找到异常。

    当指定的文件路径不存在时抛出。
    """

    def __init__(self, filepath: str, message: Optional[str] = None):
        super().__init__(message or f"文件不存在: {filepath}", {"filepath": filepath})
        self.filepath = filepath


class FormatError(LoaderError):
    """文件格式异常。

    当文件格式不符合预期时抛出。
    """

    def __init__(self, filepath: str, expected_format: str, details: Optional[dict] = None):
        super().__init__(
            f"文件格式错误 - 文件 {filepath} 不是有效的 {expected_format} 格式",
            {"filepath": filepath, "expected_format": expected_format, **(details or {})},
        )
        self.filepath = filepath
        self.expected_format = expected_format


class ValidationError(LoaderError):
    """数据验证异常。

    当加载的数据不符合病历模型规范时抛出。
    """

    def __init__(self, message: str, errors: Optional[list] = None):
        super().__init__(message or "数据验证失败", {"errors": errors or []})
        self.errors = errors or []


class DatabaseError(LoaderError):
    """数据库操作异常。

    当数据库连接或查询失败时抛出。
    """

    def __init__(self, message: str, database: Optional[str] = None, query: Optional[str] = None):
        super().__init__(message or "数据库操作失败", {"database": database, "query": query})
        self.database = database
        self.query = query


class ConfigurationError(LoaderError):
    """配置错误异常。

    当加载器配置不正确或缺少必要配置时抛出。
    """

    def __init__(self, message: str, missing_keys: Optional[list] = None):
        super().__init__(message or "配置错误", {"missing_keys": missing_keys or []})
        self.missing_keys = missing_keys or []


class UnsupportedFormatError(LoaderError):
    """不支持的格式异常。

    当尝试加载不支持的文件格式时抛出。
    """

    def __init__(self, filepath: str, supported_formats: Optional[list] = None):
        super().__init__(
            f"不支持的文件格式: {filepath}",
            {"filepath": filepath, "supported_formats": supported_formats or []},
        )
        self.filepath = filepath
        self.supported_formats = supported_formats or []


class PermissionError(LoaderError):
    """文件权限异常。

    当没有足够的权限读取文件时抛出。
    """

    def __init__(self, filepath: str):
        super().__init__(f"没有权限读取文件: {filepath}", {"filepath": filepath})
        self.filepath = filepath


class NetworkError(LoaderError):
    """网络异常。

    当数据库连接失败或网络请求失败时抛出。
    """

    def __init__(self, message: str, host: Optional[str] = None, port: Optional[int] = None):
        super().__init__(message or "网络错误", {"host": host, "port": port})
        self.host = host
        self.port = port
