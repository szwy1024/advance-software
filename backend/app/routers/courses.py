"""课程管理路由：CRUD、选课、课表、学情统计、Excel 导出。"""

import io
from datetime import date, datetime

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import RoleChecker, get_current_user
from app.ws_manager import compute_realtime_stats, get_online_count
from app.models.course import Course, StudentCourse
from app.models.emoji import EpochStatistics
from app.models.user import User
from app.schemas.common import PageData, R
from app.schemas.course import (
    ChatMessageOut,
    CourseCreate,
    CourseOut,
    CourseUpdate,
    CurrentCourseResponse,
    EpochIntervalUpdate,
    EpochStatisticsOut,
    ScheduleItem,
    ScheduleResponse,
)

router = APIRouter(prefix="/api/courses", tags=["课程管理"])


# ===================== 辅助函数 =====================

def _parse_week_schedule(schedule: str) -> set[int]:
    """解析周次字符串 (如 '1-6,9-18') 为周次集合。"""
    weeks: set[int] = set()
    for part in schedule.split(","):
        part = part.strip()
        if "-" in part:
            start_str, end_str = part.split("-", 1)
            weeks.update(range(int(start_str), int(end_str) + 1))
        else:
            weeks.add(int(part))
    return weeks


async def _get_course_or_404(course_id: int, db: AsyncSession) -> Course:
    result = await db.execute(select(Course).where(Course.id == course_id))
    course = result.scalar_one_or_none()
    if course is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="课程不存在")
    return course


async def _get_teacher_name(teacher_id: int, db: AsyncSession) -> str:
    result = await db.execute(select(User.name).where(User.id == teacher_id))
    name = result.scalar_one_or_none()
    return name or ""


async def _build_course_out(course: Course, db: AsyncSession) -> CourseOut:
    teacher_name = await _get_teacher_name(course.teacher_id, db)
    return CourseOut(
        id=course.id,
        course_code=course.course_code,
        name=course.name,
        teacher_id=course.teacher_id,
        teacher_name=teacher_name,
        day_of_week=course.day_of_week,
        start_period=course.start_period,
        end_period=course.end_period,
        week_schedule=course.week_schedule,
        epoch_interval=course.epoch_interval,
        created_at=course.created_at,
    )


# ===================== 课程 CRUD（管理员）=====================

