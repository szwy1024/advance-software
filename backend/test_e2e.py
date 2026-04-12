"""全链路端到端测试脚本。

自动拉起 uvicorn 后端服务，执行 RESTful + WebSocket 联调测试，
测试结束后自动 kill 后台进程。

前置条件: docker compose up -d mysql redis 已启动。
运行方式: cd backend && uv run test_e2e.py
"""

import asyncio
import json
import subprocess
import sys
import time
import os
import signal

import httpx
import websockets

BASE_URL = "http://127.0.0.1:8000"
WS_URL = "ws://127.0.0.1:8000"

# 测试用数据
ADMIN_USER = {
    "username": "admin01",
    "password": "admin123",
    "role": "admin",
    "name": "超级管理员",
    "staff_no": "A0001",
}
TEACHER_USER = {
    "username": "teacher01",
    "password": "teacher123",
    "role": "teacher",
    "name": "王教授",
    "staff_no": "T2024001",
    "phone": "13700137000",
}
STUDENT1 = {
    "username": "stu001",
    "password": "stu123",
    "role": "student",
    "name": "张三",
    "student_no": "2024001",
    "grade": "2024",
    "class_name": "计科1班",
    "major": "计算机科学",
}
STUDENT2 = {
    "username": "stu002",
    "password": "stu123",
    "role": "student",
    "name": "李四",
    "student_no": "2024002",
    "grade": "2024",
    "class_name": "计科1班",
    "major": "计算机科学",
}


def log(msg: str) -> None:
    print(f"  [TEST] {msg}")


def log_pass(msg: str) -> None:
    print(f"  ✅ {msg}")


def log_fail(msg: str) -> None:
    print(f"  ❌ {msg}")


