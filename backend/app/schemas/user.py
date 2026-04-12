"""用户管理模块请求/响应模型。"""

from datetime import datetime

from pydantic import BaseModel


class UserCreate(BaseModel):
    username: str
    password: str
    role: str  # student / teacher / admin
    name: str
    age: int | None = None
    gender: str | None = None
    phone: str | None = None
    # 学生专用
    student_no: str | None = None
    grade: str | None = None
    class_name: str | None = None
    major: str | None = None
    # 教师/管理员专用
    staff_no: str | None = None


class UserUpdate(BaseModel):
    name: str | None = None
    age: int | None = None
    gender: str | None = None
    phone: str | None = None
    student_no: str | None = None
    grade: str | None = None
    class_name: str | None = None
    major: str | None = None
    staff_no: str | None = None


class UserOut(BaseModel):
    id: int
    username: str
    role: str
    name: str
    age: int | None = None
    gender: str | None = None
    phone: str | None = None
    student_no: str | None = None
    grade: str | None = None
    class_name: str | None = None
    major: str | None = None
    staff_no: str | None = None
    wechat_id: str | None = None
    qq_id: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
