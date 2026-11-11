# -*- coding: utf-8 -*-
"""
src/inference/llm_engine.py
===========================
Unified offline model registry validator (models/manifest.toml) and inference
engines (vLLM for 2x RTX 5090 Linux container, Transformers fallback, and <think>/code parser).
"""
from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol, Tuple

try:
    import tomllib  # Python 3.11+
except ImportError:
    import tomli as tomllib  # Python 3.9 fallback


CUTOFF_DATE = "2026-10-26"
MAX_TOTAL_PARAMS_B = 15.0


def extract_thinking_and_code(response_text: str) -> Tuple[Optional[str], str]:
    """Extract raw untruncated <think>...</think> reasoning and Python code block."""
    if not response_text:
        return None, ""

    think_matches = re.findall(r"<think>(.*?)</think>", response_text, re.DOTALL | re.IGNORECASE)
    if think_matches:
        thinking: Optional[str] = "\n\n".join(m.strip() for m in think_matches if m.strip()) or None
    elif "<think>" in response_text.lower() and "</think>" not in response_text.lower():
        # Handle unclosed thinking trace cleanly without truncation
        idx = response_text.lower().find("<think>")
        thinking = response_text[idx + 7:].strip() or None
    else:
        thinking = None

    code_area = re.sub(r"<think>.*?</think>", "", response_text, flags=re.DOTALL | re.IGNORECASE)
    py_blocks = re.findall(r"```(?:python)?\s*\n(.*?)```", code_area, re.DOTALL | re.IGNORECASE)
    if py_blocks:
        code = py_blocks[-1].strip()
    else:
        code = code_area.strip()
    return thinking, code