@router.get("", response_model=R[PageData[CourseOut]])
async def list_courses(
    keyword: str | None = Query(None, description="按课程名模糊搜索"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _admin: User = Depends(RoleChecker("admin")),
    db: AsyncSession = Depends(get_db),
) -> R[PageData[CourseOut]]:
    query = select(Course)
    count_query = select(func.count()).select_from(Course)

    if keyword:
        query = query.where(Course.name.contains(keyword))
        count_query = count_query.where(Course.name.contains(keyword))

    total = (await db.execute(count_query)).scalar_one()
    query = query.order_by(Course.id).offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    courses = result.scalars().all()

    items = [await _build_course_out(c, db) for c in courses]
    return R(data=PageData(items=items, total=total, page=page, page_size=page_size))


@router.get("/available", response_model=R[PageData[CourseOut]])
async def list_available_courses(
    keyword: str | None = Query(None, description="按课程名模糊搜索"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _student: User = Depends(RoleChecker("student")),
    db: AsyncSession = Depends(get_db),
) -> R[PageData[CourseOut]]:
    """学生查看可选课程列表。"""
    query = select(Course)
    count_query = select(func.count()).select_from(Course)

    if keyword:
        query = query.where(Course.name.contains(keyword))
        count_query = count_query.where(Course.name.contains(keyword))

    total = (await db.execute(count_query)).scalar_one()
    query = query.order_by(Course.id).offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    courses = result.scalars().all()

    items = [await _build_course_out(c, db) for c in courses]
    return R(data=PageData(items=items, total=total, page=page, page_size=page_size))


@router.post("", response_model=R[CourseOut], status_code=status.HTTP_201_CREATED)
async def create_course(
    body: CourseCreate,
    _admin: User = Depends(RoleChecker("admin")),
    db: AsyncSession = Depends(get_db),
) -> R[CourseOut]:
    # 检查课程号唯一
    exists = await db.execute(
        select(Course).where(Course.course_code == body.course_code)
    )
    if exists.scalar_one_or_none() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="课程号已存在")

    course = Course(**body.model_dump())
    db.add(course)
    await db.commit()
    await db.refresh(course)
    return R(data=await _build_course_out(course, db))


@router.get("/{course_id}", response_model=R[CourseOut])
async def get_course(
    course_id: int,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> R[CourseOut]:
    course = await _get_course_or_404(course_id, db)
    return R(data=await _build_course_out(course, db))


@router.put("/{course_id}", response_model=R[CourseOut])
async def update_course(
    course_id: int,
    body: CourseUpdate,
    _admin: User = Depends(RoleChecker("admin")),
    db: AsyncSession = Depends(get_db),
) -> R[CourseOut]:
    course = await _get_course_or_404(course_id, db)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(course, field, value)
    await db.commit()
    await db.refresh(course)
    return R(data=await _build_course_out(course, db))


@router.delete("/{course_id}", response_model=R[None])
async def delete_course(
    course_id: int,
    _admin: User = Depends(RoleChecker("admin")),
    db: AsyncSession = Depends(get_db),
) -> R[None]:
    course = await _get_course_or_404(course_id, db)
    await db.delete(course)
    await db.commit()
    return R(msg="删除成功")


# ===================== 选课（学生）=====================

@router.post("/{course_id}/enroll", response_model=R[None])
async def enroll_course(
    course_id: int,
    student: User = Depends(RoleChecker("student")),
    db: AsyncSession = Depends(get_db),
) -> R[None]:
    """学生选课，自动检测时间冲突。"""
    course = await _get_course_or_404(course_id, db)

    # 检查是否已选
    exists = await db.execute(
        select(StudentCourse).where(
            StudentCourse.student_id == student.id,
            StudentCourse.course_id == course_id,
        )
    )
    if exists.scalar_one_or_none() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="已选过该课程")

    # 检测时间冲突：同一天、节次有重叠、周次有交集
    target_weeks = _parse_week_schedule(course.week_schedule)
    enrolled_query = (
        select(Course)
        .join(StudentCourse, StudentCourse.course_id == Course.id)
        .where(
            StudentCourse.student_id == student.id,
            Course.day_of_week == course.day_of_week,
        )
    )
    result = await db.execute(enrolled_query)
    enrolled_courses = result.scalars().all()

    for ec in enrolled_courses:
        # 节次重叠判断
        if ec.start_period <= course.end_period and course.start_period <= ec.end_period:
            ec_weeks = _parse_week_schedule(ec.week_schedule)
            if target_weeks & ec_weeks:  # 周次有交集
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"与课程「{ec.name}」时间冲突",
                )

    sc = StudentCourse(student_id=student.id, course_id=course_id)
    db.add(sc)
    await db.commit()
    return R(msg="选课成功")


@router.delete("/{course_id}/enroll", response_model=R[None])
async def drop_course(
    course_id: int,
    student: User = Depends(RoleChecker("student")),
    db: AsyncSession = Depends(get_db),
) -> R[None]:
    """学生退选。"""
    result = await db.execute(
        select(StudentCourse).where(
            StudentCourse.student_id == student.id,
            StudentCourse.course_id == course_id,
        )
    )
    sc = result.scalar_one_or_none()
    if sc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="未选过该课程")
    await db.delete(sc)
    await db.commit()
    return R(msg="退选成功")


# ===================== 课表查询（教师/学生）=====================

