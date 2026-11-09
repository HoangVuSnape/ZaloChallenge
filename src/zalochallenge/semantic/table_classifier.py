"""Table Role Classifier: assigns semantic business roles to cleaned tables."""

import logging
from typing import Dict, List, Optional, Tuple
import polars as pl

from zalochallenge.core.types import CleanedTable
from zalochallenge.semantic.cube_config import (
    CANONICAL_SYNONYMS,
    ColumnMapping,
    SemanticRole,
    TableClassification,
)
from zalochallenge.storage.duckdb_manager import DuckDBManager

logger = logging.getLogger(__name__)


class TableClassifier:
    """Analyzes table schema and classifies each table into its semantic business role."""

    @classmethod
    def match_column(cls, col_name: str, canonical_key: str) -> bool:
        """Check if column name matches any synonym of the canonical key."""
        clean_col = DuckDBManager.sanitize_identifier(col_name, is_table=False)
        synonyms = CANONICAL_SYNONYMS.get(canonical_key, [])

        # 1. Exact match
        if clean_col in synonyms:
            return True

        # 2. Match with original lowercase
        lower_raw = col_name.lower().strip()
        if lower_raw in synonyms:
            return True

        # 3. Substring match (synonym must be >= 4 chars to avoid false positives like 'sl')
        for syn in synonyms:
            if syn == clean_col:
                return True
            if len(syn) >= 4 and syn in clean_col:
                return True

        return False

    @classmethod
    def resolve_mapping(cls, columns: List[str]) -> ColumnMapping:
        """Map actual column names to canonical semantic fields respecting synonym priority."""
        mapping_dict: Dict[str, Optional[str]] = {}

        for canon_field, synonyms in CANONICAL_SYNONYMS.items():
            matched_col = None
            # 1. Exact match first across synonyms
            for syn in synonyms:
                for col in columns:
                    clean_col = DuckDBManager.sanitize_identifier(col, is_table=False)
                    lower_raw = col.lower().strip()
                    if clean_col == syn or lower_raw == syn:
                        matched_col = col
                        break
                if matched_col:
                    break

            # 2. Substring fallback (avoid matching category names like 'loai', 'nhom' into product_name)
            if not matched_col:
                for syn in synonyms:
                    for col in columns:
                        clean_col = DuckDBManager.sanitize_identifier(col, is_table=False)
                        if len(syn) >= 4 and syn in clean_col:
                            if canon_field == "product_name" and any(w in clean_col for w in ["loai", "nhom", "cat"]):
                                continue
                            matched_col = col
                            break
                    if matched_col:
                        break

            mapping_dict[canon_field] = matched_col

        return ColumnMapping(
            order_id=mapping_dict.get("order_id"),
            order_date=mapping_dict.get("order_date"),
            order_time=mapping_dict.get("order_time"),
            product_id=mapping_dict.get("product_id"),
            product_name=mapping_dict.get("product_name"),
            category=mapping_dict.get("category"),
            quantity=mapping_dict.get("quantity"),
            unit_price=mapping_dict.get("unit_price"),
            cost_price=mapping_dict.get("cost_price"),
            discount=mapping_dict.get("discount"),
            total_amount=mapping_dict.get("total_amount"),
            status=mapping_dict.get("status"),
            unit=mapping_dict.get("unit"),
            customer_id=mapping_dict.get("customer_id"),
            customer_name=mapping_dict.get("customer_name"),
            payment_method=mapping_dict.get("payment_method"),
            employee_name=mapping_dict.get("employee_name"),
        )

    @classmethod
    def classify_table(cls, table: CleanedTable) -> TableClassification:
        """Classify a single CleanedTable into its SemanticRole."""
        cols = table.df.columns
        name_lower = table.table_name.lower()
        mapping = cls.resolve_mapping(cols)

        # Check conversion table first
        if any(w in name_lower for w in ["quy_doi", "quydoi", "conversion"]) or (
            "he_so" in cols or "he_so_quy_doi" in cols
        ):
            return TableClassification(
                table_name=table.table_name,
                role=SemanticRole.DIM_CONVERSION,
                column_mapping=mapping,
                row_count=table.df.height,
            )

        # Check sales detail by table name pattern (e.g. sqlite_chi_tiet_don, chi_tiet_ban_hang)
        if any(w in name_lower for w in ["chi_tiet", "detail", "line_item", "order_item"]):
            return TableClassification(
                table_name=table.table_name,
                role=SemanticRole.SALES_DETAIL,
                column_mapping=mapping,
                row_count=table.df.height,
            )

        # Check product catalog / dimension
        if any(w in name_lower for w in ["san_pham", "hang_hoa", "danh_muc", "products", "item"]):
            if mapping.cost_price or mapping.category or ("gia_von" in cols) or not mapping.order_id:
                return TableClassification(
                    table_name=table.table_name,
                    role=SemanticRole.DIM_PRODUCTS,
                    column_mapping=mapping,
                    row_count=table.df.height,
                )

        # Check customer catalog
        if any(w in name_lower for w in ["khach_hang", "customers", "doi_tac", "khach"]):
            if mapping.customer_id and not mapping.total_amount:
                return TableClassification(
                    table_name=table.table_name,
                    role=SemanticRole.DIM_CUSTOMERS,
                    column_mapping=mapping,
                    row_count=table.df.height,
                )

        # Check inventory / purchases
        if any(w in name_lower for w in ["nhap_hang", "nhap_kho", "purchases", "receipt", "phieu_nhap"]):
            return TableClassification(
                table_name=table.table_name,
                role=SemanticRole.PURCHASES,
                column_mapping=mapping,
                row_count=table.df.height,
            )
        if any(w in name_lower for w in ["ton_kho", "inventory", "stock", "kho"]):
            return TableClassification(
                table_name=table.table_name,
                role=SemanticRole.INVENTORY,
                column_mapping=mapping,
                row_count=table.df.height,
            )

        # Check aggregate / summary rollup report table (e.g. "Tổng hợp cả năm 2024", "Báo cáo doanh thu")
        if any(w in name_lower for w in ["tong_hop", "bao_cao", "luy_ke", "dashboard", "thong_ke"]) or (
            ("tong_cong" in name_lower or "doanh_thu_nam" in name_lower) and not mapping.order_id
        ):
            return TableClassification(
                table_name=table.table_name,
                role=SemanticRole.AGGREGATE_REPORT,
                column_mapping=mapping,
                row_count=table.df.height,
            )

        # Sales classifications
        has_id = mapping.order_id is not None
        has_date = mapping.order_date is not None
        has_prod = mapping.product_name is not None or mapping.product_id is not None
        has_qty = mapping.quantity is not None
        has_amt = mapping.total_amount is not None

        # Flat sales: has both product details and transaction info
        if (has_prod and has_qty and has_amt) or (has_date and has_prod and (has_qty or has_amt)):
            return TableClassification(
                table_name=table.table_name,
                role=SemanticRole.SALES_FLAT,
                column_mapping=mapping,
                row_count=table.df.height,
            )

        # Sales detail only: has product and quantity, but maybe no customer or invoice header
        if has_prod and has_qty:
            return TableClassification(
                table_name=table.table_name,
                role=SemanticRole.SALES_DETAIL,
                column_mapping=mapping,
                row_count=table.df.height,
            )

        # Sales header only: has order ID, date, total amount, but no product line items
        if has_id and (has_date or has_amt):
            return TableClassification(
                table_name=table.table_name,
                role=SemanticRole.SALES_HEADER,
                column_mapping=mapping,
                row_count=table.df.height,
            )

        return TableClassification(
            table_name=table.table_name,
            role=SemanticRole.UNKNOWN,
            column_mapping=mapping,
            row_count=table.df.height,
            confidence_score=0.5,
        )

    @classmethod
    def classify_all(cls, tables: Dict[str, CleanedTable]) -> Dict[str, TableClassification]:
        """Classify all tables in an SME."""
        return {name: cls.classify_table(tbl) for name, tbl in tables.items()}
