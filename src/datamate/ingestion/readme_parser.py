"""Parse the per-business ``README.md`` shipped next to each SME's data files.

Every SME folder in train and public test has a README with the same structure::

    # Dữ liệu <id>
    <intro paragraphs>
    ## File
    - `<file or file pattern>` (<kind>)
    ## Bảng                                   (SQLite only: table list + free text)
    ## Cột trong `<file pattern>`[, sheet `<sheet>`]
    - **<column>**: <description>
    ## Quy ước
    - <free text>                             e.g. "Dữ liệu có đến hết 08/07/2026."
    - **<title>**: <text>
      - <item>                                e.g. "Coca Cola 330ml: 1 lốc = 6 lon"

The parser is structural only: it returns what the README says, without interpreting meaning.
Mapping descriptions to business concepts is the semantic layer's job (``semantic/metadata.py``).
The title id is kept for logging only and must never drive behaviour.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
_COLUMNS_HEADING = re.compile(r"^Cột trong `([^`]+)`(?:\s*,\s*sheet\s+`([^`]+)`)?\s*$")
_FILE_ITEM = re.compile(r"^-\s+`([^`]+)`\s*(?:\(([^)]*)\))?\s*(?::\s*(.*))?$")
_BOLD_ITEM = re.compile(r"^-\s+\*\*(.+?)\*\*\s*:\s*(.*)$")
_BULLET = re.compile(r"^-\s+(.*)$")
_SUB_BULLET = re.compile(r"^\s{2,}-\s+(.*)$")
_BACKTICK_NAME = re.compile(r"`([^`]+)`")
_QUALIFIED_NOTE = re.compile(r"`([A-Za-z_][\w]*)\.([A-Za-z_][\w]*)`\s+là\s+([^;]+?)(?=;|$)")
_BOLD_NOTE = re.compile(r"\*\*([^*]+)\*\*\s+là\s+([^;]+?)(?=;|$)")
_PLACEHOLDER = re.compile(r"<[^<>]+>")
_UNIT_CONVERSION = re.compile(r"^(.+?):\s*1\s+(.+?)\s*=\s*(\d+(?:[.,]\d+)?)\s+(.+?)\s*$")


@dataclass(frozen=True, slots=True)
class UnitConversion:
    """``<product>: 1 <big_unit> = <factor> <unit>`` from a ``## Quy ước`` sub-item."""

    product: str
    big_unit: str
    factor: float
    unit: str


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


@dataclass(frozen=True, slots=True)
class ReadmeFile:
    pattern: str            # file name, possibly with <placeholders> such as BanHang_T<tháng>_<năm>.xlsx
    kind: str | None
    description: str | None = None

    def matches(self, filename: str) -> bool:
        return _pattern_regex(self.pattern).fullmatch(_nfc(filename)) is not None


@dataclass(frozen=True, slots=True)
class ReadmeColumn:
    name: str
    description: str


@dataclass(frozen=True, slots=True)
class ReadmeSection:
    """A ``## Cột trong`` section: the columns of one file (pattern), optionally one sheet."""

    file_pattern: str
    sheet: str | None
    columns: tuple[ReadmeColumn, ...]

    def matches(self, filename: str, sheet: str | None = None) -> bool:
        if _pattern_regex(self.file_pattern).fullmatch(_nfc(filename)) is None:
            return False
        if self.sheet is None or sheet is None:
            return True
        return _nfc(self.sheet).casefold() == _nfc(sheet).casefold()


@dataclass(frozen=True, slots=True)
class ReadmeConvention:
    """One bullet of ``## Quy ước``: optional bold title, its text and indented sub-items."""

    title: str | None
    text: str
    items: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ReadmeColumnNote:
    """A column described inside free text rather than in a ``## Cột trong`` section.

    ```table.Column` là ...`` (SQLite READMEs) sets ``table``; ``**Column** là ...`` inside a
    convention (READMEs without column sections) leaves ``table`` as ``None``.
    """

    table: str | None
    column: str
    text: str


@dataclass(frozen=True, slots=True)
class ReadmeDoc:
    title: str
    intro: str
    files: tuple[ReadmeFile, ...]
    tables: tuple[str, ...]
    tables_note: str
    sections: tuple[ReadmeSection, ...]
    conventions: tuple[ReadmeConvention, ...]
    column_notes: tuple[ReadmeColumnNote, ...]

    def columns_for(self, filename: str, sheet: str | None = None) -> dict[str, str]:
        """Column → description for a data file (and sheet). Later sections override earlier ones."""
        result: dict[str, str] = {}
        for section in self.sections:
            if section.matches(filename, sheet):
                result.update({c.name: c.description for c in section.columns})
        return result

    def notes_for_table(self, table: str) -> dict[str, str]:
        """Column → text from ```table.Column` là ...`` notes, matched case-insensitively."""
        key = table.casefold()
        return {n.column: n.text for n in self.column_notes if n.table is not None and n.table.casefold() == key}

    @property
    def unit_conversions(self) -> tuple[UnitConversion, ...]:
        found: list[UnitConversion] = []
        for convention in self.conventions:
            for item in convention.items:
                if m := _UNIT_CONVERSION.match(item):
                    factor = float(m.group(3).replace(",", "."))
                    found.append(UnitConversion(m.group(1).strip(), m.group(2).strip(), factor, m.group(4).strip()))
        return tuple(found)

    @property
    def column_count(self) -> int:
        return sum(len(s.columns) for s in self.sections)

    def full_text(self) -> str:
        """Every free-text part, for convention searches."""
        parts = [self.intro, self.tables_note]
        for c in self.conventions:
            parts.extend([c.title or "", c.text, *c.items])
        return "\n".join(p for p in parts if p)


