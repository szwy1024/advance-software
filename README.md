# 课堂学情监控管理系统

一个面向高校课堂的实时学情监控平台。学生通过发送表情（1-6 分）反馈对课堂内容的理解程度，教师端实时展示统计图表，辅助教师动态调整教学节奏。系统同时提供在线讨论区、课表管理、数据导出等功能，支持 200 人同时在线。

## 功能概览

| 角色 | 功能 |
|------|------|
| **学生** | 表情打分(1-6分)、在线讨论、查看课表、选课/退选 |
| **教师** | 实时学情图表(ECharts)、历史时段回顾、在线讨论、课表查看、Excel 数据导出 |
| **管理员** | 教师/学生/管理员用户管理、课程 CRUD |

### 核心业务：Epoch 学情统计

系统以可配置的时间周期（5-10 分钟，称为 Epoch）为单位进行学情采集与结算：

- **实时采集**：学生在当前 Epoch 内可多次发送表情，系统仅保留最后一次（覆盖原则）
- **实时聚合**：基于去重后的数据，实时计算各分段人数、加权平均分、方差
- **跃迁统计**：对比上一 Epoch，计算"有收获"（低分 → 高分）和"开始听不懂"（高分 → 低分）的人数
- **周期结算**：Epoch 结束后自动归档到 MySQL，清空 Redis 暂存，广播结果到所有客户端

## 技术栈

| 层级 | 技术 |
|------|------|
| **前端** | Vue 3 (Composition API) + Vite + Tailwind CSS v4 + ECharts |
| **后端** | Python 3.11+ / FastAPI (async) + SQLAlchemy 2.0 (aiomysql) + Pydantic v2 |
| **数据库** | MySQL 8.0（持久化）+ Redis 7（缓存 / Pub/Sub / 在线状态） |
| **鉴权** | JWT（REST: Bearer Token / WebSocket: Query Param）+ bcrypt 密码哈希 |
| **部署** | Docker Compose + Nginx 反向代理 |
| **包管理** | uv (Python) + npm (Node.js) |

## 系统架构

```
┌─────────────────────────────────────────────────────────┐
│                     Docker Compose                       │
│                                                          │
│  ┌──────────┐    ┌──────────────┐    ┌───────────────┐  │
│  │  Nginx   │───▶│   FastAPI    │───▶│   MySQL 8.0   │  │
│  │  :80     │    │   :8000      │    │   :3306       │  │
│  │          │    │              │    └───────────────┘  │
│  │ ┌──────┐ │    │ ┌──────────┐ │    ┌───────────────┐  │
│  │ │ Vue  │ │    │ │ WS 管理器│ │───▶│   Redis 7     │  │
│  │ │ SPA  │ │    │ │ 调度器   │ │    │   :6379       │  │
│  │ └──────┘ │    │ └──────────┘ │    └───────────────┘  │
│  └──────────┘    └──────────────┘                        │
└─────────────────────────────────────────────────────────┘
```

- **Nginx**：托管 Vue SPA 静态文件，反向代理 `/api/*` 和 `/ws/*` 到 FastAPI
- **FastAPI**：提供 RESTful API + WebSocket 端点，内置 Epoch 定时结算调度器
- **Redis**：在线状态管理 (Set)、表情暂存 (Hash)、跨 worker 广播 (Pub/Sub)
- **MySQL**：用户、课程、选课、聊天记录、Epoch 统计的持久化存储

> 完整的 Mermaid 架构图见 [architecture.md](architecture.md)

## 项目结构