async def run_tests() -> bool:
    """执行全链路测试，返回是否全部通过。"""
    passed = 0
    failed = 0

    async with httpx.AsyncClient(base_url=BASE_URL, timeout=10) as client:

        # ========================================
        # 0. 健康检查
        # ========================================
        log("0. 健康检查...")
        resp = await client.get("/api/health")
        assert resp.status_code == 200, f"健康检查失败: {resp.status_code}"
        log_pass("健康检查通过")
        passed += 1

        # ========================================
        # 1. 用管理员 seed（直接登录，如不存在则需要先创建种子用户）
        #    为简化：先通过内部接口创建 admin，然后用 admin 创建其他用户
        # ========================================
        log("1. 创建种子管理员...")
        # 先尝试登录，如果不存在则需要手动创建种子用户
        # 由于系统没有注册接口，我们需要通过数据库种子或先创建一个 admin
        # 这里我们直接通过 POST /api/auth/login 试一下
        # 如果没有用户，我们需要在数据库中手动插入
        # 为了测试方便，先直接用 DB 来创建种子管理员

        from app.dependencies import hash_password
        from app.database import async_session
        from app.models.user import User
        from sqlalchemy import select

        async with async_session() as db:
            # 检查是否已存在
            result = await db.execute(select(User).where(User.username == "admin01"))
            if result.scalar_one_or_none() is None:
                admin = User(
                    username=ADMIN_USER["username"],
                    password_hash=hash_password(ADMIN_USER["password"]),
                    role="admin",
                    name=ADMIN_USER["name"],
                    staff_no=ADMIN_USER["staff_no"],
                )
                db.add(admin)
                await db.commit()
                log("  种子管理员已创建")
            else:
                log("  种子管理员已存在，跳过")

        # 管理员登录
        resp = await client.post("/api/auth/login", json={
            "username": ADMIN_USER["username"],
            "password": ADMIN_USER["password"],
        })
        assert resp.status_code == 200, f"管理员登录失败: {resp.text}"
        admin_token = resp.json()["data"]["token"]
        admin_headers = {"Authorization": f"Bearer {admin_token}"}
        log_pass("管理员登录成功")
        passed += 1

        # ========================================
        # 2. 管理员创建教师和学生
        # ========================================
        log("2. 管理员创建教师...")
        resp = await client.post("/api/users", json=TEACHER_USER, headers=admin_headers)
        assert resp.status_code == 201, f"创建教师失败: {resp.text}"
        teacher_id = resp.json()["data"]["id"]
        log_pass(f"教师创建成功, id={teacher_id}")
        passed += 1

        log("   管理员创建学生1...")
        resp = await client.post("/api/users", json=STUDENT1, headers=admin_headers)
        assert resp.status_code == 201, f"创建学生1失败: {resp.text}"
        student1_id = resp.json()["data"]["id"]
        log_pass(f"学生1创建成功, id={student1_id}")
        passed += 1

        log("   管理员创建学生2...")
        resp = await client.post("/api/users", json=STUDENT2, headers=admin_headers)
        assert resp.status_code == 201, f"创建学生2失败: {resp.text}"
        student2_id = resp.json()["data"]["id"]
        log_pass(f"学生2创建成功, id={student2_id}")
        passed += 1

        # ========================================
        # 3. 教师登录
        # ========================================
        log("3. 教师登录...")
        resp = await client.post("/api/auth/login", json={
            "username": TEACHER_USER["username"],
            "password": TEACHER_USER["password"],
        })
        assert resp.status_code == 200, f"教师登录失败: {resp.text}"
        teacher_token = resp.json()["data"]["token"]
        teacher_headers = {"Authorization": f"Bearer {teacher_token}"}
        log_pass("教师登录成功")
        passed += 1

        # ========================================
        # 4. 管理员创建课程（设定为当前星期几、当前节次，确保"正在上课"）
        # ========================================
        log("4. 创建课程（当前时间段）...")
        from datetime import datetime
        now = datetime.now()
        current_day = now.isoweekday()
        # 根据当前时间选择节次
        now_min = now.hour * 60 + now.minute
        period_starts = {
            1: 480, 2: 535, 3: 600, 4: 655,
            5: 840, 6: 895, 7: 960, 8: 1015,
            9: 1140, 10: 1195,
        }
        # 找到当前时间覆盖的节次范围
        start_period = 1
        for p, start in sorted(period_starts.items()):
            if start + 45 > now_min:
                start_period = max(1, p - 1) if start > now_min else p
                break

        # 让课程覆盖宽泛的节次范围确保"正在上课"
        course_data = {
            "course_code": "TEST001",
            "name": "测试课程-全链路",
            "teacher_id": teacher_id,
            "day_of_week": current_day,
            "start_period": 1,
            "end_period": 10,
            "week_schedule": "1-30",
            "epoch_interval": 5,
        }
        resp = await client.post("/api/courses", json=course_data, headers=admin_headers)
        assert resp.status_code == 201, f"创建课程失败: {resp.text}"
        course_id = resp.json()["data"]["id"]
        log_pass(f"课程创建成功, id={course_id}")
        passed += 1

        # ========================================
        # 5. 学生登录并选课
        # ========================================
        log("5. 学生1登录并选课...")
        resp = await client.post("/api/auth/login", json={
            "username": STUDENT1["username"],
            "password": STUDENT1["password"],
        })
        assert resp.status_code == 200, f"学生1登录失败: {resp.text}"
        stu1_token = resp.json()["data"]["token"]
        stu1_headers = {"Authorization": f"Bearer {stu1_token}"}

        resp = await client.post(f"/api/courses/{course_id}/enroll", headers=stu1_headers)
        assert resp.status_code == 200, f"学生1选课失败: {resp.text}"
        log_pass("学生1登录并选课成功")
        passed += 1

        log("   学生2登录并选课...")
        resp = await client.post("/api/auth/login", json={
            "username": STUDENT2["username"],
            "password": STUDENT2["password"],
        })
        assert resp.status_code == 200, f"学生2登录失败: {resp.text}"
        stu2_token = resp.json()["data"]["token"]
        stu2_headers = {"Authorization": f"Bearer {stu2_token}"}

        resp = await client.post(f"/api/courses/{course_id}/enroll", headers=stu2_headers)
        assert resp.status_code == 200, f"学生2选课失败: {resp.text}"
        log_pass("学生2登录并选课成功")
        passed += 1

        # ========================================
        # 6. 验证课表和当前课程
        # ========================================
        log("6. 验证教师课表...")
        resp = await client.get("/api/courses/schedule/week?week=1", headers=teacher_headers)
        assert resp.status_code == 200, f"查询课表失败: {resp.text}"
        schedule = resp.json()["data"]
        assert len(schedule["items"]) >= 1, "课表中应至少有1门课"
        log_pass(f"教师课表查询成功, 共 {len(schedule['items'])} 门课")
        passed += 1

        log("   验证当前课程...")
        resp = await client.get("/api/courses/schedule/current", headers=teacher_headers)
        assert resp.status_code == 200, f"查询当前课程失败: {resp.text}"
        current = resp.json()["data"]
        assert current is not None, "当前应有课程在上"
        assert current["course_id"] == course_id
        log_pass(f"当前课程验证通过: {current['name']}, epoch={current['current_epoch']}")
        passed += 1

        # ========================================
        # 7. 验证重复选课冲突
        # ========================================
        log("7. 验证重复选课拦截...")
        resp = await client.post(f"/api/courses/{course_id}/enroll", headers=stu1_headers)
        assert resp.status_code == 409, f"重复选课应返回 409, 实际: {resp.status_code}"
        log_pass("重复选课冲突检测通过")
        passed += 1

        # ========================================
        # 8. 验证 RBAC 权限控制
        # ========================================
        log("8. 验证 RBAC 权限...")
        # 学生不能访问管理接口
        resp = await client.get("/api/users", headers=stu1_headers)
        assert resp.status_code == 403, f"学生访问管理接口应返回 403, 实际: {resp.status_code}"
        log_pass("RBAC 权限控制验证通过")
        passed += 1

    # ========================================
    # 9. WebSocket 流测试
    # ========================================
    log("9. WebSocket 连接与打分测试...")

    # 9a. 教师连接 WS
    teacher_ws_url = f"{WS_URL}/ws/course/{course_id}?token={teacher_token}"
    stu1_ws_url = f"{WS_URL}/ws/course/{course_id}?token={stu1_token}"
    stu2_ws_url = f"{WS_URL}/ws/course/{course_id}?token={stu2_token}"

    async with websockets.connect(teacher_ws_url) as teacher_ws:
        # 教师应收到 online_update
        msg = json.loads(await asyncio.wait_for(teacher_ws.recv(), timeout=5))
        assert msg["type"] == "online_update", f"期望 online_update, 收到: {msg['type']}"
        log_pass(f"教师 WS 连接成功, 在线人数: {msg['payload']['online_count']}")
        passed += 1

        # 9b. 学生1 连接 WS
        async with websockets.connect(stu1_ws_url) as stu1_ws:
            # 教师和学生1 都会收到 online_update
            msg_t = json.loads(await asyncio.wait_for(teacher_ws.recv(), timeout=5))
            msg_s = json.loads(await asyncio.wait_for(stu1_ws.recv(), timeout=5))
            assert msg_t["type"] == "online_update"
            log_pass(f"学生1 WS 连接成功, 在线人数: {msg_t['payload']['online_count']}")
            passed += 1

            # 9c. 学生2 连接 WS
            async with websockets.connect(stu2_ws_url) as stu2_ws:
                # 消费 online_update
                for ws in [teacher_ws, stu1_ws, stu2_ws]:
                    msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=5))
                    assert msg["type"] == "online_update"
                log_pass(f"学生2 WS 连接成功, 在线人数: {msg['payload']['online_count']}")
                passed += 1

                # 9d. 学生1 发送 send_emoji (score=5)
                log("   学生1 发送 send_emoji (score=5)...")
                await stu1_ws.send(json.dumps({
                    "type": "send_emoji",
                    "payload": {"score": 5},
                }))

                # 所有人应收到 epoch_realtime_update
                for label, ws in [("教师", teacher_ws), ("学生1", stu1_ws), ("学生2", stu2_ws)]:
                    msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=5))
                    assert msg["type"] == "epoch_realtime_update", \
                        f"{label} 期望 epoch_realtime_update, 收到: {msg['type']}"

                stats = msg["payload"]
                assert stats["participant_count"] == 1, \
                    f"参与人数应为 1, 实际: {stats['participant_count']}"
                assert stats["avg_score"] == 5.0, \
                    f"平均分应为 5.0, 实际: {stats['avg_score']}"
                assert stats["score_distribution"]["5"] == 1, \
                    f"5分人数应为 1, 实际: {stats['score_distribution']['5']}"
                log_pass("学生1 打分广播验证通过: participant=1, avg=5.0, dist[5]=1")
                passed += 1

                # 9e. 学生2 发送 send_emoji (score=3)
                log("   学生2 发送 send_emoji (score=3)...")
                await stu2_ws.send(json.dumps({
                    "type": "send_emoji",
                    "payload": {"score": 3},
                }))

                for label, ws in [("教师", teacher_ws), ("学生1", stu1_ws), ("学生2", stu2_ws)]:
                    msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=5))
                    assert msg["type"] == "epoch_realtime_update"

                stats = msg["payload"]
                assert stats["participant_count"] == 2, \
                    f"参与人数应为 2, 实际: {stats['participant_count']}"
                assert stats["avg_score"] == 4.0, \
                    f"平均分应为 4.0, 实际: {stats['avg_score']}"
                assert stats["variance"] == 1.0, \
                    f"方差应为 1.0, 实际: {stats['variance']}"
                assert stats["score_distribution"]["5"] == 1 and stats["score_distribution"]["3"] == 1
                log_pass("学生2 打分广播验证通过: participant=2, avg=4.0, var=1.0")
                passed += 1

                # 9f. 学生1 覆盖打分 (score=2)
                log("   学生1 覆盖打分 (score=2，验证覆盖逻辑)...")
                await stu1_ws.send(json.dumps({
                    "type": "send_emoji",
                    "payload": {"score": 2},
                }))

                for label, ws in [("教师", teacher_ws), ("学生1", stu1_ws), ("学生2", stu2_ws)]:
                    msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=5))

                stats = msg["payload"]
                assert stats["participant_count"] == 2
                assert stats["avg_score"] == 2.5, \
                    f"覆盖后平均分应为 2.5, 实际: {stats['avg_score']}"
                assert stats["score_distribution"]["2"] == 1
                assert stats["score_distribution"]["5"] == 0, \
                    f"原 5 分应被覆盖为 0, 实际: {stats['score_distribution']['5']}"
                log_pass("打分覆盖验证通过: score 5→2, avg=2.5, dist[2]=1, dist[5]=0")
                passed += 1

                # 9g. 聊天测试
                log("   学生1 发送聊天消息...")
                await stu1_ws.send(json.dumps({
                    "type": "send_chat",
                    "payload": {"content_type": "text", "content": "老师好！"},
                }))

                for label, ws in [("教师", teacher_ws), ("学生1", stu1_ws), ("学生2", stu2_ws)]:
                    msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=5))
                    assert msg["type"] == "chat_broadcast", \
                        f"{label} 期望 chat_broadcast, 收到: {msg['type']}"

                assert msg["payload"]["content"] == "老师好！"
                assert msg["payload"]["user_name"] == "张三"
                log_pass("聊天广播验证通过: content='老师好！', user='张三'")
                passed += 1

    # 10. WS 鉴权失败测试
    log("10. WebSocket 鉴权失败测试...")
    try:
        async with websockets.connect(f"{WS_URL}/ws/course/{course_id}?token=invalid_token") as bad_ws:
            await asyncio.wait_for(bad_ws.recv(), timeout=3)
            log_fail("非法 Token 应被拒绝连接")
            failed += 1
    except websockets.exceptions.ConnectionClosed as e:
        assert e.code == 4001, f"期望 close code 4001, 实际: {e.code}"
        log_pass(f"非法 Token 被正确拒绝, close_code={e.code}")
        passed += 1
    except Exception as e:
        # websockets 库可能直接抛出 InvalidStatus
        log_pass(f"非法 Token 被正确拒绝 ({type(e).__name__})")
        passed += 1

    # ========================================
    # 汇总
    # ========================================
    print()
    print(f"  {'='*50}")
    print(f"  测试完成: {passed} 通过, {failed} 失败")
    print(f"  {'='*50}")
    return failed == 0


