"""Workbook Census and File Ingestion Engine."""

import os
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union
import polars as pl

from datamate.core.types import CleanedTable, CleaningStats, RawFileInfo
from datamate.ingestion.cleaner import DataCleaner
from datamate.ingestion.header_detector import HeaderDetector


class WorkbookCensus:
    """Scans SME folders, ingests diverse file formats, and coordinates data cleaning."""

    SUPPORTED_EXTS = {".xlsx", ".xls", ".csv", ".sqlite", ".db"}

    @classmethod
    def scan_folder(cls, folder_path: Union[str, Path]) -> List[RawFileInfo]:
        """Scan a folder and catalog all raw tabular data files."""
        folder = Path(folder_path)
        if not folder.exists() or not folder.is_dir():
            return []

        files_info: List[RawFileInfo] = []
        for file in sorted(folder.iterdir()):
            ext = file.suffix.lower()
            if ext in cls.SUPPORTED_EXTS and not file.name.startswith("~$"):
                size = file.stat().st_size
                sheets: List[str] = []
                if ext in (".xlsx", ".xls"):
                    try:
                        import fastexcel
                        wb = fastexcel.read_excel(str(file))
                        sheets = wb.sheet_names
                    except Exception:
                        pass
                files_info.append(
                    RawFileInfo(
                        file_path=str(file),
                        filename=file.name,
                        extension=ext,
                        file_size_bytes=size,
                        sheet_names=sheets,
                    )
                )

        return files_info

    @classmethod
    def ingest_csv(cls, file_path: Path) -> CleanedTable:
        """Robustly ingest a CSV file with automatic encoding & delimiter detection."""
        # Detect encoding
        encodings = ["utf-8-sig", "utf-8", "windows-1258", "latin-1"]
        raw_lines: List[str] = []
        selected_encoding = "utf-8"

        for enc in encodings:
            try:
                with open(file_path, "r", encoding=enc) as f:
                    raw_lines = [f.readline() for _ in range(10)]
                selected_encoding = enc
                break
            except (UnicodeDecodeError, Exception):
                continue

        # Detect delimiter from sample lines
        sample_text = "".join(raw_lines)
        comma_count = sample_text.count(",")
        semicolon_count = sample_text.count(";")
        separator = ";" if semicolon_count > comma_count else ","

        # Detect header offset
        sample_rows = [[c.strip() for c in line.split(separator)] for line in raw_lines if line.strip()]
        header_offset = HeaderDetector.detect_header_offset(sample_rows, max_scan_rows=5)

        # Read using Polars with all-string schema to avoid type parsing crash on currency strings
        try:
            df = pl.read_csv(
                file_path,
                separator=separator,
                encoding=selected_encoding,
                skip_rows=header_offset,
                infer_schema_length=0,
                truncate_ragged_lines=True,
                ignore_errors=True,
            )
        except Exception:
            # Fallback with Python csv reader
            import csv
            with open(file_path, "r", encoding=selected_encoding, errors="replace") as f:
                reader = csv.reader(f, delimiter=separator)
                all_rows = list(reader)
            if header_offset < len(all_rows):
                headers = all_rows[header_offset]
                data = all_rows[header_offset + 1:]
                df = pl.DataFrame(data, schema=headers, orient="row")
            else:
                df = pl.DataFrame()

        # Clean column names
        cleaned_headers = HeaderDetector.clean_column_names(df.columns)
        df.columns = cleaned_headers

        table_name = file_path.stem.lower()
        cleaned_table = DataCleaner.clean_table(
            raw_df=df,
            table_name=table_name,
            original_file=file_path.name,
            sheet_name=table_name,
            is_excel=False,
            ffill=False,
        )
        cleaned_table.stats.header_offset = header_offset
        return cleaned_table

    @classmethod
    def ingest_excel(cls, file_path: Path) -> List[CleanedTable]:
        """Ingest all sheets from an Excel workbook with header detection and cell cleaning."""
        import fastexcel

        tables: List[CleanedTable] = []
        try:
            excel_reader = fastexcel.read_excel(str(file_path))
            sheet_names = excel_reader.sheet_names
        except Exception as e:
            # Fallback to calamine if fastexcel fails
            from python_calamine import CalamineWorkbook
            wb = CalamineWorkbook.from_path(str(file_path))
            sheet_names = wb.sheet_names

        for sheet in sheet_names:
            try:
                # Read sample rows without headers to accurately detect header offset
                sample_sheet = excel_reader.load_sheet(sheet, header_row=None)
                sample_df = sample_sheet.to_polars()
                sample_rows = list(sample_df.head(6).iter_rows())

                header_offset = HeaderDetector.detect_header_offset(sample_rows, max_scan_rows=5)

                sheet_data = excel_reader.load_sheet(sheet, header_row=header_offset)
                df = sheet_data.to_polars()

                # Clean column headers
                df.columns = HeaderDetector.clean_column_names(df.columns)

                base_table_name = f"{file_path.stem}__{sheet}".lower()
                # Remove spaces and special chars in table name for clean SQL identifiers
                safe_table_name = pl.Series([base_table_name]).str.replace_all(r"[^\w]", "_")[0]

                cleaned = DataCleaner.clean_table(
                    raw_df=df,
                    table_name=safe_table_name,
                    original_file=file_path.name,
                    sheet_name=sheet,
                    is_excel=True,
                    # Row groups are filled in gold, by concept (ADR 0003): a header-name guess here
                    # filled the date but not an unaccented order-code column and split the groups.
                    ffill=False,
                )
                cleaned.stats.header_offset = header_offset
                tables.append(cleaned)
            except Exception as sheet_err:
                # Log error and continue to other sheets
                continue

        return tables

    @classmethod
    def ingest_sqlite(cls, file_path: Path) -> List[CleanedTable]:
        """Ingest all tables from a SQLite database."""
        conn = sqlite3.connect(str(file_path))
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
        table_names = [row[0] for row in cursor.fetchall()]

        tables: List[CleanedTable] = []
        for t_name in table_names:
            try:
                df = pl.read_database(f"SELECT * FROM [{t_name}]", conn)
                df.columns = HeaderDetector.clean_column_names(df.columns)
                safe_name = f"sqlite__{t_name}".lower()

                cleaned = DataCleaner.clean_table(
                    raw_df=df,
                    table_name=safe_name,
                    original_file=file_path.name,
                    sheet_name=t_name,
                    is_excel=False,
                    ffill=False,
                )
                tables.append(cleaned)
            except Exception:
                continue

        conn.close()
        return tables

    @classmethod
    def ingest_sme(cls, sme_folder_path: Union[str, Path]) -> Dict[str, CleanedTable]:
        """Ingest and clean all data files for a specific SME.

        Returns:
            Dict[table_name, CleanedTable]: All cleaned tables ready for DuckDB.
        """
        folder = Path(sme_folder_path)
        files = cls.scan_folder(folder)
        all_tables: Dict[str, CleanedTable] = {}

        for finfo in files:
            path = Path(finfo.file_path)
            if finfo.extension in (".xlsx", ".xls"):
                sheets = cls.ingest_excel(path)
                for t in sheets:
                    all_tables[t.table_name] = t
            elif finfo.extension == ".csv":
                t = cls.ingest_csv(path)
                all_tables[t.table_name] = t
            elif finfo.extension in (".sqlite", ".db"):
                sqlite_tables = cls.ingest_sqlite(path)
                for t in sqlite_tables:
                    all_tables[t.table_name] = t

        return all_tables
