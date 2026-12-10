"""全局配置中心。

用 pydantic-settings 从环境变量 / `.env` 文件读取配置，`get_settings()` 以进程内单例
（`@lru_cache`）返回，避免重复解析。所有领域与基础设施统一从这里取配置，不散落硬编码。
"""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用配置。字段名会映射为大写环境变量（如 `DATABASE_URL`、`LLM_PROVIDER`）。

    `Literal` 类型约束了可选值，配置非法值会在启动时由 pydantic 报错。
    """

    # ---- 基础 ----
    app_name: str = "ai-assistant-platform"
    env: str = "dev"

    # ---- 数据库 ----
    database_url: str = "sqlite:///./data/app.db"

    # ---- LLM（统一走 LLMPort；provider 决定用真实 DeepSeek 还是 Fake） ----
    llm_provider: Literal["deepseek", "fake"] = "fake"
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-chat"
    llm_timeout_seconds: int = 60
    llm_max_retries: int = 1

    # ---- 嵌入模型（向量化；provider 决定本地 BGE-M3 还是阿里 DashScope 在线） ----
    embedding_model: str = "BAAI/bge-m3"
    embedding_provider: Literal["bge_m3", "dashscope"] = "dashscope"
    dashscope_api_key: str = ""
    dashscope_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    dashscope_embedding_model: str = "text-embedding-v4"

    # ---- 向量检索（Milvus） ----
    milvus_uri: str = ""
    retrieval_mode: Literal["dense", "hybrid"] = "dense"
    sales_faq_top_k: int = 4

    # ---- 外部课程分类接口（销售助手课程推荐） ----
    subject_api_url: str = "https://www.mbz-edu.cn/eduservice/subject/getAllSubject"
    course_list_api_url: str = (
        "https://www.mbz-edu.cn/eduservice/coursefront/getFrontCourseList/1/12/undefined"
    )

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    """返回进程内唯一的 Settings 实例（带缓存）。"""
    return Settings()
