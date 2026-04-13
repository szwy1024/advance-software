"""Epoch 定时结算调度器。

每 15 秒轮询一次，扫描所有"正在上课 + 有在线用户"的课程，
检查是否需要结算当前 Epoch。结算时：
1. 从 Redis 获取最终聚合快照
2. 持久化 emoji_records + epoch_statistics 到 MySQL
3. 原子性轮转 Redis 状态 (Lua 脚本)
4. 广播 epoch_completed + 空的 epoch_realtime_update
"""

import asyncio
import logging
from datetime import date, datetime

from sqlalchemy import select

from app.database import async_session
from app.models.course import Course
from app.models.emoji import EmojiRecord, EpochStatistics
from app.redis_client import get_redis
from app.ws_manager import compute_realtime_stats, get_online_count, publish_to_course

logger = logging.getLogger("scheduler")

# 调度器任务句柄，用于 shutdown 时取消
_scheduler_task: asyncio.Task[None] | None = None

# 轮询间隔（秒）
POLL_INTERVAL = 15

# ===================== 节次→时间映射（与 ws.py 保持一致）=====================

_PERIOD_START = {
    1: (7, 50), 2: (8, 40), 3: (9, 45), 4: (10, 35),
    5: (11, 25), 6: (12, 15), 7: (13, 5), 8: (14, 0),
    9: (14, 50), 10: (15, 55), 11: (16, 45), 12: (17, 35),
    13: (19, 30), 14: (20, 20), 15: (21, 10),
}


def _get_course_time_range(course: Course) -> tuple[int, int] | None:
    """返回课程的 (start_total_min, end_total_min)，非今天上课返回 None。"""
    now = datetime.now()
    if now.isoweekday() != course.day_of_week:
        return None
    start_h, start_m = _PERIOD_START.get(course.start_period, (0, 0))
    end_h, end_m = _PERIOD_START.get(course.end_period, (0, 0))
    start_total = start_h * 60 + start_m
    end_total = end_h * 60 + end_m + 45
    return (start_total, end_total)


def _calc_epoch_for_time(course: Course, now_min: int, start_min: int) -> int:
    """根据当前分钟数计算 Epoch 编号。"""
    return (now_min - start_min) // course.epoch_interval + 1


# ===================== Lua 脚本：原子性 Redis 状态轮转 =====================

# 功能：
# 1. 读取当前 epoch hash (emoji:{cid}:{epoch}) 的全部数据
# 2. 删除当前 epoch hash
# 3. 删除旧的 emoji_prev:{cid}
# 4. 将当前 epoch 数据写入 emoji_prev:{cid} 作为下一轮对比基准
# 返回值：当前 epoch 的 {student_id: score} 扁平列表 [k1, v1, k2, v2, ...]
_LUA_ROTATE_EPOCH = """
local current_key = KEYS[1]
local prev_key = KEYS[2]

-- 读取当前 epoch 所有打分
local data = redis.call('HGETALL', current_key)

-- 删除当前 epoch
redis.call('DEL', current_key)

-- 删除旧的 prev，写入新的 prev
redis.call('DEL', prev_key)
if #data > 0 then
    redis.call('HSET', prev_key, unpack(data))
end

return data
"""


async def _rotate_epoch_atomic(course_id: int, epoch: int) -> dict[str, str]:
    """原子性执行 Redis 状态轮转，返回结算时的打分快照。"""
    r = get_redis()
    try:
        current_key = f"emoji:{course_id}:{epoch}"
        prev_key = f"emoji_prev:{course_id}"
        raw: list[str] = await r.eval(  # type: ignore[misc]
            _LUA_ROTATE_EPOCH, 2, current_key, prev_key
        )
        # raw 是扁平列表 [k1, v1, k2, v2, ...]，转为 dict
        result: dict[str, str] = {}
        for i in range(0, len(raw), 2):
            result[raw[i]] = raw[i + 1]
        return result
    finally:
        await r.aclose()


# ===================== 单课程结算逻辑 =====================

