"""数据库加载器。

从关系型数据库加载病历数据。
支持数据库：
- SQLite
- MySQL
- PostgreSQL
"""

import sqlite3
from typing import Any, Dict, List, Optional

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor

    POSTGRES_AVAILABLE = True
except ImportError:
    POSTGRES_AVAILABLE = False

try:
    import pymysql
    from pymysql.cursors import DictCursor

    MYSQL_AVAILABLE = False  # PyMySQL 的 DictCursor 不稳定
    MYSQL_AVAILABLE = True
except ImportError:
    MYSQL_AVAILABLE = False

from ..models.schemas import MedicalRecord
from .exceptions import ConfigurationError, DatabaseError, ValidationError

# 默认 SQL 查询
DEFAULT_SQL = """
SELECT
    patient_id,
    record_id,
    record_type,
    text,
    patient_name,
    patient_age,
    patient_sex,
    admission_date,
    discharge_date,
    created_at,
    updated_at
FROM medical_records
WHERE 1=1
"""

DEFAULT_SQL_WITH_LIMIT = DEFAULT_SQL + " LIMIT :limit"


class BaseDatabaseLoader:
    """数据库加载器基类。

    提供数据库连接和查询的基础功能。
    """

    def __init__(self, connection_info: Dict[str, Any]):
        """初始化数据库加载器。

        Args:
            connection_info: 连接信息字典
        """
        self.connection_info = connection_info
        self.connection = None
        self.db_type = connection_info.get("db_type", "sqlite")

    def connect(self) -> None:
        """建立数据库连接。

        Raises:
            DatabaseError: 连接失败
        """
        raise NotImplementedError

    def disconnect(self) -> None:
        """关闭数据库连接。"""
        if self.connection:
            try:
                self.connection.close()
            except Exception:
                pass
            finally:
                self.connection = None

    def load_records(
        self,
        sql: Optional[str] = None,
        params: Optional[Dict[str, Any]] = None,
        limit: Optional[int] = None,
    ) -> List[MedicalRecord]:
        """从数据库加载病历记录。

        Args:
            sql: SQL 查询语句（None 使用默认查询）
            params: 查询参数
            limit: 限制返回记录数

        Returns:
            MedicalRecord 列表
        """
        raise NotImplementedError

    def load_by_patient_id(self, patient_id: str) -> List[MedicalRecord]:
        """根据患者ID加载病历。

        Args:
            patient_id: 患者ID

        Returns:
            MedicalRecord 列表
        """
        sql = DEFAULT_SQL + " WHERE patient_id = :patient_id"
        return self.load_records(sql, {"patient_id": patient_id})

    def load_by_date_range(self, start_date: str, end_date: str) -> List[MedicalRecord]:
        """根据日期范围加载病历。

        Args:
            start_date: 开始日期（字符串格式）
            end_date: 结束日期（字符串格式）

        Returns:
            MedicalRecord 列表
        """
        sql = DEFAULT_SQL + " WHERE admission_date BETWEEN :start_date AND :end_date"
        return self.load_records(sql, {"start_date": start_date, "end_date": end_date})

    def count_records(self) -> int:
        """获取记录总数。

        Returns:
            记录数
        """
        raise NotImplementedError


class SQLiteLoader(BaseDatabaseLoader):
    """SQLite 数据库加载器。"""

    def __init__(self, connection_info: Dict[str, Any]):
        """初始化 SQLite 加载器。

        Args:
            connection_info: 连接信息，必须包含 "database" 键
        """
        super().__init__(connection_info)
        if "database" not in connection_info:
            raise ConfigurationError("SQLite 连接信息必须包含 'database' 键", ["database"])
        self.database = connection_info["database"]

    def connect(self) -> None:
        """建立 SQLite 数据库连接。"""
        if self.connection is None:
            try:
                self.connection = sqlite3.connect(self.database)
                self.connection.row_factory = sqlite3.Row
            except sqlite3.Error as e:
                raise DatabaseError(
                    f"无法连接到 SQLite 数据库: {self.database}", self.db_type, str(e)
                ) from None

    def load_records(
        self,
        sql: Optional[str] = None,
        params: Optional[Dict[str, Any]] = None,
        limit: Optional[int] = None,
    ) -> List[MedicalRecord]:
        """从 SQLite 数据库加载病历记录。

        Args:
            sql: SQL 查询语句
            params: 查询参数
            limit: 限制返回记录数

        Returns:
            MedicalRecord 列表
        """
        if self.connection is None:
            self.connect()

        if sql is None:
            sql = DEFAULT_SQL_WITH_LIMIT
            params = {"limit": limit} if limit else {}

        records = []
        cursor = None

        try:
            cursor = self.connection.cursor()

            # 执行查询
            if params:
                cursor.execute(sql, params)
            else:
                cursor.execute(sql)

            # 获取结果
            rows = cursor.fetchall()

            for row in rows:
                try:
                    record_data = dict(row)
                    records.append(validate_and_create_record(record_data, "sqlite"))
                except ValidationError:
                    continue

        except sqlite3.Error as e:
            raise DatabaseError(f"数据库查询失败: {str(e)}", self.db_type, sql) from None
        finally:
            if cursor:
                cursor.close()

        return records

    def count_records(self) -> int:
        """获取记录总数。

        Returns:
            记录数
        """
        if self.connection is None:
            self.connect()

        cursor = None
        try:
            cursor = self.connection.cursor()
            cursor.execute("SELECT COUNT(*) FROM medical_records")
            return cursor.fetchone()[0]
        except sqlite3.Error as e:
            raise DatabaseError(f"获取记录数失败: {str(e)}", self.db_type) from None
        finally:
            if cursor:
                cursor.close()


