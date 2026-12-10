"""SQLAlchemy 声明基类与时间工具。

所有 ORM 模型都继承这里的 `Base`；时间字段统一存 naive UTC（无时区信息），
并额外提供中国时区（UTC+8）自然日的边界计算，供「每日限额」这类业务规则使用。
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import DeclarativeBase

# 中国标准时间（UTC+8）
CHINA_TZ = timezone(timedelta(hours=8))


def utcnow() -> datetime:
    """返回当前 naive UTC 时间（去掉时区信息，作为数据库默认时间戳）。"""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def china_today_start_utc() -> datetime:
    """返回中国时区（UTC+8）今天 00:00 对应的 naive UTC 时间，用于「每日」配额边界。

    例如中国时间 2026-12-10 15:00，返回的是 2026-12-09 16:00（naive UTC），
    与库里存的 naive UTC 时间直接可比，从而把「一天」按中国自然日划分。
    """
    now_cst = datetime.now(CHINA_TZ)
    today_cst = now_cst.replace(hour=0, minute=0, second=0, microsecond=0)
    return today_cst.astimezone(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    """所有 ORM 模型的声明基类（继承它即可被 Alembic 自动发现建表）。"""

    pass
