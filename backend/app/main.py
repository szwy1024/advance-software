from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import engine, Base
from app.redis_client import init_pool, close_pool
from app.scheduler import start_scheduler, stop_scheduler
import app.models  # noqa: F401  确保所有模型注册到 metadata
from app.routers import auth, users, courses
from app.routers.ws import router as ws_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Startup
    await init_pool()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    start_scheduler()
    yield
    # Shutdown
    await stop_scheduler()
    await close_pool()
    await engine.dispose()


app = FastAPI(title="课堂学情监控管理系统", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:80", "http://localhost"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(courses.router)
app.include_router(ws_router)


@app.get("/api/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}