def _sha256_dir_or_file(path: Path) -> str:
    h = hashlib.sha256()
    if path.is_file():
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        return h.hexdigest()
    files = sorted(p for p in path.rglob("*") if p.is_file())
    for p in files:
        h.update(p.relative_to(path).as_posix().encode("utf-8"))
        with p.open("rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
    return h.hexdigest()


def validate_manifest(
    manifest_path: str = "models/manifest.toml",
    root_dir: Optional[str] = None,
    check_weights: bool = True,
) -> Dict[str, Any]:
    """Validate models/manifest.toml against competition rules (<=15B, <2026-10-26, local paths)."""
    m_path = Path(manifest_path)
    if not m_path.exists():
        raise FileNotFoundError(f"Model manifest not found: {manifest_path}")

    with m_path.open("rb") as f:
        data = tomllib.load(f)

    select_map: Dict[str, str] = data.get("select", {})
    models_list: List[Dict[str, Any]] = data.get("model", [])
    by_name = {m["name"]: m for m in models_list if "name" in m}

    if not select_map:
        raise ValueError("Manifest missing [select] section")

    base_dir = Path(root_dir) if root_dir else m_path.parent.parent
    total_params = 0.0
    selected_entries: Dict[str, Dict[str, Any]] = {}

    for role, model_name in select_map.items():
        if model_name not in by_name:
            raise ValueError(f"Selected model {model_name!r} for role {role!r} not in [[model]]")
        entry = by_name[model_name]

        rel_date = str(entry.get("release_date", ""))
        if not rel_date or rel_date >= CUTOFF_DATE:
            raise ValueError(f"Model {model_name!r} release_date {rel_date!r} must be strictly before {CUTOFF_DATE}")

        params_b = float(entry.get("params_b", 0.0))
        if params_b <= 0:
            raise ValueError(f"Model {model_name!r} has invalid params_b={params_b}")
        total_params += params_b

        rel_model_path = Path(str(entry.get("path", "")))
        if not rel_model_path.parts or rel_model_path.parts[0] != "models":
            raise ValueError(f"Model {model_name!r} path {rel_model_path!r} must live under models/")

        if check_weights:
            abs_model_path = base_dir / rel_model_path
            if not abs_model_path.exists():
                raise FileNotFoundError(f"Offline model weights missing at {abs_model_path}")
            expected_sha = str(entry.get("sha256", "")).strip()
            if expected_sha and expected_sha != "PENDING_EXPORT":
                actual_sha = _sha256_dir_or_file(abs_model_path)
                if actual_sha != expected_sha:
                    raise ValueError(f"SHA-256 mismatch for {model_name}: expected {expected_sha}, got {actual_sha}")

        selected_entries[role] = entry

    if total_params > MAX_TOTAL_PARAMS_B:
        raise ValueError(
            f"Combined selected model parameters ({total_params:.2f}B) exceed 15B budget!"
        )

    return {"select": select_map, "models": selected_entries, "total_params_b": total_params}


class TextGenerator(Protocol):
    def generate(self, prompt: str, temperature: float = 0.0, n: int = 1, seed: int = 42) -> List[str]:
        ...


class VllmEngine:
    """Offline vLLM engine tuned for 2x RTX 5090 / single GPU containers."""

    def __init__(
        self,
        model_path: str,
        max_model_len: int = 16384,
        max_new_tokens: int = 2048,
        tensor_parallel_size: Optional[int] = None,
        gpu_memory_utilization: float = 0.90,
    ):
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
        import torch
        from vllm import LLM

        tp = tensor_parallel_size or max(torch.cuda.device_count(), 1)
        self.max_new_tokens = max_new_tokens
        self.llm = LLM(
            model=model_path,
            tensor_parallel_size=tp,
            max_model_len=max_model_len,
            gpu_memory_utilization=gpu_memory_utilization,
            trust_remote_code=False,
            dtype="bfloat16",
            seed=42,
        )

    def generate(self, prompt: str, temperature: float = 0.0, n: int = 1, seed: int = 42) -> List[str]:
        from vllm import SamplingParams

        params = SamplingParams(
            temperature=temperature if n > 1 else 0.0,
            top_p=0.95 if temperature > 0 else 1.0,
            max_tokens=self.max_new_tokens,
            n=n,
            seed=seed,
        )
        outputs = self.llm.generate([prompt], params, use_tqdm=False)
        return [cand.text for cand in outputs[0].outputs]


class TransformersEngine:
    """Offline HuggingFace / PEFT / Unsloth fallback engine when vLLM is unavailable."""

    def __init__(self, model_path: str, max_new_tokens: int = 1536, load_in_4bit: bool = True):
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
        self.max_new_tokens = max_new_tokens
        try:
            from unsloth import FastLanguageModel

            self.model, self.tokenizer = FastLanguageModel.from_pretrained(
                model_name=model_path,
                max_seq_length=8192,
                dtype=None,
                load_in_4bit=load_in_4bit,
                local_files_only=True,
            )
            FastLanguageModel.for_inference(self.model)
        except ImportError:
            from transformers import AutoModelForCausalLM, AutoTokenizer
            import torch

            self.tokenizer = AutoTokenizer.from_pretrained(model_path, local_files_only=True)
            self.model = AutoModelForCausalLM.from_pretrained(
                model_path,
                torch_dtype=torch.bfloat16 if torch.cuda.is_available() else torch.float32,
                device_map="auto" if torch.cuda.is_available() else None,
                local_files_only=True,
            )

    def generate(self, prompt: str, temperature: float = 0.0, n: int = 1, seed: int = 42) -> List[str]:
        import torch

        torch.manual_seed(seed)
        inputs = self.tokenizer(prompt, return_tensors="pt")
        device = next(self.model.parameters()).device
        inputs = {k: v.to(device) for k, v in inputs.items()}

        results: List[str] = []
        do_sample = temperature > 0.0
        for _ in range(n):
            with torch.no_grad():
                out = self.model.generate(
                    **inputs,
                    max_new_tokens=self.max_new_tokens,
                    do_sample=do_sample,
                    temperature=temperature if do_sample else None,
                    pad_token_id=self.tokenizer.eos_token_id,
                )
            gen_ids = out[0][inputs["input_ids"].shape[1]:]
            results.append(self.tokenizer.decode(gen_ids, skip_special_tokens=True))
        return results


def build_offline_engine(model_path: str, backend: str = "auto") -> TextGenerator:
    """Create the best available offline engine (vLLM -> Transformers)."""
    if backend == "vllm":
        return VllmEngine(model_path)
    if backend == "transformers":
        return TransformersEngine(model_path)
    try:
        import vllm  # noqa: F401
        return VllmEngine(model_path)
    except ImportError:
        return TransformersEngine(model_path)