```
.
├── docker-compose.yml          # 容器编排
├── nginx.conf                  # Nginx 反向代理配置
├── .env.example                # 环境变量模板
├── architecture.md             # Mermaid 架构详图
│
├── backend/                    # FastAPI 后端
│   ├── Dockerfile
│   ├── pyproject.toml          # Python 依赖 (uv)
│   └── app/
│       ├── main.py             # 应用入口 + lifespan
│       ├── config.py           # pydantic-settings 配置
│       ├── database.py         # SQLAlchemy async engine
│       ├── redis_client.py     # Redis 连接池
│       ├── dependencies.py     # JWT 鉴权 / 密码哈希 / 角色检查
│       ├── scheduler.py        # Epoch 定时结算调度器
│       ├── ws_manager.py       # WebSocket 连接管理 + Redis Pub/Sub
│       ├── models/             # SQLAlchemy ORM 模型
│       │   ├── user.py         #   users 表
│       │   ├── course.py       #   courses + student_courses 表
│       │   ├── emoji.py        #   emoji_records + epoch_statistics 表
│       │   └── chat.py         #   chat_messages 表
│       ├── schemas/            # Pydantic 请求/响应模型
│       │   ├── auth.py
│       │   ├── user.py
│       │   ├── course.py
│       │   └── common.py       #   统一响应 R<T> + PageData<T>
│       └── routers/            # API 路由
│           ├── auth.py         #   认证 (密码/短信/微信/QQ)
│           ├── users.py        #   用户 CRUD
│           ├── courses.py      #   课程/选课/课表/统计/导出
│           └── ws.py           #   WebSocket 实时互动
│
└── frontend/                   # Vue 3 前端
    ├── Dockerfile              # 多阶段构建 (Node → Nginx)
    ├── package.json
    └── src/
        ├── main.js
        ├── App.vue
        ├── api/request.js      # Axios 实例 (自动携带 JWT)
        ├── stores/auth.js      # 认证状态管理
        ├── router/index.js     # Vue Router (角色路由守卫)
        ├── layouts/
        │   └── MainLayout.vue  # 侧边栏 + 内容区布局
        ├── composables/
        │   └── useClassroomWS.js  # WebSocket composable
        ├── components/
        │   ├── TeacherBoard.vue   # 教师课堂面板 (ECharts)
        │   └── StudentBoard.vue   # 学生课堂面板
        └── views/
            ├── LoginView.vue      # 登录页
            ├── ClassroomView.vue  # 课堂主视图
            ├── ScheduleView.vue   # 15节网格课表
            ├── SettingsView.vue   # 个人设置
            ├── EnrollView.vue     # 学生选课
            ├── ExportView.vue     # 教师数据导出
            └── admin/
                ├── TeacherManage.vue
                ├── StudentManage.vue
                ├── CourseManage.vue
                └── AdminManage.vue
```

## 快速开始

### 前置条件

