"""Model manifest checks and engine adapters (ADR 0002). Imports only ``contracts``; ``runtime`` wires it in."""

from datamate.engines.manifest import (
    MAX_PARAMS_B,
    RELEASE_CUTOFF,
    Manifest,
    ManifestError,
    ModelEntry,
    load_manifest,
    verify_selection,
    weights_sha256,
)

__all__ = ["MAX_PARAMS_B", "RELEASE_CUTOFF", "Manifest", "ManifestError", "ModelEntry", "load_manifest",
           "verify_selection", "weights_sha256"]
