# 课堂学情监控管理系统 — 架构文档

## 1. 系统总体架构

```mermaid
graph TB
    subgraph Client["客户端"]
        Browser["浏览器<br/>(PC / 移动端)"]
    end

    subgraph Docker["Docker Compose 编排"]
        subgraph Frontend["前端容器 (Nginx)"]
            Nginx["Nginx<br/>· 静态资源托管<br/>· 反向代理 /api/ → backend:8000<br/>· WebSocket 代理 /ws/ → backend:8000"]
            SPA["Vue 3 SPA<br/>(Vite 构建产物)"]
        end

        subgraph Backend["后端容器 (FastAPI)"]
            FastAPI["FastAPI (uvicorn)<br/>· RESTful API<br/>· WebSocket 端点<br/>· CORS 中间件"]
            Scheduler["Epoch 调度器<br/>(asyncio.Task)<br/>每 15 秒轮询结算"]
            WSManager["WS 连接管理器<br/>· 连接映射<br/>· Redis Pub/Sub 广播"]
        end

        subgraph DataLayer["数据层"]
            MySQL["MySQL 8.0<br/>持久化存储"]
            Redis["Redis 7 (Alpine)<br/>· 在线状态 (Set)<br/>· 表情暂存 (Hash)<br/>· Pub/Sub 广播<br/>· Epoch 追踪"]
        end
    end

    Browser -- "HTTP/HTTPS :80" --> Nginx
    Browser -- "WebSocket :80 /ws/" --> Nginx
    Nginx -- "/api/*" --> FastAPI
    Nginx -- "/ws/*" --> FastAPI
    FastAPI -- "SQLAlchemy Async<br/>(aiomysql)" --> MySQL
    FastAPI -- "redis.asyncio" --> Redis
    Scheduler -- "轮询结算" --> Redis
    Scheduler -- "批量持久化" --> MySQL
    Scheduler -- "广播 epoch_completed" --> Redis
    WSManager -- "Pub/Sub" --> Redis
```

## 2. 技术栈全景

```mermaid
mindmap
  root((课堂学情监控<br/>管理系统))
    前端
      Vue 3 (Composition API)
      Vite (构建工具)
      Tailwind CSS v4
      ECharts (图表)
      Vue Router (路由)
      WebSocket (实时通信)
    后端
      Python 3.11+
      FastAPI (ASGI)
      SQLAlchemy 2.0 (异步 ORM)
      Pydantic v2 (数据校验)
      passlib + bcrypt (密码哈希)
      PyJWT (JWT 鉴权)
      pandas + openpyxl (Excel 导出)
    数据库
      MySQL 8.0 (持久化)
      Redis 7 (缓存 + Pub/Sub)
    基础设施
      Docker Compose (编排)
      Nginx (反向代理)
      uv (Python 包管理)
```

## 3. 数据库 ER 图

