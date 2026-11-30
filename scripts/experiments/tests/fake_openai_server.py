"""A local stand-in for an OpenAI-compatible chat endpoint (tests and dry runs of the hosted-model path).

It answers every ``POST /v1/chat/completions`` with a fixed metric query, records the request bodies, and
can fail the first N calls with a status code to exercise retries.

    python -m scripts.experiments.tests.fake_openai_server --port 8765   # dry run of eval_train --endpoint
"""

from __future__ import annotations

import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

REVENUE_THIS_MONTH = {"reasoning": "doanh thu tháng này", "measure": "doanh_thu", "filters": [],
                     "time": {"kind": "this_month"}, "output": "value"}


class FakeServer:
    def __init__(self, answer: dict[str, Any] | str = REVENUE_THIS_MONTH, fail_first: int = 0,
                 fail_status: int = 503, port: int = 0, served: str = "qwen3-8b") -> None:
        self.answer = answer
        self.served = served
        self.fail_first = fail_first
        self.fail_status = fail_status
        self.bodies: list[dict[str, Any]] = []
        self.headers: list[dict[str, str]] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def _json(self, payload: dict[str, Any]) -> None:
                data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self) -> None:  # noqa: N802 - http.server API
                if self.path.rstrip("/") != "/v1/models":
                    self.send_error(404)
                    return
                self._json({"object": "list", "data": [{"id": outer.served, "object": "model"}]})

            def do_POST(self) -> None:  # noqa: N802 - http.server API
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                outer.bodies.append(body)
                outer.headers.append(dict(self.headers.items()))
                if self.path.rstrip("/") != "/v1/chat/completions":
                    self.send_error(404)
                    return
                if len(outer.bodies) <= outer.fail_first:
                    self.send_error(outer.fail_status)
                    return
                content = outer.answer if isinstance(outer.answer, str) else json.dumps(outer.answer,
                                                                                       ensure_ascii=False)
                self._json({"choices": [{"message": {"role": "assistant", "content": content},
                                         "logprobs": {"content": [{"logprob": -0.1}, {"logprob": -0.3}]}}],
                            "usage": {"completion_tokens": 2}})

            def log_message(self, *_args: Any) -> None:
                return

        self._server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}/v1"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self) -> FakeServer:
        self._thread.start()
        return self

    def __exit__(self, *_exc: object) -> None:
        self._server.shutdown()
        self._server.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Local fake OpenAI-compatible endpoint.")
    _ = parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    with FakeServer(port=args.port) as server:
        print(f"serving {server.url} (Ctrl+C to stop)", flush=True)
        threading.Event().wait()
