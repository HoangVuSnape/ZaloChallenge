"""Bắn thử server vLLM đang host trên Kaggle qua ngrok.

Dev-only. Đọc VLLM_API_KEY (và tùy chọn VLLM_BASE_URL) từ .env ở gốc repo.

    uv run python scripts/experiments/model_comparison/kaggle/ping_server.py \
        --base-url https://<ngrok-domain>/v1

Không in API key ra màn hình.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[4]
DEFAULT_PROMPT = (
    "Tổng doanh thu 3 tháng là 120, 150 và 90 triệu đồng. "
    "Trung bình mỗi tháng bao nhiêu triệu? Trả lời ngắn gọn."
)


def load_dotenv(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        values[key.strip().removeprefix("export ").strip()] = val.strip().strip("\"'")
    return values


def call(base_url: str, api_key: str, path: str, body: dict[str, Any] | None = None, timeout: float = 300) -> dict[str, Any]:
    req = urllib.request.Request(
        base_url.rstrip("/") + path,
        data=json.dumps(body).encode() if body is not None else None,
        method="POST" if body is not None else "GET",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "ngrok-skip-browser-warning": "1",
            "User-Agent": "datamate-dev-ping",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):  # Windows console
            stream.reconfigure(encoding="utf-8")
    env = {**load_dotenv(ROOT / ".env"), **os.environ}
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--base-url", default=env.get("VLLM_BASE_URL"), help="vd https://xxx.ngrok-free.dev/v1")
    ap.add_argument("--prompt", default=DEFAULT_PROMPT)
    ap.add_argument("--thinking", action="store_true", help="bật chế độ thinking của Qwen3")
    ap.add_argument("--max-tokens", type=int, default=512)
    args = ap.parse_args()

    api_key = env.get("VLLM_API_KEY")
    if not api_key:
        sys.exit("Thiếu VLLM_API_KEY trong .env")
    if not args.base_url:
        sys.exit("Thiếu --base-url (hoặc VLLM_BASE_URL trong .env)")
    base_url = args.base_url.rstrip("/")
    if not base_url.endswith("/v1"):
        base_url += "/v1"

    try:
        models = call(base_url, api_key, "/models", timeout=30)
        model_id = models["data"][0]["id"]
        print(f"[ok] /models -> {model_id}")

        t0 = time.time()
        r = call(base_url, api_key, "/chat/completions", {
            "model": model_id,
            "messages": [{"role": "user", "content": args.prompt}],
            "temperature": 0,
            "max_tokens": args.max_tokens,
            "chat_template_kwargs": {"enable_thinking": args.thinking},
        })
    except urllib.error.HTTPError as e:
        text = e.read().decode("utf-8", "replace")
        if "ERR_NGROK_3200" in text:
            hint = "tunnel ngrok offline: notebook Kaggle chưa chạy tới ô ngrok hoặc đã tắt"
        else:
            hint = {401: "sai VLLM_API_KEY", 404: "sai đường dẫn (thiếu /v1?)",
                    502: "ngrok có nhưng vLLM phía sau chưa chạy / đã chết"}.get(e.code, "")
        sys.exit(f"[lỗi] HTTP {e.code}: {hint}\n{text[:300]}")
    except urllib.error.URLError as e:
        sys.exit(f"[lỗi] không kết nối được: {e.reason}")

    dt = time.time() - t0
    msg = r["choices"][0]["message"]
    usage = r.get("usage", {})
    if msg.get("reasoning_content"):
        print("--- thinking ---\n" + msg["reasoning_content"].strip())
    print("--- answer ---\n" + (msg.get("content") or "").strip())
    toks = usage.get("completion_tokens", 0)
    print(f"--- {dt:.1f}s | prompt {usage.get('prompt_tokens')} tok | completion {toks} tok"
          f" | {toks / dt if dt else 0:.1f} tok/s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
