"""用户管理路由：管理员 CRUD + 当前用户 /me 接口。"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import RoleChecker, get_current_user, hash_password
from app.models.user import User
from app.schemas.common import PageData, R
from app.schemas.user import UserCreate, UserOut, UserUpdate

router = APIRouter(prefix="/api/users", tags=["用户管理"])


# ===================== 当前用户 =====================
# 注意：/me 路由必须在 /{user_id} 之前注册，否则 "me" 会被当作 user_id 解析

@router.get("/me", response_model=R[UserOut])
async def get_me(user: User = Depends(get_current_user)) -> R[UserOut]:
    """获取当前登录用户信息。"""
    return R(data=UserOut.model_validate(user))


@router.put("/me", response_model=R[UserOut])
async def update_me(
    body: UserUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> R[UserOut]:
    """修改当前登录用户的个人信息。"""
    update_data = body.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(user, field, value)
    await db.commit()
    await db.refresh(user)
    return R(data=UserOut.model_validate(user))


# ===================== 管理员 CRUD =====================

@router.get("", response_model=R[PageData[UserOut]])
async def list_users(
    role: str | None = Query(None, description="按角色筛选: student/teacher/admin"),
    keyword: str | None = Query(None, description="按姓名模糊搜索"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _admin: User = Depends(RoleChecker("admin")),
    db: AsyncSession = Depends(get_db),
) -> R[PageData[UserOut]]:
    """用户列表（管理员）。支持角色筛选和姓名模糊搜索。"""
    query = select(User)
    count_query = select(func.count()).select_from(User)

    if role:
        query = query.where(User.role == role)
        count_query = count_query.where(User.role == role)
    if keyword:
        query = query.where(User.name.contains(keyword))
        count_query = count_query.where(User.name.contains(keyword))

    # 总数
    total = (await db.execute(count_query)).scalar_one()

    # 分页
    query = query.order_by(User.id).offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    users = result.scalars().all()

    return R(
        data=PageData(
            items=[UserOut.model_validate(u) for u in users],
            total=total,
            page=page,
            page_size=page_size,
        )
    )


@router.get("/{user_id}", response_model=R[UserOut])
async def get_user(
    user_id: int,
    _admin: User = Depends(RoleChecker("admin")),
    db: AsyncSession = Depends(get_db),
) -> R[UserOut]:
    """用户详情（管理员）。"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")
    return R(data=UserOut.model_validate(user))


@router.post("", response_model=R[UserOut], status_code=status.HTTP_201_CREATED)
async def create_user(
    body: UserCreate,
    _admin: User = Depends(RoleChecker("admin")),
    db: AsyncSession = Depends(get_db),
) -> R[UserOut]:
    """创建用户（管理员）。"""
    # 检查用户名是否已存在
    exists = await db.execute(select(User).where(User.username == body.username))
    if exists.scalar_one_or_none() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="用户名已存在")

    user = User(
        username=body.username,
        password_hash=hash_password(body.password),
        role=body.role,
        name=body.name,
        age=body.age,
        gender=body.gender,
        phone=body.phone,
        student_no=body.student_no,
        grade=body.grade,
        class_name=body.class_name,
        major=body.major,
        staff_no=body.staff_no,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return R(data=UserOut.model_validate(user))


@router.put("/{user_id}", response_model=R[UserOut])
async def update_user(
    user_id: int,
    body: UserUpdate,
    _admin: User = Depends(RoleChecker("admin")),
    db: AsyncSession = Depends(get_db),
) -> R[UserOut]:
    """修改用户信息（管理员）。"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")

    update_data = body.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(user, field, value)
    await db.commit()
    await db.refresh(user)
    return R(data=UserOut.model_validate(user))


@router.delete("/{user_id}", response_model=R[None])
async def delete_user(
    user_id: int,
    _admin: User = Depends(RoleChecker("admin")),
    db: AsyncSession = Depends(get_db),
) -> R[None]:
    """删除用户（管理员）。"""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")
    await db.delete(user)
    await db.commit()
    return R(msg="删除成功")
