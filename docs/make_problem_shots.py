"""把真实运行日志渲染成"终端截图"，作为报告中「未达成目标」的佐证图。

原则：
1. 图中每一行都直接来自原始日志（只做行筛选与去空白），不修改、不补写内容；
2. 图片底部标注来源文件，便于与 docs/evidence/logs/ 中的原件对照；
3. 日志按 UTF-16（PowerShell 重定向默认）或 UTF-8 自动识别解码。

用法（项目根目录）：
    python docs/make_problem_shots.py
输出：docs/evidence/problems/*.png
"""
from __future__ import annotations

import html
import re
import shutil
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DOCS = Path(__file__).resolve().parent
LOGS = DOCS / "evidence" / "logs"
AI_LOG = DOCS / "evidence" / "ai_call_log.txt"
OUT = DOCS / "evidence" / "problems"

ANSI = re.compile(r"\x1b\[[0-9;]*m")


def read_text(path: Path) -> str:
    raw = path.read_bytes()
    encodings = ["utf-16", "utf-8-sig", "gbk"] if b"\x00" in raw[:200] else ["utf-8-sig", "utf-16", "gbk"]
    best, best_bad = "", 10**9
    for enc in encodings:
        try:
            text = raw.decode(enc, errors="replace")
        except Exception:
            continue
        bad = text.count("\ufffd")
        if bad < best_bad:
            best, best_bad = text, bad
        if bad == 0:
            break
    return ANSI.sub("", best).replace("\r\n", "\n")


def pick(text: str, pattern: str, limit: int = 26) -> list[str]:
    """按正则筛选行，保持原始顺序。"""
    picked = [line.rstrip() for line in text.split("\n") if re.search(pattern, line)]
    picked = [line for line in picked if line.strip()][:limit]
    return picked or ["（未匹配到内容，请检查原始日志）"]


