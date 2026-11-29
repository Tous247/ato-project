"""自动生成产品界面截图（Playwright），用于报告第 6 章与 AC-01~AC-12 验收证据。

用法（项目根目录）：
    python docs/ui_capture.py
行为：
    1. 临时启动后端（端口 8013，独立数据库 demo_ui.db）；
    2. 通过 API 造演示数据（账号、卡组、卡片、AI 生成、复习记录）；
    3. 打开浏览器逐页截图到 docs/evidence/ui/；
    4. 关闭浏览器与后端。
说明：
    每一步独立 try/except，某一步失败不影响其它截图；结束时打印 OK/SKIP 汇总。
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import httpx

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
OUT_DIR = Path(__file__).resolve().parent / "evidence" / "ui"
BASE = "http://127.0.0.1:8013"
USERNAME = "demo_ui"
PASSWORD = "pass123456"

NOTE = (
    "TCP 三次握手用于在客户端与服务端之间建立可靠连接。"
    "第一次握手：客户端发送 SYN 报文，进入 SYN_SENT 状态。"
    "第二次握手：服务端回复 SYN+ACK 报文，进入 SYN_RCVD 状态。"
    "第三次握手：客户端发送 ACK，双方进入 ESTABLISHED 状态。"
    "三次握手的目的是确认双方收发能力正常并同步初始序列号。"
)

RESULT: list[str] = []


def log(msg: str) -> None:
    print(msg)
    RESULT.append(msg)


def wait_ready(client: httpx.Client, seconds: int = 30) -> None:
    for _ in range(seconds * 4):
        try:
            if client.get(f"{BASE}/api/health", timeout=2).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.25)
    raise RuntimeError("后端启动超时")


def seed_data() -> tuple[str, int]:
    """通过 API 建立演示数据，返回 (token, deck_id)。"""
    with httpx.Client(base_url=BASE, timeout=30) as c:
        reg = c.post("/api/auth/register", json={"username": USERNAME, "password": PASSWORD})
        if reg.status_code == 409:
            reg = c.post("/api/auth/login", json={"username": USERNAME, "password": PASSWORD})
        token = reg.json()["token"]
        headers = {"Authorization": f"Bearer {token}"}

        decks = c.get("/api/decks", headers=headers).json()
        deck = next((d for d in decks if d["name"] == "计算机网络-第3章"), None)
        if deck is None:
            deck = c.post(
                "/api/decks",
                headers=headers,
                json={"name": "计算机网络-第3章", "description": "三次握手 / 四次挥手"},
            ).json()

        cards = c.get(f"/api/decks/{deck['id']}/cards", headers=headers).json()
        if len(cards) < 3:
            manual = [
                {"front": "TCP 三次握手的作用是什么？", "back": "确认双方收发能力并同步初始序列号", "tags": "网络"},
                {"front": "四次挥手为什么需要 TIME_WAIT？", "back": "确保最后一个 ACK 能到达，并让旧报文在网络中消失", "tags": "网络"},
                {"front": "UDP 与 TCP 的核心区别？", "back": "UDP 无连接、不可靠、开销小；TCP 面向连接、可靠、有序", "tags": "对比"},
            ]
            for item in manual:
                c.post(f"/api/decks/{deck['id']}/cards", headers=headers, json=item)

        gen = c.post("/api/ai/generate", headers=headers, json={"text": NOTE, "max_cards": 5}).json()
        if gen.get("cards"):
            c.post(
                f"/api/decks/{deck['id']}/cards/bulk?source=ai",
                headers=headers,
                json={"cards": gen["cards"]},
            )

        cards = c.get(f"/api/decks/{deck['id']}/cards", headers=headers).json()
        summary = c.get("/api/review/today", headers=headers).json()
        if summary["total"] == 0 and len(cards) >= 4:
            # 只评价前 3 张，保留其余卡片今天到期，保证复习页有内容可截
            subset = cards[:3]
            for index, quality in enumerate([4, 3, 0, 5, 4, 3]):
                c.post(
                    "/api/review/answer",
                    headers=headers,
                    json={"card_id": subset[index % len(subset)]["id"], "quality": quality},
                )
        return token, deck["id"]


def capture(token: str, deck_id: int) -> None:
    from playwright.sync_api import sync_playwright

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    def shot(page, name: str, note: str, full: bool = True) -> None:
        try:
            page.screenshot(path=str(OUT_DIR / name), full_page=full)
            log(f"[OK]   {name}　{note}")
        except Exception as exc:  # 单张失败不影响整体
            log(f"[SKIP] {name}　{note} -> {exc}")

    with sync_playwright() as p:
        browser = p.chromium.launch()

        # ① 登录页（无令牌）
        ctx = browser.new_context(viewport={"width": 1280, "height": 860})
        page = ctx.new_page()
        page.goto(f"{BASE}/#/login", wait_until="networkidle")
        shot(page, "06-01-登录注册页.png", "登录 / 注册界面")
        ctx.close()

        # ② 已登录上下文
        ctx = browser.new_context(viewport={"width": 1280, "height": 860})
        ctx.add_init_script(f"localStorage.setItem('studycard_token', '{token}')")
        page = ctx.new_page()

        page.goto(f"{BASE}/#/decks", wait_until="networkidle")
        page.wait_for_timeout(900)
        shot(page, "06-02-我的卡组.png", "卡组列表与今日待复习角标")

        page.goto(f"{BASE}/#/decks/{deck_id}", wait_until="networkidle")
        page.wait_for_timeout(900)
        shot(page, "06-06-卡片列表.png", "卡片列表：来源 / 间隔 / EF / 到期日")

        # ③ 空正面校验（AC-02）
        try:
            page.get_by_role("button", name="添加卡片").click()
            page.wait_for_timeout(500)
            if "卡片正面不能为空" in page.inner_text("body"):
                shot(page, "06-03-空正面校验.png", "红字提示：卡片正面不能为空")
            else:
                log("[SKIP] 06-03 未出现校验提示")
        except Exception as exc:
            log(f"[SKIP] 06-03 校验截图失败 -> {exc}")

        # ④ AI 面板与生成结果（AC-06 / AC-07）
        try:
            page.get_by_text("AI 生成卡片（DeepSeek）", exact=False).click()
            page.wait_for_timeout(400)
            shot(page, "06-04-AI生成面板.png", "AI 面板与当前模式徽标")
            page.get_by_role("button", name="填入示例笔记").click()
            page.get_by_role("button", name="生成卡片").click()
            page.get_by_text("生成结果", exact=False).first.wait_for(timeout=60000)
            page.wait_for_timeout(700)
            shot(page, "06-05-AI生成结果可编辑.png", "生成结果表格（可编辑 / 勾选入库）")
        except Exception as exc:
            log(f"[SKIP] 06-04/05 AI 面板截图失败 -> {exc}")

        # ⑤ 复习页（AC-05）
        page.goto(f"{BASE}/#/review", wait_until="networkidle")
        page.wait_for_timeout(900)
        shot(page, "06-07a-复习页翻面前.png", "复习页：问题面")
        try:
            page.get_by_role("button", name="显示答案").click()
            page.wait_for_timeout(400)
            shot(page, "06-07b-复习页翻面后.png", "复习页：答案面 + 四档按钮")
        except Exception as exc:
            log(f"[SKIP] 06-07b 翻面失败 -> {exc}")

        # ⑥ 完成一轮 → 小结（AC-09）
        try:
            for _ in range(30):
                if "本轮复习完成" in page.inner_text("body"):
                    break
                clicked = False
                for label in ("简单 (4)", "记得 (3)", "模糊 (2)", "忘记 (1)"):
                    btn = page.get_by_role("button", name=label)
                    if btn.count() and btn.first.is_visible():
                        btn.first.click()
                        page.wait_for_timeout(350)
                        clicked = True
                        break
                if not clicked:
                    reveal = page.get_by_role("button", name="显示答案")
                    if reveal.count():
                        reveal.first.click()
                        page.wait_for_timeout(250)
                    else:
                        break
            shot(page, "06-08-复习小结.png", "本轮复习小结（各档计数）")
        except Exception as exc:
            log(f"[SKIP] 06-08 小结截图失败 -> {exc}")

        # ⑦ 统计页（AC-11）
        page.goto(f"{BASE}/#/stats", wait_until="networkidle")
        page.wait_for_timeout(900)
        shot(page, "06-09-统计页.png", "统计看板与近 7 日柱状图")

        # ⑧ 接口文档与 AI 状态（工具证据 / 脱敏证据）
        page.goto(f"{BASE}/docs", wait_until="networkidle")
        page.wait_for_timeout(1300)
        shot(page, "06-11-接口文档.png", "Swagger 接口文档")
        page.goto(f"{BASE}/api/ai/status", wait_until="networkidle")
        shot(page, "06-13-AI状态掩码.png", "/api/ai/status 只返回 Key 掩码")
        ctx.close()

        # ⑨ 窄屏 AC-12
        ctx = browser.new_context(viewport={"width": 375, "height": 667})
        ctx.add_init_script(f"localStorage.setItem('studycard_token', '{token}')")
        page = ctx.new_page()
        page.goto(f"{BASE}/#/review", wait_until="networkidle")
        page.wait_for_timeout(900)
        shot(page, "06-10-窄屏375复习页.png", "375×667 复习页（AC-12）")
        scroll_w = page.evaluate("document.documentElement.scrollWidth")
        client_w = page.evaluate("document.documentElement.clientWidth")
        log(f"[INFO] 窄屏 scrollWidth={scroll_w} / clientWidth={client_w} → 横向滚动：{'有' if scroll_w > client_w else '无'}")
        ctx.close()
        browser.close()


def main() -> int:
    db_file = BACKEND / "demo_ui.db"
    if db_file.exists():
        db_file.unlink()

    env = os.environ.copy()
    env["STUDYCARD_DB"] = str(db_file)
    env["PYTHONIOENCODING"] = "utf-8"

    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8013"],
        cwd=str(BACKEND),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    log("=" * 60)
    log("学卡 AI 界面截图（Playwright）")
    log(f"输出目录：{OUT_DIR}")
    log("=" * 60)
    try:
        with httpx.Client(timeout=30) as client:
            wait_ready(client)
        token, deck_id = seed_data()
        capture(token, deck_id)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()

    ok = sum(1 for line in RESULT if line.startswith("[OK]"))
    skip = sum(1 for line in RESULT if line.startswith("[SKIP]"))
    log("=" * 60)
    log(f"截图完成：成功 {ok} 张，跳过 {skip} 张")
    (OUT_DIR.parent / "ui_capture_result.txt").write_text("\n".join(RESULT), encoding="utf-8")
    print(f"结果已写入 {OUT_DIR.parent / 'ui_capture_result.txt'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
