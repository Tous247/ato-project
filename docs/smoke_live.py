"""学卡 AI 端到端冒烟测试（真实启动后端 → 走完整业务流程 → 关闭后端）。

用法（在项目根目录执行）：
    python docs/smoke_live.py
结果同时打印到控制台并写入 docs/smoke_result.txt，可直接作为报告中的运行证据。
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import httpx

# Windows 控制台默认 GBK，遇到 ⑪ 这类字符会抛 UnicodeEncodeError，这里统一切到 UTF-8
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
BASE = "http://127.0.0.1:8000"
LOG_FILE = Path(__file__).resolve().parent / "smoke_result.txt"

LINES: list[str] = []
FAILURES = 0


def log(message: str = "") -> None:
    print(message)
    LINES.append(message)


def check(name: str, ok: bool, detail: str) -> None:
    global FAILURES
    if not ok:
        FAILURES += 1
    log(f"[{'PASS' if ok else 'FAIL'}] {name} → {detail}")


def wait_ready(client: httpx.Client, seconds: int = 25) -> None:
    for _ in range(seconds * 4):
        try:
            if client.get(f"{BASE}/api/health", timeout=2).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.25)
    raise RuntimeError("后端启动超时，请检查 8000 端口是否被占用")


def run_steps(client: httpx.Client) -> None:
    # ① 首页（前端构建产物由 FastAPI 同源托管）
    home = client.get(f"{BASE}/")
    check("① 首页可访问", home.status_code == 200 and "学卡" in home.text,
          f"HTTP {home.status_code}，HTML 长度 {len(home.text)}")

    # ② 健康检查（含 AI 配置状态）
    health = client.get(f"{BASE}/api/health").json()
    check("② 健康检查", health["status"] == "ok",
          f"ai_enabled={health['ai_enabled']} model={health['model']} frontend_built={health['frontend_built']}")

    # ③ 注册并拿到令牌
    username = f"demo{int(time.time()) % 100000}"
    reg = client.post(f"{BASE}/api/auth/register", json={"username": username, "password": "pass123456"})
    token = reg.json().get("token", "")
    check("③ 注册登录", reg.status_code == 200 and bool(token),
          f"username={username}，令牌长度 {len(token)}")
    headers = {"Authorization": f"Bearer {token}"}

    # ④ 新建卡组
    deck = client.post(f"{BASE}/api/decks", headers=headers,
                       json={"name": "计算机网络-第3章", "description": "三次握手 / 四次挥手"}).json()
    check("④ 新建卡组", deck.get("id") is not None, f"id={deck.get('id')} name={deck.get('name')}")

    # ⑤ 空正面校验（AC-02）
    bad = client.post(f"{BASE}/api/decks/{deck['id']}/cards", headers=headers,
                      json={"front": "   ", "back": "答案"})
    detail = bad.json().get("detail", "") if bad.status_code == 422 else ""
    check("⑤ 空正面校验", bad.status_code == 422 and detail == "卡片正面不能为空",
          f"HTTP {bad.status_code}，提示“{detail}”")

    # ⑥ 新建正常卡片
    card = client.post(f"{BASE}/api/decks/{deck['id']}/cards", headers=headers,
                       json={"front": "TCP 三次握手的作用是什么？",
                             "back": "确认双方收发能力并同步初始序列号", "tags": "网络"}).json()
    check("⑥ 新建卡片", card.get("id") is not None,
          f"id={card.get('id')} 到期日={card.get('due_date')} 来源={card.get('source')}")

    # ⑦ 待复习队列（AC-04）
    queue = client.get(f"{BASE}/api/review/queue", headers=headers).json()
    check("⑦ 待复习队列", queue["total_due"] >= 1,
          f"今日到期 {queue['total_due']} 张，本页返回 {len(queue['cards'])} 张")

    # ⑧ 提交评价“记得”（AC-05）
    ans = client.post(f"{BASE}/api/review/answer", headers=headers,
                      json={"card_id": card["id"], "quality": 4}).json()
    check("⑧ 评价与排期", ans["interval_days"] == 1 and ans["next_due"] > queue["today"],
          f"档位={ans['label']} 间隔={ans['interval_days']} 天 EF={ans['ef']} 下次到期={ans['next_due']}")

    # ⑨ 统计一致性（AC-11）
    stats = client.get(f"{BASE}/api/stats/overview?days=7", headers=headers).json()
    check("⑨ 统计看板", stats["today_reviews"] == 1 and stats["series"][-1]["count"] == 1,
          f"今日复习 {stats['today_reviews']} 次，累计 {stats['total_reviews']} 次，卡片总数 {stats['total_cards']}")

    # ⑩ AI 生成（未配置 Key → 本地规则降级，AC-07）
    note = (
        "TCP 三次握手用于建立可靠连接。第一次握手：客户端发送 SYN 报文，进入 SYN_SENT 状态。"
        "第二次握手：服务端回复 SYN+ACK 报文，进入 SYN_RCVD 状态。"
        "第三次握手：客户端发送 ACK，双方进入 ESTABLISHED 状态。"
    )
    gen = client.post(f"{BASE}/api/ai/generate", headers=headers,
                      json={"text": note, "max_cards": 6}).json()
    check("⑩ AI 生成（降级）", gen["mode"] in ("deepseek", "rule") and len(gen["cards"]) > 0,
          f"mode={gen['mode']} 生成 {len(gen['cards'])} 张，提示：{gen['warning']}")

    # ⑪ 批量入库（AI 结果确认后）
    bulk = client.post(f"{BASE}/api/decks/{deck['id']}/cards/bulk?source=ai", headers=headers,
                       json={"cards": gen["cards"]}).json()
    check("⑪ 批量入库", bulk["created"] == len(gen["cards"]), f"created={bulk['created']}，来源标记=ai")

    # ⑫ 导出 CSV 往返（AC-10）
    csv_resp = client.get(f"{BASE}/api/decks/{deck['id']}/export.csv", headers=headers)
    csv_text = csv_resp.text
    new_deck = client.post(f"{BASE}/api/decks", headers=headers,
                           json={"name": "导入测试卡组", "description": ""}).json()
    imported = client.post(f"{BASE}/api/decks/{new_deck['id']}/import", headers=headers,
                           json={"csv_text": csv_text}).json()
    has_bom = csv_text.startswith("\ufeff")
    check("⑫ CSV 导出/导入", has_bom and imported["created"] >= 1,
          f"含 BOM={has_bom}，导出 {csv_text.count(chr(10)) - 1} 行，导入 {imported['created']} 张")

    # ⑬ 未登录访问被拦截
    anon = client.get(f"{BASE}/api/decks")
    check("⑬ 未登录拦截", anon.status_code == 401,
          f"HTTP {anon.status_code}，提示“{anon.json().get('detail')}”")

    # ⑭ 数据持久化（重新查询同一数据库）
    cards_again = client.get(f"{BASE}/api/decks/{deck['id']}/cards", headers=headers).json()
    check("⑭ 数据持久化", len(cards_again) == bulk["created"] + 1,
          f"重新查询得到 {len(cards_again)} 张（应等于 1 + {bulk['created']}）")


def main() -> int:
    demo_db = BACKEND / "demo.db"
    if demo_db.exists():
        demo_db.unlink()

    env = os.environ.copy()
    env["STUDYCARD_DB"] = str(demo_db)
    env["PYTHONIOENCODING"] = "utf-8"

    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=str(BACKEND),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    log("=" * 60)
    log("学卡 AI 端到端冒烟测试")
    log(f"时间：{time.strftime('%Y-%m-%d %H:%M:%S')}")
    log(f"数据库：{demo_db}")
    log("=" * 60)
    try:
        with httpx.Client(timeout=30) as client:
            wait_ready(client)
            run_steps(client)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
        log("=" * 60)
        log(f"测试结束：失败项 {FAILURES} 个")
        LOG_FILE.write_text("\n".join(LINES), encoding="utf-8")
        print(f"结果已写入 {LOG_FILE}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