@router.get("/schedule/current", response_model=R[CurrentCourseResponse | None])
async def get_current_course(
    user: User = Depends(RoleChecker("student", "teacher")),
    db: AsyncSession = Depends(get_db),
) -> R[CurrentCourseResponse | None]:
    """获取当前正在上的课程。无课时 data 为 null。"""
    now = datetime.now()
    current_day = now.isoweekday()  # 1=周一, 7=周日

    # 简化节次→时间映射（每节课 45 分钟，08:00 开始，课间 10 分钟）
    period_start_hours = {
        1: (7, 50), 2: (8, 40), 3: (9, 45), 4: (10, 35),
        5: (11, 25), 6: (12, 15), 7: (13, 5), 8: (14, 0),
        9: (14, 50), 10: (15, 55), 11: (16, 45), 12: (17, 35),
        13: (19, 30), 14: (20, 20), 15: (21, 10),
    }

    # 查询该用户今天的课程
    if user.role == "teacher":
        query = select(Course).where(Course.teacher_id == user.id, Course.day_of_week == current_day)
    else:
        query = (
            select(Course)
            .join(StudentCourse, StudentCourse.course_id == Course.id)
            .where(StudentCourse.student_id == user.id, Course.day_of_week == current_day)
        )

    result = await db.execute(query)
    courses = result.scalars().all()

    for course in courses:
        # 检查当前时间是否在该课的节次范围内
        start_h, start_m = period_start_hours.get(course.start_period, (0, 0))
        end_h, end_m = period_start_hours.get(course.end_period, (0, 0))
        # 结束时间为最后一节课开始后 45 分钟
        end_total_min = end_h * 60 + end_m + 45
        now_total_min = now.hour * 60 + now.minute

        if start_h * 60 + start_m <= now_total_min <= end_total_min:
            # 计算当前是第几个 epoch 及其结束时间
            elapsed_min = now_total_min - (start_h * 60 + start_m)
            current_epoch = elapsed_min // course.epoch_interval + 1
            # epoch 结束时刻 = 课程开始 + current_epoch * interval 分钟
            epoch_end_min = (start_h * 60 + start_m) + current_epoch * course.epoch_interval
            epoch_end_dt = now.replace(hour=epoch_end_min // 60, minute=epoch_end_min % 60, second=0, microsecond=0)
            epoch_end_ts = epoch_end_dt.timestamp()

            # 统计选课总人数
            total_result = await db.execute(
                select(func.count()).select_from(StudentCourse).where(
                    StudentCourse.course_id == course.id
                )
            )
            total_enrolled = total_result.scalar_one()

            teacher_name = await _get_teacher_name(course.teacher_id, db)
            return R(
                data=CurrentCourseResponse(
                    course_id=course.id,
                    course_code=course.course_code,
                    name=course.name,
                    teacher_name=teacher_name,
                    epoch_interval=course.epoch_interval,
                    current_epoch=current_epoch,
                    online_count=await get_online_count(course.id),
                    total_enrolled=total_enrolled,
                    epoch_end_ts=epoch_end_ts,
                )
            )

    return R(msg="当前没有课程", data=None)


@router.get("/schedule/week", response_model=R[ScheduleResponse])
async def get_schedule(
    week: int = Query(1, ge=1, le=30, description="查询周次"),
    user: User = Depends(RoleChecker("student", "teacher")),
    db: AsyncSession = Depends(get_db),
) -> R[ScheduleResponse]:
    """查询指定周次的课表。"""
    if user.role == "teacher":
        query = select(Course).where(Course.teacher_id == user.id)
    else:
        query = (
            select(Course)
            .join(StudentCourse, StudentCourse.course_id == Course.id)
            .where(StudentCourse.student_id == user.id)
        )

    result = await db.execute(query)
    courses = result.scalars().all()

    items: list[ScheduleItem] = []
    for course in courses:
        weeks = _parse_week_schedule(course.week_schedule)
        teacher_name = await _get_teacher_name(course.teacher_id, db)
        items.append(
            ScheduleItem(
                course_id=course.id,
                course_code=course.course_code,
                name=course.name,
                teacher_name=teacher_name,
                day_of_week=course.day_of_week,
                start_period=course.start_period,
                end_period=course.end_period,
                has_class_this_week=week in weeks,
            )
        )

    return R(data=ScheduleResponse(week=week, items=items))


# ===================== Epoch 设置（教师）=====================

@router.put("/{course_id}/epoch-interval", response_model=R[None])
async def update_epoch_interval(
    course_id: int,
    body: EpochIntervalUpdate,
    teacher: User = Depends(RoleChecker("teacher")),
    db: AsyncSession = Depends(get_db),
) -> R[None]:
    """教师修改学情刷新周期（5-10 分钟）。"""
    if not 5 <= body.epoch_interval <= 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="刷新周期必须在 5-10 分钟之间",
        )
    course = await _get_course_or_404(course_id, db)
    if course.teacher_id != teacher.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="只能修改自己的课程")
    course.epoch_interval = body.epoch_interval
    await db.commit()
    return R(msg=f"刷新周期已更新为{body.epoch_interval}分钟")


# ===================== 当前 Epoch 实时统计（师生）=====================