def _pattern_regex(pattern: str) -> re.Pattern[str]:
    pieces = _PLACEHOLDER.split(_nfc(pattern))
    return re.compile(".+?".join(re.escape(p) for p in pieces), re.IGNORECASE)


def parse_readme(text: str) -> ReadmeDoc:
    """Parse README markdown into a structural ``ReadmeDoc``. Never raises on unknown sections."""
    title = ""
    intro: list[str] = []
    files: list[ReadmeFile] = []
    tables: list[str] = []
    tables_note: list[str] = []
    sections: list[ReadmeSection] = []
    conventions: list[ReadmeConvention] = []

    current = "intro"
    section_file: str | None = None
    section_sheet: str | None = None
    section_cols: list[ReadmeColumn] = []
    conv: tuple[str | None, str, list[str]] | None = None

    def flush_section() -> None:
        nonlocal section_file, section_cols
        if section_file is not None:
            sections.append(ReadmeSection(section_file, section_sheet, tuple(section_cols)))
        section_file, section_cols = None, []

    def flush_convention() -> None:
        nonlocal conv
        if conv is not None:
            conventions.append(ReadmeConvention(conv[0], conv[1], tuple(conv[2])))
        conv = None

    for raw in _nfc(text).splitlines():
        line = raw.rstrip()
        heading = _HEADING.match(line)
        if heading:
            flush_section()
            flush_convention()
            level, name = len(heading.group(1)), heading.group(2)
            if level == 1:
                title, current = name, "intro"
            elif cm := _COLUMNS_HEADING.match(name):
                current, section_file, section_sheet = "columns", cm.group(1), cm.group(2)
            elif name.casefold() == "file":
                current = "files"
            elif name.casefold() == "bảng":
                current = "tables"
            elif name.casefold() == "quy ước":
                current = "conventions"
            else:
                current = "other"
            continue
        if not line.strip():
            continue

        if current == "intro":
            intro.append(line.strip())
        elif current == "files":
            if fm := _FILE_ITEM.match(line):
                files.append(ReadmeFile(fm.group(1), fm.group(2), (fm.group(3) or "").strip() or None))
        elif current == "tables":
            names = _BACKTICK_NAME.findall(line)
            if names and line.strip().startswith("`"):
                tables.extend(names)
            else:
                tables_note.append(line.strip())
        elif current == "columns":
            if bm := _BOLD_ITEM.match(line):
                section_cols.append(ReadmeColumn(bm.group(1).strip(), bm.group(2).strip()))
        elif current == "conventions":
            if sub := _SUB_BULLET.match(raw):
                if conv is not None:
                    conv[2].append(sub.group(1).strip())
            elif bm := _BOLD_ITEM.match(line):
                flush_convention()
                conv = (bm.group(1).strip(), bm.group(2).strip(), [])
            elif b := _BULLET.match(line):
                flush_convention()
                conv = (None, b.group(1).strip(), [])
            elif conv is not None:
                conv = (conv[0], f"{conv[1]} {line.strip()}", conv[2])
    flush_section()
    flush_convention()

    notes: list[ReadmeColumnNote] = []
    for chunk in [*tables_note, *(c.text for c in conventions)]:
        for m in _QUALIFIED_NOTE.finditer(chunk):
            notes.append(ReadmeColumnNote(m.group(1), m.group(2), m.group(3).strip()))
        for m in _BOLD_NOTE.finditer(chunk):
            notes.append(ReadmeColumnNote(None, m.group(1).strip(), m.group(2).strip()))

    return ReadmeDoc(
        title=title, intro=" ".join(intro), files=tuple(files), tables=tuple(tables),
        tables_note=" ".join(tables_note), sections=tuple(sections), conventions=tuple(conventions),
        column_notes=tuple(notes),
    )


def load_readme(folder: Path) -> ReadmeDoc | None:
    """Parse ``README.md`` (any case) in an SME folder; ``None`` when there is none."""
    for path in sorted(folder.iterdir()):
        if path.is_file() and path.name.casefold() == "readme.md":
            return parse_readme(path.read_text(encoding="utf-8"))
    return None