```mermaid
erDiagram
    users {
        int id PK "自增主键"
        varchar(50) username UK "用户名(唯一)"
        varchar(255) password_hash "bcrypt 哈希"
        enum role "student / teacher / admin"
        varchar(50) name "姓名"
        int age "年龄"
        enum gender "male / female"
        varchar(20) phone "手机号"
        varchar(50) student_no "学号(学生)"
        varchar(20) grade "年级(学生)"
        varchar(50) class_name "班级(学生)"
        varchar(50) major "专业(学生)"
        varchar(50) staff_no "职工号(教师/管理员)"
        varchar(100) wechat_id "微信 OpenID"
        varchar(100) qq_id "QQ OpenID"
        datetime created_at "创建时间"
        datetime updated_at "更新时间"
    }

    courses {
        int id PK "自增主键"
        varchar(20) course_code UK "课程号(唯一)"
        varchar(100) name "课程名称"
        int teacher_id FK "授课教师 → users.id"
        smallint day_of_week "星期(1-7)"
        smallint start_period "起始节次(1-15)"
        smallint end_period "结束节次(1-15)"
        varchar(255) week_schedule "上课周次(如 1-6,9-18)"
        int epoch_interval "刷新周期(分钟, 5-10)"
        datetime created_at "创建时间"
    }

    student_courses {
        int id PK "自增主键"
        int student_id FK "学生 → users.id"
        int course_id FK "课程 → courses.id"
        datetime created_at "选课时间"
    }

    emoji_records {
        int id PK "自增主键"
        int course_id FK "课程 → courses.id"
        int student_id FK "学生 → users.id"
        smallint score "表情分数(1-6)"
        int epoch_number "时段编号"
        date session_date "上课日期"
        datetime created_at "创建时间"
    }

    epoch_statistics {
        int id PK "自增主键"
        int course_id FK "课程 → courses.id"
        date session_date "上课日期"
        int epoch_number "时段编号"
        int participant_count "参与人数"
        float avg_score "平均分"
        float variance "方差"
        int score_1_count "1分人数"
        int score_2_count "2分人数"
        int score_3_count "3分人数"
        int score_4_count "4分人数"
        int score_5_count "5分人数"
        int score_6_count "6分人数"
        int understand_gain "有收获人数"
        int understand_loss "开始听不懂人数"
        datetime created_at "创建时间"
    }

    chat_messages {
        int id PK "自增主键"
        int course_id FK "课程 → courses.id"
        int user_id FK "发送者 → users.id"
        enum content_type "text / image"
        text content "消息内容"
        datetime created_at "发送时间"
    }

    users ||--o{ courses : "teacher_id 授课"
    users ||--o{ student_courses : "student_id 选课"
    courses ||--o{ student_courses : "course_id"
    courses ||--o{ emoji_records : "course_id"
    users ||--o{ emoji_records : "student_id"
    courses ||--o{ epoch_statistics : "course_id"
    courses ||--o{ chat_messages : "course_id"
    users ||--o{ chat_messages : "user_id"
```

## 4. Redis 数据结构

```mermaid
graph LR
    subgraph Redis["Redis 7 键空间"]
        direction TB
        A["<b>online:{course_id}</b><br/>类型: Set<br/>成员: user_id<br/>用途: 在线人数统计"]
        B["<b>emoji:{course_id}:{epoch}</b><br/>类型: Hash<br/>field: student_id → score<br/>用途: 当前 Epoch 表情暂存<br/>同 Epoch 内覆盖写入"]
        C["<b>emoji_prev:{course_id}</b><br/>类型: Hash<br/>field: student_id → score<br/>用途: 上一 Epoch 快照<br/>用于跃迁对比计算"]
        D["<b>epoch_settled:{course_id}</b><br/>类型: String<br/>值: 最后结算的 epoch 编号<br/>TTL: 24 小时"]
        E["<b>ws_broadcast:{course_id}</b><br/>类型: Pub/Sub Channel<br/>用途: 跨 worker 消息广播"]
    end
```

## 5. 前后端 RESTful API 接口总览

```mermaid
graph LR
    subgraph Auth["认证模块 /api/auth"]
        A1["POST /login<br/>密码登录"]
        A2["POST /sms/send<br/>发送短信验证码"]
        A3["POST /login/sms<br/>短信登录"]
        A4["POST /login/wechat<br/>微信登录(Mock)"]
        A5["POST /login/qq<br/>QQ登录(Mock)"]
        A6["PUT /password<br/>修改密码"]
        A7["PUT /password/reset<br/>短信重置密码"]
    end

    subgraph Users["用户管理 /api/users"]
        U1["GET /me<br/>当前用户信息"]
        U2["PUT /me<br/>修改个人信息"]
        U3["GET /<br/>用户列表(管理员)"]
        U4["POST /<br/>创建用户(管理员)"]
        U5["PUT /{user_id}<br/>修改用户(管理员)"]
        U6["DELETE /{user_id}<br/>删除用户(管理员)"]
    end

    subgraph Courses["课程管理 /api/courses"]
        C1["GET /<br/>课程列表(管理员)"]
        C2["GET /available<br/>可选课程(学生)"]
        C3["POST /<br/>创建课程(管理员)"]
        C4["PUT /{id}<br/>修改课程(管理员)"]
        C5["DELETE /{id}<br/>删除课程(管理员)"]
        C6["POST /{id}/enroll<br/>选课(学生)"]
        C7["DELETE /{id}/enroll<br/>退选(学生)"]
    end

    subgraph Schedule["课表与课堂 /api/courses"]
        S1["GET /schedule/current<br/>当前正在上的课"]
        S2["GET /schedule/week<br/>周课表查询"]
        S3["PUT /{id}/epoch-interval<br/>修改刷新周期(教师)"]
    end

    subgraph Stats["学情数据 /api/courses"]
        ST1["GET /{id}/realtime<br/>当前 Epoch 实时统计"]
        ST2["GET /{id}/statistics<br/>历史统计(按日期)"]
        ST3["GET /{id}/statistics/today<br/>今日已结算统计"]
        ST4["GET /{id}/chat<br/>今日聊天记录"]
        ST5["GET /{id}/export<br/>导出 Excel(教师)"]
    end
```

