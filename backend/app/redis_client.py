"""全局 Redis 异步连接池，在 FastAPI lifespan 中管理生命周期。"""

import redis.asyncio as aioredis

from app.config import settings

# 全局连接池实例，lifespan 中初始化 / 关闭
pool: aioredis.ConnectionPool | None = None


def get_pool() -> aioredis.ConnectionPool:
    if pool is None:
        raise RuntimeError("Redis 连接池未初始化，请检查 lifespan 配置")
    return pool


def get_redis() -> aioredis.Redis:
    """获取 Redis 客户端（复用全局连接池）。"""
    return aioredis.Redis(connection_pool=get_pool())


async def init_pool() -> None:
    """创建全局连接池，在 lifespan startup 中调用。"""
    global pool
    pool = aioredis.ConnectionPool.from_url(
        f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}",
        decode_responses=True,
        max_connections=50,
    )


async def close_pool() -> None:
    """关闭全局连接池，在 lifespan shutdown 中调用。"""
    global pool
    if pool is not None:
        await pool.aclose()
        pool = None
