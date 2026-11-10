"""SME Archetype and Industry Registry."""

from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, List, Optional


class SMEArchetype(str, Enum):
    """The 7 structural archetypes identified across SMEs."""
    SINGLE_FLAT_CSV = "Single Flat CSV"
    RELATIONAL_MULTI_CSV = "Relational Multi-CSV"
    SINGLE_EXCEL_WORKBOOK = "Single Excel Workbook"
    SMALL_EXCEL_POS = "Small Excel POS (1-4 tables)"
    FULL_RELATIONAL_ERP = "Full Relational ERP (Excel)"
    HYBRID_EXCEL_CSV = "Hybrid Excel + CSV"
    SQLITE_DATABASE = "SQLite Database"


@dataclass
class SMEProfile:
    """Detailed profile of an SME business."""
    business_id: str
    archetype: SMEArchetype
    industry: str
    file_count: int
    has_header_offset: bool = False
    has_summary_rows: bool = False
    has_sqlite: bool = False
    notes: List[str] = field(default_factory=list)


class SMERegistry:
    """Lookup registry for all known SMEs and dynamic categorization for unseen SMEs."""

    # Static registry of the 30 train SMEs
    _PROFILES: Dict[str, SMEProfile] = {
        "biz_101": SMEProfile("biz_101", SMEArchetype.SINGLE_FLAT_CSV, "Retail POS", 1),
        "biz_102": SMEProfile("biz_102", SMEArchetype.SMALL_EXCEL_POS, "F&B Cafe", 2, notes=["No SKU codes, JOIN by product name"]),
        "biz_103": SMEProfile("biz_103", SMEArchetype.SMALL_EXCEL_POS, "Fashion Retail", 2),
        "biz_104": SMEProfile("biz_104", SMEArchetype.SMALL_EXCEL_POS, "Cosmetics", 2, has_summary_rows=True),
        "biz_105": SMEProfile("biz_105", SMEArchetype.FULL_RELATIONAL_ERP, "Electronics", 6, has_header_offset=True, has_summary_rows=True),
        "biz_106": SMEProfile("biz_106", SMEArchetype.FULL_RELATIONAL_ERP, "Construction Supply", 10),
        "biz_107": SMEProfile("biz_107", SMEArchetype.SINGLE_EXCEL_WORKBOOK, "F&B Beverage", 1, notes=["Serial float dates", "Quantities with unit suffix '1 ly'"]),
        "biz_108": SMEProfile("biz_108", SMEArchetype.FULL_RELATIONAL_ERP, "Supermarket", 7),
        "biz_109": SMEProfile("biz_109", SMEArchetype.SMALL_EXCEL_POS, "Pet Shop", 2),
        "biz_110": SMEProfile("biz_110", SMEArchetype.SINGLE_FLAT_CSV, "Wholesale Groceries", 1, has_summary_rows=True, notes=["429 Cộng ngày rows"]),
        "biz_111": SMEProfile("biz_111", SMEArchetype.RELATIONAL_MULTI_CSV, "Footwear Retail", 5),
        "biz_112": SMEProfile("biz_112", SMEArchetype.SMALL_EXCEL_POS, "Bakery", 3, has_header_offset=True, notes=["Row 0 is title, Row 2 is real header"]),
        "biz_113": SMEProfile("biz_113", SMEArchetype.SINGLE_EXCEL_WORKBOOK, "Stationery", 1),
        "biz_114": SMEProfile("biz_114", SMEArchetype.SINGLE_FLAT_CSV, "Bookstore", 1),
        "biz_115": SMEProfile("biz_115", SMEArchetype.SMALL_EXCEL_POS, "Hardware Store", 4, has_summary_rows=True),
        "biz_116": SMEProfile("biz_116", SMEArchetype.SINGLE_EXCEL_WORKBOOK, "Optics Eyewear", 1),
        "biz_117": SMEProfile("biz_117", SMEArchetype.FULL_RELATIONAL_ERP, "Home Furniture", 7, has_summary_rows=True),
        "biz_118": SMEProfile("biz_118", SMEArchetype.SMALL_EXCEL_POS, "Billiards Club", 4),
        "biz_119": SMEProfile("biz_119", SMEArchetype.FULL_RELATIONAL_ERP, "Pharmacy Chain", 10),
        "biz_120": SMEProfile("biz_120", SMEArchetype.FULL_RELATIONAL_ERP, "Auto Parts", 10),
        "biz_121": SMEProfile("biz_121", SMEArchetype.SMALL_EXCEL_POS, "Karaoke Lounge", 2),
        "biz_122": SMEProfile("biz_122", SMEArchetype.FULL_RELATIONAL_ERP, "Jewelry Store", 9),
        "biz_123": SMEProfile("biz_123", SMEArchetype.SQLITE_DATABASE, "Restaurant POS", 1, has_sqlite=True, notes=["pos.sqlite 17 tables"]),
        "biz_124": SMEProfile("biz_124", SMEArchetype.HYBRID_EXCEL_CSV, "Pharmacy ERP", 13, notes=["13 xlsx + 1 csv"]),
        "biz_125": SMEProfile("biz_125", SMEArchetype.SINGLE_FLAT_CSV, "Florist", 1),
        "biz_126": SMEProfile("biz_126", SMEArchetype.SINGLE_EXCEL_WORKBOOK, "Spa & Cosmetics", 1),
        "biz_127": SMEProfile("biz_127", SMEArchetype.RELATIONAL_MULTI_CSV, "Sports Equipment", 5),
        "biz_128": SMEProfile("biz_128", SMEArchetype.FULL_RELATIONAL_ERP, "Apparel Manufacturing", 8),
        "biz_129": SMEProfile("biz_129", SMEArchetype.RELATIONAL_MULTI_CSV, "Toy Store", 5),
        "biz_130": SMEProfile("biz_130", SMEArchetype.SMALL_EXCEL_POS, "Motorcycle Accessories", 3, has_summary_rows=True),
    }

    @classmethod
    def get_profile(cls, business_id: str) -> Optional[SMEProfile]:
        """Retrieve known profile by business ID."""
        return cls._PROFILES.get(business_id)

    @classmethod
    def infer_archetype(cls, file_extensions: List[str], sheet_count: int) -> SMEArchetype:
        """Dynamically infer archetype for an unseen SME (e.g. in test set)."""
        ext_set = set(e.lower() for e in file_extensions)
        if ".sqlite" in ext_set or ".db" in ext_set:
            return SMEArchetype.SQLITE_DATABASE
        if ".xlsx" in ext_set and ".csv" in ext_set:
            return SMEArchetype.HYBRID_EXCEL_CSV
        if ext_set == {".csv"}:
            return SMEArchetype.SINGLE_FLAT_CSV if len(file_extensions) == 1 else SMEArchetype.RELATIONAL_MULTI_CSV
        if ext_set == {".xlsx"} or ext_set == {".xls"}:
            if len(file_extensions) == 1:
                return SMEArchetype.SINGLE_EXCEL_WORKBOOK
            elif sheet_count <= 6:
                return SMEArchetype.SMALL_EXCEL_POS
            else:
                return SMEArchetype.FULL_RELATIONAL_ERP
        return SMEArchetype.SMALL_EXCEL_POS