- [Docker](https://docs.docker.com/get-docker/) + Docker Compose
- (可选) [uv](https://github.com/astral-sh/uv) — 本地开发后端
- (可选) [Node.js 20+](https://nodejs.org/) + npm — 本地开发前端

### 一键部署（Docker Compose）

**1. 克隆仓库**

```bash
git clone <your-repo-url>
cd software
```

**2. 配置环境变量**

```bash
cp .env.example .env
```

编辑 `.env` 文件，**务必修改以下敏感项**：

```ini
# 必须修改
MYSQL_PASSWORD=your_secure_password
JWT_SECRET_KEY=your_random_secret_string

# 可按需修改
MYSQL_DATABASE=classroom_monitor
JWT_EXPIRE_MINUTES=1440
```

> Docker Compose 模式下，`MYSQL_HOST` 和 `REDIS_HOST` 保持默认值 `mysql` / `redis`（Docker 内部 DNS）。

**3. 启动服务**

```bash
docker compose up --build -d
```

首次启动会自动：
- 拉取 MySQL 8.0、Redis 7 镜像
- 构建后端 (Python + uv) 和前端 (Node → Nginx) 镜像
- 等待 MySQL 健康检查通过后启动后端
- FastAPI lifespan 自动创建数据库表

**4. 访问系统**

| 服务 | 地址 |
|------|------|
| 前端页面 | http://localhost |
| 后端 API 文档 | http://localhost/api/docs |
| 健康检查 | http://localhost/api/health |

**5. 创建初始管理员**

首次部署后需通过 API 手动创建管理员账号（系统无默认账号）：

```bash
# 进入后端容器
docker compose exec backend bash

# 使用 Python 创建管理员
uv run python -c "
import asyncio
from app.database import async_session, engine, Base
from app.models.user import User
from app.dependencies import hash_password
import app.models

async def create_admin():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with async_session() as db:
        admin = User(
            username='admin',
            password_hash=hash_password('admin123'),
            role='admin',
            name='管理员',
        )
        db.add(admin)
        await db.commit()
        print('管理员创建成功: admin / admin123')

asyncio.run(create_admin())
"
```

之后使用管理员账号登录，即可通过管理后台创建教师和学生。

**6. 停止服务**

```bash
docker compose down
```

如需清除数据卷（**会删除所有数据**）：

```bash
docker compose down -v
```

### 本地开发

适用于开发调试，无需 Docker 构建前后端，但仍需 MySQL 和 Redis。

**1. 启动数据库服务**

可以单独用 Docker 启动 MySQL 和 Redis：

```bash
docker compose up mysql redis -d
```

**2. 配置本地环境变量**

编辑 `.env`，将数据库地址改为 `127.0.0.1`：

```ini
MYSQL_HOST=127.0.0.1
REDIS_HOST=127.0.0.1
```

**3. 启动后端**

```bash
cd backend
uv sync                # 安装依赖
uv run uvicorn app.main:app --reload
```

后端默认监听 http://localhost:8000，API 文档在 http://localhost:8000/docs。

**4. 启动前端**

```bash
cd frontend
npm install            # 安装依赖
npm run dev
```

前端默认监听 http://localhost:5173，Vite 自动代理 `/api` 和 `/ws` 到后端 8000 端口。

## 数据库设计

系统包含 6 张核心表：

| 表名 | 说明 |
|------|------|
| `users` | 用户表（学生/教师/管理员统一存储，角色字段区分） |
| `courses` | 课程表（含上课时间、周次、Epoch 间隔等） |
| `student_courses` | 选课关联表（学生-课程多对多，唯一约束防重复选课） |
| `chat_messages` | 聊天消息表（支持文本和图片类型） |
| `emoji_records` | 表情打分记录（Epoch 结算时从 Redis 批量写入） |
| `epoch_statistics` | 时段统计表（每个 Epoch 的聚合数据：均分、方差、各分段人数、跃迁人数） |

> 完整 ER 图见 [architecture.md](architecture.md) 第 3 节。

## API 接口

### 认证 `/api/auth`

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/login` | 密码登录 |
| POST | `/sms/send` | 发送短信验证码 (Mock: 固定 123456) |
| POST | `/login/sms` | 短信验证码登录 |
| POST | `/login/wechat` | 微信登录 (Mock) |
| POST | `/login/qq` | QQ 登录 (Mock) |
| PUT | `/password` | 修改密码（需登录） |
| PUT | `/password/reset` | 短信重置密码 |

### 用户管理 `/api/users`

| 方法 | 路径 | 权限 | 说明 |
|------|------|------|------|
| GET | `/me` | 登录用户 | 获取当前用户信息 |
| PUT | `/me` | 登录用户 | 修改个人信息 |
| GET | `/` | 管理员 | 用户列表（支持角色筛选、姓名搜索、分页） |
| POST | `/` | 管理员 | 创建用户 |
| PUT | `/{user_id}` | 管理员 | 修改用户 |
| DELETE | `/{user_id}` | 管理员 | 删除用户 |

### 课程管理 `/api/courses`

| 方法 | 路径 | 权限 | 说明 |
|------|------|------|------|
| GET | `/` | 管理员 | 课程列表 |
| GET | `/available` | 学生 | 可选课程列表 |
| POST | `/` | 管理员 | 创建课程 |
| PUT | `/{id}` | 管理员 | 修改课程 |
| DELETE | `/{id}` | 管理员 | 删除课程 |
| POST | `/{id}/enroll` | 学生 | 选课（自动检测时间冲突） |
| DELETE | `/{id}/enroll` | 学生 | 退选 |
| GET | `/schedule/current` | 教师/学生 | 获取当前正在上的课程 |
| GET | `/schedule/week` | 教师/学生 | 查询指定周次课表 |
| PUT | `/{id}/epoch-interval` | 教师 | 修改学情刷新周期 |
| GET | `/{id}/realtime` | 教师/学生 | 当前 Epoch 实时统计 |
| GET | `/{id}/statistics` | 教师 | 历史统计（按日期） |
| GET | `/{id}/statistics/today` | 教师/学生 | 今日已结算统计 |
| GET | `/{id}/chat` | 教师/学生 | 今日聊天记录 |
| GET | `/{id}/export` | 教师 | 导出 Excel |

### WebSocket `/ws/course/{course_id}?token=<jwt>`

**客户端 → 服务端：**

| 类型 | 负载 | 说明 |
|------|------|------|
| `send_emoji` | `{score: 1-6}` | 发送表情打分 |
| `send_chat` | `{content, content_type}` | 发送聊天消息 |

**服务端 → 客户端：**

| 类型 | 说明 |
|------|------|
| `online_update` | 在线人数变动 |
| `epoch_realtime_update` | 当前 Epoch 实时统计更新 |
| `chat_broadcast` | 新聊天消息广播 |
| `epoch_completed` | Epoch 结算完成，携带该时段最终统计 |

## 环境变量说明

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `MYSQL_HOST` | `mysql` | MySQL 地址（Docker 内用 `mysql`，本地开发用 `127.0.0.1`） |
| `MYSQL_PORT` | `3306` | MySQL 端口 |
| `MYSQL_USER` | `root` | MySQL 用户 |
| `MYSQL_PASSWORD` | `change_me` | MySQL 密码 |
| `MYSQL_DATABASE` | `classroom_monitor` | 数据库名 |
| `REDIS_HOST` | `redis` | Redis 地址（Docker 内用 `redis`，本地开发用 `127.0.0.1`） |
| `REDIS_PORT` | `6379` | Redis 端口 |
| `JWT_SECRET_KEY` | `change_me_to_a_random_secret` | JWT 签名密钥 |
| `JWT_ALGORITHM` | `HS256` | JWT 算法 |
| `JWT_EXPIRE_MINUTES` | `1440` | Token 有效期（分钟，默认 24 小时） |
| `SMS_MOCK` | `true` | 短信验证码 Mock 模式（固定 123456） |

## 许可证

MIT