@router.get("/{course_id}/realtime", response_model=R[dict | None])  # type: ignore[type-arg]
async def get_realtime_stats(
    course_id: int,
    user: User = Depends(RoleChecker("student", "teacher")),
    db: AsyncSession = Depends(get_db),
) -> R[dict | None]:  # type: ignore[type-arg]
    """从 Redis 获取当前 Epoch 的实时聚合数据。无数据时 data 为 null。"""
    course = await _get_course_or_404(course_id, db)
    now = datetime.now()

    period_start_hours = {
        1: (7, 50), 2: (8, 40), 3: (9, 45), 4: (10, 35),
        5: (11, 25), 6: (12, 15), 7: (13, 5), 8: (14, 0),
        9: (14, 50), 10: (15, 55), 11: (16, 45), 12: (17, 35),
        13: (19, 30), 14: (20, 20), 15: (21, 10),
    }

    if now.isoweekday() != course.day_of_week:
        return R(data=None)

    start_h, start_m = period_start_hours.get(course.start_period, (0, 0))
    end_h, end_m = period_start_hours.get(course.end_period, (0, 0))
    start_total = start_h * 60 + start_m
    end_total = end_h * 60 + end_m + 45
    now_total = now.hour * 60 + now.minute

    if not (start_total <= now_total <= end_total):
        return R(data=None)

    epoch = (now_total - start_total) // course.epoch_interval + 1
    stats = await compute_realtime_stats(course_id, epoch)
    online = await get_online_count(course_id)

    total_result = await db.execute(
        select(func.count()).select_from(StudentCourse).where(
            StudentCourse.course_id == course_id
        )
    )
    total_enrolled = total_result.scalar_one()

    return R(data={
        "epoch_number": epoch,
        "online_count": online,
        "total_enrolled": total_enrolled,
        **stats,
    })


# ===================== 学情统计查询（教师）=====================

@router.get("/{course_id}/statistics", response_model=R[list[EpochStatisticsOut]])
async def get_statistics(
    course_id: int,
    session_date: date = Query(default_factory=date.today, alias="date", description="上课日期"),
    teacher: User = Depends(RoleChecker("teacher")),
    db: AsyncSession = Depends(get_db),
) -> R[list[EpochStatisticsOut]]:
    """查询某课程某天的历史统计数据。"""
    await _get_course_or_404(course_id, db)

    result = await db.execute(
        select(EpochStatistics)
        .where(
            EpochStatistics.course_id == course_id,
            EpochStatistics.session_date == session_date,
        )
        .order_by(EpochStatistics.epoch_number)
    )
    stats = result.scalars().all()

    items = [
        EpochStatisticsOut(
            epoch_number=s.epoch_number,
            participant_count=s.participant_count,
            avg_score=s.avg_score,
            variance=s.variance,
            score_distribution={
                "1": s.score_1_count, "2": s.score_2_count, "3": s.score_3_count,
                "4": s.score_4_count, "5": s.score_5_count, "6": s.score_6_count,
            },
            understand_gain=s.understand_gain,
            understand_loss=s.understand_loss,
        )
        for s in stats
    ]
    return R(data=items)


# ===================== Excel 导出（教师）=====================

@router.get("/{course_id}/export")
async def export_statistics(
    course_id: int,
    session_date: date = Query(default_factory=date.today, alias="date", description="上课日期"),
    teacher: User = Depends(RoleChecker("teacher")),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """导出指定课程某天的学情统计 Excel。"""
    course = await _get_course_or_404(course_id, db)

    # 查询统计数据
    result = await db.execute(
        select(EpochStatistics)
        .where(
            EpochStatistics.course_id == course_id,
            EpochStatistics.session_date == session_date,
        )
        .order_by(EpochStatistics.epoch_number)
    )
    stats = result.scalars().all()

    # 查询选课总人数
    total_result = await db.execute(
        select(func.count()).select_from(StudentCourse).where(
            StudentCourse.course_id == course_id
        )
    )
    total_enrolled = total_result.scalar_one()

    # 计算活跃/不活跃人数
    all_epochs = {s.epoch_number for s in stats}
    if stats:
        # 从 emoji_records 中查询每个学生参与的 epoch 数（通过统计表近似）
        # 活跃 = 每个时段都参与的人，不活跃 = 每个时段都不参与的人
        from app.models.emoji import EmojiRecord
        from sqlalchemy import distinct

        # 查询本日所有参与过的学生及其参与的 epoch 数
        participation_query = (
            select(
                EmojiRecord.student_id,
                func.count(distinct(EmojiRecord.epoch_number)).label("epoch_count"),
            )
            .where(
                EmojiRecord.course_id == course_id,
                EmojiRecord.session_date == session_date,
            )
            .group_by(EmojiRecord.student_id)
        )
        participation_result = await db.execute(participation_query)
        participations = participation_result.all()

        total_epochs = len(all_epochs)
        active_count = sum(1 for _, count in participations if count >= total_epochs)
        participated_student_count = len(participations)
        inactive_count = total_enrolled - participated_student_count
    else:
        active_count = 0
        inactive_count = total_enrolled

    # 构建 DataFrame
    rows = []
    for s in stats:
        rows.append({
            "时段号": s.epoch_number,
            "平均理解程度": round(s.avg_score, 2),
            "1分人数": s.score_1_count,
            "2分人数": s.score_2_count,
            "3分人数": s.score_3_count,
            "4分人数": s.score_4_count,
            "5分人数": s.score_5_count,
            "6分人数": s.score_6_count,
            "方差": round(s.variance, 2),
            "变懂人数": s.understand_gain,
            "变不懂人数": s.understand_loss,
        })

    df = pd.DataFrame(rows)

    # 写入 Excel
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="学情统计", index=False, startrow=3)

        # 获取 worksheet 以写入顶部合并单元格
        ws = writer.sheets["学情统计"]
        from openpyxl.utils import get_column_letter

        max_col = max(len(df.columns), 1)
        end_col_letter = get_column_letter(max_col)

        # 第 1 行：课程信息
        ws.merge_cells(f"A1:{end_col_letter}1")
        ws["A1"] = f"课程名称：{course.name}　|　课程号：{course.course_code}　|　日期：{session_date}"

        # 第 2 行：活跃/不活跃人数
        ws.merge_cells(f"A2:{end_col_letter}2")
        ws["A2"] = f"课堂活跃人数：{active_count}　|　不活跃人数：{inactive_count}"

    buf.seek(0)
    filename = f"{course.name}_{session_date}.xlsx"

    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )


