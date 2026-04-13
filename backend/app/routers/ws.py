"""WebSocket 路由：课堂实时互动（表情打分 + 聊天）。

连接地址: ws://host/ws/course/{course_id}?token=<jwt>
鉴权: 在 accept() 之前校验 JWT，失败返回 4001/4003 close code。
"""

import json
from datetime import datetime

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select, func

from app.database import async_session
from app.dependencies import decode_token
from app.models.course import Course, StudentCourse
from app.models.chat import ChatMessage
from app.models.user import User
from app.ws_manager import (
    add_connection,
    add_online,
    compute_realtime_stats,
    ensure_subscriber,
    get_online_count,
    publish_to_course,
    remove_connection,
    remove_online,
    set_emoji_score,
)

router = APIRouter()


# ===================== 辅助：节次→时间映射 =====================

_PERIOD_START = {
    1: (7, 50), 2: (8, 40), 3: (9, 45), 4: (10, 35),
    5: (11, 25), 6: (12, 15), 7: (13, 5), 8: (14, 0),
    9: (14, 50), 10: (15, 55), 11: (16, 45), 12: (17, 35),
    13: (19, 30), 14: (20, 20), 15: (21, 10),
}


def _calc_current_epoch(course: Course) -> int | None:
    """根据当前时间计算课程所在的 Epoch 编号，不在上课时间返回 None。"""
    now = datetime.now()
    if now.isoweekday() != course.day_of_week:
        return None

    start_h, start_m = _PERIOD_START.get(course.start_period, (0, 0))
    end_h, end_m = _PERIOD_START.get(course.end_period, (0, 0))
    end_total = end_h * 60 + end_m + 45
    start_total = start_h * 60 + start_m
    now_total = now.hour * 60 + now.minute

    if start_total <= now_total <= end_total:
        return (now_total - start_total) // course.epoch_interval + 1
    return None


async def _get_total_enrolled(course_id: int) -> int:
    async with async_session() as db:
        result = await db.execute(
            select(func.count()).select_from(StudentCourse).where(
                StudentCourse.course_id == course_id
            )
        )
        return result.scalar_one()


# ===================== WebSocket 主路由 =====================

@router.websocket("/ws/course/{course_id}")
async def ws_course(websocket: WebSocket, course_id: int) -> None:
    # ---------- 1. accept() 前鉴权 ----------
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=4001, reason="缺少 Token")
        return

    try:
        payload = decode_token(token)
    except Exception:
        await websocket.close(code=4001, reason="Token 无效或已过期")
        return

    user_id = int(payload["sub"])
    user_role: str = payload.get("role", "")

    # ---------- 2. 校验用户与课程权限 ----------
    async with async_session() as db:
        # 用户存在性
        user_result = await db.execute(select(User).where(User.id == user_id))
        user = user_result.scalar_one_or_none()
        if user is None:
            await websocket.close(code=4001, reason="用户不存在")
            return

        # 课程存在性
        course_result = await db.execute(select(Course).where(Course.id == course_id))
        course = course_result.scalar_one_or_none()
        if course is None:
            await websocket.close(code=4003, reason="课程不存在")
            return

        # 权限：教师只能连自己的课程，学生必须已选课
        if user_role == "teacher" and course.teacher_id != user_id:
            await websocket.close(code=4003, reason="无权限访问该课程")
            return
        if user_role == "student":
            sc_result = await db.execute(
                select(StudentCourse).where(
                    StudentCourse.student_id == user_id,
                    StudentCourse.course_id == course_id,
                )
            )
            if sc_result.scalar_one_or_none() is None:
                await websocket.close(code=4003, reason="未选修该课程")
                return

        user_name = user.name
        epoch_interval = course.epoch_interval

    # ---------- 3. 接受连接，上线 ----------
    await websocket.accept()

    # 注册到本 worker 连接映射 & Redis 在线集合
    add_connection(course_id, user_id, websocket)
    ensure_subscriber(course_id)
    online_count = await add_online(course_id, user_id)
    total_enrolled = await _get_total_enrolled(course_id)

    # 广播 online_update
    await publish_to_course(course_id, {
        "type": "online_update",
        "payload": {"online_count": online_count, "total_enrolled": total_enrolled},
    })

    # ---------- 4. 消息循环 ----------
    try:
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                continue

            msg_type = msg.get("type")
            msg_payload = msg.get("payload", {})

            if msg_type == "send_emoji":
                await _handle_emoji(
                    course_id, user_id, epoch_interval, course, msg_payload
                )
            elif msg_type == "send_chat":
                await _handle_chat(
                    course_id, user_id, user_name, user_role, msg_payload
                )

    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        # ---------- 5. 清理：移除连接、离线、广播 ----------
        remove_connection(course_id, user_id)
        online_count = await remove_online(course_id, user_id)
        total_enrolled = await _get_total_enrolled(course_id)
        await publish_to_course(course_id, {
            "type": "online_update",
            "payload": {"online_count": online_count, "total_enrolled": total_enrolled},
        })


# ===================== 消息处理器 =====================

async def _handle_emoji(
    course_id: int,
    user_id: int,
    epoch_interval: int,
    course: Course,
    payload: dict,  # type: ignore[type-arg]
) -> None:
    """处理 send_emoji：写入 Redis 并广播实时聚合数据。"""
    score = payload.get("score")
    if not isinstance(score, int) or not 1 <= score <= 6:
        return

    epoch = _calc_current_epoch(course)
    if epoch is None:
        return  # 非上课时间，忽略

    # 写入 Redis（同一 Epoch 内覆盖）
    await set_emoji_score(course_id, epoch, user_id, score)

    # 实时计算聚合数据
    stats = await compute_realtime_stats(course_id, epoch)

    online_count = await get_online_count(course_id)
    total_enrolled = await _get_total_enrolled(course_id)

    # 通过 Pub/Sub 广播 epoch_realtime_update
    await publish_to_course(course_id, {
        "type": "epoch_realtime_update",
        "payload": {
            "epoch_number": epoch,
            "online_count": online_count,
            "total_enrolled": total_enrolled,
            **stats,
        },
    })


async def _handle_chat(
    course_id: int,
    user_id: int,
    user_name: str,
    user_role: str,
    payload: dict,  # type: ignore[type-arg]
) -> None:
    """处理 send_chat：持久化到 MySQL，通过 Pub/Sub 广播。"""
    content_type = payload.get("content_type")
    content = payload.get("content")

    if content_type not in ("text", "image") or not content:
        return

    # 持久化
    async with async_session() as db:
        msg = ChatMessage(
            course_id=course_id,
            user_id=user_id,
            content_type=content_type,
            content=content,
        )
        db.add(msg)
        await db.commit()
        await db.refresh(msg)
        message_id = msg.id
        created_at = msg.created_at.isoformat() if msg.created_at else ""

    # 广播 chat_broadcast
    await publish_to_course(course_id, {
        "type": "chat_broadcast",
        "payload": {
            "message_id": message_id,
            "user_id": user_id,
            "user_name": user_name,
            "user_role": user_role,
            "content_type": content_type,
            "content": content,
            "created_at": created_at,
        },
    })
