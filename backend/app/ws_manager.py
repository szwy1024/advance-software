"""WebSocket 连接管理器 + Redis Pub/Sub 广播。

职责：
1. 维护本 worker 内的 WebSocket 连接映射 (course_id → {user_id: websocket})
2. 通过 Redis Pub/Sub 实现跨 worker 广播
3. 提供 broadcast / send_to_course 等高层方法
"""

import asyncio
import json
from collections import defaultdict

from fastapi import WebSocket

from app.redis_client import get_redis

# 本 worker 内的连接映射：course_id -> {user_id: WebSocket}
_connections: dict[int, dict[int, WebSocket]] = defaultdict(dict)


# ===================== 连接管理 =====================

def add_connection(course_id: int, user_id: int, ws: WebSocket) -> None:
    _connections[course_id][user_id] = ws


def remove_connection(course_id: int, user_id: int) -> None:
    course_conns = _connections.get(course_id)
    if course_conns:
        course_conns.pop(user_id, None)
        if not course_conns:
            del _connections[course_id]


def get_local_connections(course_id: int) -> dict[int, WebSocket]:
    return _connections.get(course_id, {})


# ===================== Redis Pub/Sub 广播 =====================

def _channel_name(course_id: int) -> str:
    """统一频道命名：ws_broadcast:{course_id}"""
    return f"ws_broadcast:{course_id}"


async def publish_to_course(course_id: int, message: dict) -> None:  # type: ignore[type-arg]
    """发布消息到 Redis 频道，所有 worker 的订阅者都会收到。"""
    r = get_redis()
    try:
        await r.publish(_channel_name(course_id), json.dumps(message, ensure_ascii=False))
    finally:
        await r.aclose()


async def _deliver_to_local(course_id: int, message_text: str) -> None:
    """将消息分发给本 worker 内该课程的所有 WebSocket 连接。"""
    conns = get_local_connections(course_id)
    if not conns:
        return

    dead_keys: list[int] = []
    for user_id, ws in conns.items():
        try:
            await ws.send_text(message_text)
        except Exception:
            dead_keys.append(user_id)

    # 清理断开的连接
    for uid in dead_keys:
        remove_connection(course_id, uid)


async def subscribe_loop(course_id: int) -> None:
    """为指定课程启动 Pub/Sub 订阅循环。

    当该课程在本 worker 内有第一个连接时启动，
    所有连接断开后自动退出。
    """
    r = get_redis()
    pubsub = r.pubsub()
    channel = _channel_name(course_id)
    await pubsub.subscribe(channel)

    try:
        async for raw_message in pubsub.listen():
            # 如果本 worker 已无该课程的连接，退出循环
            if not get_local_connections(course_id):
                break
            if raw_message["type"] != "message":
                continue
            data = raw_message.get("data")
            if isinstance(data, (str, bytes)):
                text = data if isinstance(data, str) else data.decode()
                await _deliver_to_local(course_id, text)
    finally:
        await pubsub.unsubscribe(channel)
        await pubsub.aclose()
        await r.aclose()


# 记录每个课程的订阅任务，避免重复启动
_subscribe_tasks: dict[int, asyncio.Task[None]] = {}


def ensure_subscriber(course_id: int) -> None:
    """确保该课程的 Pub/Sub 订阅循环正在运行。"""
    task = _subscribe_tasks.get(course_id)
    if task is None or task.done():
        _subscribe_tasks[course_id] = asyncio.create_task(subscribe_loop(course_id))


# ===================== 在线状态 (Redis Set) =====================

async def add_online(course_id: int, user_id: int) -> int:
    """用户上线，加入 online:{course_id} 集合，返回当前在线人数。"""
    r = get_redis()
    try:
        await r.sadd(f"online:{course_id}", str(user_id))  # type: ignore[misc]
        count = int(await r.scard(f"online:{course_id}"))  # type: ignore[misc]
        return count
    finally:
        await r.aclose()


async def remove_online(course_id: int, user_id: int) -> int:
    """用户离线，从 online:{course_id} 集合移除，返回当前在线人数。"""
    r = get_redis()
    try:
        await r.srem(f"online:{course_id}", str(user_id))  # type: ignore[misc]
        count = int(await r.scard(f"online:{course_id}"))  # type: ignore[misc]
        return count
    finally:
        await r.aclose()


async def get_online_count(course_id: int) -> int:
    """获取在线人数。"""
    r = get_redis()
    try:
        count = int(await r.scard(f"online:{course_id}"))  # type: ignore[misc]
        return count
    finally:
        await r.aclose()


# ===================== 表情打分 Redis 聚合 =====================

async def set_emoji_score(course_id: int, epoch: int, student_id: int, score: int) -> None:
    """写入/覆盖学生在当前 Epoch 的打分到 Redis Hash。
    Key: emoji:{course_id}:{epoch}, Field: student_id, Value: score
    """
    r = get_redis()
    try:
        await r.hset(f"emoji:{course_id}:{epoch}", str(student_id), str(score))  # type: ignore[misc]
    finally:
        await r.aclose()


async def compute_realtime_stats(course_id: int, epoch: int) -> dict:  # type: ignore[type-arg]
    """从 Redis 实时计算当前 Epoch 的聚合统计数据。

    返回:
        {
            "participant_count": int,
            "avg_score": float,
            "variance": float,
            "score_distribution": {"1": n, ..., "6": n},
            "understand_gain": int,
            "understand_loss": int,
        }
    """
    r = get_redis()
    try:
        # 当前 Epoch 所有打分
        current_scores: dict[str, str] = await r.hgetall(f"emoji:{course_id}:{epoch}")  # type: ignore[misc]
        # 上一 Epoch 最终打分（用于状态跃迁计算）
        prev_scores: dict[str, str] = await r.hgetall(f"emoji_prev:{course_id}")  # type: ignore[misc]
    finally:
        await r.aclose()

    # 各分段计数
    dist = {str(i): 0 for i in range(1, 7)}
    scores: list[int] = []
    for score_str in current_scores.values():
        s = int(score_str)
        scores.append(s)
        dist[str(s)] += 1

    participant_count = len(scores)

    if participant_count == 0:
        return {
            "participant_count": 0,
            "avg_score": 0.0,
            "variance": 0.0,
            "score_distribution": dist,
            "understand_gain": 0,
            "understand_loss": 0,
        }

    avg = sum(scores) / participant_count
    variance = sum((s - avg) ** 2 for s in scores) / participant_count

    # 状态跃迁统计：1-3 为"不懂"，4-6 为"懂"
    gain = 0  # 变懂
    loss = 0  # 变不懂
    for student_id_str, cur_score_str in current_scores.items():
        prev_score_str = prev_scores.get(student_id_str)
        if prev_score_str is None:
            continue
        prev_s = int(prev_score_str)
        cur_s = int(cur_score_str)
        was_low = prev_s <= 3
        is_low = cur_s <= 3
        if was_low and not is_low:
            gain += 1
        elif not was_low and is_low:
            loss += 1

    return {
        "participant_count": participant_count,
        "avg_score": round(avg, 2),
        "variance": round(variance, 2),
        "score_distribution": dist,
        "understand_gain": gain,
        "understand_loss": loss,
    }
