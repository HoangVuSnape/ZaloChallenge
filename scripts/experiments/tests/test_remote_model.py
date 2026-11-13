"""Hosted-model client (scripts/experiments/answer_path/remote_model.py) against a local fake endpoint."""

import datetime as dt
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from datamate.query import answer_question
from scripts.experiments.answer_path.remote_model import (
    RemoteError,
    RemoteJsonModel,
    RemoteSettings,
    env_value,
    read_dotenv,
)
from scripts.experiments.tests.fake_openai_server import FakeServer
from tests.query_helpers import RULEBOOK, query
from tests.test_query_metric_path import AS_OF, MARCH, gold

SCHEMA = {"type": "object", "properties": {"measure": {"enum": ["doanh_thu"]}}}


def model(server: FakeServer, **kw) -> RemoteJsonModel:
    return RemoteJsonModel(RemoteSettings(server.url, "Qwen/Qwen3-8B", **kw), api_key="secret")


class TestRequest(unittest.TestCase):
    def test_greedy_seeded_thinking_off_with_the_schema_as_guided_json(self):
        with FakeServer() as server:
            text = model(server).generate("câu hỏi", SCHEMA)
        self.assertEqual(json.loads(text)["measure"], "doanh_thu")
        body = server.bodies[0]
        self.assertEqual(body["messages"], [{"role": "user", "content": "câu hỏi"}])
        self.assertEqual((body["temperature"], body["seed"], body["model"]), (0, 0, "Qwen/Qwen3-8B"))
        self.assertEqual(body["chat_template_kwargs"], {"enable_thinking": False})
        self.assertEqual(body["guided_json"], SCHEMA)
        self.assertEqual(server.headers[0]["Authorization"], "Bearer secret")

    def test_other_structured_modes(self):
        with FakeServer() as server:
            _ = model(server, structured="response_format").generate("q", SCHEMA)
            _ = model(server, structured="structured_outputs").generate("q", SCHEMA)
            _ = model(server, structured="none").generate("q", SCHEMA)
        self.assertEqual(server.bodies[0]["response_format"]["json_schema"]["schema"], SCHEMA)
        self.assertEqual(server.bodies[1]["structured_outputs"], {"json": SCHEMA})
        self.assertFalse({"guided_json", "response_format", "structured_outputs"} & set(server.bodies[2]))

    def test_settings_record_never_holds_the_key(self):
        with FakeServer() as server:
            self.assertNotIn("secret", json.dumps(model(server).settings.record()))


class TestResponse(unittest.TestCase):
    def test_thinking_block_is_dropped_and_logprobs_averaged(self):
        with FakeServer(answer='<think>hmm</think>{"measure": "doanh_thu"}') as server:
            out = model(server).generate_many(["a"], [SCHEMA])[0]
        self.assertEqual(out.text, '{"measure": "doanh_thu"}')
        self.assertAlmostEqual(out.mean_logprob or 0.0, -0.2)

    def test_many_prompts_keep_their_order(self):
        with FakeServer() as server:
            outs = model(server, concurrency=3).generate_many(["a", "b", "c"], [SCHEMA] * 3)
        self.assertEqual(len(outs), 3)
        self.assertEqual(sorted(b["messages"][0]["content"] for b in server.bodies), ["a", "b", "c"])

    def test_transient_errors_are_retried_and_others_raise(self):
        with FakeServer(fail_first=2, fail_status=503) as server:
            _ = model(server, retries=2).generate("q", SCHEMA)
        self.assertEqual(len(server.bodies), 3)
        with FakeServer(fail_first=5, fail_status=400) as server, self.assertRaises(RemoteError):
            _ = model(server, retries=3).generate("q", SCHEMA)
        self.assertEqual(len(server.bodies), 1)

    def test_check_lists_the_served_models_and_rejects_a_wrong_name(self):
        with FakeServer(served="qwen3-8b") as server:
            self.assertEqual(RemoteJsonModel(RemoteSettings(server.url, "qwen3-8b")).check(), ["qwen3-8b"])
            with self.assertRaisesRegex(RemoteError, "--endpoint-model"):
                _ = RemoteJsonModel(RemoteSettings(server.url, "Qwen/Qwen3-8B")).check()
            with self.assertRaisesRegex(RemoteError, "HTTP 404"):
                _ = RemoteJsonModel(RemoteSettings(server.url + "/nope", "qwen3-8b")).check()

    def test_ngrok_header_is_sent(self):
        with FakeServer() as server:
            _ = model(server).generate("q", SCHEMA)
        headers = {k.lower(): v for k, v in server.headers[0].items()}   # urllib capitalises names
        self.assertEqual(headers.get("ngrok-skip-browser-warning"), "1")


class TestDotenv(unittest.TestCase):
    def test_environment_wins_over_the_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".env"
            _ = path.write_text('# c\nexport A="1"\nB = 2\n', encoding="utf-8")
            self.assertEqual(read_dotenv(path), {"A": "1", "B": "2"})
            with mock.patch.dict(os.environ, {"B": "env"}):
                self.assertEqual((env_value("A", path), env_value("B", path), env_value("C", path)),
                                 ("1", "env", None))
            self.assertEqual(read_dotenv(Path(tmp) / "missing"), {})


class TestAnswerPath(unittest.TestCase):
    def test_a_question_answered_through_the_endpoint(self):
        with FakeServer(answer=query("doanh_thu", MARCH)) as server:
            result = answer_question("q", "Doanh thu tháng 3 năm 2025 là bao nhiêu?", AS_OF, gold(), RULEBOOK,
                                     None, model(server))
        self.assertEqual(result.answer.submission("q"), {"id": "q", "type": "number", "answer": 1001})
        self.assertEqual(result.log["signals"]["mean_logprob"], -0.2)
        self.assertIn("SELECT", result.log["code"])
        self.assertEqual(dt.date.fromisoformat(result.log["as_of_date"]), AS_OF)


if __name__ == "__main__":
    unittest.main()
