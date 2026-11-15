"""Live Web Tracing Dashboard for DataMate Inference.

Starts a local web server (http://localhost:8765) to monitor:
1. Token / Context breakdown (Few-shot, System prompt, Rulebook, Question, Free space)
2. Live request stream (Prompt size, Model latency, Status, Error warnings)
3. Shard 1 & Shard 2 progress and Ngrok endpoint health
"""
from __future__ import annotations
import argparse
import datetime as dt
import http.server
import json
import socketserver
import sys
import threading
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent


# The two dashboard panels: (label, log folder or None for the default shard folder, expected question count).
# Set from --source LABEL=DIR[:N]; defaults keep the old shard1 / shard2 view.
SOURCES: list[tuple[str, Path | None, int | None]] = [("Shard 1", None, 1500), ("Shard 2", None, 1500)]


def parse_source(spec: str) -> tuple[str, Path | None, int | None]:
    """``LABEL=DIR[:N]``: every question_logs.jsonl under DIR (relative to the repo root), N questions expected.

    DIR may hold ``*`` to merge several runs into one panel, e.g. ``data/derived/answer_path_eval/*-t42-44-s*``."""
    label, _, rest = spec.partition("=")
    if not rest:
        raise argparse.ArgumentTypeError(f"--source needs LABEL=DIR[:N], got {spec!r}")
    head, sep, tail = rest.rpartition(":")
    folder, n = (head, tail) if sep and tail.isdigit() else (rest, "")
    path = Path(folder)
    return label, path if path.is_absolute() else ROOT / path, int(n) if n else None


def find_source_logs(folder: Path) -> list[Path]:
    if "*" in str(folder):
        rel = folder.relative_to(ROOT) if folder.is_relative_to(ROOT) else folder
        folders = [f for f in ROOT.glob(rel.as_posix()) if f.is_dir()]
    else:
        folders = [folder]
    return sorted((log for f in folders for log in f.glob("**/question_logs.jsonl")), key=lambda f: f.stat().st_mtime)


def find_shard_logs(shard_name: str) -> list[Path]:
    """Every attempt's question_logs.jsonl of a shard, oldest first (resume runs add new attempts)."""
    base = ROOT / "data" / "derived" / "train_shards" / shard_name
    logs = list(base.glob("**/question_logs.jsonl"))
    if not logs:
        # Check public test shards as fallback
        base_pub = ROOT / "data" / "derived" / "public_test_shards" / shard_name
        logs = list(base_pub.glob("**/question_logs.jsonl"))
    return sorted(logs, key=lambda f: f.stat().st_mtime)


def load_rows(log_paths: list[Path]) -> list[dict[str, Any]]:
    """One row per question id across all attempts; a later attempt replaces an earlier one (same as merge).
    Rows are ordered oldest to newest, so the last row is the most recent answer."""
    merged: dict[str, dict[str, Any]] = {}
    for path in log_paths:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        for line in text.splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            qid = row.get("id")
            if qid is None:
                continue
            merged.pop(qid, None)
            merged[qid] = row
    return list(merged.values())


EMPTY_PANEL: dict[str, Any] = {"total": 0, "success": 0, "abstain": 0, "errors": 0, "avg_latency_ms": 0,
                               "avg_tokens": 0, "endpoint": "", "is_offline": False, "latest_breakdown": None,
                               "latest_tokens": 0, "latest_budget": 4000, "recent_items": [], "scored": 0,
                               "pa": None, "baseline_pa": None}


