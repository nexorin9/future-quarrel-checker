"""病历加载器模块。

提供从多种数据源加载病历数据的功能：
- CLI 输入（stdin 或命令行参数）
- 文件（JSON, JSON Lines, CSV, TXT）
- 数据库（SQLite, MySQL, PostgreSQL）

使用示例:
    # 从文件加载
    from src.loaders import load_file
    records = load_file("data/examples/sample.json")

    # 从 stdin 加载
    from src.loaders.cli_loader import load_from_stdin
    record = load_from_stdin()

    # 从数据库加载
    from src.loaders.database_loader import create_loader
    loader = create_loader({
        "db_type": "sqlite",
        "database": "data/records.db"
    })
    records = loader.load_records()
"""

from .cli_loader import (
    iter_from_args_batch,
    iter_from_stdin_batch,
    load_from_arg,
    load_from_args,
    load_from_stdin,
)
from .database_loader import (
    BaseDatabaseLoader,
    MySQLLoader,
    PostgreSQLLoader,
    SQLiteLoader,
    create_loader,
)
from .exceptions import (
    ConfigurationError,
    DatabaseError,
    FileNotFoundError,
    FormatError,
    LoaderError,
    NetworkError,
    PermissionError,
    UnsupportedFormatError,
    ValidationError,
)
from .file_loader import (
    SUPPORTED_EXTENSIONS,
    iter_load_jsonl,
    load_csv,
    load_directory,
    load_file,
    load_json,
    load_jsonl,
    load_txt,
)

__all__ = [
    # 异常类
    "LoaderError",
    "FileNotFoundError",
    "FormatError",
    "ValidationError",
    "DatabaseError",
    "ConfigurationError",
    "UnsupportedFormatError",
    "PermissionError",
    "NetworkError",
    # CLI 加载器
    "load_from_stdin",
    "load_from_arg",
    "load_from_args",
    "iter_from_stdin_batch",
    "iter_from_args_batch",
    # 文件加载器
    "load_file",
    "load_directory",
    "load_json",
    "load_jsonl",
    "load_csv",
    "load_txt",
    "iter_load_jsonl",
    "SUPPORTED_EXTENSIONS",
    # 数据库加载器
    "BaseDatabaseLoader",
    "SQLiteLoader",
    "MySQLLoader",
    "PostgreSQLLoader",
    "create_loader",
]


def load_records(source: str, **kwargs) -> list:
    """统一的数据加载入口。

    根据源类型自动选择合适的加载器。

    支持的源类型：
    - file: 从文件加载
        load_records("file", filepath="data.json")
    - stdin: 从标准输入加载
        load_records("stdin")
    - cli: 从命令行参数加载
        load_records("cli", args=["data1.json", "data2.json"])
    - directory: 从目录加载
        load_records("directory", path="data/", pattern="*.json")
    - sqlite: 从 SQLite 数据库加载
        load_records("sqlite", database="data.db")
    - mysql: 从 MySQL 数据库加载
        load_records("mysql", host="localhost", port=3306, user="root", password="123456", database="test")
    - postgresql: 从 PostgreSQL 数据库加载
        load_records("postgresql", host="localhost", port=5432, user="postgres", password="123456", database="test")

    Args:
        source: 数据源类型
        **kwargs: 加载参数

    Returns:
        MedicalRecord 列表

    Raises:
        ValueError: 不支持的源类型
        FileNotFoundError: 文件或目录不存在
        DatabaseError: 数据库连接或查询失败
        ValidationError: 数据验证失败
    """
    source_type = source.lower()

    if source_type == "file":
        filepath = kwargs.get("filepath")
        if not filepath:
            raise ValueError("file 源类型需要 'filepath' 参数")
        return load_file(filepath)

    elif source_type == "stdin":
        from .cli_loader import load_from_stdin

        return [load_from_stdin()]

    elif source_type == "cli":
        args = kwargs.get("args", [])
        return load_from_args(args)

    elif source_type == "directory":
        path = kwargs.get("path", ".")
        pattern = kwargs.get("pattern", "*.json")
        return load_directory(path, pattern)

    elif source_type == "sqlite":
        connection_info = {"db_type": "sqlite", "database": kwargs.get("database")}
        loader = create_loader(connection_info)
        return loader.load_records(kwargs.get("sql"), kwargs.get("params"))

    elif source_type == "mysql":
        connection_info = {
            "db_type": "mysql",
            "host": kwargs.get("host", "localhost"),
            "port": kwargs.get("port", 3306),
            "user": kwargs.get("user"),
            "password": kwargs.get("password"),
            "database": kwargs.get("database"),
        }
        loader = create_loader(connection_info)
        return loader.load_records(kwargs.get("sql"), kwargs.get("params"))

    elif source_type == "postgresql":
        connection_info = {
            "db_type": "postgresql",
            "host": kwargs.get("host", "localhost"),
            "port": kwargs.get("port", 5432),
            "user": kwargs.get("user"),
            "password": kwargs.get("password"),
            "database": kwargs.get("database"),
        }
        loader = create_loader(connection_info)
        return loader.load_records(kwargs.get("sql"), kwargs.get("params"))

    else:
        raise ValueError(f"不支持的数据源类型: {source}")
