"""认证模块路由：密码登录、短信登录、第三方 Mock 登录、密码修改与重置。"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import (
    create_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    PasswordChangeRequest,
    PasswordResetRequest,
    SmsSendRequest,
    SmsLoginRequest,
    ThirdPartyLoginRequest,
    TokenResponse,
    UserBrief,
)
from app.schemas.common import R

router = APIRouter(prefix="/api/auth", tags=["认证"])

# Mock 短信验证码（固定值）
MOCK_SMS_CODE = "123456"


def _build_token_response(user: User) -> R[TokenResponse]:
    """构造统一的登录成功响应。"""
    token = create_token(user.id, user.role)
    return R(
        data=TokenResponse(
            token=token,
            user=UserBrief(
                id=user.id,
                username=user.username,
                name=user.name,
                role=user.role,
            ),
        )
    )


# ===================== 密码登录 =====================

@router.post("/login", response_model=R[TokenResponse])
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)) -> R[TokenResponse]:
    result = await db.execute(select(User).where(User.username == body.username))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户名或密码错误")
    return _build_token_response(user)


# ===================== 短信验证码 =====================

@router.post("/sms/send", response_model=R[None])
async def sms_send(body: SmsSendRequest) -> R[None]:
    """发送短信验证码（Mock：始终返回 123456）。"""
    _ = body.phone  # 实际场景中调用短信服务
    return R(msg=f"验证码已发送（Mock: {MOCK_SMS_CODE}）")


@router.post("/login/sms", response_model=R[TokenResponse])
async def login_sms(
    body: SmsLoginRequest, db: AsyncSession = Depends(get_db)
) -> R[TokenResponse]:
    if body.code != MOCK_SMS_CODE:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="验证码错误")
    result = await db.execute(select(User).where(User.phone == body.phone))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="该手机号未注册")
    return _build_token_response(user)


# ===================== 第三方登录 Mock =====================

@router.post("/login/wechat", response_model=R[TokenResponse])
async def login_wechat(
    body: ThirdPartyLoginRequest, db: AsyncSession = Depends(get_db)
) -> R[TokenResponse]:
    """微信登录 Mock：用 code 当作 wechat_id 查找用户。"""
    result = await db.execute(select(User).where(User.wechat_id == body.code))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="该微信账号未绑定")
    return _build_token_response(user)


@router.post("/login/qq", response_model=R[TokenResponse])
async def login_qq(
    body: ThirdPartyLoginRequest, db: AsyncSession = Depends(get_db)
) -> R[TokenResponse]:
    """QQ 登录 Mock：用 code 当作 qq_id 查找用户。"""
    result = await db.execute(select(User).where(User.qq_id == body.code))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="该 QQ 账号未绑定")
    return _build_token_response(user)


# ===================== 密码修改与重置 =====================

@router.put("/password", response_model=R[None])
async def change_password(
    body: PasswordChangeRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> R[None]:
    """已登录用户修改密码。"""
    if not verify_password(body.old_password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="旧密码不正确")
    user.password_hash = hash_password(body.new_password)
    await db.commit()
    return R(msg="密码修改成功")


@router.put("/password/reset", response_model=R[None])
async def reset_password(
    body: PasswordResetRequest, db: AsyncSession = Depends(get_db)
) -> R[None]:
    """短信验证码重置密码（无需登录）。"""
    if body.code != MOCK_SMS_CODE:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="验证码错误")
    result = await db.execute(select(User).where(User.phone == body.phone))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="该手机号未注册")
    user.password_hash = hash_password(body.new_password)
    await db.commit()
    return R(msg="密码重置成功")