# ===================== 聊天记录查询（师生）=====================

@router.get("/{course_id}/chat", response_model=R[list[ChatMessageOut]])
async def get_chat_history(
    course_id: int,
    limit: int = Query(100, ge=1, le=500, description="最多返回条数"),
    user: User = Depends(RoleChecker("student", "teacher")),
    db: AsyncSession = Depends(get_db),
) -> R[list[ChatMessageOut]]:
    """获取课程今日的聊天记录（最近 N 条）。"""
    from app.models.chat import ChatMessage

    today = date.today()
    result = await db.execute(
        select(ChatMessage)
        .where(
            ChatMessage.course_id == course_id,
            func.date(ChatMessage.created_at) == today,
        )
        .order_by(ChatMessage.id.desc())
        .limit(limit)
    )
    messages = list(reversed(result.scalars().all()))

    # 批量获取用户名和角色
    user_ids = {m.user_id for m in messages}
    if user_ids:
        users_result = await db.execute(
            select(User).where(User.id.in_(user_ids))
        )
        user_map = {u.id: u for u in users_result.scalars().all()}
    else:
        user_map = {}

    items = [
        ChatMessageOut(
            message_id=m.id,
            user_id=m.user_id,
            user_name=user_map.get(m.user_id, User()).name or "",
            user_role=user_map.get(m.user_id, User()).role or "",
            content_type=m.content_type,
            content=m.content,
            created_at=m.created_at.isoformat() if m.created_at else "",
        )
        for m in messages
    ]
    return R(data=items)


# ===================== 今日统计查询（师生）=====================

@router.get("/{course_id}/statistics/today", response_model=R[list[EpochStatisticsOut]])
async def get_today_statistics(
    course_id: int,
    user: User = Depends(RoleChecker("student", "teacher")),
    db: AsyncSession = Depends(get_db),
) -> R[list[EpochStatisticsOut]]:
    """查询课程今日已结算的历史 Epoch 统计。"""
    today = date.today()
    result = await db.execute(
        select(EpochStatistics)
        .where(
            EpochStatistics.course_id == course_id,
            EpochStatistics.session_date == today,
        )
        .order_by(EpochStatistics.epoch_number)
    )
    stats = result.scalars().all()

    items = [
        EpochStatisticsOut(
            epoch_number=s.epoch_number,
            participant_count=s.participant_count,
            avg_score=s.avg_score,
            variance=s.variance,
            score_distribution={
                "1": s.score_1_count, "2": s.score_2_count, "3": s.score_3_count,
                "4": s.score_4_count, "5": s.score_5_count, "6": s.score_6_count,
            },
            understand_gain=s.understand_gain,
            understand_loss=s.understand_loss,
        )
        for s in stats
    ]
    return R(data=items)
