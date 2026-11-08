"""DuckDB Storage & Query Execution Engine for DataMate.

Provides high-performance in-memory and persistent analytical querying for cleaned SME tables.
Automatically manages table creation, Vietnamese identifier sanitization, and normalized views.
"""

import logging
import re
import time
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import duckdb
import polars as pl

from zalochallenge.core.types import CleanedTable, ExecutionResult

logger = logging.getLogger(__name__)


class DuckDBManager:
    """Manager for DuckDB analytical database sessions and SQL query execution."""

    @staticmethod
    def sanitize_identifier(text: str, is_table: bool = True) -> str:
        """Sanitize table or column name into a safe, valid SQL identifier.

        - Converts Vietnamese accents to ASCII equivalents via NFKD normalization.
        - Translates special characters, spaces, and punctuation to underscores.
        - Ensures identifier starts with a valid character ('t_' or 'col_' if starting with digit).
        - Collapses repeated underscores.
        """
        if not text:
            return "t_unnamed" if is_table else "col_unnamed"

        # 1. NFKD decomposition to separate base letters from diacritical marks
        nfkd = unicodedata.normalize("NFKD", str(text))
        ascii_text = "".join(c for c in nfkd if not unicodedata.combining(c))

        # 2. Vietnamese D-bar handling
        ascii_text = ascii_text.replace("đ", "d").replace("Đ", "d")

        # 3. Replace non-alphanumeric characters with underscore
        clean = re.sub(r"[^a-zA-Z0-9_]+", "_", ascii_text).strip("_").lower()

        # 4. Collapse repeated underscores
        clean = re.sub(r"_+", "_", clean)

        # 5. Ensure valid leading character
        prefix = "t_" if is_table else "col_"
        if not clean:
            clean = f"{prefix}unnamed"
        elif clean[0].isdigit():
            clean = f"{prefix}{clean}"

        return clean

    @classmethod
    def create_connection(
        cls,
        db_path: Optional[Union[str, Path]] = None,
        read_only: bool = False,
        threads: int = 4,
        memory_limit: Optional[str] = "4GB",
    ) -> duckdb.DuckDBPyConnection:
        """Create and configure a DuckDB database connection.

        Args:
            db_path: Path to database file on disk, or None for an in-memory session.
            read_only: Connect in read-only mode if opening an existing disk file.
            threads: Number of worker threads DuckDB may utilize for parallel execution.
            memory_limit: Maximum RAM DuckDB may consume before spilling to temporary files.

        Returns:
            Configured duckdb.DuckDBPyConnection instance.
        """
        path_str = str(db_path) if db_path else ":memory:"
        config = {}
        if path_str != ":memory:" and not read_only:
            # Ensure database file is written with v1.1.0 storage format (version 64) for DataGrip / DBeaver compatibility
            config["storage_compatibility_version"] = "v1.1.0"

        con = duckdb.connect(database=path_str, read_only=read_only, config=config)

        # Apply performance and consistency PRAGMAs
        con.execute(f"PRAGMA threads={threads}")
        if memory_limit and path_str == ":memory:":
            try:
                con.execute(f"PRAGMA max_memory='{memory_limit}'")
            except Exception as e:
                logger.debug("Failed setting memory limit: %s", e)

        # Disable insertion order preservation for faster hash aggregation / sorting
        con.execute("PRAGMA preserve_insertion_order=false")

        return con

    @classmethod
    def load_cleaned_table(
        cls,
        con: duckdb.DuckDBPyConnection,
        table: CleanedTable,
        create_normalized_view: bool = True,
    ) -> str:
        """Register and persist a CleanedTable into DuckDB.

        Args:
            con: Target DuckDB connection.
            table: CleanedTable data structure containing the Polars DataFrame.
            create_normalized_view: Whether to generate an ASCII normalized snake_case VIEW.

        Returns:
            The sanitized table name registered in DuckDB.
        """
        safe_name = cls.sanitize_identifier(table.table_name, is_table=True)
        temp_view_name = f"_tmp_{safe_name}"

        # Register DataFrame in DuckDB session
        con.register(temp_view_name, table.df)

        # Create physical base table
        con.execute(f'CREATE OR REPLACE TABLE "{safe_name}" AS SELECT * FROM "{temp_view_name}"')
        con.unregister(temp_view_name)

        # Optionally create normalized view with sanitized, collision-free column names
        if create_normalized_view and table.df.width > 0:
            view_name = f"v_{safe_name}"
            seen_cols: Dict[str, int] = {}
            col_projections: List[str] = []

            for col in table.df.columns:
                sanitized_col = cls.sanitize_identifier(col, is_table=False)
                # Handle column collisions
                if sanitized_col in seen_cols:
                    seen_cols[sanitized_col] += 1
                    sanitized_col = f"{sanitized_col}_{seen_cols[sanitized_col]}"
                else:
                    seen_cols[sanitized_col] = 1

                # Project original column to clean alias
                col_projections.append(f'"{col}" AS "{sanitized_col}"')

            view_sql = f'CREATE OR REPLACE VIEW "{view_name}" AS SELECT {", ".join(col_projections)} FROM "{safe_name}"'
            con.execute(view_sql)

        return safe_name

    @classmethod
    def load_tables(
        cls,
        con: duckdb.DuckDBPyConnection,
        tables: Dict[str, CleanedTable],
        create_normalized_views: bool = True,
    ) -> Dict[str, str]:
        """Bulk load a dictionary of CleanedTable instances into DuckDB.

        Returns:
            Mapping of {original_table_name: duckdb_safe_table_name}.
        """
        name_mapping: Dict[str, str] = {}
        for orig_name, tbl in tables.items():
            safe_name = cls.load_cleaned_table(
                con=con,
                table=tbl,
                create_normalized_view=create_normalized_views,
            )
            name_mapping[orig_name] = safe_name
        return name_mapping

    @classmethod
    def execute_query(
        cls,
        con: duckdb.DuckDBPyConnection,
        sql: str,
    ) -> ExecutionResult:
        """Execute a SQL query against DuckDB and capture detailed performance metrics.

        Args:
            con: DuckDB connection.
            sql: SQL statement string.

        Returns:
            ExecutionResult containing query output, execution timing, row count, or error message.
        """
        start_time = time.perf_counter()
        try:
            cursor = con.execute(sql)
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0

            # Inspect description for returned columns
            if cursor.description is None:
                # DDL / DML statement that returns no rows (e.g. CREATE TABLE, DROP TABLE)
                return ExecutionResult(
                    sql_text=sql,
                    success=True,
                    raw_value=None,
                    row_count=0,
                    column_names=[],
                    execution_time_ms=elapsed_ms,
                )

            col_names = [d[0] for d in cursor.description]
            rows = cursor.fetchall()
            row_count = len(rows)

            # Scalar convenience unpacking for 1x1 result (e.g. SELECT SUM(...))
            if row_count == 1 and len(col_names) == 1:
                raw_val = rows[0][0]
            else:
                raw_val = rows

            return ExecutionResult(
                sql_text=sql,
                success=True,
                raw_value=raw_val,
                row_count=row_count,
                column_names=col_names,
                execution_time_ms=elapsed_ms,
            )

        except Exception as e:
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0
            logger.warning("DuckDB query execution failed: %s | SQL: %s", e, sql)
            return ExecutionResult(
                sql_text=sql,
                success=False,
                raw_value=None,
                row_count=0,
                column_names=[],
                execution_time_ms=elapsed_ms,
                error_message=str(e),
            )

    @classmethod
    def query_df(cls, con: duckdb.DuckDBPyConnection, sql: str) -> pl.DataFrame:
        """Execute query and directly return a Polars DataFrame."""
        return con.sql(sql).pl()

    @classmethod
    def query_scalar(cls, con: duckdb.DuckDBPyConnection, sql: str) -> Any:
        """Execute query expecting a single scalar value."""
        res = cls.execute_query(con, sql)
        if not res.success:
            raise RuntimeError(f"Query failed: {res.error_message} | SQL: {sql}")
        return res.raw_value

    @classmethod
    def list_tables(
        cls,
        con: duckdb.DuckDBPyConnection,
        include_views: bool = False,
    ) -> List[str]:
        """List all user tables (and optionally views) in the DuckDB database."""
        if include_views:
            q = "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main' ORDER BY table_name"
        else:
            q = "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main' AND table_type = 'BASE TABLE' ORDER BY table_name"
        rows = con.execute(q).fetchall()
        return [r[0] for r in rows]

    @classmethod
    def get_table_schema(
        cls,
        con: duckdb.DuckDBPyConnection,
        table_name: str,
    ) -> List[Tuple[str, str]]:
        """Return list of (column_name, data_type) for the given table or view."""
        # Sanitize check or wrap in quotes
        quoted_name = f'"{table_name}"' if not table_name.startswith('"') else table_name
        rows = con.execute(f"PRAGMA table_info({quoted_name})").fetchall()
        return [(r[1], r[2]) for r in rows]

    @classmethod
    def table_exists(cls, con: duckdb.DuckDBPyConnection, table_name: str) -> bool:
        """Check if a table or view exists in the current session."""
        clean_name = table_name.strip('"')
        row = con.execute(
            "SELECT 1 FROM information_schema.tables WHERE table_schema = 'main' AND table_name = ?",
            [clean_name],
        ).fetchone()
        return row is not None