class MySQLLoader(BaseDatabaseLoader):
    """MySQL 数据库加载器。"""

    def __init__(self, connection_info: Dict[str, Any]):
        """初始化 MySQL 加载器。

        Args:
            connection_info: 连接信息，必须包含：
                - host: 主机地址
                - port: 端口号
                - user: 用户名
                - password: 密码
                - database: 数据库名
        """
        super().__init__(connection_info)

        required_keys = ["host", "port", "user", "password", "database"]
        missing_keys = [k for k in required_keys if k not in connection_info]
        if missing_keys:
            raise ConfigurationError("MySQL 连接信息缺少必要键", missing_keys)

    def connect(self) -> None:
        """建立 MySQL 数据库连接。"""
        if self.connection is None:
            if not MYSQL_AVAILABLE:
                raise DatabaseError("MySQL 支持未安装，请运行: pip install pymysql", self.db_type)

            try:
                self.connection = pymysql.connect(
                    host=self.connection_info["host"],
                    port=self.connection_info["port"],
                    user=self.connection_info["user"],
                    password=self.connection_info["password"],
                    database=self.connection_info["database"],
                    cursorclass=DictCursor,
                )
            except pymysql.MySQLError as e:
                raise DatabaseError(
                    f"无法连接到 MySQL 数据库: {self.connection_info['host']}:{self.connection_info['port']}",
                    self.db_type,
                    str(e),
                ) from None

    def load_records(
        self,
        sql: Optional[str] = None,
        params: Optional[Dict[str, Any]] = None,
        limit: Optional[int] = None,
    ) -> List[MedicalRecord]:
        """从 MySQL 数据库加载病历记录。

        Args:
            sql: SQL 查询语句
            params: 查询参数
            limit: 限制返回记录数

        Returns:
            MedicalRecord 列表
        """
        if self.connection is None:
            self.connect()

        if sql is None:
            sql = DEFAULT_SQL_WITH_LIMIT

        records = []
        cursor = None

        try:
            cursor = self.connection.cursor()

            # 执行查询
            if params:
                cursor.execute(sql, params)
            else:
                cursor.execute(sql)

            # 获取结果
            rows = cursor.fetchall()

            for row in rows:
                try:
                    record_data = dict(row)
                    # 处理日期类型
                    for key in ["admission_date", "discharge_date", "created_at", "updated_at"]:
                        if key in record_data and record_data[key]:
                            if hasattr(record_data[key], "isoformat"):
                                record_data[key] = record_data[key].isoformat()
                    records.append(validate_and_create_record(record_data, "mysql"))
                except ValidationError:
                    continue

        except pymysql.MySQLError as e:
            raise DatabaseError(f"数据库查询失败: {str(e)}", self.db_type, sql) from None
        finally:
            if cursor:
                cursor.close()

        return records

    def count_records(self) -> int:
        """获取记录总数。

        Returns:
            记录数
        """
        if self.connection is None:
            self.connect()

        cursor = None
        try:
            cursor = self.connection.cursor()
            cursor.execute("SELECT COUNT(*) FROM medical_records")
            result = cursor.fetchone()
            return result["COUNT(*)"] if isinstance(result, dict) else result[0]
        except pymysql.MySQLError as e:
            raise DatabaseError(f"获取记录数失败: {str(e)}", self.db_type) from None
        finally:
            if cursor:
                cursor.close()


