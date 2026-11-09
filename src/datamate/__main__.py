"""Entry point for ``predict.sh`` (``python -m datamate``).

The inference pipeline does not exist yet. This fails loudly instead of writing an empty
``submission.jsonl``, so a build that reaches the organizers cannot look like a valid run.
Replace ``main`` with the real pipeline: read ``/data``, append and flush each answer to
``/result/submission.jsonl`` and write one record per question to ``/result/logs/``.
"""
import sys


def main() -> int:
    _ = sys.stderr.write("datamate: the inference pipeline is not implemented yet\n")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
