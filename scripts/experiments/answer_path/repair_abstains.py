"""Dissect and repair abstained questions from shard runs.

Tests 5 concrete questions per failure category, showing:
- Original failure and abstain reason
- Applied repair function
- Executed SQL and answer
- Comparison against Ground Truth
"""
import json
import re
import datetime as dt
from pathlib import Path
from collections import defaultdict
from datamate.query import Catalogs, Calendar, execute_metric_query, MetricQuery
from datamate.runtime.shop import build_sme_gold


def repair_json_runaway(raw_text: str) -> dict | None:
    """Repair JSON truncated by runaway repeated tokens (zeros, keywords)."""
    if not raw_text or not isinstance(raw_text, str):
        return None
    # 1. Clean runaway zeroes in value_filters
    # e.g. "value": 1000000000000...
    cleaned = re.sub(r'("value"\s*:\s*\d{10,})\d+', r'\1', raw_text)
    
    # 2. Clean runaway repeated words like ,"driver","driver",... or ,"lot_no",...
    cleaned = re.sub(r'(,"[a-zA-Z0-9_]+"){5,}', '', cleaned)
    
    # 3. If truncated before closing braces, close open structures
    # Try finding the outermost JSON object
    first_brace = cleaned.find('{')
    if first_brace == -1:
        return None
    
    # Check if we can balance braces
    trimmed = cleaned[first_brace:]
    # Cut off partial keys at the end
    trimmed = re.sub(r',\s*"[^"]*"?\s*$', '', trimmed)
    trimmed = re.sub(r',\s*$', '', trimmed)
    
    # Add closing brackets / braces
    open_brackets = trimmed.count('[') - trimmed.count(']')
    open_braces = trimmed.count('{') - trimmed.count('}')
    
    candidate = trimmed + (']' * max(0, open_brackets)) + ('}' * max(0, open_braces))
    try:
        data = json.loads(candidate)
        # Ensure value_filters with absurdly large numbers are dropped if invalid
        if "value_filters" in data and isinstance(data["value_filters"], list):
            valid_vf = []
            for vf in data["value_filters"]:
                if isinstance(vf, dict) and isinstance(vf.get("value"), (int, float)) and vf["value"] < 1e12:
                    valid_vf.append(vf)
            data["value_filters"] = valid_vf
        return data
    except Exception:
        # Fallback regex extraction of key fields
        try:
            m_meas = re.search(r'"measure"\s*:\s*"([^"]+)"', raw_text)
            m_out = re.search(r'"output"\s*:\s*"([^"]+)"', raw_text)
            if m_meas and m_out:
                return {
                    "reasoning": "Recovered from partial JSON",
                    "output": m_out.group(1),
                    "measure": m_meas.group(1),
                    "filters": [],
                    "group_by": None,
                    "k": None,
                    "value_filters": [],
                    "compare": None,
                    "having": None,
                    "trend": None
                }
        except Exception:
            pass
    return None