class PostgreSQLLoader(BaseDatabaseLoader):
    """PostgreSQL 数据库加载器。"""

    def __init__(self, connection_info: Dict[str, Any]):
        """初始化 PostgreSQL 加载器。

        Args:
            connection_info: 连接信息，必须包含：
                - host: 主机地址
                - port: 端口号
                - user: 用户名
                - password: 密码
                - database: 数据库名
        """
        super().__init__(connection_info)

        required_keys = ["host", "port", "user", "password", "database"]
        missing_keys = [k for k in required_keys if k not in connection_info]
        if missing_keys:
            raise ConfigurationError("PostgreSQL 连接信息缺少必要键", missing_keys)

    def connect(self) -> None:
        """建立 PostgreSQL 数据库连接。"""
        if self.connection is None:
            if not POSTGRES_AVAILABLE:
                raise DatabaseError(
                    "PostgreSQL 支持未安装，请运行: pip install psycopg2-binary", self.db_type
                ) from None

            try:
                self.connection = psycopg2.connect(
                    host=self.connection_info["host"],
                    port=self.connection_info["port"],
                    user=self.connection_info["user"],
                    password=self.connection_info["password"],
                    database=self.connection_info["database"],
                )
                self.connection.cursor_factory = RealDictCursor
            except psycopg2.Error as e:
                raise DatabaseError(
                    f"无法连接到 PostgreSQL 数据库: {self.connection_info['host']}:{self.connection_info['port']}",
                    self.db_type,
                    str(e),
                ) from None

    def load_records(
        self,
        sql: Optional[str] = None,
        params: Optional[Dict[str, Any]] = None,
        limit: Optional[int] = None,
    ) -> List[MedicalRecord]:
        """从 PostgreSQL 数据库加载病历记录。

        Args:
            sql: SQL 查询语句
            params: 查询参数
            limit: 限制返回记录数

        Returns:
            MedicalRecord 列表
        """
        if self.connection is None:
            self.connect()

        if sql is None:
            sql = DEFAULT_SQL_WITH_LIMIT

        records = []
        cursor = None

        try:
            cursor = self.connection.cursor()

            # 执行查询
            if params:
                cursor.execute(sql, params)
            else:
                cursor.execute(sql)

            # 获取结果
            rows = cursor.fetchall()

            for row in rows:
                try:
                    record_data = dict(row)
                    # 处理日期类型
                    for key in ["admission_date", "discharge_date", "created_at", "updated_at"]:
                        if key in record_data and record_data[key]:
                            if hasattr(record_data[key], "isoformat"):
                                record_data[key] = record_data[key].isoformat()
                    records.append(validate_and_create_record(record_data, "postgresql"))
                except ValidationError:
                    continue

        except psycopg2.Error as e:
            raise DatabaseError(f"数据库查询失败: {str(e)}", self.db_type, sql) from None
        finally:
            if cursor:
                cursor.close()

        return records

    def count_records(self) -> int:
        """获取记录总数。

        Returns:
            记录数
        """
        if self.connection is None:
            self.connect()

        cursor = None
        try:
            cursor = self.connection.cursor()
            cursor.execute("SELECT COUNT(*) FROM medical_records")
            result = cursor.fetchone()
            return int(result["count"]) if isinstance(result, dict) else int(result[0])
        except psycopg2.Error as e:
            raise DatabaseError(f"获取记录数失败: {str(e)}", self.db_type) from None
        finally:
            if cursor:
                cursor.close()


def create_loader(connection_info: Dict[str, Any]) -> BaseDatabaseLoader:
    """创建数据库加载器。

    根据连接信息自动选择合适的加载器类型。

    Args:
        connection_info: 连接信息

    Returns:
        BaseDatabaseLoader 子类实例

    Raises:
        ConfigurationError: 无法确定数据库类型或缺少必要配置
    """
    db_type = connection_info.get("db_type", "").lower()

    if db_type == "sqlite":
        return SQLiteLoader(connection_info)
    elif db_type == "mysql":
        return MySQLLoader(connection_info)
    elif db_type == "postgresql" or db_type == "postgres":
        return PostgreSQLLoader(connection_info)
    elif "database" in connection_info and connection_info["database"].endswith(".db"):
        # 推测为 SQLite
        return SQLiteLoader(connection_info)
    else:
        raise ConfigurationError(
            "无法确定数据库类型，请在 connection_info 中指定 'db_type' 键", ["db_type"]
        )


# 帮助函数
def validate_and_create_record(data: dict, source: str = "unknown") -> MedicalRecord:
    """验证数据并创建 MedicalRecord 对象。

    Args:
        data: 字典数据
        source: 数据来源标识

    Returns:
        MedicalRecord 对象

    Raises:
        ValidationError: 数据验证失败
    """
    required_fields = ["patient_id", "record_id", "record_type", "text"]

    # 检查必需字段
    missing_fields = [field for field in required_fields if field not in data or not data[field]]
    if missing_fields:
        raise ValidationError(
            f"缺少必需字段: {', '.join(missing_fields)}",
            {"missing_fields": missing_fields, "source": source},
        )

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
            admission_date=data.get("admission_date"),
            discharge_date=data.get("discharge_date"),
            created_at=data.get("created_at"),
            updated_at=data.get("updated_at"),
            metadata=data.get("metadata"),
        )
    except Exception as e:
        raise ValidationError(
            f"创建病历对象失败: {e}", {"raw_data": data, "source": source}
        ) from None
