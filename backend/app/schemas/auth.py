"""认证模块请求/响应模型。"""

from pydantic import BaseModel


# ---- 请求体 ----

class LoginRequest(BaseModel):
    username: str
    password: str


class SmsLoginRequest(BaseModel):
    phone: str
    code: str


class ThirdPartyLoginRequest(BaseModel):
    code: str


class SmsSendRequest(BaseModel):
    phone: str


class PasswordChangeRequest(BaseModel):
    old_password: str
    new_password: str


class PasswordResetRequest(BaseModel):
    phone: str
    code: str
    new_password: str


# ---- 响应体 ----

class UserBrief(BaseModel):
    id: int
    username: str
    name: str
    role: str

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    token: str
    user: UserBrief
