"""
ParkSmart — Pure-Python OpenXML (.xlsx) Workbook Builder
======================================================
Generates standards-compliant Microsoft Excel (.xlsx) files with multiple
worksheets, live Excel formulas, cached formula values, frozen panes, merged
title banners, custom cell styling, borders, and auto-sized column widths
using only the Python standard library.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape
import zipfile


def col_letter(col_idx: int) -> str:
    """Converts 1-based column index to Excel column letter (1 -> A, 27 -> AA)."""
    if col_idx < 1:
        raise ValueError("Column index must be >= 1")
    result = []
    n = col_idx
    while n > 0:
        n, rem = divmod(n - 1, 26)
        result.append(chr(65 + rem))
    return "".join(reversed(result))


def cell_ref(row: int, col: int) -> str:
    return f"{col_letter(col)}{row}"


@dataclass
class CellValue:
    """Represents a styled cell, optionally containing a formula and cached value."""
    value: Any = ""
    style: str = "body"
    formula: Optional[str] = None
    cached: Any = None


@dataclass
class SheetSpec:
    name: str
    rows: Dict[Tuple[int, int], CellValue] = field(default_factory=dict)
    col_widths: Dict[int, float] = field(default_factory=dict)
    row_heights: Dict[int, float] = field(default_factory=dict)
    merges: List[str] = field(default_factory=list)
    freeze_row: Optional[int] = None
    freeze_col: Optional[int] = None

    def set(
        self,
        row: int,
        col: int,
        value: Any = "",
        style: str = "body",
        formula: Optional[str] = None,
        cached: Any = None,
    ):
        self.rows[(row, col)] = CellValue(
            value=value, style=style, formula=formula, cached=cached
        )

    def merge(self, r1: int, c1: int, r2: int, c2: int):
        self.merges.append(f"{cell_ref(r1, c1)}:{cell_ref(r2, c2)}")

    def set_banner(self, title: str, subtitle: str, max_col: int):
        self.merge(1, 1, 1, max_col)
        self.merge(2, 1, 2, max_col)
        for c in range(1, max_col + 1):
            self.set(1, c, title if c == 1 else "", style="banner")
            self.set(2, c, subtitle if c == 1 else "", style="subbanner")
        self.row_heights[1] = 28
        self.row_heights[2] = 20


# Style index mapping must stay aligned with _build_styles_xml()
STYLE_INDEX = {
    "body": 0,
    "body_center": 1,
    "body_bold": 2,
    "body_bold_center": 3,
    "odd": 4,
    "odd_center": 5,
    "odd_bold": 6,
    "header": 7,
    "banner": 8,
    "subbanner": 9,
    "section": 10,
    "num": 11,
    "num_bold": 12,
    "pct": 13,
    "pct_bold": 14,
    "risk_crit": 15,
    "risk_high": 16,
    "risk_med": 17,
    "risk_low": 18,
    "kpi_label": 19,
    "kpi_val": 20,
    "matrix_strong": 21,
    "matrix_mod": 22,
    "matrix_weak": 23,
    "matrix_none": 24,
}


def _build_styles_xml() -> str:
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <numFmts count="2">
    <numFmt numFmtId="164" formatCode="#,##0.0"/>
    <numFmt numFmtId="165" formatCode="0.0%"/>
  </numFmts>
  <fonts count="8">
    <font><sz val="10"/><color rgb="FF1E293B"/><name val="Calibri"/></font>
    <font><b/><sz val="10"/><color rgb="FF0F172A"/><name val="Calibri"/></font>
    <font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>
    <font><b/><sz val="14"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>
    <font><i/><sz val="10"/><color rgb="FF334155"/><name val="Calibri"/></font>
    <font><b/><sz val="10"/><color rgb="FF991B1B"/><name val="Calibri"/></font>
    <font><b/><sz val="10"/><color rgb="FF92400E"/><name val="Calibri"/></font>
    <font><b/><sz val="10"/><color rgb="FF065F46"/><name val="Calibri"/></font>
  </fonts>
  <fills count="12">
    <fill><patternFill patternType="none"/></fill>
    <fill><patternFill patternType="gray125"/></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFFFFFF"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFF8FAFC"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FF1E3A8A"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FF0F172A"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFE2E8F0"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFEE2E2"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFEF3C7"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFD1FAE5"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFDBEAFE"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFEFF6FF"/></patternFill></fill>
  </fills>
  <borders count="2">
    <border><left/><right/><top/><bottom/><diagonal/></border>
    <border>
      <left style="thin"><color rgb="FFCBD5E1"/></left>
      <right style="thin"><color rgb="FFCBD5E1"/></right>
      <top style="thin"><color rgb="FFCBD5E1"/></top>
      <bottom style="thin"><color rgb="FFCBD5E1"/></bottom>
      <diagonal/>
    </border>
  </borders>
  <cellStyleXfs count="1">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>
  </cellStyleXfs>
  <cellXfs count="25">
    <!-- 0: body -->
    <xf numFmtId="0" fontId="0" fillId="2" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>
    <!-- 1: body_center -->
    <xf numFmtId="0" fontId="0" fillId="2" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>
    <!-- 2: body_bold -->
    <xf numFmtId="0" fontId="1" fillId="2" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>
    <!-- 3: body_bold_center -->
    <xf numFmtId="0" fontId="1" fillId="2" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>
    <!-- 4: odd -->
    <xf numFmtId="0" fontId="0" fillId="3" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>
    <!-- 5: odd_center -->
    <xf numFmtId="0" fontId="0" fillId="3" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>
    <!-- 6: odd_bold -->
    <xf numFmtId="0" fontId="1" fillId="3" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>
    <!-- 7: header -->
    <xf numFmtId="0" fontId="2" fillId="5" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>
    <!-- 8: banner -->
    <xf numFmtId="0" fontId="3" fillId="4" borderId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment horizontal="left" vertical="center"/></xf>
    <!-- 9: subbanner -->
    <xf numFmtId="0" fontId="4" fillId="6" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center"/></xf>
    <!-- 10: section -->
    <xf numFmtId="0" fontId="1" fillId="10" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center"/></xf>
    <!-- 11: num -->
    <xf numFmtId="164" fontId="0" fillId="2" borderId="1" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <!-- 12: num_bold -->
    <xf numFmtId="164" fontId="1" fillId="11" borderId="1" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <!-- 13: pct -->
    <xf numFmtId="165" fontId="0" fillId="2" borderId="1" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <!-- 14: pct_bold -->
    <xf numFmtId="165" fontId="1" fillId="11" borderId="1" applyNumberFormat="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <!-- 15: risk_crit -->
    <xf numFmtId="0" fontId="5" fillId="7" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <!-- 16: risk_high -->
    <xf numFmtId="0" fontId="6" fillId="8" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <!-- 17: risk_med -->
    <xf numFmtId="0" fontId="1" fillId="10" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <!-- 18: risk_low -->
    <xf numFmtId="0" fontId="7" fillId="9" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <!-- 19: kpi_label -->
    <xf numFmtId="0" fontId="1" fillId="6" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center"/></xf>
    <!-- 20: kpi_val -->
    <xf numFmtId="0" fontId="1" fillId="11" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <!-- 21: matrix_strong -->
    <xf numFmtId="0" fontId="7" fillId="9" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <!-- 22: matrix_mod -->
    <xf numFmtId="0" fontId="1" fillId="10" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <!-- 23: matrix_weak -->
    <xf numFmtId="0" fontId="6" fillId="8" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <!-- 24: matrix_none -->
    <xf numFmtId="0" fontId="0" fillId="3" borderId="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
  </cellXfs>
</styleSheet>"""