## 6. WebSocket 协议

```mermaid
sequenceDiagram
    participant S as 学生浏览器
    participant N as Nginx
    participant F as FastAPI
    participant R as Redis
    participant T as 教师浏览器

    Note over S,F: 建立连接 (JWT 鉴权)
    S->>N: WS /ws/course/{id}?token=jwt
    N->>F: 代理 WebSocket
    F->>F: decode_token(jwt) 校验
    F->>R: SADD online:{course_id} user_id
    F->>R: PUBLISH ws_broadcast:{cid} online_update
    R-->>F: Pub/Sub → 分发
    F-->>T: {"type":"online_update","payload":{...}}
    F-->>S: {"type":"online_update","payload":{...}}

    Note over S,R: 学生发送表情
    S->>F: {"type":"send_emoji","payload":{"score":5}}
    F->>R: HSET emoji:{cid}:{epoch} student_id 5
    F->>F: compute_realtime_stats()
    F->>R: PUBLISH epoch_realtime_update
    R-->>F: Pub/Sub → 分发
    F-->>T: {"type":"epoch_realtime_update","payload":{stats...}}
    F-->>S: {"type":"epoch_realtime_update","payload":{stats...}}

    Note over S,R: 聊天消息
    S->>F: {"type":"send_chat","payload":{"content":"你好","content_type":"text"}}
    F->>F: INSERT chat_messages (MySQL)
    F->>R: PUBLISH chat_broadcast
    R-->>F: Pub/Sub → 分发
    F-->>T: {"type":"chat_broadcast","payload":{message...}}
    F-->>S: {"type":"chat_broadcast","payload":{message...}}

    Note over S,R: Epoch 结算 (调度器触发)
    F->>R: Lua 脚本原子轮转 emoji → emoji_prev
    F->>F: INSERT epoch_statistics (MySQL)
    F->>R: PUBLISH epoch_completed
    R-->>F: Pub/Sub → 分发
    F-->>T: {"type":"epoch_completed","payload":{stats...}}
    F-->>S: {"type":"epoch_completed","payload":{stats...}}
    F->>R: PUBLISH epoch_realtime_update (空数据, 新 Epoch)
```

### WebSocket 消息类型汇总

```mermaid
graph TD
    subgraph 客户端发送["客户端 → 服务端"]
        CE["send_emoji<br/>{score: 1-6}"]
        CC["send_chat<br/>{content, content_type}"]
    end

    subgraph 服务端推送["服务端 → 客户端"]
        SO["online_update<br/>{online_count, total_enrolled}"]
        SR["epoch_realtime_update<br/>{epoch_number, avg_score, variance,<br/>score_distribution, understand_gain/loss,<br/>participant_count, online_count}"]
        SB["chat_broadcast<br/>{message_id, user_id, user_name,<br/>user_role, content_type, content}"]
        SC["epoch_completed<br/>{epoch_number, avg_score, variance,<br/>score_distribution, understand_gain/loss,<br/>participant_count}"]
    end
```

## 7. Epoch 结算流程

```mermaid
flowchart TD
    A["调度器每 15 秒轮询"] --> B{"扫描所有今日课程"}
    B --> C{"当前时间在上课范围内?"}
    C -- 否 --> B
    C -- 是 --> D{"有在线用户?"}
    D -- 否 --> B
    D -- 是 --> E["计算 current_epoch"]
    E --> F{"current_epoch > last_settled + 1?"}
    F -- 否 --> B
    F -- 是 --> G["对 last_settled+1 到 current_epoch-1<br/>逐个结算"]
    G --> H["compute_realtime_stats()<br/>从 Redis 计算聚合快照"]
    H --> I["Lua 原子脚本:<br/>1. HGETALL emoji:{cid}:{epoch}<br/>2. DEL emoji:{cid}:{epoch}<br/>3. DEL emoji_prev:{cid}<br/>4. HSET emoji_prev:{cid} ← 快照"]
    I --> J["MySQL 批量写入:<br/>· emoji_records (逐条)<br/>· epoch_statistics (聚合)"]
    J --> K["广播 epoch_completed"]
    K --> L["广播空 epoch_realtime_update<br/>(清空前端面板, 新 Epoch)"]
    L --> M["记录 epoch_settled:{cid} = epoch"]
    M --> B
```