async def _settle_epoch(course: Course, epoch: int) -> None:
    """对指定课程的指定 Epoch 执行结算。"""
    course_id = course.id
    today = date.today()

    # 1. 获取最终聚合快照（在轮转前计算，包含跃迁数据）
    stats = await compute_realtime_stats(course_id, epoch)

    # 2. 原子性轮转 Redis：当前 epoch → emoji_prev，清除当前
    snapshot = await _rotate_epoch_atomic(course_id, epoch)

    # 3. 持久化到 MySQL
    async with async_session() as db:
        # 3a. 写入每条 emoji_record（结算快照）
        for student_id_str, score_str in snapshot.items():
            record = EmojiRecord(
                course_id=course_id,
                student_id=int(student_id_str),
                score=int(score_str),
                epoch_number=epoch,
                session_date=today,
            )
            db.add(record)

        # 3b. 写入聚合统计
        dist = stats["score_distribution"]
        epoch_stat = EpochStatistics(
            course_id=course_id,
            session_date=today,
            epoch_number=epoch,
            participant_count=stats["participant_count"],
            avg_score=stats["avg_score"],
            variance=stats["variance"],
            score_1_count=dist["1"],
            score_2_count=dist["2"],
            score_3_count=dist["3"],
            score_4_count=dist["4"],
            score_5_count=dist["5"],
            score_6_count=dist["6"],
            understand_gain=stats["understand_gain"],
            understand_loss=stats["understand_loss"],
        )
        db.add(epoch_stat)
        await db.commit()

    logger.info(
        "课程 %d epoch %d 结算完成: %d 人参与, 平均 %.2f",
        course_id, epoch, stats["participant_count"], stats["avg_score"],
    )

    # 4. 广播 epoch_completed
    await publish_to_course(course_id, {
        "type": "epoch_completed",
        "payload": {
            "epoch_number": epoch,
            **stats,
        },
    })

    # 5. 广播新 Epoch 的空 realtime_update（清空前端实时面板）
    new_epoch = epoch + 1
    online_count = await get_online_count(course_id)
    await publish_to_course(course_id, {
        "type": "epoch_realtime_update",
        "payload": {
            "epoch_number": new_epoch,
            "online_count": online_count,
            "total_enrolled": 0,  # 前端已有此值，此处仅为协议完整性
            "participant_count": 0,
            "avg_score": 0.0,
            "variance": 0.0,
            "score_distribution": {"1": 0, "2": 0, "3": 0, "4": 0, "5": 0, "6": 0},
            "understand_gain": 0,
            "understand_loss": 0,
        },
    })


# ===================== Redis Epoch 追踪 =====================

async def _get_last_settled_epoch(course_id: int) -> int:
    """获取该课程今天已结算到的最新 Epoch 编号（0 表示尚未结算）。"""
    r = get_redis()
    try:
        val = await r.get(f"epoch_settled:{course_id}")  # type: ignore[misc]
        return int(val) if val else 0
    finally:
        await r.aclose()


async def _set_last_settled_epoch(course_id: int, epoch: int) -> None:
    """记录该课程今天已结算到的 Epoch 编号，24 小时后自动过期。"""
    r = get_redis()
    try:
        await r.set(f"epoch_settled:{course_id}", str(epoch), ex=86400)  # type: ignore[misc]
    finally:
        await r.aclose()


# ===================== 主轮询循环 =====================

async def _poll_once() -> None:
    """单次轮询：扫描所有课程，判断是否需要结算。"""
    now = datetime.now()
    now_total_min = now.hour * 60 + now.minute
    current_day = now.isoweekday()

    # 查询今天有课的所有课程
    async with async_session() as db:
        result = await db.execute(
            select(Course).where(Course.day_of_week == current_day)
        )
        courses = result.scalars().all()

    for course in courses:
        try:
            time_range = _get_course_time_range(course)
            if time_range is None:
                continue

            start_min, end_min = time_range

            # 不在上课时间范围内，跳过
            if not (start_min <= now_total_min <= end_min):
                continue

            # 无在线用户，跳过
            online = await get_online_count(course.id)
            if online == 0:
                continue

            # 计算当前应该处于的 Epoch
            current_epoch = _calc_epoch_for_time(course, now_total_min, start_min)

            # 获取上次已结算到的 Epoch
            last_settled = await _get_last_settled_epoch(course.id)

            # 如果当前 Epoch > 已结算 Epoch，说明有未结算的 Epoch
            # 需要结算 last_settled+1 到 current_epoch-1 之间的所有 Epoch
            # （current_epoch 正在进行中，不结算）
            for epoch_to_settle in range(last_settled + 1, current_epoch):
                await _settle_epoch(course, epoch_to_settle)
                await _set_last_settled_epoch(course.id, epoch_to_settle)

        except Exception:
            logger.exception("轮询课程 %d 时发生异常", course.id)


async def _scheduler_loop() -> None:
    """调度器主循环，每 POLL_INTERVAL 秒执行一次轮询。"""
    logger.info("Epoch 调度器已启动，轮询间隔 %d 秒", POLL_INTERVAL)
    while True:
        try:
            await _poll_once()
        except Exception:
            logger.exception("调度器轮询异常")
        await asyncio.sleep(POLL_INTERVAL)


# ===================== 生命周期管理 =====================

def start_scheduler() -> None:
    """在 FastAPI lifespan startup 中调用，启动调度器后台任务。"""
    global _scheduler_task
    _scheduler_task = asyncio.create_task(_scheduler_loop())


async def stop_scheduler() -> None:
    """在 FastAPI lifespan shutdown 中调用，优雅停止调度器。"""
    global _scheduler_task
    if _scheduler_task is not None:
        _scheduler_task.cancel()
        try:
            await _scheduler_task
        except asyncio.CancelledError:
            pass
        _scheduler_task = None
    logger.info("Epoch 调度器已停止")
