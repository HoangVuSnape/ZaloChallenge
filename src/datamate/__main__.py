"""Entry point for ``predict.sh`` (``python -m datamate``): ``/data`` -> ``/result`` with the selected model.

Every default is spelled out in ``predict.sh``; the values here only back it up. Start-up checks the
model manifest (ADR 0002) and stops with an error rather than run an unchecked model.
"""

from __future__ import annotations

import argparse
import dataclasses
import sys
import time
from collections.abc import Sequence
from pathlib import Path

STARTED = time.monotonic()
PACKAGE = Path(__file__).resolve().parent
CODE_DIR = PACKAGE.parents[1]
ROLE = "answer_model"


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="datamate", description="Answer /data questions into /result.")
    _ = p.add_argument("--data", type=Path, default=Path("/data"))
    _ = p.add_argument("--result", type=Path, default=Path("/result"))
    _ = p.add_argument("--models-dir", type=Path, default=CODE_DIR / "models")
    _ = p.add_argument("--few-shot-pool", type=Path, default=PACKAGE / "resources" / "answer_path" / "few_shot_pool.jsonl")
    _ = p.add_argument("--calibrator", type=Path, default=PACKAGE / "resources" / "answer_path" / "calibrator.json")
    _ = p.add_argument("--k", type=int, default=1)
    _ = p.add_argument("--repair-rounds", type=int, default=0)
    _ = p.add_argument("--refine-rounds", type=int, default=2, help="context-gap loop rounds; 0 = off")
    _ = p.add_argument("--reasoning-max-chars", type=int, default=600)
    _ = p.add_argument("--token-budget", type=int, default=4000)
    _ = p.add_argument("--few-shot-k", type=int, default=4)
    _ = p.add_argument("--max-candidates", type=int, default=20)
    _ = p.add_argument("--deadline-s", type=float, default=6 * 3600 - 20 * 60)
    _ = p.add_argument("--reserve-s", type=float, default=90.0)
    _ = p.add_argument("--seed", type=int, default=0)
    _ = p.add_argument("--max-tokens", type=int, default=1024)
    _ = p.add_argument("--max-model-len", type=int, default=8192)
    _ = p.add_argument("--tensor-parallel-size", type=int, default=1)
    _ = p.add_argument("--gpu-memory-utilization", type=float, default=0.85)
    _ = p.add_argument("--skip-weight-hash", action="store_true", help="dev only; predict.sh never passes it")
    return p.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    from datamate.engines import ManifestError, load_manifest, verify_selection
    from datamate.engines.vllm_engine import VllmJsonModel, VllmSettings
    from datamate.query import ContextParams, FewShotPool, RefineParams
    from datamate.runtime import Calibrator, RunSettings, run

    try:
        manifest = load_manifest(args.models_dir / "manifest.toml")
        (entry, weights), = verify_selection(manifest, [ROLE], args.models_dir,
                                             check_hash=not args.skip_weight_hash).values()
    except ManifestError as err:
        _ = sys.stderr.write(f"datamate: model check failed: {err}\n")
        return 2

    model = VllmJsonModel(weights, VllmSettings(
        seed=args.seed, max_tokens=args.max_tokens, max_model_len=args.max_model_len,
        tensor_parallel_size=args.tensor_parallel_size, gpu_memory_utilization=args.gpu_memory_utilization))
    load_s = round(time.monotonic() - STARTED, 1)
    context = ContextParams(token_budget=args.token_budget, reasoning_max_chars=args.reasoning_max_chars,
                            few_shot_k=args.few_shot_k, max_candidates=args.max_candidates,
                            count_tokens=model.count_tokens)
    settings = RunSettings(k=args.k, repair_rounds=args.repair_rounds, deadline_s=args.deadline_s,
                           reserve_s=args.reserve_s, context=context,
                           refine=RefineParams(max_rounds=args.refine_rounds))
    pool = FewShotPool.load(args.few_shot_pool) if args.few_shot_pool.exists() else None
    if pool is None and args.few_shot_k > 0:
        # Not fatal (a crash scores nothing), but prompts without examples answer far worse.
        _ = sys.stderr.write(f"datamate: WARNING few-shot pool {args.few_shot_pool} not found; "
                             "prompts carry no examples\n")
    calibrator = Calibrator.load(args.calibrator) if args.calibrator.exists() else None
    record = {**entry.record(), "model_load_s": load_s,
              "engine": {k: v for k, v in dataclasses.asdict(model.settings).items()}}
    summary = run(args.data, args.result, model, settings=settings, started=STARTED, pool=pool,
                  calibrator=calibrator, model_record=record)
    _ = sys.stderr.write(f"datamate: {summary['questions']} questions, {summary['answers']} in {summary['elapsed_s']}s\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