def repair_query_shape(q_dict: dict, question: str, entity_candidates: list[dict], available_dims: list[str]) -> dict:
    """Repair common structural shape errors in MetricQuery."""
    repaired = dict(q_dict)
    q_lower = question.lower()
    
    # 1. Output 'value' with group_by -> If question asks for a single specific group, convert group_by to filter
    if repaired.get("output") == "value" and repaired.get("group_by"):
        gb = repaired.pop("group_by")
        dim = gb.get("dimension") if isinstance(gb, dict) else gb
        
        # Check if question specifies a value for this dimension
        if dim == "ca_ban_hang":
            if "sáng" in q_lower or "sang" in q_lower:
                repaired.setdefault("filters", []).append({"dimension": "ca_ban_hang", "value": "sang"})
            elif "chiều" in q_lower or "chieu" in q_lower:
                repaired.setdefault("filters", []).append({"dimension": "ca_ban_hang", "value": "chieu"})
            elif "tối" in q_lower or "toi" in q_lower:
                repaired.setdefault("filters", []).append({"dimension": "ca_ban_hang", "value": "toi"})
        elif entity_candidates:
            # Check if any entity candidate matches this dimension
            for cand in entity_candidates:
                if cand.get("dimension") == dim:
                    repaired.setdefault("filters", []).append({"dimension": dim, "value": cand.get("value")})
                    break

    # 2. Output 'share_of_total' shape fixes
    if repaired.get("output") == "share_of_total":
        # share_of_total cannot have group_by in the query language
        if repaired.get("group_by"):
            gb = repaired.pop("group_by")
            dim = gb.get("dimension") if isinstance(gb, dict) else gb
            # If numerator filter is missing, use entity candidates or dimension
            if not repaired.get("filters") and entity_candidates:
                for cand in entity_candidates:
                    repaired.setdefault("filters", []).append({"dimension": cand.get("dimension"), "value": cand.get("value")})
                    break
        
        # If numerator filter is still missing: check question for common categories
        if not repaired.get("filters"):
            if "kê đơn" in q_lower:
                if any(w in q_lower for w in ["không kê đơn", "hông kê đơn", "khong ke don", "phi kê đơn"]):
                    repaired.setdefault("filters", []).append({"dimension": "ke_don", "value": "khong_ke_don"})
                else:
                    repaired.setdefault("filters", []).append({"dimension": "ke_don", "value": "ke_don"})
            elif "thân thiết" in q_lower:
                repaired.setdefault("filters", []).append({"dimension": "nhom_khach_hang", "value": "Thân thiết"})
            elif entity_candidates:
                cand = entity_candidates[0]
                dim = "mat_hang" if cand.get("dimension") == "mat_hang_nhap" else cand.get("dimension")
                repaired.setdefault("filters", []).append({"dimension": dim, "value": cand.get("value")})

    # 3. Output 'top_k' without k, but question asks "có mấy ngày", "bao nhiêu ngày" -> count/value
    if repaired.get("output") == "top_k" and not repaired.get("k"):
        if any(w in q_lower for w in ["mấy ngày", "bao nhiêu ngày", "co may ngay", "so ngay"]):
            # This is asking for count of days meeting condition
            repaired["output"] = "count_groups"
            if not repaired.get("group_by"):
                repaired["group_by"] = {"dimension": "ngay"}

    # 4. Map 'mat_hang_nhap' to 'mat_hang' if querying sales
    if repaired.get("filters"):
        new_filters = []
        for f in repaired["filters"]:
            f_copy = dict(f)
            if f_copy.get("dimension") == "mat_hang_nhap":
                f_copy["dimension"] = "mat_hang"
            new_filters.append(f_copy)
        repaired["filters"] = new_filters

    return repaired


def repair_entity_linking(candidates: list[dict], question: str) -> list[dict]:
    """Disambiguate ambiguous entity candidates based on exact phrasing."""
    q_lower = question.lower()
    fixed = []
    has_prescription_negation = any(neg in q_lower for neg in ["không kê", "hông kê", "khong ke", "trừ thuốc kê đơn", "trừ kê đơn"])
    
    for c in candidates:
        c_copy = dict(c)
        # Fix mat_hang_nhap mapping
        if c_copy.get("dimension") == "mat_hang_nhap":
            c_copy["dimension"] = "mat_hang"
        
        # Disambiguate ke_don vs khong_ke_don
        if c_copy.get("dimension") == "ke_don":
            if has_prescription_negation:
                if c_copy.get("value") == "khong_ke_don":
                    c_copy["score"] = 1.0
                    fixed.append(c_copy)
                else:
                    continue
            else:
                if c_copy.get("value") == "ke_don":
                    c_copy["score"] = 1.0
                    fixed.append(c_copy)
                else:
                    continue
        else:
            fixed.append(c_copy)
    return fixed or candidates
