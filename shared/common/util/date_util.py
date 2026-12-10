"""通用日期工具。

统一时间获取与 ISO 格式化的静态工具集合。
"""

from datetime import datetime, timezone


class DateUtil:
    """日期时间的静态工具集合。"""

    @staticmethod
    def now() -> datetime:
        """返回当前 UTC 时间（带时区信息）。"""
        return datetime.now(timezone.utc)

    @staticmethod
    def now_iso() -> str:
        """返回当前 UTC 时间的 ISO 8601 字符串。"""
        return DateUtil.now().isoformat()

    @staticmethod
    def to_iso(dt: datetime) -> str:
        """把任意 datetime 转为 ISO 8601 字符串。"""
        return dt.isoformat()