def build_html(title: str, subtitle: str, lines: list[str], source: str) -> str:
    body = "\n".join(html.escape(line) for line in lines)
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; padding: 18px; background: #eef1f6;
         font-family: "Microsoft YaHei", "Segoe UI", sans-serif; }}
  #shot {{ width: 1160px; background: #0f1720; border-radius: 10px; overflow: hidden;
           box-shadow: 0 10px 30px rgba(15,23,42,.25); }}
  .bar {{ display: flex; align-items: center; gap: 8px; padding: 9px 14px;
          background: #1b2634; border-bottom: 1px solid #2b3a4d; }}
  .dot {{ width: 11px; height: 11px; border-radius: 50%; }}
  .r {{ background: #ff5f57; }} .y {{ background: #febc2e; }} .g {{ background: #28c840; }}
  .ttl {{ color: #d7e0ea; font-size: 13px; margin-left: 8px; }}
  .sub {{ color: #8aa0b6; font-size: 12px; margin-left: auto; }}
  pre {{ margin: 0; padding: 16px 18px 18px; color: #d6e2ef; font-size: 13.5px;
         line-height: 1.55; font-family: Consolas, "Courier New", monospace;
         white-space: pre-wrap; word-break: break-all; }}
  .src {{ padding: 8px 14px; background: #131c27; color: #7f93a8; font-size: 11.5px;
          border-top: 1px solid #24313f; }}
</style></head><body>
<div id="shot">
  <div class="bar"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span>
    <span class="ttl">{html.escape(title)}</span><span class="sub">{html.escape(subtitle)}</span></div>
  <pre>{body}</pre>
  <div class="src">来源：{html.escape(source)}（原始日志逐行截取，未修改内容）</div>
</div></body></html>"""


def capture_path_demo() -> Path:
    """现场执行四条命令并记录真实输出（用于问题一：PATH 与完整路径对比）。"""
    import subprocess

    out = LOGS / "01-03-PATH与完整路径对比.log"
    commands = [
        "node --version",
        r"D:\browserDownload\nodeJs\node.exe --version",
        "npm --version",
        r"D:\browserDownload\nodeJs\npm.cmd --version",
    ]
    lines: list[str] = []
    for cmd in commands:
        proc = subprocess.run(cmd, shell=True, capture_output=True)
        text = (proc.stdout + proc.stderr).decode("gbk", errors="replace").strip()
        lines.append(f"PS> {cmd}")
        lines.append(text or "(无输出)")
        lines.append("")
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


SPECS = [
    {
        "out": "5-00-PATH与完整路径对比.png",
        "title": "环境复核 · Node / npm 版本与完整路径调用",
        "subtitle": "问题一验证：早期 shell 中 node 未在 PATH，改完整路径后可用",
        "source": "docs/evidence/logs/01-03-PATH与完整路径对比.log",
        "file": LOGS / "01-03-PATH与完整路径对比.log",
        "pattern": r".+",
        "limit": 12,
    },
    {
        "out": "5-01-pytest首次失败.png",
        "title": "pytest · 首次运行：1 failed, 47 passed",
        "subtitle": "问题三：档位校验漏在 next_interval()",
        "source": "docs/evidence/logs/05-01-pytest首次失败_1failed47passed.log",
        "file": LOGS / "05-01-pytest首次失败_1failed47passed.log",
        "pattern": r"failed|passed|DID NOT RAISE|test_invalid_quality|test_srs\.py|Failed|^\s*\^",
        "limit": 22,
    },
    {
        "out": "5-02-pytest修复后通过.png",
        "title": "pytest · 修复后：48 passed",
        "subtitle": "问题三验证：补齐校验后全部通过",
        "source": "docs/evidence/logs/05-02-pytest修复后48passed.log",
        "file": LOGS / "05-02-pytest修复后48passed.log",
        "pattern": r"passed|warning",
        "limit": 8,
    },
    {
        "out": "5-03-npm安装EPERM.png",
        "title": "npm install · EPERM：无法创建缓存目录",
        "subtitle": "问题二：依赖装不上，node_modules 未生成",
        "source": "docs/evidence/logs/04-01-npm安装EPERM报错.log",
        "file": LOGS / "04-01-npm安装EPERM报错.log",
        "pattern": r"EPERM|mkdir|node_cache|npm error|EXITCODE",
        "limit": 20,
    },
    {
        "out": "5-04-冒烟脚本GBK崩溃.png",
        "title": "python docs/smoke_live.py · UnicodeEncodeError",
        "subtitle": "问题五：打印 ⑪ 时 GBK 编码失败，脚本中断",
        "source": "docs/evidence/logs/05-03-冒烟脚本GBK编码崩溃traceback.log",
        "file": LOGS / "05-03-冒烟脚本GBK编码崩溃traceback.log",
        "pattern": r"Traceback|UnicodeEncodeError|smoke_live\.py|line \d+|sys\.exit|run_steps|log\(",
        "limit": 22,
    },
    {
        "out": "5-05-冒烟脚本修复后通过.png",
        "title": "python docs/smoke_live.py · 14 项全部 PASS",
        "subtitle": "问题五验证：重配置 UTF-8 后运行完成",
        "source": "docs/smoke_result.txt",
        "file": DOCS / "smoke_result.txt",
        "pattern": r"\[PASS\]|失败项|冒烟测试",
        "limit": 20,
    },
    {
        "out": "5-06-截图脚本首次超时.png",
        "title": "python docs/ui_capture.py · 首次运行 06-07b 被跳过",
        "subtitle": "问题七：自动截图脚本第一版拿不到「翻面后」画面",
        "source": "docs/evidence/logs/06-01-截图脚本首次跳过06-07b.log",
        "file": LOGS / "06-01-截图脚本首次跳过06-07b.log",
        "pattern": r"SKIP|Timeout|Locator\.click|INFO|OK .*06-07",
        "limit": 16,
        "sanitize": True,
    },
    {
        "out": "5-07-未配置Key未真实调用.png",
        "title": "python docs/ai_smoke.py · 未检测到有效 API Key",
        "subtitle": "问题八：无法证明真实调用，只能如实标注为「未发起」",
        "source": "docs/evidence/ai_call_log.txt",
        "file": AI_LOG,
        "pattern": r".+",
        "limit": 14,
    },
]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    capture_path_demo()

    # 归档"自动截图脚本首次跑失败"的日志（同一次开发过程的真实输出）
    extra = Path(r"C:\Users\60502\.cline\data\workspaces\chat\ui_capture.log")
    target = LOGS / "06-01-截图脚本首次跳过06-07b.log"
    if extra.exists() and not target.exists():
        shutil.copyfile(extra, target)

    from playwright.sync_api import sync_playwright

    done = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 900}, device_scale_factor=2)
        for spec in SPECS:
            file: Path = spec["file"]
            if not file.exists():
                print(f"[SKIP] {spec['out']}：缺少 {file.name}")
                continue
            lines = pick(read_text(file), spec["pattern"], limit=spec["limit"])
            source = spec["source"]
            if spec.get("sanitize"):
                # 原始日志中的中文已损坏（控制台 GBK 乱码），用 … 省略并注明，不臆造内容
                lines = [re.sub(r"[\u4e00-\u9fff\ufffd]+", "…", line) for line in lines]
                source += "（原文含乱码字符，已用 … 省略）"
            page.set_content(build_html(spec["title"], spec["subtitle"], lines, source))
            page.wait_for_timeout(250)
            page.locator("#shot").screenshot(path=str(OUT / spec["out"]))
            print(f"[OK] {spec['out']}")
            done += 1
        browser.close()

    print(f"完成：{done} 张，输出目录 {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
