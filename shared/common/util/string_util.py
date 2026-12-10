"""通用字符串工具。

供各领域共享的字符串处理小工具，均为无副作用的纯函数/静态方法。
"""


class StringUtil:
    """字符串处理的静态工具集合。"""

    @staticmethod
    def is_blank(value: str | None) -> bool:
        """判断字符串是否为空（None 或去空白后为空串）。"""
        return value is None or value.strip() == ""

    @staticmethod
    def strip_to_none(value: str | None) -> str | None:
        """去首尾空白；若结果为空串则返回 None，否则返回去空白后的字符串。"""
        if value is None:
            return None
        stripped = value.strip()
        return stripped if stripped else None

    @staticmethod
    def truncate(value: str, max_len: int, suffix: str = "...") -> str:
        """按长度截断，超出部分用 suffix 结尾；未超长则原样返回。"""
        if len(value) <= max_len:
            return value
        return value[:max_len] + suffix
