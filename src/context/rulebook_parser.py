# -*- coding: utf-8 -*-
"""
src/context/rulebook_parser.py
==============================
Parse split-specific rulebook.md dynamically at runtime and retrieve relevant core +
domain/question-matched rule sections without overflowing the LLM context window.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple


@dataclass
class RuleSection:
    level: int
    title: str
    section_num: Optional[int]
    parent_num: Optional[int]
    body: str


class RulebookParser:
    """Dynamically parses any DataMate rulebook.md and selects relevant rules per question."""

    _CORE_SECTION_NUMS = {1, 2, 7, 9}
    _ALWAYS_USEFUL_IF_MATCH = {
        3: {"xếp", "hạng", "top", "nhất", "bán chạy", "ưa chuộng", "khách", "nhân viên", "thợ", "sộp", "trung thành", "trung bình"},
        4: {"nợ", "công nợ", "tuổi nợ", "thu nợ", "trả nợ", "trả góp", "cod", "sàn", "dư nợ"},
        5: {"tồn", "kho", "nhập", "vốn", "lời", "lãi", "giá vốn", "hết hàng", "ế", "đơn vị lớn", "ncc", "nhà cung cấp"},
        8: {"trạng thái", "huỷ", "hủy", "trả hàng", "nhóm dòng", "gộp", "sheet", "trùng"},
        10: {"đơn vị cơ bản", "đơn vị lớn", "quy đổi"},
    }

    def __init__(self, rulebook_path: Optional[str] = None):
        self.rulebook_path = Path(rulebook_path) if rulebook_path else None
        self.preamble: str = ""
        self.sections: List[RuleSection] = []
        if self.rulebook_path and self.rulebook_path.exists():
            raw = self.rulebook_path.read_text(encoding="utf-8")
            self._parse(raw)

    @staticmethod
    def _strip_accents_tokens(text: str) -> Set[str]:
        s = str(text).replace("đ", "d").replace("Đ", "D")
        s = unicodedata.normalize("NFD", s.lower())
        s = "".join(c for c in s if unicodedata.category(c) != "Mn")
        return {t for t in re.findall(r"[a-z0-9]+", s) if len(t) >= 2}

    def _parse(self, markdown_text: str) -> None:
        lines = markdown_text.splitlines()
        preamble_lines: List[str] = []
        sections: List[RuleSection] = []

        curr_level = 0
        curr_title = ""
        curr_num: Optional[int] = None
        curr_parent: Optional[int] = None
        buf: List[str] = []

        def flush():
            if curr_level > 0:
                body = "\n".join(buf).strip()
                sections.append(RuleSection(curr_level, curr_title, curr_num, curr_parent, body))

        active_h2_num: Optional[int] = None
        for line in lines:
            m_h2 = re.match(r"^##\s+(.+)$", line.strip())
            m_h3 = re.match(r"^###\s+(.+)$", line.strip())
            if m_h2:
                flush()
                buf = []
                curr_level = 2
                curr_title = m_h2.group(1).strip()
                m_num = re.match(r"^(\d+)\.", curr_title)
                curr_num = int(m_num.group(1)) if m_num else None
                active_h2_num = curr_num
                curr_parent = None
            elif m_h3:
                flush()
                buf = []
                curr_level = 3
                curr_title = m_h3.group(1).strip()
                curr_num = None
                curr_parent = active_h2_num
            else:
                if curr_level == 0:
                    preamble_lines.append(line)
                else:
                    buf.append(line)

        flush()
        self.preamble = "\n".join(preamble_lines).strip()
        self.sections = sections

    def select_rules(
        self,
        question: str,
        readme: str = "",
        table_hints: str = "",
        max_chars: int = 5500,
    ) -> str:
        """Select core rule sections plus matching domain/topic sections up to max_chars."""
        if not self.sections:
            return self.preamble[:max_chars]

        context_text = f"{question}\n{readme}\n{table_hints}"
        ctx_low = context_text.lower()
        ctx_tokens = self._strip_accents_tokens(context_text)

        selected: List[Tuple[int, RuleSection]] = []
        for idx, sec in enumerate(self.sections):
            # Core sections (revenue, time, unanswerable, output format) always selected
            if sec.level == 2 and sec.section_num in self._CORE_SECTION_NUMS:
                selected.append((1000 - idx, sec))
                continue

            # Section 6 intro note is short and useful when an industry subsection matches
            if sec.level == 2 and sec.section_num == 6:
                continue

            # Subsection (typically industry-specific under §6 Theo ngành)
            if sec.level == 3:
                sec_tokens = self._strip_accents_tokens(f"{sec.title}\n{sec.body}")
                title_tokens = self._strip_accents_tokens(sec.title)
                title_overlap = len(ctx_tokens & title_tokens)
                body_overlap = len(ctx_tokens & sec_tokens)
                if title_overlap >= 1 or body_overlap >= 3:
                    selected.append((500 + title_overlap * 20 + body_overlap - idx, sec))
                continue

            # Conditional H2 sections (3 ranking, 4 debt, 5 inventory/cost, 8 file, 10 terms)
            matched = False
            if sec.section_num in self._ALWAYS_USEFUL_IF_MATCH:
                if any(kw in ctx_low for kw in self._ALWAYS_USEFUL_IF_MATCH[sec.section_num]):
                    matched = True
            sec_tokens = self._strip_accents_tokens(f"{sec.title}\n{sec.body}")
            overlap = len(ctx_tokens & sec_tokens)
            if matched or overlap >= 4:
                selected.append((300 + overlap * 5 - idx, sec))

        # Preserve natural document order when formatting, trimming lowest priority if over budget
        selected_set = {id(sec) for _, sec in selected}
        score_map = {id(sec): sc for sc, sec in selected}

        parts: List[str] = []
        if self.preamble:
            parts.append(self.preamble)

        total_len = sum(len(p) for p in parts)
        ordered_chosen = [s for s in self.sections if id(s) in selected_set]

        # Sort only if dropping needed; first keep high-priority sections
        kept: List[RuleSection] = []
        for sec in sorted(ordered_chosen, key=lambda s: -score_map[id(s)]):
            prefix = "## " if sec.level == 2 else "### "
            block = f"{prefix}{sec.title}\n{sec.body}".strip()
            if total_len + len(block) + 2 <= max_chars or len(kept) == 0:
                kept.append(sec)
                total_len += len(block) + 2

        kept_ids = {id(s) for s in kept}
        for sec in self.sections:
            if id(sec) in kept_ids:
                prefix = "## " if sec.level == 2 else "### "
                parts.append(f"{prefix}{sec.title}\n{sec.body}".strip())

        return "\n\n".join(parts)[:max_chars]
