"""Model hosted behind an OpenAI-compatible HTTP endpoint (development only, e.g. Qwen3-8B on Kaggle).

The answer path calls the model once per prompt with the same contract as
``datamate.engines.vllm_engine.VllmJsonModel``: greedy (temperature 0), fixed seed, the metric-query JSON
schema as a decoding constraint, Qwen3 thinking off. Only this request leaves the machine; the shop data,
DuckDB and the answers stay local. ``src/`` never imports this file: inference in the image is offline.

How the schema is sent (``structured``), depending on the server:
- ``guided_json`` (default): vLLM's extra field ``"guided_json": schema``;
- ``structured_outputs``: newer vLLM, ``"structured_outputs": {"json": schema}``;
- ``response_format``: OpenAI style ``{"type": "json_schema", "json_schema": {...}}`` (vLLM, SGLang,
  llama.cpp server, TGI...);
- ``none``: no constraint (the validator then rejects bad output, which abstains).

Standard library only (urllib), so the dev environment needs no new package.
"""

from __future__ import annotations

import json
import logging
import math
import os
import re
import time
import urllib.error
import urllib.request
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

STRUCTURED_MODES = ("guided_json", "structured_outputs", "response_format", "none")
_log = logging.getLogger(__name__)
_THINK = re.compile(r"<think>.*?</think>", re.DOTALL)


@dataclass(frozen=True, slots=True)
class RemoteSettings:
    base_url: str                     # e.g. https://xxxx.ngrok-free.app/v1  (".../chat/completions" is added)
    model: str                        # model name the server serves, e.g. "Qwen/Qwen3-8B"
    structured: str = "guided_json"
    seed: int = 0
    max_tokens: int = 1024
    timeout_s: float = 180.0
    retries: int = 3                  # transport errors and 429/5xx only; the request itself never changes
    concurrency: int = 4              # parallel requests for generate_many (k > 1)
    enable_thinking: bool = False
    logprobs: bool = True             # ask for token log-probs (calibrator signal) when the server has them

    def record(self) -> dict[str, Any]:
        return asdict(self)           # never holds the API key


@dataclass(frozen=True, slots=True)
class Generation:
    text: str
    mean_logprob: float | None
    tokens: int


class RemoteError(RuntimeError):
    pass


def _ms(started: float) -> int:
    return int(round((time.perf_counter() - started) * 1000))


def read_dotenv(path: Path) -> dict[str, str]:
    """``KEY=value`` lines of a ``.env`` file (git-ignored); missing file -> empty."""
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip().removeprefix("export ").strip()] = value.strip().strip("\"'")
    return values


def env_value(name: str, dotenv: Path) -> str | None:
    """The process environment wins over ``.env``."""
    return os.environ.get(name) or read_dotenv(dotenv).get(name) or None


