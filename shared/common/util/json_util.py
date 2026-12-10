"""通用 JSON 工具。

统一 JSON 序列化/反序列化行为：序列化保留中文、失败时给默认值兜底。
"""

import json
from typing import Any


class JsonUtil:
    """JSON 处理的静态工具集合。"""

    @staticmethod
    def dumps(value: Any) -> str:
        """序列化为 JSON 字符串：不转义非 ASCII（中文原样输出），未知类型用 str 兜底。"""
        return json.dumps(value, ensure_ascii=False, default=str)

    @staticmethod
    def loads(value: str, default: Any = None) -> Any:
        """反序列化 JSON；解析失败时返回 default（默认 None），不抛异常。"""
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError, ValueError):
            return default