class WorkbookBuilder:
    """Assembles multiple SheetSpec objects into an .xlsx package."""

    def __init__(self):
        self.sheets: List[SheetSpec] = []

    def add_sheet(self, sheet: SheetSpec):
        self.sheets.append(sheet)

    def save(self, filepath: str):
        shared_strings: List[str] = []
        ss_index: Dict[str, int] = {}

        def intern_str(text: str) -> int:
            if text not in ss_index:
                ss_index[text] = len(shared_strings)
                shared_strings.append(text)
            return ss_index[text]

        sheet_xmls: List[str] = []
        for sheet in self.sheets:
            sheet_xmls.append(self._render_sheet_xml(sheet, intern_str))

        ss_xml = self._render_shared_strings(shared_strings)
        ct_xml = self._render_content_types()
        root_rels = self._render_root_rels()
        wb_xml = self._render_workbook_xml()
        wb_rels = self._render_workbook_rels()
        styles_xml = _build_styles_xml()

        with zipfile.ZipFile(filepath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("[Content_Types].xml", ct_xml)
            zf.writestr("_rels/.rels", root_rels)
            zf.writestr("xl/workbook.xml", wb_xml)
            zf.writestr("xl/_rels/workbook.xml.rels", wb_rels)
            zf.writestr("xl/styles.xml", styles_xml)
            zf.writestr("xl/sharedStrings.xml", ss_xml)
            for idx, xml_data in enumerate(sheet_xmls, start=1):
                zf.writestr(f"xl/worksheets/sheet{idx}.xml", xml_data)

    def _render_sheet_xml(self, sheet: SheetSpec, intern_str) -> str:
        parts = [
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
        ]

        # Freeze panes
        if sheet.freeze_row or sheet.freeze_col:
            y_split = (sheet.freeze_row - 1) if sheet.freeze_row else 0
            x_split = (sheet.freeze_col - 1) if sheet.freeze_col else 0
            top_left = cell_ref(sheet.freeze_row or 1, sheet.freeze_col or 1)
            parts.append(
                f'<sheetViews><sheetView tabSelected="1" workbookViewId="0">'
                f'<pane xSplit="{x_split}" ySplit="{y_split}" topLeftCell="{top_left}" activePane="bottomRight" state="frozen"/>'
                f'</sheetView></sheetViews>'
            )
        else:
            parts.append('<sheetViews><sheetView workbookViewId="0"/></sheetViews>')

        parts.append('<sheetFormatPr defaultRowHeight="20"/>')

        # Column widths
        if sheet.col_widths:
            parts.append("<cols>")
            for col_idx in sorted(sheet.col_widths.keys()):
                w = sheet.col_widths[col_idx]
                parts.append(
                    f'<col min="{col_idx}" max="{col_idx}" width="{w:.2f}" customWidth="1"/>'
                )
            parts.append("</cols>")

        # Rows & cells
        parts.append("<sheetData>")
        row_nums = sorted({r for (r, _) in sheet.rows.keys()})
        for r in row_nums:
            ht_attr = (
                f' ht="{sheet.row_heights[r]}" customHeight="1"'
                if r in sheet.row_heights
                else ""
            )
            parts.append(f'<row r="{r}"{ht_attr}>')
            cols = sorted([c for (rr, c) in sheet.rows.keys() if rr == r])
            for c in cols:
                cv = sheet.rows[(r, c)]
                ref = cell_ref(r, c)
                s_idx = STYLE_INDEX.get(cv.style, 0)
                if cv.formula is not None:
                    clean_formula = cv.formula.lstrip("=")
                    f_xml = f"<f>{escape(clean_formula)}</f>"
                    if cv.cached is not None:
                        if isinstance(cv.cached, (int, float)):
                            parts.append(f'<c r="{ref}" s="{s_idx}">{f_xml}<v>{cv.cached}</v></c>')
                        else:
                            parts.append(
                                f'<c r="{ref}" t="str" s="{s_idx}">{f_xml}<v>{escape(str(cv.cached))}</v></c>'
                            )
                    else:
                        parts.append(f'<c r="{ref}" s="{s_idx}">{f_xml}</c>')
                elif isinstance(cv.value, bool):
                    parts.append(f'<c r="{ref}" t="b" s="{s_idx}"><v>{1 if cv.value else 0}</v></c>')
                elif isinstance(cv.value, (int, float)):
                    parts.append(f'<c r="{ref}" s="{s_idx}"><v>{cv.value}</v></c>')
                else:
                    s_id = intern_str(str(cv.value if cv.value is not None else ""))
                    parts.append(f'<c r="{ref}" t="s" s="{s_idx}"><v>{s_id}</v></c>')
            parts.append("</row>")
        parts.append("</sheetData>")

        if sheet.merges:
            parts.append(f'<mergeCells count="{len(sheet.merges)}">')
            for m in sheet.merges:
                parts.append(f'<mergeCell ref="{m}"/>')
            parts.append("</mergeCells>")

        parts.append("</worksheet>")
        return "".join(parts)

    @staticmethod
    def _render_shared_strings(strings: List[str]) -> str:
        items = "".join(f'<si><t xml:space="preserve">{escape(s)}</t></si>' for s in strings)
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            f'count="{len(strings)}" uniqueCount="{len(strings)}">{items}</sst>'
        )

    def _render_content_types(self) -> str:
        overrides = [
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
            '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>',
        ]
        for idx in range(1, len(self.sheets) + 1):
            overrides.append(
                f'<Override PartName="/xl/worksheets/sheet{idx}.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            )
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            f'{"".join(overrides)}</Types>'
        )

    @staticmethod
    def _render_root_rels() -> str:
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>'
        )

    def _render_workbook_xml(self) -> str:
        sheets_xml = "".join(
            f'<sheet name="{escape(s.name[:31])}" sheetId="{idx}" r:id="rId{idx}"/>'
            for idx, s in enumerate(self.sheets, start=1)
        )
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f'<sheets>{sheets_xml}</sheets>'
            '<calcPr calcId="171027" fullCalcOnLoad="1"/>'
            '</workbook>'
        )

    def _render_workbook_rels(self) -> str:
        rels = [
            f'<Relationship Id="rId{idx}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            f'Target="worksheets/sheet{idx}.xml"/>'
            for idx in range(1, len(self.sheets) + 1)
        ]
        base = len(self.sheets)
        rels.append(
            f'<Relationship Id="rId{base + 1}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
            'Target="styles.xml"/>'
        )
        rels.append(
            f'<Relationship Id="rId{base + 2}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" '
            'Target="sharedStrings.xml"/>'
        )
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f'{"".join(rels)}</Relationships>'
        )
