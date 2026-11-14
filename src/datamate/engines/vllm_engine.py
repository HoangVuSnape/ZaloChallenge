"""vLLM adapter with structured output (xgrammar through vLLM's guided decoding), greedy and seeded.

Satisfies the answer path's ``ConstrainedModel`` Protocol (``generate``) and adds ``generate_many``
(one batched call for self-consistency variants, ticket 13) and ``count_tokens`` (the prompt budget of
the context builder). ``vllm`` is imported lazily: it ships with the image (``vllm/vllm-openai``), not
with ``requirements.txt``, so tests and dev machines without a GPU never import it.

Non-thinking mode: the Qwen3 model card warns that greedy decoding with thinking mode repeats; the
schema's ``reasoning`` field carries the model's reasoning instead.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class Generation:
    text: str
    mean_logprob: float | None     # mean log-probability of the generated tokens (calibrator signal)
    tokens: int


@dataclass(frozen=True, slots=True)
class VllmSettings:
    seed: int = 0
    max_tokens: int = 1024
    max_model_len: int = 8192
    tensor_parallel_size: int = 1
    gpu_memory_utilization: float = 0.85
    enable_thinking: bool = False


class VllmJsonModel:
    """One local model; every call is greedy (temperature 0) with a fixed seed and a JSON-schema constraint."""

    def __init__(self, weights: Path, settings: VllmSettings | None = None) -> None:
        from vllm import LLM  # pyright: ignore[reportMissingImports]

        self.settings = settings or VllmSettings()
        s = self.settings
        self._llm: Any = LLM(model=str(weights), seed=s.seed, max_model_len=s.max_model_len,
                             tensor_parallel_size=s.tensor_parallel_size,
                             gpu_memory_utilization=s.gpu_memory_utilization, trust_remote_code=False)
        self._tokenizer: Any = self._llm.get_tokenizer()

    def count_tokens(self, text: str) -> int:
        return len(self._tokenizer.encode(text))

    def _chat(self, prompt: str) -> str:
        return str(self._tokenizer.apply_chat_template(
            [{"role": "user", "content": prompt}], tokenize=False, add_generation_prompt=True,
            enable_thinking=self.settings.enable_thinking))

    def generate_many(self, prompts: Sequence[str], schemas: Sequence[Mapping[str, Any]]) -> list[Generation]:
        from vllm import SamplingParams  # pyright: ignore[reportMissingImports]
        from vllm.sampling_params import GuidedDecodingParams  # pyright: ignore[reportMissingImports]

        params = [SamplingParams(temperature=0.0, top_p=1.0, max_tokens=self.settings.max_tokens,
                                 seed=self.settings.seed, logprobs=0,
                                 guided_decoding=GuidedDecodingParams(json=dict(schema)))
                  for schema in schemas]
        outputs: Any = self._llm.generate([self._chat(p) for p in prompts], params, use_tqdm=False)
        result: list[Generation] = []
        for out in outputs:
            completion = out.outputs[0]
            n = len(completion.token_ids)
            cumulative = completion.cumulative_logprob
            mean = float(cumulative) / n if cumulative is not None and n else None
            result.append(Generation(str(completion.text), mean, n))
        return result

    def generate(self, prompt: str, schema: Mapping[str, Any]) -> str:
        return self.generate_many([prompt], [schema])[0].text