## 8. 前端路由与页面结构

```mermaid
graph TD
    subgraph Public["公开页面"]
        Login["/login<br/>LoginView<br/>密码 / 短信 / 微信 / QQ 登录"]
    end

    subgraph MainLayout["/ MainLayout (侧边栏 + 内容区)"]
        subgraph TeacherStudent["教师 & 学生共用"]
            Classroom["/classroom<br/>ClassroomView<br/>实时课堂互动"]
            Schedule["/schedule<br/>ScheduleView<br/>15节网格课表"]
            Settings["/settings<br/>SettingsView<br/>修改密码与个人信息"]
        end

        subgraph StudentOnly["学生专属"]
            Enroll["/enroll<br/>EnrollView<br/>选课(冲突检测)"]
        end

        subgraph TeacherOnly["教师专属"]
            Export["/export<br/>ExportView<br/>历史查询 + Excel 导出"]
        end

        subgraph Admin["管理员"]
            AT["/admin/teachers<br/>TeacherManage"]
            AS["/admin/students<br/>StudentManage"]
            AC["/admin/courses<br/>CourseManage"]
            AA["/admin/admins<br/>AdminManage"]
        end
    end

    Login -- "JWT Token" --> MainLayout
    Classroom --> TB["TeacherBoard 组件<br/>(v-if role=teacher)<br/>· ECharts 柱状图/饼图<br/>· 实时统计面板<br/>· 历史 Timeline<br/>· 讨论区"]
    Classroom --> SB["StudentBoard 组件<br/>(v-else-if role=student)<br/>· 6 个表情按钮<br/>· 讨论区"]
```

## 9. 鉴权流程

```mermaid
sequenceDiagram
    participant C as 客户端
    participant N as Nginx
    participant F as FastAPI

    Note over C,F: RESTful API 鉴权
    C->>N: HTTP 请求<br/>Header: Authorization: Bearer {jwt}
    N->>F: 转发请求
    F->>F: get_current_user()<br/>decode JWT → user_id, role
    F->>F: RoleChecker(allowed_roles)<br/>角色权限校验
    F-->>C: 200 / 401 / 403

    Note over C,F: WebSocket 鉴权
    C->>N: WS /ws/course/{id}?token={jwt}
    N->>F: 代理 WebSocket
    F->>F: decode_token(jwt)<br/>在 accept() 之前校验
    alt Token 有效
        F->>F: 校验用户 & 课程权限
        F-->>C: WebSocket accept()
    else Token 无效
        F-->>C: close(4001)
    else 无权限
        F-->>C: close(4003)
    end
```

## 10. Docker 部署拓扑

```mermaid
graph TB
    subgraph DockerCompose["docker-compose.yml"]
        FE["frontend<br/>· Node 多阶段构建<br/>· Nginx 运行时<br/>· 端口 :80"]
        BE["backend<br/>· Python + uv<br/>· uvicorn<br/>· 端口 :8000"]
        DB["mysql<br/>· mysql:8.0<br/>· 端口 :3306<br/>· 持久化 volume"]
        RD["redis<br/>· redis:7-alpine<br/>· 端口 :6379<br/>· 持久化 volume"]
    end

    FE -- "depends_on" --> BE
    BE -- "depends_on<br/>(healthy)" --> DB
    BE -- "depends_on<br/>(started)" --> RD

    subgraph Volumes["持久化卷"]
        V1["mysql_data"]
        V2["redis_data"]
    end

    DB --- V1
    RD --- V2
```

## 11. 统一响应格式

所有 RESTful API 使用统一响应包装 `R<T>`:

```json
{
  "code": 0,
  "msg": "ok",
  "data": "<T> | null"
}
```

分页响应 `PageData<T>`:

```json
{
  "code": 0,
  "msg": "ok",
  "data": {
    "items": ["<T>..."],
    "total": 100,
    "page": 1,
    "page_size": 20
  }
}
```
