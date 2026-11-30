import json, pathlib
import numpy as np
from datamate.core.text import fold
from datamate.query.question_shape import type_agrees
from datamate.query.type_gate import check_answer_gate

# Load questions from the full train eval run
run_path = pathlib.Path("data/derived/answer_path_eval/20261113T133915Z-2a2b76ec-full-test-debt")
rows = [json.loads(line) for line in (run_path / "questions.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
train_qs = {r["id"]: r["question"] for r in (json.loads(line) for line in pathlib.Path("data/train/train/questions.jsonl").read_text(encoding="utf-8").splitlines() if line.strip())}

# Update signals with fixed regex_agrees / regex_disagrees
for r in rows:
    q = train_qs.get(r["id"], "")
    sig = r.get("signals")
    if sig:
        ta = type_agrees(q, sig.get("answer_type"))
        sig["regex_agrees"] = (ta == 1.0)
        sig["regex_disagrees"] = (ta == 0.0)

answered = [r for r in rows if r["raw_score"] != 0 and r.get("signals")]
train = [r for r in answered if not r["holdout"]]
held = [r for r in answered if r["holdout"]]

all_held = [r for r in rows if r["holdout"]]
held_before_pa = sum(r["raw_score"] for r in all_held) / len(all_held)
print(f"Holdout questions: {len(all_held)}, PA before calibration: {held_before_pa:.4f}")

# Features
NUMERIC = ("agreement", "link_score", "mean_logprob", "regex_agrees", "regex_disagrees")
TYPES = ("number", "percent", "string", "date", "boolean", "list", "table", "unanswerable")

def get_feat(name, signals):
    if name.startswith("type="):
        return 1.0 if signals.get("answer_type") == name.removeprefix("type=") else 0.0
    val = signals.get(name)
    if isinstance(val, bool):
        return float(val)
    if isinstance(val, (int, float)) and np.isfinite(val):
        return float(val)
    return 0.0

feat_names = list(NUMERIC) + [f"type={t}" for t in TYPES[1:]]

def make_X(part):
    return np.array([[get_feat(n, r["signals"]) for n in feat_names] for r in part], dtype=float)

X_train = make_X(train)
y_train = np.array([r["raw_score"] == 1 for r in train], dtype=float)

def fit_logistic(x, y, l2=1.0, iters=50):
    xb = np.hstack([np.ones((x.shape[0], 1)), x])
    w = np.zeros(xb.shape[1])
    penalty = np.eye(xb.shape[1]) * l2
    penalty[0, 0] = 0.0
    for _ in range(iters):
        p = 1.0 / (1.0 + np.exp(-np.clip(xb @ w, -60, 60)))
        grad = xb.T @ (p - y) + penalty @ w
        hess = xb.T @ (xb * (p * (1 - p))[:, None]) + penalty
        step = np.linalg.solve(hess + 1e-9 * np.eye(len(w)), grad)
        w -= step
        if np.max(np.abs(step)) < 1e-8:
            break
    return float(w[0]), w[1:]

X_held = make_X(held)
y_held = np.array([r["raw_score"] == 1 for r in held], dtype=float)

for l2 in (0.1, 0.5, 1.0, 2.0, 5.0):
    intercept, weights = fit_logistic(X_train, y_train, l2=l2)
    # Check predictions on holdout
    xb_held = np.hstack([np.ones((X_held.shape[0], 1)), X_held])
    w_all = np.array([intercept, *weights])
    p_held = 1.0 / (1.0 + np.exp(-np.clip(xb_held @ w_all, -60, 60)))
    
    print(f"\n--- L2={l2} (intercept={intercept:.3f}) ---")
    for n, w in zip(feat_names, weights):
        if abs(w) > 0.05:
            print(f"  {n}: {w:.3f}")
            
    for thresh in (0.50, 0.55, 0.60, 0.65, 0.70):
        kept_ids = {r["id"] for r, pi in zip(held, p_held) if pi > thresh}
        after_score = sum(r["raw_score"] for r in all_held if r["id"] in kept_ids)
        pa_after = after_score / len(all_held)
        kept_count = len(kept_ids)
        print(f"  Thresh={thresh:.2f}: kept {kept_count}/{len(held)}, Holdout PA = {pa_after:.4f} (diff = {pa_after - held_before_pa:+.4f})")