class RemoteJsonModel:
    """``generate`` / ``generate_many`` / ``count_tokens`` over HTTP; one POST per prompt."""

    def __init__(self, settings: RemoteSettings, api_key: str | None = None) -> None:
        if settings.structured not in STRUCTURED_MODES:
            raise ValueError(f"structured must be one of {STRUCTURED_MODES}")
        self.settings = settings
        self._api_key = api_key
        self._url = settings.base_url.rstrip("/") + "/chat/completions"
        self.requests = 0
        # Every HTTP exchange (status, retries, latency, raw response; never the API key), for traces.
        self.exchanges: list[dict[str, Any]] = []

    # -- request ---------------------------------------------------------------------------------
    def body(self, prompt: str, schema: Mapping[str, Any]) -> dict[str, Any]:
        s = self.settings
        body: dict[str, Any] = {"model": s.model, "messages": [{"role": "user", "content": prompt}],
                                "temperature": 0, "top_p": 1, "seed": s.seed, "max_tokens": s.max_tokens,
                                "chat_template_kwargs": {"enable_thinking": s.enable_thinking}}
        if s.logprobs:
            body["logprobs"] = True
        if s.structured == "guided_json":
            body["guided_json"] = schema
        elif s.structured == "structured_outputs":
            body["structured_outputs"] = {"json": schema}
        elif s.structured == "response_format":
            body["response_format"] = {"type": "json_schema",
                                       "json_schema": {"name": "metric_query", "schema": schema, "strict": True}}
        return body

    def _headers(self) -> dict[str, str]:
        # ngrok free tunnels answer a browser-warning HTML page unless this header is present
        headers = {"Content-Type": "application/json", "ngrok-skip-browser-warning": "1",
                   "User-Agent": "datamate-dev-eval"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        return headers

    def check(self) -> list[str]:
        """``GET /models`` once before a run; raises ``RemoteError`` with a hint when the server is not usable."""
        url = self.settings.base_url.rstrip("/") + "/models"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=self._headers()), timeout=30) as resp:
                served = [str(m.get("id")) for m in json.loads(resp.read().decode("utf-8")).get("data") or []]
        except urllib.error.HTTPError as err:
            detail = err.read().decode("utf-8", "replace")
            hint = ("ngrok tunnel offline: the Kaggle notebook is stopped" if "ERR_NGROK_3200" in detail else
                    {401: "wrong API key", 404: "wrong path (missing /v1?)",
                     502: "tunnel up but the server behind it is down"}.get(err.code, ""))
            raise RemoteError(f"HTTP {err.code} from {url}: {hint} {detail[:200]}") from err
        except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError) as err:
            raise RemoteError(f"cannot reach {url}: {err}") from err
        if self.settings.model not in served:
            raise RemoteError(f"server serves {served}, not {self.settings.model!r} (use --endpoint-model)")
        return served

    def _post(self, body: Mapping[str, Any]) -> dict[str, Any]:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers = self._headers()
        last: Exception | None = None
        tries: list[dict[str, Any]] = []
        exchange: dict[str, Any] = {"url": self._url, "tries": tries}
        self.exchanges.append(exchange)
        n_tries = self.settings.retries + 1
        for attempt in range(n_tries):
            request = urllib.request.Request(self._url, data=data, headers=headers, method="POST")
            started = time.perf_counter()
            _log.debug("POST %s try %d/%d (%d bytes, timeout %.0f s)", self._url, attempt + 1, n_tries, len(data),
                       self.settings.timeout_s)
            try:
                with urllib.request.urlopen(request, timeout=self.settings.timeout_s) as response:
                    self.requests += 1
                    raw = response.read().decode("utf-8")
                    tries.append({"status": response.status, "latency_ms": _ms(started)})
                    exchange["response"] = json.loads(raw)
                    usage = exchange["response"].get("usage") or {}
                    _log.info("HTTP %d in %.1f s (prompt %s tok, completion %s tok)", response.status,
                              _ms(started) / 1000, usage.get("prompt_tokens"), usage.get("completion_tokens"))
                    return exchange["response"]
            except urllib.error.HTTPError as err:
                detail = err.read().decode("utf-8", "replace")[:2000]
                tries.append({"status": err.code, "latency_ms": _ms(started), "error": detail})
                _log.warning("HTTP %d on try %d/%d after %.1f s: %s", err.code, attempt + 1, n_tries,
                             _ms(started) / 1000, detail[:300])
                if err.code not in (408, 429, 500, 502, 503, 504):
                    raise RemoteError(f"HTTP {err.code} from {self._url}: {detail}") from err
                last = RemoteError(f"HTTP {err.code}: {detail}")
            except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError) as err:
                tries.append({"status": None, "latency_ms": _ms(started), "error": f"{type(err).__name__}: {err}"})
                _log.warning("%s on try %d/%d after %.1f s: %s", type(err).__name__, attempt + 1, n_tries,
                             _ms(started) / 1000, err)
                last = err
            if attempt + 1 < n_tries:
                wait = min(2 ** attempt, 10)
                _log.info("retrying in %d s", wait)
                time.sleep(wait)
        raise RemoteError(f"no answer from {self._url} after {self.settings.retries + 1} tries: {last}")

    @staticmethod
    def parse(response: Mapping[str, Any]) -> Generation:
        choice = (response.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        text = _THINK.sub("", str(message.get("content") or "")).strip()
        lps = [t.get("logprob") for t in ((choice.get("logprobs") or {}).get("content") or [])]
        values = [float(v) for v in lps if isinstance(v, int | float) and math.isfinite(v)]
        usage = response.get("usage") or {}
        tokens = int(usage.get("completion_tokens") or len(values))
        return Generation(text, sum(values) / len(values) if values else None, tokens)

    # -- ConstrainedModel / BatchModel -------------------------------------------------------------
    def generate(self, prompt: str, schema: Mapping[str, Any]) -> str:
        return self.parse(self._post(self.body(prompt, schema))).text

    def generate_many(self, prompts: Sequence[str], schemas: Sequence[Mapping[str, Any]]) -> list[Generation]:
        bodies = [self.body(p, s) for p, s in zip(prompts, schemas, strict=True)]
        if len(bodies) == 1 or self.settings.concurrency <= 1:
            return [self.parse(self._post(b)) for b in bodies]
        with ThreadPoolExecutor(max_workers=min(self.settings.concurrency, len(bodies))) as pool:
            return [self.parse(r) for r in pool.map(self._post, bodies)]      # results keep prompt order

    @staticmethod
    def count_tokens(text: str) -> int:
        """No local tokenizer: the context builder's conservative approximation."""
        from datamate.query.context import approx_tokens

        return approx_tokens(text)