def analyze_log_file(log_paths: list[Path]) -> dict[str, Any]:
    if not log_paths:
        return {**EMPTY_PANEL, "status": "no_data"}

    lines = load_rows(log_paths)

    if not lines:
        return {**EMPTY_PANEL, "status": "empty"}

    total = len(lines)
    success = 0
    abstains = 0
    errors = 0
    latencies = []
    tokens_list = []

    processed_items = []
    for row in lines[-30:][::-1]:  # Latest 30 items
        ctx = row.get("context") or {}
        tokens = ctx.get("tokens", 0)
        budget = ctx.get("budget", 4000)
        timings = row.get("timings_ms") or {}
        model_ms = timings.get("model", row.get("elapsed_ms", 0))
        reason = row.get("reason") or ""
        reason_kind = row.get("reason_kind") or ""

        # Status categorization
        if "model_error" in reason or "RemoteError" in reason or "HTTP 404" in reason:
            status = "ERROR"
            errors += 1
        elif row.get("answer", {}).get("type") == "abstain":
            status = "ABSTAIN"
            abstains += 1
        else:
            status = "SUCCESS"
            success += 1

        latencies.append(model_ms)
        tokens_list.append(tokens)

        # Context breakdown estimation (a log may give exact parts, e.g. the SQL probe)
        few_shots = ctx.get("few_shot", [])
        parts = ctx.get("parts") or {}
        few_shot_tokens = len(few_shots) * 450
        rulebook_rows = ctx.get("rulebook_rows", 0)
        rulebook_tokens = rulebook_rows * 130
        q_text = row.get("question", "")
        q_tokens = max(15, len(q_text) // 3)
        cands = row.get("entity_candidates") or []
        cand_tokens = len(cands) * 25
        if parts:
            rulebook_tokens = parts.get("rulebook", 0)
            q_tokens = parts.get("question", q_tokens)
        system_and_schema = max(200, tokens - (few_shot_tokens + rulebook_tokens + q_tokens + cand_tokens))
        free_space = max(0, budget - tokens)

        processed_items.append({
            "id": row.get("id"),
            "biz": row.get("business_id"),
            "question": q_text,
            "status": status,
            "reason": reason,
            "reason_kind": reason_kind,
            "elapsed_ms": row.get("elapsed_ms", 0),
            "model_ms": model_ms,
            "tokens": tokens,
            "budget": budget,
            "breakdown": {
                "few_shot": {"tokens": few_shot_tokens, "pct": round(few_shot_tokens / budget * 100, 1)},
                "system_schema": {"tokens": system_and_schema, "pct": round(system_and_schema / budget * 100, 1)},
                "rulebook": {"tokens": rulebook_tokens, "pct": round(rulebook_tokens / budget * 100, 1)},
                "question_cands": {"tokens": q_tokens + cand_tokens, "pct": round((q_tokens + cand_tokens) / budget * 100, 1)},
                "free": {"tokens": free_space, "pct": round(free_space / budget * 100, 1)}
            },
            "answer": row.get("answer"),
            "metric_query": row.get("metric_query"),
            "score": row.get("score"),
            "baseline_score": row.get("baseline_score"),
        })

    # Overall counts across ALL lines
    all_errors = sum(1 for r in lines if "model_error" in (r.get("reason") or "") or "RemoteError" in (r.get("reason") or ""))
    all_abstains = sum(1 for r in lines if r.get("answer", {}).get("type") == "abstain") - all_errors
    all_success = total - all_errors - all_abstains
    avg_latency = round(sum(latencies) / len(latencies), 0) if latencies else 0
    avg_tokens = round(sum(tokens_list) / len(tokens_list), 0) if tokens_list else 0

    latest_item = processed_items[0] if processed_items else None
    endpoint = ""
    for row in reversed(lines):
        base_url = (row.get("model") or {}).get("hosted", {}).get("base_url")
        if base_url:
            endpoint = base_url
            break

    # Check if currently failing with offline error
    is_offline = bool(lines and "offline" in (lines[-1].get("reason") or "").lower())
    scored = [r["score"] for r in lines if isinstance(r.get("score"), int)]
    base = [r["baseline_score"] for r in lines if isinstance(r.get("baseline_score"), int)]

    return {
        "file": log_paths[-1].parent.parent.parent.name,
        "mtime": dt.datetime.fromtimestamp(log_paths[-1].stat().st_mtime).strftime("%H:%M:%S"),
        "total": total,
        "success": all_success,
        "abstain": all_abstains,
        "errors": all_errors,
        "avg_latency_ms": avg_latency,
        "avg_tokens": avg_tokens,
        "endpoint": endpoint,
        "is_offline": is_offline,
        "latest_breakdown": latest_item["breakdown"] if latest_item else None,
        "latest_tokens": latest_item["tokens"] if latest_item else 0,
        "latest_budget": latest_item["budget"] if latest_item else 4000,
        "recent_items": processed_items[:20],
        "scored": len(scored),
        "pa": round(sum(scored) / len(scored), 3) if scored else None,
        "baseline_pa": round(sum(base) / len(base), 3) if base else None,
    }


def get_dashboard_data() -> dict[str, Any]:
    panels = []
    for i, (label, folder, expected) in enumerate(SOURCES[:2]):
        logs = find_source_logs(folder) if folder else find_shard_logs(f"shard{i + 1}")
        panels.append({**analyze_log_file(logs), "label": label, "expected": expected})
    s1, s2 = panels
    return {
        "server_time": dt.datetime.now().strftime("%H:%M:%S"),
        "shard1": s1,
        "shard2": s2
    }


HTML_PAGE = """<!DOCTYPE html>
<html lang="vi" class="dark">
<head>
  <meta charset="UTF-8">
  <title>DataMate Live Server & Context Tracer</title>
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <script src="https://cdn.tailwindcss.com"></script>
  <script>
    tailwind.config = {
      darkMode: 'class',
      theme: {
        extend: {
          colors: {
            bgDark: '#0f172a',
            panelDark: '#1e293b',
            borderDark: '#334155'
          }
        }
      }
    }
  </script>
  <style>
    body { background-color: #0b0f19; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
    .badge { padding: 2px 8px; border-radius: 9999px; font-size: 11px; font-weight: 600; text-transform: uppercase; }
    .badge-success { background: #064e3b; color: #34d399; border: 1px solid #059669; }
    .badge-abstain { background: #78350f; color: #fbbf24; border: 1px solid #d97706; }
    .badge-error { background: #7f1d1d; color: #f87171; border: 1px solid #dc2626; }
  </style>
</head>
<body class="text-slate-100 p-4 md:p-6 min-h-screen">
  <div class="max-w-7xl mx-auto space-y-6">
    
    <!-- Top Header -->
    <header class="flex flex-col sm:flex-row justify-between items-start sm:items-center bg-slate-900 border border-slate-800 rounded-xl p-4 shadow-lg">
      <div class="flex items-center space-x-3">
        <div class="relative flex h-3 w-3">
          <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
          <span class="relative inline-flex rounded-full h-3 w-3 bg-emerald-500"></span>
        </div>
        <div>
          <h1 class="text-lg font-bold tracking-tight text-white flex items-center gap-2">
            DataMate Live Inference Tracer
            <span class="text-xs bg-indigo-950 text-indigo-400 border border-indigo-800 px-2 py-0.5 rounded">Qwen-8B Kaggle</span>
          </h1>
          <p class="text-xs text-slate-400">Theo dõi trực tiếp token context, thời gian suy luận và độ trễ server</p>
        </div>
      </div>
      <div class="mt-3 sm:mt-0 flex items-center gap-4 text-xs">
        <span class="text-slate-400">Tự động cập nhật: <span id="syncTime" class="text-emerald-400 font-mono font-bold">--:--:--</span></span>
        <button onclick="fetchData()" class="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 border border-slate-700 rounded text-slate-200 transition font-medium">Làm mới ngay</button>
      </div>
    </header>

    <!-- Shards Status Row -->
    <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
      
      <!-- Shard 1 Card -->
      <div class="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow">
        <div class="flex justify-between items-start mb-3">
          <div>
            <div class="flex items-center gap-2">
              <span class="w-2.5 h-2.5 rounded-full bg-blue-500"></span>
              <h2 id="s1Title" class="font-bold text-base text-white">Shard 1 (Terminal 1)</h2>
            </div>
            <p id="s1Endpoint" class="text-xs font-mono text-slate-400 truncate max-w-xs mt-0.5">https://...</p>
          </div>
          <span id="s1Health" class="badge badge-success">ONLINE</span>
        </div>
        
        <div class="grid grid-cols-4 gap-2 text-center py-2 bg-slate-950/60 rounded-lg border border-slate-800/80 mb-3">
          <div>
            <div class="text-xs text-slate-400">Tiến độ</div>
            <div id="s1Total" class="text-lg font-bold text-white">0 / 1500</div>
          </div>
          <div>
            <div class="text-xs text-slate-400">Đã trả lời</div>
            <div id="s1Success" class="text-lg font-bold text-emerald-400">0</div>
          </div>
          <div>
            <div class="text-xs text-slate-400">Abstain</div>
            <div id="s1Abstain" class="text-lg font-bold text-amber-400">0</div>
          </div>
          <div>
            <div class="text-xs text-slate-400">Độ trễ TB</div>
            <div id="s1Latency" class="text-lg font-bold text-blue-400">0s</div>
          </div>
        </div>
        
        <!-- Shard 1 Context Breakdown Widget (Inspired by uploaded image) -->
        <div id="s1ContextWidget" class="space-y-2 mt-4 pt-4 border-t border-slate-800">
          <div class="flex justify-between text-xs">
            <span class="font-semibold text-slate-300">Context Window Sử Dụng</span>
            <span id="s1ContextSummary" class="font-mono text-slate-300">0% (0 / 4000 tokens)</span>
          </div>
          
          <!-- Segmented Progress Bar -->
          <div class="w-full bg-slate-800 h-2.5 rounded-full overflow-hidden flex" id="s1ProgressBar">
            <div class="bg-blue-500 h-full" style="width: 0%"></div>
            <div class="bg-amber-500 h-full" style="width: 0%"></div>
            <div class="bg-emerald-500 h-full" style="width: 0%"></div>
            <div class="bg-purple-500 h-full" style="width: 0%"></div>
          </div>
          
          <!-- Details list -->
          <div class="space-y-1.5 text-xs pt-1" id="s1BreakdownList">
            <!-- Dynamic items -->
          </div>
        </div>
      </div>

      <!-- Shard 2 Card -->
      <div class="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow">
        <div class="flex justify-between items-start mb-3">
          <div>
            <div class="flex items-center gap-2">
              <span class="w-2.5 h-2.5 rounded-full bg-emerald-500"></span>
              <h2 id="s2Title" class="font-bold text-base text-white">Shard 2 (Terminal 2)</h2>
            </div>
            <p id="s2Endpoint" class="text-xs font-mono text-slate-400 truncate max-w-xs mt-0.5">https://...</p>
          </div>
          <span id="s2Health" class="badge badge-success">ONLINE</span>
        </div>
        
        <div class="grid grid-cols-4 gap-2 text-center py-2 bg-slate-950/60 rounded-lg border border-slate-800/80 mb-3">
          <div>
            <div class="text-xs text-slate-400">Tiến độ</div>
            <div id="s2Total" class="text-lg font-bold text-white">0 / 1500</div>
          </div>
          <div>
            <div class="text-xs text-slate-400">Đã trả lời</div>
            <div id="s2Success" class="text-lg font-bold text-emerald-400">0</div>
          </div>
          <div>
            <div class="text-xs text-slate-400">Abstain/Lỗi</div>
            <div id="s2Abstain" class="text-lg font-bold text-rose-400">0</div>
          </div>
          <div>
            <div class="text-xs text-slate-400">Độ trễ TB</div>
            <div id="s2Latency" class="text-lg font-bold text-blue-400">0s</div>
          </div>
        </div>

        <!-- Shard 2 Context Breakdown Widget -->
        <div id="s2ContextWidget" class="space-y-2 mt-4 pt-4 border-t border-slate-800">
          <div class="flex justify-between text-xs">
            <span class="font-semibold text-slate-300">Context Window Sử Dụng</span>
            <span id="s2ContextSummary" class="font-mono text-slate-300">0% (0 / 4000 tokens)</span>
          </div>
          
          <div class="w-full bg-slate-800 h-2.5 rounded-full overflow-hidden flex" id="s2ProgressBar">
            <div class="bg-blue-500 h-full" style="width: 0%"></div>
            <div class="bg-amber-500 h-full" style="width: 0%"></div>
            <div class="bg-emerald-500 h-full" style="width: 0%"></div>
            <div class="bg-purple-500 h-full" style="width: 0%"></div>
          </div>

          <div class="space-y-1.5 text-xs pt-1" id="s2BreakdownList">
            <!-- Dynamic items -->
          </div>
        </div>
      </div>

    </div>

    <!-- Live Questions Stream -->
    <div class="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow">
      <div class="flex justify-between items-center mb-4">
        <div>
          <h3 class="font-bold text-base text-white">Nhật Ký Từng Câu Hỏi Vừa Bắn Cho Server</h3>
          <p class="text-xs text-slate-400">Nhấp vào từng dòng để xem chi tiết Prompt và MetricQuery</p>
        </div>
        <div class="flex gap-2">
          <button onclick="activeTab='shard1'; render();" id="tabS1" class="px-3 py-1 text-xs rounded font-medium bg-blue-600 text-white">Shard 1</button>
          <button onclick="activeTab='shard2'; render();" id="tabS2" class="px-3 py-1 text-xs rounded font-medium bg-slate-800 text-slate-300 hover:bg-slate-700">Shard 2</button>
        </div>
      </div>

      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse text-xs">
          <thead>
            <tr class="border-b border-slate-800 text-slate-400 uppercase tracking-wider font-semibold">
              <th class="py-2.5 px-3">ID Câu Hỏi</th>
              <th class="py-2.5 px-3">Shop</th>
              <th class="py-2.5 px-3 w-1/2">Nội dung câu hỏi</th>
              <th class="py-2.5 px-3 text-right">Tokens</th>
              <th class="py-2.5 px-3 text-right">Thời gian GPU</th>
              <th class="py-2.5 px-3 text-center">Trạng thái</th>
              <th class="py-2.5 px-3 text-center">Điểm (mốc)</th>
            </tr>
          </thead>
          <tbody id="questionsTable" class="divide-y divide-slate-800/60 font-mono">
            <tr><td colspan="7" class="text-center py-6 text-slate-500">Đang nạp dữ liệu...</td></tr>
          </tbody>
        </table>
      </div>
    </div>

  </div>

  <script>
    let globalData = null;
    let activeTab = 'shard1';

    function renderBreakdown(containerId, listId, bd, tokens, budget) {
      if (!bd) return;
      const pct = Math.min(100, Math.round((tokens / budget) * 100));
      document.getElementById(containerId).innerHTML = `
        <div class="bg-blue-500 h-full" style="width: ${bd.few_shot.pct}%" title="Few-shot: ${bd.few_shot.tokens} tokens"></div>
        <div class="bg-amber-500 h-full" style="width: ${bd.system_schema.pct}%" title="System Prompt & Schema: ${bd.system_schema.tokens} tokens"></div>
        <div class="bg-emerald-500 h-full" style="width: ${bd.rulebook.pct}%" title="Rulebook: ${bd.rulebook.tokens} tokens"></div>
        <div class="bg-purple-500 h-full" style="width: ${bd.question_cands.pct}%" title="Question & Entity: ${bd.question_cands.tokens} tokens"></div>
        <div class="bg-slate-700 h-full" style="width: ${bd.free.pct}%" title="Free: ${bd.free.tokens} tokens"></div>
      `;

      document.getElementById(listId).innerHTML = `
        <div class="flex justify-between items-center py-0.5">
          <span class="flex items-center gap-2"><span class="w-2.5 h-2.5 rounded-sm bg-blue-500"></span>Few-shot Examples</span>
          <span class="font-mono text-slate-300 font-medium">${bd.few_shot.tokens} tokens <span class="text-slate-500">(${bd.few_shot.pct}%)</span></span>
        </div>
        <div class="flex justify-between items-center py-0.5">
          <span class="flex items-center gap-2"><span class="w-2.5 h-2.5 rounded-sm bg-amber-500"></span>System Prompt & Schema</span>
          <span class="font-mono text-slate-300 font-medium">${bd.system_schema.tokens} tokens <span class="text-slate-500">(${bd.system_schema.pct}%)</span></span>
        </div>
        <div class="flex justify-between items-center py-0.5">
          <span class="flex items-center gap-2"><span class="w-2.5 h-2.5 rounded-sm bg-emerald-500"></span>Rulebook Clauses</span>
          <span class="font-mono text-slate-300 font-medium">${bd.rulebook.tokens} tokens <span class="text-slate-500">(${bd.rulebook.pct}%)</span></span>
        </div>
        <div class="flex justify-between items-center py-0.5">
          <span class="flex items-center gap-2"><span class="w-2.5 h-2.5 rounded-sm bg-purple-500"></span>Question & Entity Hints</span>
          <span class="font-mono text-slate-300 font-medium">${bd.question_cands.tokens} tokens <span class="text-slate-500">(${bd.question_cands.pct}%)</span></span>
        </div>
        <div class="flex justify-between items-center py-0.5 text-slate-500">
          <span class="flex items-center gap-2"><span class="w-2.5 h-2.5 rounded-sm bg-slate-700"></span>Free Space (Dung lượng trống)</span>
          <span class="font-mono font-medium">${bd.free.tokens} tokens (${bd.free.pct}%)</span>
        </div>
      `;
    }

    function totalText(s) {
      const pa = s.pa === null || s.pa === undefined ? '' : ` · PA ${s.pa}` + (s.baseline_pa === null ? '' : ` (mốc ${s.baseline_pa})`);
      return (s.expected ? `${s.total} / ${s.expected}` : `${s.total}`) + pa;
    }
    function scoreCell(item) {
      if (item.score === null || item.score === undefined) return '-';
      const color = item.score > 0 ? 'text-emerald-400' : item.score < 0 ? 'text-red-400' : 'text-slate-400';
      const fmt = v => v > 0 ? '+1' : v < 0 ? '-1' : '0';
      const base = item.baseline_score === null || item.baseline_score === undefined ? '' : ` <span class="text-slate-500">(${fmt(item.baseline_score)})</span>`;
      return `<span class="${color} font-bold">${fmt(item.score)}</span>${base}`;
    }

    function render() {
      if (!globalData) return;
      document.getElementById('syncTime').textContent = globalData.server_time;

      // Update Shard 1
      const s1 = globalData.shard1;
      document.getElementById('s1Endpoint').textContent = s1.endpoint || 'chưa có URL';
      document.getElementById('s1Total').textContent = totalText(s1);
      document.getElementById('s1Title').textContent = s1.label;
      document.getElementById('tabS1').textContent = s1.label;
      document.getElementById('s1Success').textContent = s1.success;
      document.getElementById('s1Abstain').textContent = s1.abstain;
      document.getElementById('s1Latency').textContent = `${(s1.avg_latency_ms / 1000).toFixed(1)}s`;
      document.getElementById('s1ContextSummary').textContent = `${Math.round(s1.latest_tokens / s1.latest_budget * 100)}% (${s1.latest_tokens} / ${s1.latest_budget} tokens)`;
      renderBreakdown('s1ProgressBar', 's1BreakdownList', s1.latest_breakdown, s1.latest_tokens, s1.latest_budget);

      // Update Shard 2
      const s2 = globalData.shard2;
      document.getElementById('s2Endpoint').textContent = s2.endpoint || 'chưa có URL';
      document.getElementById('s2Total').textContent = totalText(s2);
      document.getElementById('s2Title').textContent = s2.label;
      document.getElementById('tabS2').textContent = s2.label;
      document.getElementById('s2Success').textContent = s2.success;
      document.getElementById('s2Abstain').textContent = `${s2.abstain + s2.errors}`;
      document.getElementById('s2Latency').textContent = `${(s2.avg_latency_ms / 1000).toFixed(1)}s`;
      document.getElementById('s2ContextSummary').textContent = `${Math.round(s2.latest_tokens / s2.latest_budget * 100)}% (${s2.latest_tokens} / ${s2.latest_budget} tokens)`;
      renderBreakdown('s2ProgressBar', 's2BreakdownList', s2.latest_breakdown, s2.latest_tokens, s2.latest_budget);

      // Offline warning for Shard 2
      const s2Health = document.getElementById('s2Health');
      if (s2.is_offline || s2.errors > 5) {
        s2Health.className = 'badge badge-error';
        s2Health.textContent = 'OFFLINE (404)';
      } else {
        s2Health.className = 'badge badge-success';
        s2Health.textContent = 'ONLINE';
      }

      // Tab switcher styles
      document.getElementById('tabS1').className = activeTab === 'shard1' ? 'px-3 py-1 text-xs rounded font-medium bg-blue-600 text-white' : 'px-3 py-1 text-xs rounded font-medium bg-slate-800 text-slate-300 hover:bg-slate-700';
      document.getElementById('tabS2').className = activeTab === 'shard2' ? 'px-3 py-1 text-xs rounded font-medium bg-blue-600 text-white' : 'px-3 py-1 text-xs rounded font-medium bg-slate-800 text-slate-300 hover:bg-slate-700';

      // Table Render
      const activeShard = activeTab === 'shard1' ? s1 : s2;
      const tbody = document.getElementById('questionsTable');
      if (!activeShard.recent_items || activeShard.recent_items.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" class="text-center py-6 text-slate-500">Chưa có dữ liệu</td></tr>';
        return;
      }

      tbody.innerHTML = activeShard.recent_items.map(item => {
        let badgeClass = 'badge-success';
        if (item.status === 'ABSTAIN') badgeClass = 'badge-abstain';
        if (item.status === 'ERROR') badgeClass = 'badge-error';

        return `
          <tr class="hover:bg-slate-800/40 transition group">
            <td class="py-2.5 px-3 text-indigo-300 font-bold">${item.id}</td>
            <td class="py-2.5 px-3 text-slate-400 font-sans">${item.biz || '-'}</td>
            <td class="py-2.5 px-3 text-slate-200 font-sans truncate max-w-md">${item.question}</td>
            <td class="py-2.5 px-3 text-right text-slate-300 font-medium">${item.tokens}</td>
            <td class="py-2.5 px-3 text-right text-blue-400">${(item.model_ms / 1000).toFixed(1)}s</td>
            <td class="py-2.5 px-3 text-center"><span class="badge ${badgeClass}">${item.status}</span></td>
            <td class="py-2.5 px-3 text-center">${scoreCell(item)}</td>
          </tr>
        `;
      }).join('');
    }

    async function fetchData() {
      try {
        const res = await fetch('/api/data');
        globalData = await res.json();
        render();
      } catch (e) {
        console.error('Fetch error:', e);
      }
    }

    fetchData();
    setInterval(fetchData, 2000);
  </script>
</body>
</html>
"""


class DashboardHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/" or self.path.startswith("/?"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HTML_PAGE.encode("utf-8"))
        elif self.path == "/api/data":
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            data = get_dashboard_data()
            self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        # Silence standard HTTP access logging to keep terminal clean
        pass


def main():
    parser = argparse.ArgumentParser(description="DataMate Live Tracing Web Dashboard")
    parser.add_argument("--port", type=int, default=8765, help="Port to listen on (default: 8765)")
    parser.add_argument("--source", type=parse_source, action="append", default=[],
                        help="LABEL=DIR[:N] for a panel (up to 2), e.g. 'SQL probe=data/derived/sql_probe:100'")
    args = parser.parse_args()
    for i, src in enumerate(args.source[:2]):
        SOURCES[i] = src

    server_address = ("", args.port)
    httpd = socketserver.TCPServer(server_address, DashboardHandler)
    print("=" * 65)
    print(f"🚀 DataMate Live Tracing Dashboard đang chạy tại:")
    print(f"👉 http://localhost:{args.port}")
    print(f"   (Bấm Ctrl+C để dừng)")
    print("=" * 65)

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nĐã tắt dashboard.")
        httpd.server_close()


if __name__ == "__main__":
    main()
