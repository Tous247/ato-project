"""真实调用一次 DeepSeek，生成可归档的「API 调用记录」（工具使用证据）。

前提：backend/.env 中已配置真实 DEEPSEEK_API_KEY（未配置时脚本会提示并退出）。

用法（项目根目录）：
    python docs/ai_smoke.py
输出：
    控制台 + docs/evidence/ai_call_log.txt（含模型、token 数、耗时、返回卡片数，Key 仅掩码）
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from app import ai_client, config  # noqa: E402

OUT = Path(__file__).resolve().parent / "evidence" / "ai_call_log.txt"

TEXT = (
    "TCP 三次握手用于在客户端与服务端之间建立可靠连接。"
    "第一次握手：客户端发送 SYN 报文，进入 SYN_SENT 状态。"
    "第二次握手：服务端回复 SYN+ACK 报文，进入 SYN_RCVD 状态。"
    "第三次握手：客户端发送 ACK，双方进入 ESTABLISHED 状态。"
    "三次握手的目的是确认双方收发能力正常并同步初始序列号。"
    "四次挥手用于断开连接，因为 TCP 是全双工，两个方向需要各自关闭一次。"
)


def main() -> int:
    lines: list[str] = []
    lines.append("=" * 64)
    lines.append("DeepSeek API 调用记录（用于报告「工具使用证据」）")
    lines.append(f"时间：{time.strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"Base URL：{config.deepseek_base_url()}")
    lines.append(f"模型：{config.deepseek_model()}")
    lines.append(f"Key（掩码）：{config.masked_api_key() or '未配置'}")
    lines.append("=" * 64)

    if not config.ai_enabled():
        lines.append("[提示] 未检测到有效 DEEPSEEK_API_KEY，未发起真实调用。")
        lines.append("       请先在 backend/.env 中填写 Key（形如 sk-xxxxxxxx），再重新运行本脚本。")
        text = "\n".join(lines)
        print(text)
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(text, encoding="utf-8")
        return 1

    started = time.perf_counter()
    try:
        content, meta = ai_client.call_deepseek(TEXT, max_cards=5)
        cards = ai_client.normalize_cards(ai_client.parse_ai_response(content), 5)
    except Exception as exc:  # 记录失败也算证据
        lines.append(f"[失败] {type(exc).__name__}: {exc}")
        text = "\n".join(lines)
        print(text)
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(text, encoding="utf-8")
        return 2

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    lines.append(f"调用结果：成功，返回 {len(cards)} 张卡片")
    lines.append(f"返回模型标识：{meta.get('model')}")
    lines.append(f"prompt_tokens={meta.get('prompt_tokens')}　completion_tokens={meta.get('completion_tokens')}　total_tokens={meta.get('total_tokens')}")
    lines.append(f"总耗时：{elapsed_ms} ms（HTTP 耗时 {meta.get('elapsed_ms')} ms）")
    lines.append("")
    lines.append("前 3 张卡片：")
    for index, card in enumerate(cards[:3], start=1):
        lines.append(f"  {index}. 正面：{card['front']}")
        lines.append(f"     背面：{card['back']}　标签：{card['tags']}")
    lines.append("")
    lines.append("说明：本次为真实网络调用，token 与耗时来自 DeepSeek 返回的 usage 字段；")
    lines.append("      Key 仅以掩码形式记录，可直接截图作为报告证据。")

    text = "\n".join(lines)
    print(text)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    print(f"\n已写入：{OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
