"""本地启动脚本（在 backend 目录下执行）：python run.py"""
from __future__ import annotations

import uvicorn

if __name__ == "__main__":
    # reload=True 方便开发；正式演示可用 --no-reload
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=False)
