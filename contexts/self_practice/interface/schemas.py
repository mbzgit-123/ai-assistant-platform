"""自主练习接口层请求模型（Pydantic schema）。

`coerce_numbers_to_str` 用于把前端可能传来的数字型 id 统一转成字符串，
避免 id 类型不一致导致查库失败。
"""

from pydantic import BaseModel, ConfigDict


class StartPracticeRequest(BaseModel):
    """从已学视频开始练习的请求体。"""

    model_config = ConfigDict(coerce_numbers_to_str=True)

    studentId: str
    chapterId: str
    videoIds: list[str]
    confirm: bool = False  # 确认复用已有题目（不再重出）
    regenerate: bool = False  # 强制重新出题


class AnswerItem(BaseModel):
    """提交时的单题作答（结构化内容）。"""

    questionId: str
    answerContent: dict


class SubmitPracticeRequest(BaseModel):
    """提交整次练习作答。"""

    practiceId: str
    answers: list[AnswerItem]


class PracticeVideoItem(BaseModel):
    """文档直读出题时携带的视频元信息（仅需 videoId）。"""

    model_config = ConfigDict(coerce_numbers_to_str=True)

    videoId: str = ""


class GeneratePracticeRequest(BaseModel):
    """由前端传入文档直读出题的请求体。"""

    model_config = ConfigDict(coerce_numbers_to_str=True)

    studentId: str
    courseDocument: str
    videos: list[PracticeVideoItem]
    courseId: str = ""
    courseTitle: str = ""


class GradeAnswerItem(BaseModel):
    """批改时的单题作答（自然作答形态）。"""

    questionId: str
    answer: list | str  # 前端自然作答：indefinite 下标数组 / code 答案数组 / 其余字符串


class GradePracticeRequest(BaseModel):
    """批改整次练习作答。"""

    practiceId: str
    answers: list[GradeAnswerItem]


class ChapterExamVideoItem(BaseModel):
    """章节考试携带的视频要点（title + summary 用于融合出题）。"""

    model_config = ConfigDict(coerce_numbers_to_str=True)

    videoId: str = ""
    title: str = ""
    summary: str = ""


class StartChapterExamRequest(BaseModel):
    """开始章节考试的请求体。"""

    model_config = ConfigDict(coerce_numbers_to_str=True)

    studentId: str
    chapterId: str
    videos: list[ChapterExamVideoItem]
    courseId: str = ""
    courseTitle: str = ""
