"""课程管理、选课、课表、统计模块请求/响应模型。"""

from datetime import datetime

from pydantic import BaseModel


# ---- 课程 CRUD ----

class CourseCreate(BaseModel):
    course_code: str
    name: str
    teacher_id: int
    day_of_week: int
    start_period: int
    end_period: int
    week_schedule: str
    epoch_interval: int = 5


class CourseUpdate(BaseModel):
    name: str | None = None
    teacher_id: int | None = None
    day_of_week: int | None = None
    start_period: int | None = None
    end_period: int | None = None
    week_schedule: str | None = None
    epoch_interval: int | None = None


class CourseOut(BaseModel):
    id: int
    course_code: str
    name: str
    teacher_id: int
    teacher_name: str | None = None
    day_of_week: int
    start_period: int
    end_period: int
    week_schedule: str
    epoch_interval: int
    created_at: datetime

    model_config = {"from_attributes": True}


# ---- 选课 ----

class EnrollOut(BaseModel):
    student_id: int
    course_id: int


# ---- 课表 ----

class ScheduleItem(BaseModel):
    course_id: int
    course_code: str
    name: str
    teacher_name: str
    day_of_week: int
    start_period: int
    end_period: int
    has_class_this_week: bool


class ScheduleResponse(BaseModel):
    week: int
    items: list[ScheduleItem]


class CurrentCourseResponse(BaseModel):
    course_id: int
    course_code: str
    name: str
    teacher_name: str
    epoch_interval: int
    current_epoch: int
    online_count: int
    total_enrolled: int
    epoch_end_ts: float  # 当前 epoch 结束的 UNIX 时间戳（秒）


class ChatMessageOut(BaseModel):
    message_id: int
    user_id: int
    user_name: str
    user_role: str
    content_type: str
    content: str
    created_at: str


# ---- 统计 ----

class ScoreDistribution(BaseModel):
    score_1: int = 0
    score_2: int = 0
    score_3: int = 0
    score_4: int = 0
    score_5: int = 0
    score_6: int = 0


class EpochStatisticsOut(BaseModel):
    epoch_number: int
    participant_count: int
    avg_score: float
    variance: float
    score_distribution: dict[str, int]
    understand_gain: int
    understand_loss: int


class EpochIntervalUpdate(BaseModel):
    epoch_interval: int