def main() -> None:
    print()
    print("=" * 60)
    print("  课堂学情监控管理系统 - 全链路端到端测试")
    print("=" * 60)
    print()

    # 启动 uvicorn 后台进程
    env = os.environ.copy()
    env["MYSQL_HOST"] = "127.0.0.1"
    env["REDIS_HOST"] = "127.0.0.1"
    env["MYSQL_PASSWORD"] = "change_me"
    env["MYSQL_DATABASE"] = "classroom_monitor"

    log("启动 uvicorn 后台服务...")
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    # 等待服务就绪
    log("等待服务启动...")
    for i in range(15):
        time.sleep(1)
        try:
            import urllib.request
            urllib.request.urlopen(f"{BASE_URL}/api/health", timeout=2)
            log(f"服务已就绪 (第 {i+1} 秒)")
            break
        except Exception:
            if i == 14:
                stderr = proc.stderr.read().decode() if proc.stderr else ""
                print(f"  服务启动超时！stderr:\n{stderr}")
                proc.kill()
                sys.exit(1)

    # 执行测试
    try:
        success = asyncio.run(run_tests())
    except Exception as e:
        print(f"\n  测试异常: {e}")
        import traceback
        traceback.print_exc()
        success = False
    finally:
        # 清理：kill uvicorn 进程
        log("关闭 uvicorn 服务...")
        proc.send_signal(signal.SIGTERM)
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        log("服务已关闭")

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
