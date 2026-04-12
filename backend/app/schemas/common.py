"""统一响应模型与分页模型。"""

from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class R(BaseModel, Generic[T]):
    """统一 API 响应包装。"""

    code: int = 0
    msg: str = "ok"
    data: T | None = None


class PageData(BaseModel, Generic[T]):
    """分页数据容器。"""

    items: list[T]
    total: int
    page: int
    page_size: int
