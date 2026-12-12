"""
ParkSmart — TQM Review 3 & 4 Deliverables Integrity Tests
=========================================================
Verifies that the Stakeholder, FMEA, and House of Quality Excel (.xlsx)
workbooks exist, are valid OOXML ZIP archives, and contain valid formulas.
"""

from pathlib import Path
import unittest
import xml.etree.ElementTree as ET
import zipfile


DELIVERABLES_DIR = Path(__file__).resolve().parent.parent / "docs" / "tqm_deliverables"
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


class TestTQMDeliverables(unittest.TestCase):
    EXPECTED_WORKBOOKS = {
        "ParkSmart_Stakeholder_Analysis.xlsx": ["Stakeholder Register", "VoC to CTQ Mapping", "Review 1-4 Incorporation"],
        "ParkSmart_FMEA_Analysis.xlsx": ["Module-Process FMEA", "Module Risk Summary"],
        "ParkSmart_House_of_Quality.xlsx": ["House of Quality (QFD)", "HOQ Guide & Rationale"],
    }

    def test_workbooks_exist_with_valid_xml_and_formulas(self):
        for filename, expected_sheets in self.EXPECTED_WORKBOOKS.items():
            path = DELIVERABLES_DIR / filename
            self.assertTrue(path.is_file(), f"Missing deliverable: {path}")

            with zipfile.ZipFile(path, "r") as zf:
                self.assertIsNone(zf.testzip(), f"Corrupt zip structure in {filename}")
                names = zf.namelist()
                for name in names:
                    if name.endswith(".xml") or name.endswith(".rels"):
                        ET.fromstring(zf.read(name))

                wb_xml = ET.fromstring(zf.read("xl/workbook.xml"))
                sheets = [s.attrib["name"] for s in wb_xml.findall(".//m:sheet", NS)]
                self.assertEqual(sheets, expected_sheets)

                formula_count = 0
                for name in names:
                    if name.startswith("xl/worksheets/sheet") and name.endswith(".xml"):
                        sheet_xml = ET.fromstring(zf.read(name))
                        for formula in sheet_xml.findall(".//m:f", NS):
                            text = formula.text or ""
                            self.assertFalse(text.startswith("="), f"Formula should not start with '=': {text}")
                            formula_count += 1
                self.assertGreater(formula_count, 10, f"Expected live formulas in {filename}")


if __name__ == "__main__":
    unittest.main()
